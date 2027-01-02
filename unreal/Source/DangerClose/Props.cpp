#include "Props.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace DCProps
{
	// one actor made of coloured blocks and cylinders
	struct FBuild
	{
		AActor* Actor;

		FBuild(UWorld* World, const FVector& At, float Yaw)
		{
			Actor = World->SpawnActor<AActor>();
			USceneComponent* Root = NewObject<USceneComponent>(Actor);
			Actor->SetRootComponent(Root);
			Root->RegisterComponent();
			Actor->SetActorLocationAndRotation(At, FRotator(0, Yaw, 0));
		}

		void Part(const TCHAR* Mesh, const FVector& At, const FVector& Size, const FLinearColor& Colour, const FRotator& Turn = FRotator::ZeroRotator, float Glow = 0, float Rough = 0.45f)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Actor);
			C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Mesh, Mesh)));
			C->SetupAttachment(Actor->GetRootComponent());
			C->SetRelativeLocationAndRotation(At, Turn);
			C->SetRelativeScale3D(Size / 100);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Street/Materials/M_Plain.M_Plain"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			if (!Base) Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
			UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Base, C);
			Mat->SetVectorParameterValue(TEXT("Tint"), Colour);
			Mat->SetVectorParameterValue(TEXT("Color"), Colour);
			Mat->SetVectorParameterValue(TEXT("Glow"), FLinearColor(Glow, Glow, Glow));
			Mat->SetScalarParameterValue(TEXT("Roughness"), Rough);
			C->SetMaterial(0, Mat);
			C->RegisterComponent();
		}

		void Block(const FVector& At, const FVector& Size, const FLinearColor& Colour, const FRotator& Turn = FRotator::ZeroRotator, float Glow = 0, float Rough = 0.45f)
		{
			Part(TEXT("Cube"), At, Size, Colour, Turn, Glow, Rough);
		}

		// a tyre and its hub, axle across the car
		void Wheel(float X, float Y, float Radius)
		{
			const FRotator Flat(0, 0, 90);
			Part(TEXT("Cylinder"), FVector(X, Y, Radius), FVector(Radius * 2, Radius * 2, 28), FLinearColor(0.006f, 0.006f, 0.006f), Flat, 0, 0.9f);
			Part(TEXT("Cylinder"), FVector(X, Y + (Y > 0 ? 15 : -15), Radius), FVector(Radius, Radius, 4), FLinearColor(0.25f, 0.24f, 0.22f), Flat, 0, 0.3f);
		}
	};

	static void Saloon(FBuild& B, const FLinearColor& Body, bool bWrecked)
	{
		const FLinearColor Glass(0.012f, 0.018f, 0.025f), Dark(0.012f, 0.011f, 0.01f), Chrome(0.18f, 0.17f, 0.16f);
		const float Gloss = bWrecked ? 0.95f : 0.28f;
		// lower body, bonnet and boot
		B.Block(FVector(0, 0, 58), FVector(440, 188, 46), Body, FRotator::ZeroRotator, 0, Gloss);
		B.Block(FVector(150, 0, 87), FVector(140, 180, 16), Body, FRotator(bWrecked ? 22 : -3, 0, 0), 0, Gloss);
		B.Block(FVector(-170, 0, 88), FVector(100, 180, 18), Body, FRotator(3, 0, 0), 0, Gloss);
		// cabin: windows, sloped screens, pillars and roof
		if (!bWrecked)
		{
			B.Block(FVector(-30, 0, 112), FVector(170, 168, 44), Glass, FRotator::ZeroRotator, 0, 0.08f);
			B.Block(FVector(68, 0, 110), FVector(12, 166, 66), Glass, FRotator(48, 0, 0), 0, 0.08f);
			B.Block(FVector(-124, 0, 110), FVector(12, 166, 62), Glass, FRotator(-42, 0, 0), 0, 0.08f);
		}
		B.Block(FVector(-32, 0, 140), FVector(150, 172, 12), Body, FRotator::ZeroRotator, 0, Gloss);
		for (float Y : { -84.f, 84.f })
		{
			B.Block(FVector(66, Y, 112), FVector(10, 8, 74), Body, FRotator(48, 0, 0), 0, Gloss);
			B.Block(FVector(-36, Y, 112), FVector(12, 8, 52), Body, FRotator::ZeroRotator, 0, Gloss);
			B.Block(FVector(-122, Y, 112), FVector(14, 8, 66), Body, FRotator(-42, 0, 0), 0, Gloss);
		}
		B.Block(FVector(224, 0, 50), FVector(16, 192, 22), Chrome, FRotator::ZeroRotator, 0, 0.3f);
		B.Block(FVector(-224, 0, 50), FVector(16, 192, 22), Chrome, FRotator::ZeroRotator, 0, 0.3f);
		for (float Y : { -66.f, 66.f })
		{
			B.Block(FVector(221, Y, 70), FVector(6, 30, 14), bWrecked ? Dark : FLinearColor(1.f, 0.85f, 0.55f), FRotator::ZeroRotator, bWrecked ? 0.f : 1.5f);
			B.Block(FVector(-221, Y, 72), FVector(6, 34, 14), bWrecked ? Dark : FLinearColor(0.7f, 0.02f, 0.01f), FRotator::ZeroRotator, bWrecked ? 0.f : 1.2f);
		}
		for (float X : { -140.f, 140.f })
			for (float Y : { -88.f, 88.f })
			{
				B.Block(FVector(X, Y * 1.06f, 66), FVector(86, 6, 30), Dark);   // wheel arch
				B.Wheel(X, Y, 36);
			}
	}

	static void Truck(FBuild& B)
	{
		const FLinearColor Olive(0.045f, 0.06f, 0.022f), Canvas(0.075f, 0.07f, 0.035f), Dark(0.01f, 0.012f, 0.008f), Glass(0.012f, 0.02f, 0.025f);
		B.Block(FVector(0, 0, 70), FVector(450, 150, 26), Dark, FRotator::ZeroRotator, 0, 0.8f);
		// cab and short nose
		B.Block(FVector(182, 0, 112), FVector(90, 170, 60), Olive, FRotator::ZeroRotator, 0, 0.7f);
		B.Block(FVector(108, 0, 150), FVector(70, 196, 140), Olive, FRotator::ZeroRotator, 0, 0.7f);
		B.Block(FVector(146, 0, 184), FVector(8, 168, 52), Glass, FRotator(8, 0, 0), 0, 0.08f);
		for (float Y : { -99.f, 99.f }) B.Block(FVector(108, Y, 184), FVector(48, 4, 46), Glass, FRotator::ZeroRotator, 0, 0.08f);
		B.Block(FVector(232, 0, 86), FVector(14, 200, 24), Dark);
		for (float Y : { -60.f, 60.f }) B.Block(FVector(229, Y, 118), FVector(6, 24, 18), FLinearColor(1.f, 0.85f, 0.55f), FRotator::ZeroRotator, 1.5f);
		// bed, sides and a canvas top on hoops
		B.Block(FVector(-90, 0, 100), FVector(280, 200, 20), Olive, FRotator::ZeroRotator, 0, 0.7f);
		for (float Y : { -96.f, 96.f }) B.Block(FVector(-90, Y, 132), FVector(280, 10, 50), Olive, FRotator::ZeroRotator, 0, 0.7f);
		B.Block(FVector(-100, 0, 186), FVector(244, 188, 62), Canvas, FRotator::ZeroRotator, 0, 0.95f);
		B.Part(TEXT("Cylinder"), FVector(-100, 0, 214), FVector(70, 184, 244), Canvas, FRotator(90, 0, 0), 0, 0.95f);
		for (float X : { -190.f, -100.f, -10.f }) B.Block(FVector(X, 0, 186), FVector(9, 193, 66), Dark, FRotator::ZeroRotator, 0, 0.9f);
		for (float X : { -170.f, -75.f, 165.f })
			for (float Y : { -90.f, 90.f }) B.Wheel(X, Y, 50);
	}

	AActor* Car(UWorld* World, ECar Kind, const FVector& At, float Yaw)
	{
		FBuild B(World, At, Yaw);
		const FLinearColor Black(0.008f, 0.008f, 0.01f), White(0.55f, 0.55f, 0.52f);
		switch (Kind)
		{
		case ECar::ArmyTruck: Truck(B); break;
		case ECar::Wreck:
			Saloon(B, FLinearColor(0.014f, 0.009f, 0.007f), true);
			break;
		case ECar::Red: Saloon(B, FLinearColor(0.32f, 0.008f, 0.006f), false); break;
		case ECar::White: Saloon(B, White, false); break;
		case ECar::Police:
			Saloon(B, White, false);
			for (float Y : { -95.f, 95.f }) B.Block(FVector(-36, Y, 64), FVector(150, 3, 44), Black);
			B.Block(FVector(-32, -36, 154), FVector(30, 68, 16), FLinearColor(1.f, 0.02f, 0.01f), FRotator::ZeroRotator, 6);
			B.Block(FVector(-32, 36, 154), FVector(30, 68, 16), FLinearColor(0.02f, 0.1f, 1.f), FRotator::ZeroRotator, 6);
			break;
		case ECar::Cab:
			Saloon(B, FLinearColor(0.6f, 0.3f, 0.004f), false);
			B.Block(FVector(-32, 0, 158), FVector(34, 70, 22), FLinearColor(1.f, 0.75f, 0.3f), FRotator::ZeroRotator, 2);
			break;
		}
		return B.Actor;
	}

	AActor* Signal(UWorld* World, const FVector& At, float Reach)
	{
		FBuild B(World, At, 0);
		const FLinearColor Pole(0.035f, 0.036f, 0.032f), Housing(0.35f, 0.2f, 0.006f);
		const float Side = Reach > 0 ? 1.f : -1.f;
		B.Part(TEXT("Cylinder"), FVector(0, 0, 290), FVector(22, 22, 580), Pole);
		B.Part(TEXT("Cylinder"), FVector(0, 0, 14), FVector(48, 48, 28), Pole);
		B.Block(FVector(0, Reach / 2, 560), FVector(12, FMath::Abs(Reach), 12), Pole);
		for (float Along : { 0.55f, 0.96f })
		{
			const FVector Head(0, Reach * Along, 505);
			B.Block(Head, FVector(34, 36, 98), Housing);
			// red showing, amber and green dark; seen from both ways along the avenue
			const FLinearColor Lamps[] = { FLinearColor(1.f, 0.02f, 0.01f), FLinearColor(0.08f, 0.045f, 0.002f), FLinearColor(0.002f, 0.05f, 0.025f) };
			for (int32 I = 0; I < 3; ++I)
				for (float Face : { -18.f, 18.f })
				{
					B.Part(TEXT("Cylinder"), Head + FVector(Face, 0, 30 - I * 30), FVector(23, 23, 3), Lamps[I], FRotator(90, 0, 0), I ? 0.f : 7.f);
					B.Block(Head + FVector(Face * 1.35f, 0, 43 - I * 30), FVector(12, 28, 3), Housing);
				}
		}
		// a walk signal on the pole itself
		B.Block(FVector(0, -Side * 16, 260), FVector(26, 16, 30), Pole);
		B.Block(FVector(-14, -Side * 16, 260), FVector(2, 12, 22), FLinearColor(1.f, 0.35f, 0.02f), FRotator::ZeroRotator, 4);
		return B.Actor;
	}
}
