#include "Art.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace DCArt
{
	static IAssetRegistry& Registry() { return FModuleManager::LoadModuleChecked<FAssetRegistryModule>("AssetRegistry").Get(); }

	void Scan()
	{
		Registry().ScanPathsSynchronous({ TEXT("/Game/Street"), TEXT("/Game/Casting"), TEXT("/Game/Anim"), TEXT("/Game/Audio"), TEXT("/Game/Characters"), TEXT("/Game/FX") });
	}

	template <class T> static TArray<T*> Load(const FString& Folder)
	{
		TArray<FAssetData> Found;
		Registry().GetAssetsByPath(FName(*Folder), Found, true);
		TArray<T*> Out;
		for (const FAssetData& Data : Found)
			if (Data.GetClass() == T::StaticClass())
				if (T* Asset = Cast<T>(Data.GetAsset())) Out.Add(Asset);
		return Out;
	}

	TArray<UStaticMesh*> Models(const FString& Folder) { return Load<UStaticMesh>(Folder); }
	TArray<USkeletalMesh*> Skins(const FString& Folder) { return Load<USkeletalMesh>(Folder); }

	FBox Bounds(const TArray<UStaticMesh*>& Meshes)
	{
		FBox Box(ForceInit);
		for (UStaticMesh* Mesh : Meshes) Box += Mesh->GetBoundingBox();
		return Box;
	}

	// the street's materials are named after the models' slots
	void Dress(UStaticMeshComponent* Part, UStaticMesh* Mesh)
	{
		const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
		for (int32 I = 0; I < Slots.Num(); ++I)
		{
			FString Name = Slots[I].MaterialSlotName.ToString();
			for (int32 Try = 0; Try < 2; ++Try)
			{
				const FString Path = FString::Printf(TEXT("/Game/Street/Materials/MI_%s.MI_%s"), *Name, *Name);
				if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn))
				{
					Part->SetMaterial(I, Mat);
					FLinearColor Shine;
					if (Name.Contains(TEXT("_lit")) && Mat->GetVectorParameterValue(FName(TEXT("Glow")), Shine))
						Part->CreateDynamicMaterialInstance(I, Mat)->SetVectorParameterValue(TEXT("Glow"), Shine * 2.6f);
					break;
				}
				int32 Cut;
				if (!Name.FindLastChar('_', Cut)) break;
				Name.LeftInline(Cut);   // a numbered copy of a name
			}
		}
	}

	void Place(UWorld* World, const TArray<UStaticMesh*>& Meshes, const FTransform& At, TArray<AActor*>& Out)
	{
		for (UStaticMesh* Mesh : Meshes)
		{
			AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>();
			A->SetMobility(EComponentMobility::Movable);
			A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
			Dress(A->GetStaticMeshComponent(), Mesh);
			A->SetActorTransform(At);
			A->SetActorEnableCollision(false);
			Out.Add(A);
		}
	}

	void Stand(UWorld* World, const TArray<UStaticMesh*>& Meshes, const FVector& At, float Yaw, TArray<AActor*>& Out)
	{
		if (!Meshes.Num()) return;
		const FBox Box = Bounds(Meshes);
		const FVector Foot(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z);
		const FRotator Turn(0, Yaw, 0);
		Place(World, Meshes, FTransform(Turn, At - Turn.RotateVector(Foot)), Out);
	}
}
