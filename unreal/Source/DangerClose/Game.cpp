#include "Game.h"
#include "Arms.h"
#include "Ragdoll.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/BoxComponent.h"
#include "Components/DecalComponent.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Art.h"
#include "Props.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraActor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/Canvas.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PointLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundConcurrency.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Sound/SoundWave.h"
#include "UnrealClient.h"
#include "CanvasItem.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

static FVector Cm(const FVector2D& P, float Z = 0) { return FVector(P.X * 100, P.Y * 100, Z); }

static UStaticMesh* Shape(const TCHAR* Name)
{
	return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name));
}

static void Paint(UStaticMeshComponent* Part, const FLinearColor& Colour)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Base, Part);
	Mat->SetVectorParameterValue(TEXT("Color"), Colour);
	Part->SetMaterial(0, Mat);
}

// ---------------------------------------------------------------- bodies

ADCBody::ADCBody()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Feet"));
	Hips = CreateDefaultSubobject<USceneComponent>(TEXT("Hips"));
	Hips->SetupAttachment(RootComponent);
}

void ADCBody::Dress(bool bSoldier, int32 Id)
{
	bIsSoldier = bSoldier;
	Number = Id;
	if (!bSoldier) SetActorScale3D(FVector(0.93f + (Id * 37 % 15) / 100.f));   // one model, so at least not one height
	auto Wear = [this](USkeletalMesh* Mesh, USceneComponent* To)
	{
		USkeletalMeshComponent* Part = NewObject<USkeletalMeshComponent>(this);
		Part->SetSkeletalMesh(Mesh);
		Part->SetupAttachment(To);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->RegisterComponent();
		return Part;
	};
	auto Person = [this, &Wear](const FString& Folder, const FString& Name)
	{
		USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/%s.%s"), *Folder, *Name, *Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Body) return false;
		Skin = Wear(Body, Hips);
		Skin->SetRelativeRotation(FRotator(0, -90, 0));
		for (USkeletalMesh* Mesh : DCArt::Skins(Folder))
		{
			const FString Part = Mesh->GetName();
			if (Mesh == Body || (Part.StartsWith(TEXT("zombie")) && (Part.Contains(TEXT("cornea")) || Part.Contains(TEXT("lash")) || Part.Contains(TEXT("tongue")) || Part.Contains(TEXT("teeth"))))) continue;
			USkeletalMeshComponent* Piece = Wear(Mesh, Skin);
			Pieces.Add(Piece);
			Piece->SetLeaderPoseComponent(Skin);
			Piece->SetCastShadow(Part.Contains(TEXT("clothes")) || Part.Contains(TEXT("uniform")) || Part.Contains(TEXT("kit")));
		}
		return true;
	};
	if (bSoldier && LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Anim/s_walk.s_walk"), nullptr, LOAD_Quiet | LOAD_NoWarn)
		&& Person(TEXT("/Game/Casting/soldier/soldier/SkeletalMeshes"), TEXT("soldier_body")))
	{
		// the clip moves a hidden man; the one seen is a copy of him with his arms put on the rifle
		Posed = NewObject<UPoseableMeshComponent>(this);
		Posed->SetSkinnedAssetAndUpdate(Skin->GetSkeletalMeshAsset());
		Posed->SetupAttachment(Skin);
		Posed->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Posed->RegisterComponent();
		for (USkeletalMeshComponent* Piece : Pieces) Piece->SetLeaderPoseComponent(Posed);
		Skin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Skin->SetVisibility(false);
		const TArray<UStaticMesh*> Rifle = DCArt::Models(TEXT("/Game/Casting/rifle"));
		if (Rifle.Num())
		{
			Weapon = NewObject<USceneComponent>(this);
			Weapon->SetupAttachment(RootComponent);
			Weapon->RegisterComponent();
			const FRotator Turn(0, -90, 0);
			const FVector Middle = Turn.RotateVector(DCArt::Bounds(Rifle).GetCenter());
			for (UStaticMesh* Mesh : Rifle)
			{
				UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
				Part->SetStaticMesh(Mesh);
				Part->SetupAttachment(Weapon);
				Part->SetRelativeLocationAndRotation(FVector(14, 0, 4) - Middle, Turn);
				Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Part->RegisterComponent();
				if (Mesh->GetName().Contains(TEXT("magazine"))) { Magazine = Part; MagazineHome = Part->GetRelativeLocation(); }
			}
		}
		return;
	}
	if (bSoldier)
	{
		// the kit soldier from the street scene, rifle up
		TArray<UStaticMesh*> Man = DCArt::Models(TEXT("/Game/Street/Models/soldier_aim"));
		const TArray<UStaticMesh*> Rifle = DCArt::Models(TEXT("/Game/Street/Models/soldier_aim_rifle"));
		if (Man.Num())
		{
			const FBox Box = DCArt::Bounds(Man);
			const FRotator Turn(0, -90, 0);   // models face +Y
			const FVector At = -Turn.RotateVector(FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z));
			Man.Append(Rifle);
			for (UStaticMesh* Mesh : Man)
			{
				UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
				Part->SetStaticMesh(Mesh);
				Part->SetupAttachment(Hips);
				Part->SetRelativeLocationAndRotation(At, Turn);
				Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Part->RegisterComponent();
			}
			return;
		}
	}
	else if (LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Anim/walk_a.walk_a"), nullptr, LOAD_Quiet | LOAD_NoWarn)
		&& Person(TEXT("/Game/Casting/zombie/zombie/SkeletalMeshes"), TEXT("zombie_body")))
		return;
	auto Add = [this](const TCHAR* Mesh, FVector At, FVector Size, FLinearColor Colour)
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetStaticMesh(Shape(Mesh));
		Part->SetupAttachment(Hips);
		Part->SetRelativeLocation(At);
		Part->SetRelativeScale3D(Size / 100);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->RegisterComponent();
		Paint(Part, Colour);
		Parts.Add(Part);
	};
	const FLinearColor Cloth = bSoldier ? FLinearColor(0.07f, 0.11f, 0.04f) : FLinearColor(0.05f + 0.03f * (Id % 3), 0.07f, 0.09f + 0.03f * (Id % 2));
	const FLinearColor Flesh = bSoldier ? FLinearColor(0.5f, 0.3f, 0.2f) : FLinearColor(0.22f, 0.3f, 0.16f);
	Add(TEXT("Cylinder"), FVector(0, -12, 45), FVector(20, 20, 90), Cloth * 0.7f);
	Add(TEXT("Cylinder"), FVector(0, 12, 45), FVector(20, 20, 90), Cloth * 0.7f);
	Add(TEXT("Cylinder"), FVector(0, 0, 120), FVector(36, 46, 62), Cloth);
	Add(TEXT("Sphere"), FVector(0, 0, 166), FVector(26, 26, 28), Flesh);
	const float Reach = bSoldier ? 25 : 38;
	Add(TEXT("Cube"), FVector(Reach, -24, 136), FVector(55, 10, 10), Cloth);
	Add(TEXT("Cube"), FVector(Reach, 24, 136), FVector(55, 10, 10), Cloth);
	if (bSoldier)
	{
		Add(TEXT("Sphere"), FVector(0, 0, 174), FVector(32, 32, 22), Cloth * 0.6f);
		Add(TEXT("Cube"), FVector(52, 8, 134), FVector(80, 7, 11), FLinearColor(0.015f, 0.015f, 0.015f));
	}
}

void ADCBody::Play(const TCHAR* Name, bool bLoop, float Rate)
{
	UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Anim/%s.%s"), Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	if (!Clip) return;
	if (Clip != Playing)
	{
		Playing = Clip;
		Skin->PlayAnimation(Clip, bLoop);
		if (bLoop) Skin->SetPosition(FMath::Fmod(Number * 0.73f, Clip->GetPlayLength()), false);   // out of step with each other
	}
	Skin->SetPlayRate(Rate);
}

// walking clips carry the body forward; the battle decides where it is, so take that travel back out
void ADCBody::Hold(bool bFalling)
{
	static const FName Hips0(TEXT("mixamorig_Hips"));
	FVector Off = Skin->GetSocketTransform(Hips0, RTS_Component).GetLocation();
	Off.Z = 0;
	Skin->SetRelativeLocation(bFalling ? FVector::ZeroVector : -Skin->GetRelativeRotation().RotateVector(Off));
}

// the dead go limp: physics drops them on whatever is there, and once they have settled they stay put
void ADCBody::Fall()
{
	const float Now = GetWorld()->GetTimeSeconds();
	if (FellAt < 0)
	{
		FellAt = Now;
		if (Posed)
		{
			for (USkeletalMeshComponent* Piece : Pieces) Piece->SetLeaderPoseComponent(Skin);
			Posed->SetVisibility(false);
			Skin->SetVisibility(true);
		}
		Skin->SetPhysicsAsset(DCRagdoll(Skin->GetSkeletalMeshAsset()), true);
		Skin->SetCollisionProfileName(TEXT("Ragdoll"));
		Skin->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		Skin->SetAllBodiesSimulatePhysics(true);
		Skin->WakeAllRigidBodies();
		// knocked back and a little to one side, no two alike
		const FVector Push = GetActorQuat().RotateVector(FVector(-230 - Number * 37 % 150, Number * 53 % 200 - 100, 60));
		Skin->SetPhysicsLinearVelocity(Push * 0.35f, false);
		Skin->SetPhysicsLinearVelocity(Push, true, TEXT("mixamorig_Spine2"));
	}
	// then it bleeds: a pool that soaks out from under the hips for a few seconds
	if (!Blood && Now - FellAt > 1.2f)
		if (UMaterialInterface* Red = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/FX/M_DCBlood.M_DCBlood"), nullptr, LOAD_Quiet | LOAD_NoWarn))
		{
			Blood = NewObject<UDecalComponent>(this);
			Blood->SetDecalMaterial(Red);
			Blood->DecalSize = FVector(10, 100, 100);
			Blood->SetupAttachment(RootComponent);
			Blood->RegisterComponent();
			FVector At = Skin->GetSocketLocation(TEXT("mixamorig_Spine1"));
			At.Z = 1;
			Blood->SetWorldLocationAndRotation(At, FRotator(-90, Number * 71 % 360, 0));
		}
	if (Blood && Now - FellAt < 8)
	{
		const float Size = (0.3f + 0.7f * FMath::Min(1.f, (Now - FellAt - 1.2f) / 5)) * (0.75f + Number * 29 % 50 / 100.f);
		Blood->SetWorldScale3D(FVector(1, Size, Size));
	}
	if (!bStill && Now - FellAt > 3)
	{
		bStill = true;
		Skin->SetComponentTickEnabled(false);
		Skin->SetAllBodiesSimulatePhysics(false);
		Skin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void ADCBody::ShowSoldier(const DC::FSoldier& S)
{
	if (!Skin) { Show(S.Pos, S.Yaw, DC::EZState::Walk, 1, S.bAlive); return; }
	if (!S.bAlive)
	{
		// the rifle falls out of his hands and lies on its side next to him
		if (Weapon && FellAt < 0) Weapon->SetWorldLocationAndRotation(GetActorLocation() + GetActorQuat().RotateVector(FVector(25, 62, 5)), GetActorQuat() * FRotator(0, 35 + Number * 47 % 90, 90).Quaternion());
		if (Magazine) { Magazine->SetRelativeLocation(MagazineHome); Magazine->SetVisibility(true); }
		Fall();
		return;
	}
	SetActorLocationAndRotation(Cm(S.Pos), FRotator(0, S.Yaw, 0));
	Hold(false);
	if (S.bMoving) Play(TEXT("s_walk"), true, 1.4f);
	else Play(TEXT("s_idle"), true, 1);
	if (!Posed || !Weapon) return;
	Posed->CopyPoseFromSkeletalComponent(Skin);
	Posed->RefreshBoneTransforms();
	const FQuat Aim = GetActorQuat();
	const float Done = S.Reload > 0 ? FMath::Clamp(1 - S.Reload / 2.2f, 0.f, 1.f) : -1.f;
	const float Tilt = Done < 0 ? 0.f : FMath::SmoothStep(0.f, 0.14f, Done) - FMath::SmoothStep(0.84f, 1.f, Done);
	const FVector Shoulder = Posed->GetBoneLocationByName(TEXT("mixamorig_RightArm"), EBoneSpaces::WorldSpace);
	// in a reload the gun comes in and turns, about the grip, so the magazine faces the left hand
	const FQuat Turned = Aim * FRotator(22 * Tilt, -14 * Tilt, -35 * Tilt).Quaternion();
	const FVector Grip = Shoulder + Aim.RotateVector(DCArms::FromShoulder + FVector(-3.5f, 0, 0) + Tilt * FVector(-3, -5, -6));
	const FTransform Gun(Turned, Grip + Turned.RotateVector(FVector(3.5f, 0, 0)));
	Weapon->SetWorldTransform(Gun);
	DCArms::Hold(Posed, Gun, Aim, Done);
	if (Magazine)
	{
		Magazine->SetRelativeLocation(MagazineHome + DCArms::MagazineShift(Posed, Gun, Done));
		Magazine->SetVisibility(!(Done > 0.33f && Done < 0.43f));
	}
}

void ADCBody::Show(const FVector2D& Pos, float Yaw, DC::EZState State, float T, bool bAlive, float Speed)
{
	if (Skin && !bAlive) { Fall(); return; }
	SetActorLocationAndRotation(Cm(Pos), FRotator(0, Yaw, 0));
	if (Skin)
	{
		Hold(false);
		static const TCHAR* Walks[] = { TEXT("walk_a"), TEXT("walk_b"), TEXT("walk_c") };
		if (State == DC::EZState::Attack) Play(Number % 2 ? TEXT("attack_a") : TEXT("attack_b"), true, 2.2f);
		else if (State == DC::EZState::Lunge) Play(TEXT("run"), true, 1.8f);
		else if (Speed > 2) Play(TEXT("run"), true, Speed / 3.2f);
		else Play(Walks[Number % 3], true, Speed / 0.8f);
		const float Dive = bAlive && State == DC::EZState::Lunge ? -35 * FMath::Sin(FMath::Min(1.f, T / 1.1f) * PI) : 0;
		Hips->SetRelativeRotation(FRotator(Dive, 0, 0));
		return;
	}
	float Lean = 0;
	if (bAlive && State == DC::EZState::Lunge) Lean = -45 * FMath::Sin(FMath::Min(1.f, T / 1.1f) * PI);
	else if (bAlive && State == DC::EZState::Attack) Lean = -22 * FMath::Max(0.f, FMath::Sin(T * 4.8f));
	// the dead fall onto their backs
	const float Pitch = bAlive ? Lean : 90 * FMath::Min(1.f, (bIsSoldier ? 1.f : T) / 0.6f);
	Hips->SetRelativeRotation(FRotator(Pitch, 0, 0));
	Hips->SetRelativeLocation(FVector(0, 0, bAlive ? 0 : 12));
}

// ---------------------------------------------------------------- game mode

ADCGameMode::ADCGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = ADCPawn::StaticClass();
	HUDClass = ADCHUD::StaticClass();
}

void ADCGameMode::BeginPlay()
{
	Super::BeginPlay();
	DCArt::Scan();
	Sim = MakeUnique<DC::FSim>(FMath::Rand());
	Light();
	Flash = NewObject<UPointLightComponent>(this);
	Flash->SetMobility(EComponentMobility::Movable);
	Flash->RegisterComponent();
	Flash->SetLightColor(FLinearColor(1.f, 0.7f, 0.35f));
	Flash->SetAttenuationRadius(700);
	Flash->SetIntensityUnits(ELightUnits::Candelas);
	Flash->SetIntensity(0);
	BuildStreet();
	// the second car in the battle's list is the one alight
	int32 Cars = 0;
	for (const DC::FBoxRec& B : Sim->Boxes)
		if (B.Kind == DC::EBox::Car && Cars++ == 1)
			Burn(FVector((B.MaxX + B.MinX) * 50 + 110, (B.MaxY + B.MinY) * 50, 105), 1.05f);
	if (FParse::Param(FCommandLine::Get(), TEXT("dcauto"))) { AutoFight(); return; }
	if (FParse::Param(FCommandLine::Get(), TEXT("dcaudio"))) { bAudioTest = true; bPaused = true; return; }
	if (FParse::Param(FCommandLine::Get(), TEXT("dcbot"))) Bot = MakeUnique<DC::FBot>(DC::ESkill::Player, 3);
	Say(TEXT("Hold the intersection. WASD move, mouse aim, R reload, Tab commands from above."), 10);
}

void ADCGameMode::Light()
{
	UWorld* W = GetWorld();
	ADirectionalLight* Sun = W->SpawnActor<ADirectionalLight>(FVector(0, 0, 1000), FRotator(-24, 34, 0));
	Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Sun->GetLightComponent()->SetIntensity(3.6f);
	Sun->GetLightComponent()->SetLightColor(FLinearColor(1.f, 0.46f, 0.18f));
	if (UMaterialInterface* Dusk = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/FX/M_DCSky.M_DCSky"), nullptr, LOAD_Quiet | LOAD_NoWarn))
	{
		AStaticMeshActor* Dome = W->SpawnActor<AStaticMeshActor>(FVector(3000, 0, 0), FRotator::ZeroRotator);
		Dome->SetMobility(EComponentMobility::Movable);
		Dome->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Sphere")));
		Dome->GetStaticMeshComponent()->SetMaterial(0, Dusk);
		Dome->GetStaticMeshComponent()->SetCastShadow(false);
		Dome->SetActorEnableCollision(false);
		Dome->SetActorScale3D(FVector(1500));
	}
	ASkyLight* Sky = W->SpawnActor<ASkyLight>(FVector(0, 0, 900), FRotator::ZeroRotator);
	Sky->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Sky->GetLightComponent()->bRealTimeCapture = true;
	Sky->GetLightComponent()->SetIntensity(1.6f);
	AExponentialHeightFog* Fog = W->SpawnActor<AExponentialHeightFog>(FVector::ZeroVector, FRotator::ZeroRotator);
	Fog->GetComponent()->SetFogDensity(0.02f);
	Fog->GetComponent()->SetFogHeightFalloff(0.12f);
	Fog->GetComponent()->SetStartDistance(1800);
	Fog->GetComponent()->SetFogInscatteringColor(FLinearColor(0.16f, 0.062f, 0.024f));
	auto Lamp = [W](FVector At, float Power, FLinearColor Colour, float Radius)
	{
		APointLight* L = W->SpawnActor<APointLight>(At, FRotator::ZeroRotator);
		UPointLightComponent* C = Cast<UPointLightComponent>(L->GetLightComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetIntensityUnits(ELightUnits::Candelas);
		C->SetIntensity(Power);
		C->SetLightColor(Colour);
		C->SetAttenuationRadius(Radius);
	};
	const FLinearColor Street(1.f, 0.72f, 0.42f);
	Burn(FVector(1400, 560, 0), 1.3f);
	Burn(FVector(-1900, -420, 0), 1.6f);
	Burn(FVector(-330, -1700, 0), 1.4f);
	Burn(FVector(4200, 420, 0), 1.2f);
	Burn(FVector(6900, -480, 0), 1.5f);
	MuzzleGlow = Glow(FVector::ZeroVector, FVector(9, 9, 9), FLinearColor(1.f, 0.65f, 0.2f), 20, TEXT("Sphere"));
	MuzzleGlow->SetActorHiddenInGame(true);
	for (int32 X = -2000; X <= 8000; X += 1400)
		Lamp(FVector(X, (X / 1400) % 2 ? 530 : -530, 505), 190, Street, 2200);
	for (int32 Y : { -2200, 2200 })
	{
		Lamp(FVector(0, Y, 520), 130, Street, 2200);
		Lamp(FVector(5500, Y, 520), 130, Street, 2200);
	}
	Lamp(FVector(250, 0, 420), 45, FLinearColor(1.f, 0.6f, 0.3f), 1400);
	// a soft fill over each crossing so the dead can be picked out
	Lamp(FVector(0, 0, 900), 110, FLinearColor(0.85f, 0.65f, 0.55f), 3000);
	Lamp(FVector(5500, 0, 900), 110, FLinearColor(0.85f, 0.65f, 0.55f), 3000);
}

// the buildings, ground and scattered things: these never move
void ADCGameMode::BuildStreet()
{
	UWorld* W = GetWorld();
	TArray<AActor*> Made;
	auto Flat = [this, W](FVector At, FVector2D Size, const TCHAR* Material, float TileU, float TileV)
	{
		AStaticMeshActor* A = W->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Plane")));
		A->SetActorScale3D(FVector(Size.X / 100, Size.Y / 100, 1));
		A->SetActorEnableCollision(false);
		const FString Path = FString::Printf(TEXT("/Game/Street/Materials/MI_%s.MI_%s"), Material, Material);
		if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn))
		{
			UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Base, A);
			Mat->SetScalarParameterValue(TEXT("TileU"), TileU);
			Mat->SetScalarParameterValue(TEXT("TileV"), TileV);
			A->GetStaticMeshComponent()->SetMaterial(0, Mat);
		}
		else Paint(A->GetStaticMeshComponent(), FLinearColor(0.035f, 0.037f, 0.042f));
	};
	Flat(FVector(3500, 0, 0), FVector2D(15000, 9000), TEXT("asphalt"), 40, 21);

	auto Slab = [this, W, &Made](FVector At, FVector Size, float Yaw, FLinearColor Colour, float Rough = 0.9f)
	{
		AStaticMeshActor* A = W->SpawnActor<AStaticMeshActor>(At, FRotator(0, Yaw, 0));
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Cube")));
		A->SetActorScale3D(Size / 100);
		A->SetActorEnableCollision(false);
		Paint(A->GetStaticMeshComponent(), Colour);
		Made.Add(A);
	};
	// a tar roof with a parapet and a few units on it, for the view from above
	FRandomStream Tops(11);
	auto Roof = [&Slab, &Tops](const FBox& Local, const FTransform& Where)
	{
		const FVector Size = Local.GetSize() * Where.GetScale3D();
		const float Yaw = Where.Rotator().Yaw;
		auto At = [&](float U, float V, float Z) { return Where.TransformPosition(FVector(Local.Min.X + Local.GetSize().X * U, Local.Min.Y + Local.GetSize().Y * V, 0)) + FVector(0, 0, Z); };
		const float Top = Local.Max.Z - 45;
		Slab(At(0.5f, 0.45f, Top), FVector(Size.X - 10, Size.Y * 0.88f, 12), Yaw, FLinearColor(0.022f, 0.021f, 0.022f));
		for (float V : { 0.01f, 0.89f }) Slab(At(0.5f, V, Top + 25), FVector(Size.X, 22, 40), Yaw, FLinearColor(0.12f, 0.1f, 0.085f));
		for (int32 I = 0; I < 3; ++I)
		{
			const float S = Tops.FRandRange(60, 150);
			Slab(At(Tops.FRandRange(0.15f, 0.85f), Tops.FRandRange(0.15f, 0.7f), Top + S * 0.3f), FVector(S, S * 0.8f, S * 0.6f), Yaw,
				I ? FLinearColor(0.05f, 0.035f, 0.025f) : FLinearColor(0.28f, 0.28f, 0.27f));
		}
	};
	const FLinearColor Yellow(0.45f, 0.26f, 0.015f), White(0.5f, 0.5f, 0.48f), Curb(0.16f, 0.15f, 0.14f);
	// double yellow lines, broken at the crossings
	for (const auto& Run : { FVector2D(-3000, -1150), FVector2D(1150, 4350), FVector2D(6650, 9000) })
		for (float Y : { -14.f, 14.f })
			Slab(FVector((Run.X + Run.Y) / 2, Y, 1), FVector(Run.Y - Run.X, 11, 1), 0, Yellow);
	for (float Cross : { 0.f, 5500.f })
	{
		for (float Side : { -1.f, 1.f })
		{
			for (float Y : { -14.f, 14.f }) Slab(FVector(Cross + Y, Side * 2150, 1), FVector(11, 2000, 1), 0, Yellow);
			// zebra stripes on all four arms
			for (float Step = -600; Step <= 600; Step += 150)
			{
				Slab(FVector(Cross + Side * 960, Step, 1), FVector(280, 60, 1), 0, White);
				Slab(FVector(Cross + Step, Side * 960, 1), FVector(60, 280, 1), 0, White);
			}
		}
	}

	struct FHouse { const TCHAR* Name; float Width; };
	const FHouse Houses[] = { { TEXT("row_flats"), 900 }, { TEXT("row_diner"), 800 }, { TEXT("row_loft"), 1100 },
		{ TEXT("row_hardware"), 1000 }, { TEXT("corner_tap"), 900 }, { TEXT("corner_drug"), 900 } };
	int32 Next = 0;
	// a run of fronts from Start, Length long, along Along; each is stretched a little so the run fits exactly
	auto Row = [&](FVector Start, FVector Along, float Length, float Yaw)
	{
		TArray<int32> Picks;
		float Sum = 0;
		while (Sum + 400 < Length) { Picks.Add(Next++ % 6); Sum += Houses[Picks.Last()].Width; }
		if (!Picks.Num()) return;
		const float Stretch = Length / Sum;
		float Done = 0;
		const bool bBackwards = FVector::DotProduct(FRotator(0, Yaw, 0).Vector(), Along) < 0;
		for (int32 Pick : Picks)
		{
			const float Width = Houses[Pick].Width * Stretch;
			const FVector At = Start + Along * (Done + (bBackwards ? Width : 0));
			const TArray<UStaticMesh*> House = DCArt::Models(FString(TEXT("/Game/Street/Models/")) + Houses[Pick].Name);
			const FTransform Where(FRotator(0, Yaw, 0), At, FVector(Stretch, 1, 1));
			const int32 First = Made.Num();
			DCArt::Place(W, House, Where, Made);
			if (House.Num()) Roof(DCArt::Bounds(House), Where);
			const FVector Mid = Where.TransformPosition(DCArt::Bounds(House).GetCenter());
			for (int32 I = First; I < Made.Num(); ++I) Tall.Add({ Made[I], Made[I]->GetActorLocation(), Made[I]->GetActorScale3D(), Mid });
			Done += Width;
		}
	};
	const float Edge = 800, Depth = 700;
	const float Segments[3][2] = { { -3000, -800 }, { 800, 4700 }, { 6300, 9000 } };
	for (const auto& S : Segments)
	{
		Row(FVector(S[0], -Edge, 0), FVector(1, 0, 0), S[1] - S[0], 0);
		Row(FVector(S[0], Edge, 0), FVector(1, 0, 0), S[1] - S[0], 180);
	}
	for (float Face : { -800.f, 800.f, 4700.f, 6300.f })
	{
		const float Yaw = (Face == -800 || Face == 4700) ? -90 : 90;
		Row(FVector(Face, Edge + Depth, 0), FVector(0, 1, 0), 3200 - Edge - Depth, Yaw);
		Row(FVector(Face, -3200, 0), FVector(0, 1, 0), 3200 - Edge - Depth, Yaw);
	}

	Row(FVector(9600, -800, 0), FVector(0, 1, 0), 1600, 90);
	Row(FVector(-3300, -800, 0), FVector(0, 1, 0), 1600, -90);
	for (float Mouth : { -800.f, 4700.f })
	{
		Row(FVector(Mouth, -3400, 0), FVector(1, 0, 0), 1600, 0);
		Row(FVector(Mouth, 3400, 0), FVector(1, 0, 0), 1600, 180);
	}

	// stains, scorch marks, rubble and blown paper, as thick as in the mock-ups
	FRandomStream Mess(23);
	for (int32 I = 0; I < 150; ++I)
	{
		const bool bAcross = I % 3 == 0;
		const float Cross = I % 2 ? 5500.f : 0.f;
		const FVector At = bAcross ? FVector(Cross + Mess.FRandRange(-500, 500), Mess.FRandRange(-2800, 2800), 1.5f + I * 0.003f)
			: FVector(Mess.FRandRange(-2600, 8400), Mess.FRandRange(-520, 520), 1.5f + I * 0.003f);
		const float Big = Mess.FRandRange(120, 380);
		const FLinearColor Dirt = I % 5 == 0 ? FLinearColor(0.035f, 0.004f, 0.002f) : FLinearColor(0.006f, 0.004f, 0.003f);
		Soft(At, FVector(Big, Big * Mess.FRandRange(0.5f, 1.1f), 3), Dirt, 1, I % 5 == 0 ? 0.9f : 0.6f);
	}
	for (int32 I = 0; I < 260; ++I)
	{
		const float X = Mess.FRandRange(-2600, 8400), Y = Mess.FRandRange(-740, 740);
		const float Yaw = Mess.FRandRange(0, 360);
		if (I % 3 == 0) Slab(FVector(X, Y, 2.5f), FVector(22, 30, 0.6f), Yaw, FLinearColor(0.35f, 0.32f, 0.27f));
		else
		{
			const float S = Mess.FRandRange(5, 19);
			Slab(FVector(X, Y, S * 0.3f), FVector(S, S * 1.6f, S * 0.7f), Yaw, I % 3 == 1 ? FLinearColor(0.16f, 0.06f, 0.035f) : FLinearColor(0.09f, 0.08f, 0.07f));
		}
	}

	// paved sidewalks with a kerb, and the lamp posts that light them
	for (const auto& S : Segments)
		for (float Side : { -1.f, 1.f })
		{
			const float Length = S[1] - S[0], Mid = (S[0] + S[1]) / 2;
			Flat(FVector(Mid, Side * 680, 3), FVector2D(Length, 240), TEXT("paving"), Length / 180, 1.3f);
			Slab(FVector(Mid, Side * 556, 6), FVector(Length, 14, 12), 0, Curb);
		}
	for (float Face : { -800.f, 800.f, 4700.f, 6300.f })
		for (float Side : { -1.f, 1.f })
		{
			const float In = (Face == -800 || Face == 4700) ? 1 : -1;
			Flat(FVector(Face + In * 120, Side * 2000, 3.5f), FVector2D(240, 2400), TEXT("paving"), 1.3f, 13);
			Slab(FVector(Face + In * 244, Side * 2000, 6), FVector(14, 2400, 12), 0, Curb);
		}
	for (int32 X = -2000; X <= 8000; X += 1400)
	{
		const float Y = (X / 1400) % 2 ? 590 : -590;
		Slab(FVector(X, Y, 270), FVector(14, 14, 540), 0, FLinearColor(0.02f, 0.02f, 0.02f));
		Slab(FVector(X, Y + (Y > 0 ? -45 : 45), 535), FVector(30, 100, 14), 0, FLinearColor(0.02f, 0.02f, 0.02f));
	}

	for (float Cross : { 0.f, 5500.f })
	{
		DCProps::Signal(W, FVector(Cross + 640, 640, 0), -420);
		DCProps::Signal(W, FVector(Cross + 640, -640, 0), 420);
	}

	FRandomStream Random(7);
	const TCHAR* Litter[] = { TEXT("metal_trash_can"), TEXT("trashbag"), TEXT("cardboard_box_01"), TEXT("barrel_03"),
		TEXT("old_military_crate"), TEXT("wooden_crate_02"), TEXT("fire_hydrant") };
	for (int32 I = 0; I < 60; ++I)
	{
		const float X = Random.FRandRange(-2800, 8600);
		if (FMath::Abs(X) < 900 || FMath::Abs(X - 5500) < 900) continue;
		const float Y = (I % 2 ? 1 : -1) * Random.FRandRange(725, 765);
		DCArt::Stand(W, DCArt::Models(FString(TEXT("/Game/Street/Models/")) + Litter[I % 7]), FVector(X, Y, 0), Random.FRandRange(0, 360), Made);
	}
}

void ADCGameMode::CutAway(bool bAbove, const FVector2D& Look)
{
	const FVector2D Away(0.707, 0.707);   // the high camera looks this way
	for (FTall& T : Tall)
	{
		const bool bLow = bAbove && FVector2D::DotProduct(FVector2D(T.Mid.X, T.Mid.Y) - Look * 100, Away) < -500;
		if (bLow == T.bLow || !T.Actor.IsValid()) continue;
		T.bLow = bLow;
		const float K = bLow ? 0.22f : 1.f;
		T.Actor->SetActorLocation(FVector(T.At.X, T.At.Y, T.At.Z * K));
		T.Actor->SetActorScale3D(FVector(T.Scale.X, T.Scale.Y, T.Scale.Z * K));
	}
}

// a lit shape that shines by itself, made from the street's plain material
AActor* ADCGameMode::Glow(const FVector& At, const FVector& Size, const FLinearColor& Colour, float Strength, const TCHAR* Mesh)
{
	AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
	A->SetMobility(EComponentMobility::Movable);
	A->GetStaticMeshComponent()->SetStaticMesh(Shape(Mesh));
	A->SetActorScale3D(Size / 100);
	A->SetActorEnableCollision(false);
	A->GetStaticMeshComponent()->SetCastShadow(false);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Street/Materials/M_Plain.M_Plain"), nullptr, LOAD_Quiet | LOAD_NoWarn))
	{
		UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Base, A);
		Mat->SetVectorParameterValue(TEXT("Tint"), Colour);
		Mat->SetVectorParameterValue(TEXT("Glow"), FLinearColor(Strength, Strength, Strength));
		A->GetStaticMeshComponent()->SetMaterial(0, Mat);
	}
	else Paint(A->GetStaticMeshComponent(), Colour);
	return A;
}

AActor* ADCGameMode::Soft(const FVector& At, const FVector& Size, const FLinearColor& Colour, float Strength, float Opacity)
{
	AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
	A->SetMobility(EComponentMobility::Movable);
	A->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Sphere")));
	A->SetActorScale3D(Size / 100);
	A->SetActorEnableCollision(false);
	A->GetStaticMeshComponent()->SetCastShadow(false);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/FX/M_DCPuff.M_DCPuff"), nullptr, LOAD_Quiet | LOAD_NoWarn))
	{
		UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Base, A);
		Mat->SetVectorParameterValue(TEXT("Tint"), Colour);
		Mat->SetScalarParameterValue(TEXT("Glow"), Strength);
		Mat->SetScalarParameterValue(TEXT("Opacity"), Opacity);
		A->GetStaticMeshComponent()->SetMaterial(0, Mat);
	}
	else Paint(A->GetStaticMeshComponent(), Colour);
	return A;
}

// a fire: licking flames, a tall column of smoke and a flickering light
void ADCGameMode::Burn(const FVector& At, float Size)
{
	for (int32 I = 0; I < 14; ++I)
	{
		const FVector Off(FMath::FRandRange(-55.f, 55.f) * Size, FMath::FRandRange(-55.f, 55.f) * Size, FMath::FRandRange(25.f, 90.f) * Size);
		const float Big = (I < 3 ? 100.f : 55.f) * Size;
		AActor* A = Soft(At + Off, FVector(Big), I % 3 ? FLinearColor(1.f, 0.24f, 0.015f) : FLinearColor(1.f, 0.6f, 0.12f), I % 3 ? 2.2f : 3.2f, 0.95f);
		Licks.Add({ A, At + Off, Big, I * 1.7f + Size, false });
	}
	for (int32 I = 0; I < 12; ++I)
		Licks.Add({ Soft(At, FVector(100), FLinearColor(0.035f, 0.026f, 0.024f), 1.f, 0.75f), At + FVector(0, 0, 120 * Size), Size, I / 12.f, true });
	UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
	Light->SetMobility(EComponentMobility::Movable);
	Light->RegisterComponent();
	Light->SetWorldLocation(At + FVector(0, 0, 130 * Size));
	Light->SetIntensityUnits(ELightUnits::Candelas);
	Light->SetLightColor(FLinearColor(1.f, 0.42f, 0.1f));
	Light->SetAttenuationRadius(2000);
	FireLights.Add(Light);
}

void ADCGameMode::Explode(const FVector& At)
{
	auto Add = [this](AActor* A, FVector Velocity, float Life, float From, float To, float Gravity)
	{
		Puffs.Add({ A, Velocity, 0, Life, From, To, Gravity });
	};
	// fireball, rising smoke, flung rubble and a flash of light
	Add(Soft(At + FVector(0, 0, 120), FVector(100), FLinearColor(1.f, 0.55f, 0.1f), 6, 0.95f), FVector(0, 0, 150), 0.3f, 2.5f, 6.5f, 0);
	for (int32 I = 0; I < 14; ++I)
		Add(Soft(At + FVector(FMath::FRandRange(-220.f, 220.f), FMath::FRandRange(-220.f, 220.f), FMath::FRandRange(20.f, 240.f)), FVector(100), FLinearColor(1.f, 0.2f, 0.01f), 3, 0.9f),
			FVector(0, 0, FMath::FRandRange(100.f, 320.f)), FMath::FRandRange(0.45f, 1.0f), 1.2f, 3.0f, 0);
	for (int32 I = 0; I < 14; ++I)
		Add(Soft(At + FVector(FMath::FRandRange(-200.f, 200.f), FMath::FRandRange(-200.f, 200.f), FMath::FRandRange(60.f, 260.f)), FVector(100), FLinearColor(0.04f, 0.028f, 0.024f), 1, 0.85f),
			FVector(FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(90.f, 260.f)), FMath::FRandRange(2.2f, 4.2f), 1.6f, 4.8f, 0);
	for (int32 I = 0; I < 14; ++I)
	{
		AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(At + FVector(0, 0, 30), FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), 0));
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Cube")));
		A->SetActorEnableCollision(false);
		Paint(A->GetStaticMeshComponent(), FLinearColor(0.07f, 0.045f, 0.03f));
		const float Size = FMath::FRandRange(0.08f, 0.22f);
		Add(A, FVector(FMath::FRandRange(-650.f, 650.f), FMath::FRandRange(-650.f, 650.f), FMath::FRandRange(350.f, 950.f)), 1.4f, Size, Size, 1400);
	}
	UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
	Light->SetMobility(EComponentMobility::Movable);
	Light->RegisterComponent();
	Light->SetWorldLocation(At + FVector(0, 0, 250));
	Light->SetIntensityUnits(ELightUnits::Candelas);
	Light->SetLightColor(FLinearColor(1.f, 0.55f, 0.2f));
	Light->SetAttenuationRadius(3000);
	Light->SetIntensity(2500);
	Flashes.Add({ Light, 0 });
}

void ADCGameMode::RunEffects(float Delta)
{
	Shake = FMath::Max(0.f, Shake - Delta * 1.6f);
	for (int32 I = Puffs.Num() - 1; I >= 0; --I)
	{
		FPuff& P = Puffs[I];
		P.Age += Delta;
		if (!P.Actor.IsValid() || P.Age >= P.Life)
		{
			if (P.Actor.IsValid()) P.Actor->Destroy();
			Puffs.RemoveAtSwap(I);
			continue;
		}
		P.Velocity.Z -= P.Gravity * Delta;
		FVector At = P.Actor->GetActorLocation() + P.Velocity * Delta;
		if (At.Z < 8) { At.Z = 8; P.Velocity = FVector::ZeroVector; }
		P.Actor->SetActorLocation(At);
		const float T = P.Age / P.Life;
		// swells, then thins away at the end
		P.Actor->SetActorScale3D(FVector(FMath::Lerp(P.From, P.To, T) * (T > 0.8f ? (1 - T) * 5 : 1.f)));
	}
	for (int32 I = Flashes.Num() - 1; I >= 0; --I)
	{
		FFlash& F = Flashes[I];
		F.Age += Delta;
		if (F.Age > 0.5f || !F.Light.IsValid())
		{
			if (F.Light.IsValid()) F.Light->DestroyComponent();
			Flashes.RemoveAtSwap(I);
			continue;
		}
		F.Light->SetIntensity(2500 * FMath::Square(1 - F.Age / 0.5f));
	}
	// a red flare marks where the bombs are going
	if (!Flare)
	{
		Flare = NewObject<UPointLightComponent>(this);
		Flare->SetMobility(EComponentMobility::Movable);
		Flare->RegisterComponent();
		Flare->SetIntensityUnits(ELightUnits::Candelas);
		Flare->SetLightColor(FLinearColor(1.f, 0.03f, 0.02f));
		Flare->SetAttenuationRadius(1600);
	}
	Flare->SetIntensity(Sim->Strike.Left > 0 ? 600.f : 0.f);
	if (Sim->Strike.Left > 0)
	{
		const FVector Mark = Cm(Sim->Strike.Where, 60);
		Flare->SetWorldLocation(Mark + FVector(0, 0, 120));
		if (FMath::FRand() < Delta * 12)
			Puffs.Add({ Soft(Mark, FVector(60), FLinearColor(0.7f, 0.015f, 0.008f), 1.1f, 0.55f), FVector(FMath::FRandRange(-40.f, 40.f), FMath::FRandRange(-40.f, 40.f), 260), 0, 1.4f, 0.35f, 1.3f, 0 });
	}
	// where the bombs will land, for the commander only
	if (Sim->Strike.Left > 0 && Cast<ADCPawn>(UGameplayStatics::GetPlayerPawn(this, 0)) && Cast<ADCPawn>(UGameplayStatics::GetPlayerPawn(this, 0))->bOverseer)
		for (int32 I = 0; I < Sim->Strike.Left; ++I)
		{
			const FVector2D Way(FMath::Cos(FMath::DegreesToRadians(Sim->Strike.Yaw)), FMath::Sin(FMath::DegreesToRadians(Sim->Strike.Yaw)));
			const FVector2D P = Sim->Strike.Where + Way * ((3 - (I + 1)) * -4.f + 0.f) + Way * ((5 - Sim->Strike.Left) * 4.f - 4.f);
			DrawDebugCircle(GetWorld(), Cm(P, 12), 220, 32, FColor(255, 60, 40), false, -1, 0, 1.5f, FVector(1, 0, 0), FVector(0, 1, 0), false);
		}
}

// -dcaudio: one sound at a time at set distances and sides from a fixed ear, recording what comes out
// (Saved/BouncedWavFiles/AudioTest.wav, read by Tools/audio-falloff.py)
void ADCGameMode::AudioTest(float Delta)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	FApp::SetUnfocusedVolumeMultiplier(1);   // the test window may be behind others
	const FVector Ear(0, 0, 160);
	PC->SetAudioListenerOverride(nullptr, Ear, FRotator::ZeroRotator);
	static const TCHAR* Names[] = { TEXT("zvoice4"), TEXT("zdeath1"), TEXT("rifle1") };
	static const FVector2D Spots[] = { { 2, 0 }, { 8, 0 }, { 16, 0 }, { 28, 0 }, { 40, 0 }, { 0, -8 }, { 0, 8 }, { -8, 0 } };
	const float Before = TestTime;
	TestTime += Delta;
	if (Before == 0) { UAudioMixerBlueprintLibrary::StartRecordingOutput(this, 60.f); return; }
	for (int32 N = 0; N < 3; ++N)
		for (int32 I = 0; I < 8; ++I)
		{
			const float T = 2.f + (N * 8 + I) * 2.f;
			if (Before < T && TestTime >= T)
				PlaySoundAt(Names[N], Ear + FVector(Spots[I].X, Spots[I].Y, 0) * 100, 1.f);
		}
	if (Before < 51 && TestTime >= 51)
	{
		UAudioMixerBlueprintLibrary::StopRecordingOutput(this, EAudioRecordingExportType::WavFile, TEXT("AudioTest"), TEXT(""));
		UE_LOG(LogTemp, Display, TEXT("DCAUDIO recorded"));
	}
	if (TestTime > 55) FPlatformMisc::RequestExit(false);
}

// -dcgun: pictures of the rifle in the player's hands (hip, sights, firing, through a reload) and of a
// soldier seen from outside, into Saved/Screenshots (Tools/gun-test.sh)
void ADCGameMode::GunTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	Sim->Zombies.Reset();
	const float Before = TestTime;
	TestTime += FMath::Min(GetWorld()->GetDeltaSeconds(), 0.05f);
	auto At = [Before, this](float T) { return Before < T && TestTime >= T; };
	auto Key = [PC](const FKey& K, bool bDown) { PC->InputKey(FInputKeyEventArgs::CreateSimulated(K, bDown ? IE_Pressed : IE_Released, bDown ? 1.f : 0.f)); };
	auto Shot = [&At](float T, const FString& Name) { if (At(T)) FScreenshotRequest::RequestScreenshot(Name, false, false); };
	Shot(5, TEXT("gun_a_hip"));
	if (At(5.5f)) Key(EKeys::RightMouseButton, true);
	Shot(7, TEXT("gun_b_aim"));
	if (At(7.2f)) Key(EKeys::LeftMouseButton, true);
	Shot(7.5f, TEXT("gun_c_aimfire"));
	if (At(7.6f)) Key(EKeys::LeftMouseButton, false);
	if (At(8)) Key(EKeys::RightMouseButton, false);
	if (At(9)) Key(EKeys::R, true);
	if (At(9.1f)) Key(EKeys::R, false);
	for (int32 I = 0; I < 7; ++I) Shot(9.15f + I * 0.34f, FString::Printf(TEXT("gun_r%d"), I));

	// the same man from outside
	static const float Outside = 13;
	if (Sim->Soldiers.Num() < 2) return;
	DC::FSoldier& Man = Sim->Soldiers[1];
	if (At(Outside - 1))
	{
		ACameraActor* Eye = GetWorld()->SpawnActor<ACameraActor>();
		Eye->GetCameraComponent()->SetFieldOfView(40);
		Eye->GetCameraComponent()->bConstrainAspectRatio = false;
		Eye->GetCameraComponent()->PostProcessSettings.bOverride_AutoExposureMethod = true;
		Eye->GetCameraComponent()->PostProcessSettings.AutoExposureMethod = AEM_Manual;
		Eye->GetCameraComponent()->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
		Eye->GetCameraComponent()->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
		Eye->GetCameraComponent()->PostProcessSettings.bOverride_AutoExposureBias = true;
		Eye->GetCameraComponent()->PostProcessSettings.AutoExposureBias = 1.8f;
		TestEye = Eye;
		PC->SetViewTarget(Eye);
	}
	if (TestEye)
	{
		// off the front quarter, then from the side
		const float Round = TestTime < Outside + 4 ? 35.f : 90.f;
		const FVector Chest = Cm(Man.Pos, Man.bAlive && TestTime < 21.5f ? 115 : 60);
		const FVector From = Chest + FRotator(0, Man.Yaw + Round, 0).Vector() * (Man.bAlive && TestTime < 21.5f ? 330 : 520) + FVector(0, 0, Man.bAlive && TestTime < 21.5f ? 25 : 220);
		TestEye->SetActorLocationAndRotation(From, (Chest - From).Rotation());
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const float T = Outside + Side * 4;
		const TCHAR* Tag = Side ? TEXT("side") : TEXT("front");
		Shot(T, FString::Printf(TEXT("man_%s_0idle"), Tag));
		if (At(T + 0.3f)) { Man.Mag = 5; Sim->Reload(Man); }
		for (int32 I = 0; I < 6; ++I) Shot(T + 0.5f + I * 0.4f, FString::Printf(TEXT("man_%s_r%d"), Tag, I));
	}
	if (At(21.5f)) { Man.Yaw = 0; Sim->Order(Man.Id, Man.Pos + FVector2D(-8, 0)); }
	for (int32 I = 0; I < 3; ++I) Shot(22.4f + I * 0.45f, FString::Printf(TEXT("man_walk%d"), I));
	if (At(24)) { Man.bAlive = false; Man.Health = 0; }
	for (int32 I = 0; I < 3; ++I) Shot(24.3f + I * 0.7f, FString::Printf(TEXT("man_z_fall%d"), I));
	if (At(26.5f)) FPlatformMisc::RequestExit(false);
}

// -dcposes: a soldier and some dead, close up from all sides (Tools/pose-test.sh)
void ADCGameMode::PoseTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || Sim->Soldiers.Num() < 2) return;
	const float Before = TestTime;
	TestTime += FMath::Min(GetWorld()->GetDeltaSeconds(), 0.05f);
	auto At = [Before, this](float T) { return Before < T && TestTime >= T; };
	auto Shot = [&At](float T, const FString& Name) { if (At(T)) FScreenshotRequest::RequestScreenshot(Name, false, false); };
	static FVector2D Spot;
	DC::FSoldier& Man = Sim->Soldiers[1];
	if (At(1))
	{
		Spot = Man.Pos + FVector2D(-8, 1.5);
		TestEye = GetWorld()->SpawnActor<ACameraActor>();
		UCameraComponent* C = TestEye->GetCameraComponent();
		C->SetFieldOfView(35);
		C->bConstrainAspectRatio = false;
		C->PostProcessSettings.bOverride_AutoExposureMethod = true;
		C->PostProcessSettings.AutoExposureMethod = AEM_Manual;
		C->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
		C->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
		C->PostProcessSettings.bOverride_AutoExposureBias = true;
		C->PostProcessSettings.AutoExposureBias = 2.f;
	}
	if (!TestEye) return;
	Sim->NextTime = 1000;   // no waves
	MessageTime = 0;
	PC->SetViewTarget(TestEye);
	const bool bDead = TestTime >= 12;
	if (!bDead)
	{
		Sim->Zombies.Reset();
		const bool bWalk = TestTime >= 8;
		Man.Pos = Man.Post = Spot; Man.Yaw = 0; Man.bMoving = bWalk; Man.Reload = TestTime >= 6 && TestTime < 8 ? 1.f : 0.f;
		static const float Round[] = { 0, 45, 90, 180, -90 };
		const int32 View = int32(TestTime - (bWalk ? 8 : TestTime >= 6 ? 6 : 1)) % 5;
		const FVector Chest = Cm(Spot, 125);
		TestEye->SetActorLocationAndRotation(Chest + FRotator(0, Round[View], 0).Vector() * 290 + FVector(0, 0, 30), (-(FRotator(0, Round[View], 0).Vector() * 290 + FVector(0, 0, 30))).Rotation());
		for (int32 I = 0; I < 5; ++I) Shot(1.9f + I, FString::Printf(TEXT("pose_idle%d"), I));
		Shot(6.5f, TEXT("pose_reload0")); Shot(7.4f, TEXT("pose_reload1"));
		Shot(8.9f, TEXT("pose_walk0")); Shot(9.9f, TEXT("pose_walk1")); Shot(10.9f, TEXT("pose_walk2"));
		if (At(5)) if (ADCBody** B = Bodies.Find(Man.Id)) if ((*B)->Skin)
		{
			static const TCHAR* Bones[] = { TEXT("RightShoulder"), TEXT("RightArm"), TEXT("RightForeArm"), TEXT("RightHand"), TEXT("RightHandMiddle1"), TEXT("LeftArm"), TEXT("LeftForeArm"), TEXT("LeftHand"), TEXT("LeftHandMiddle1"), TEXT("Head") };
			for (const TCHAR* Bone : Bones)
			{
				const FVector P = (*B)->GetActorTransform().InverseTransformPosition((*B)->Skin->GetSocketLocation(FName(*(FString(TEXT("mixamorig_")) + Bone))));
				UE_LOG(LogTemp, Display, TEXT("DCBONE %s %.1f %.1f %.1f"), Bone, P.X, P.Y, P.Z);
			}
		}
	}
	else
	{
		if (At(12))
		{
			Man.bAlive = false; Man.Health = 0;
			Sim->Zombies.Reset();
			for (int32 I = 0; I < 6; ++I)
			{
				DC::FZombie Z; Z.Id = 9000 + I; Z.Pos = Spot + FVector2D(2.2f * (I / 3) - 1, 2.2f * (I % 3) - 2.2f); Z.Yaw = I * 67; Z.State = DC::EZState::Walk;
				Sim->Zombies.Add(Z);
			}
		}
		if (At(12.5f)) for (DC::FZombie& Z : Sim->Zombies) { Z.State = DC::EZState::Dead; Z.StateTime = 0; Z.Health = 0; }
		for (DC::FZombie& Z : Sim->Zombies) if (Z.State == DC::EZState::Dead) Z.StateTime = FMath::Min(Z.StateTime, 2.f);
		const FVector Mid = Cm(Spot, 10);
		const FVector Off = TestTime < 16 ? FVector(-620, 0, 420) : TestTime < 17 ? FVector(0, 520, 150) : FVector(-60, 0, 1300);
		TestEye->SetActorLocationAndRotation(Mid + Off, (-Off).Rotation());
		Shot(15.5f, TEXT("pose_zdead0")); Shot(16.5f, TEXT("pose_zdead1")); Shot(17.5f, TEXT("pose_zdead2"));
		if (At(18.5f)) FPlatformMisc::RequestExit(false);
	}
}

// -dccars: one picture of each car in the battle, into Saved/Screenshots (Tools/car-test.sh)
void ADCGameMode::CarTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	Sim->Zombies.Reset();
	const float Before = TestTime;
	TestTime += FMath::Min(GetWorld()->GetDeltaSeconds(), 0.05f);
	if (!TestEye)
	{
		TestEye = GetWorld()->SpawnActor<ACameraActor>();
		UCameraComponent* C = TestEye->GetCameraComponent();
		C->SetFieldOfView(60);
		C->bConstrainAspectRatio = false;
		C->PostProcessSettings.bOverride_AutoExposureMethod = true;
		C->PostProcessSettings.AutoExposureMethod = AEM_Manual;
		C->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
		C->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
		C->PostProcessSettings.bOverride_AutoExposureBias = true;
		C->PostProcessSettings.AutoExposureBias = 0.8f;
	}
	PC->SetViewTarget(TestEye);
	int32 I = 0;
	for (const DC::FBoxRec& B : Sim->Boxes)
	{
		if (B.Kind != DC::EBox::Car) continue;
		const float Start = 2.f + I * 2.f;
		const FVector At((B.MaxX + B.MinX) * 50, (B.MaxY + B.MinY) * 50, 70);
		if (TestTime >= Start && TestTime < Start + 2)
		{
			// from the road side, off one end
			const FVector From = At + FVector(At.X > 100 ? -520 : 520, At.Y > 0 ? -430 : 430, 220);
			TestEye->SetActorLocationAndRotation(From, (At - From).Rotation());
			if (Before < Start + 1.5f && TestTime >= Start + 1.5f)
				FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("car_%d"), I), false, false);
		}
		++I;
	}
	if (TestTime > 2.f + I * 2.f + 0.5f) FPlatformMisc::RequestExit(false);
}

// presses the keys the way a player would and reports what answered: -dcinput
void ADCGameMode::InputTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ADCPawn* Pawn = PC ? Cast<ADCPawn>(PC->GetPawn()) : nullptr;
	if (!Pawn) return;
	const float Before = TestTime;
	TestTime += FMath::Min(GetWorld()->GetDeltaSeconds(), 0.05f);
	auto At = [Before, this](float T) { return Before < T && TestTime >= T; };
	auto Key = [PC](const FKey& K, bool bDown) { PC->InputKey(FInputKeyEventArgs::CreateSimulated(K, bDown ? IE_Pressed : IE_Released, bDown ? 1.f : 0.f)); };
	auto Check = [](const TCHAR* What, bool bOk) { UE_LOG(LogTemp, Display, TEXT("DCINPUT %s %s"), bOk ? TEXT("ok  ") : TEXT("FAIL"), What); };
	DC::FSoldier* Me = Sim->Find(Sim->Controlled);
	if (At(1)) { if (Me) TestPos = Me->Pos; Key(EKeys::S, true); }
	if (At(2)) { Key(EKeys::S, false); Check(TEXT("S walks"), Me && FVector2D::Distance(Me->Pos, TestPos) > 1); }
	if (At(2.5f)) { if (Me) TestPos = Me->Pos; Key(EKeys::D, true); }
	if (At(3)) { Key(EKeys::D, false); Check(TEXT("D strafes"), Me && FVector2D::Distance(Me->Pos, TestPos) > 0.5); }
	if (At(3.5f)) Key(EKeys::LeftMouseButton, true);
	if (At(4)) { Key(EKeys::LeftMouseButton, false); Check(TEXT("left button fires"), Me && Me->Mag < 30); }
	if (At(4.5f)) Key(EKeys::R, true);
	if (At(4.7f)) { Key(EKeys::R, false); Check(TEXT("R starts a reload"), Me && Me->Reload > 0); }
	if (At(7.5f)) Check(TEXT("reload fills the magazine"), Me && Me->Mag == 30);
	if (At(8) && Me) { TestYaw = Me->Yaw; PC->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseX, IE_Axis, 60.f)); }
	if (At(8.5f)) Check(TEXT("mouse turns"), Me && FMath::Abs(FRotator::NormalizeAxis(Me->Yaw - TestYaw)) > 1);
	if (At(9)) Key(EKeys::Tab, true);
	if (At(9.3f)) { Key(EKeys::Tab, false); Check(TEXT("Tab goes above"), Pawn->bOverseer); }
	if (At(10)) Key(EKeys::E, true);
	if (At(10.3f)) { Key(EKeys::E, false); Check(TEXT("E drops back in"), !Pawn->bOverseer && Sim->Controlled >= 0); }
	if (At(11)) { TestYaw = Sim->Strikes; Key(EKeys::Q, true); }
	if (At(11.3f)) { Key(EKeys::Q, false); Check(TEXT("Q calls the strike"), Sim->Strikes < TestYaw); }
	if (At(12)) Key(EKeys::P, true);
	if (At(12.3f)) { Key(EKeys::P, false); Check(TEXT("P pauses"), bPaused); }
	if (At(13)) FPlatformMisc::RequestExit(false);
}

void ADCGameMode::BuildBlocks()
{
	for (AActor* A : Blocks) A->Destroy();
	Blocks.Reset();
	// what the dead land on and against; nothing else in the game touches physics
	{
		AActor* Solid = GetWorld()->SpawnActor<AActor>();
		Blocks.Add(Solid);
		auto Wall = [Solid](FVector At, FVector Half)
		{
			UBoxComponent* Box = NewObject<UBoxComponent>(Solid);
			if (!Solid->GetRootComponent()) Solid->SetRootComponent(Box); else Box->SetupAttachment(Solid->GetRootComponent());
			Box->SetBoxExtent(Half, false);
			Box->SetCollisionProfileName(TEXT("BlockAll"));
			Box->RegisterComponent();
			Box->SetWorldLocation(At);
		};
		Wall(FVector(3000, 0, -100), FVector(9000, 9000, 100));
		for (const DC::FBoxRec& B : Sim->Boxes)
			Wall(FVector((B.MaxX + B.MinX) * 50, (B.MaxY + B.MinY) * 50, B.Height * 50), FVector((B.MaxX - B.MinX) * 50, (B.MaxY - B.MinY) * 50, B.Height * 50));
	}
	Tall.RemoveAll([](const FTall& T) { return !T.Actor.IsValid() || T.Actor->IsActorBeingDestroyed(); });
	auto Add = [this](FVector At, FVector Size, FLinearColor Colour)
	{
		AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Shape(TEXT("Cube")));
		A->SetActorScale3D(Size / 100);
		A->SetActorEnableCollision(false);
		Paint(A->GetStaticMeshComponent(), Colour);
		Blocks.Add(A);
	};
	for (int32 X = -2800; X < 8800; X += 500) Add(FVector(X, 0, 1), FVector(200, 14, 2), FLinearColor(0.5f, 0.32f, 0.03f));
	auto Long = [](const TArray<UStaticMesh*>& M) { const FVector S = DCArt::Bounds(M).GetSize(); return FMath::Max(S.X, S.Y); };
	auto AlongX = [](const TArray<UStaticMesh*>& M) { const FVector S = DCArt::Bounds(M).GetSize(); return S.X >= S.Y; };
	int32 Cars = 0;
	const TArray<UStaticMesh*> Bag = DCArt::Models(TEXT("/Game/Street/Models/sandbags"));
	const TArray<UStaticMesh*> Block = DCArt::Models(TEXT("/Game/Street/Models/concrete_road_barrier"));
	for (const DC::FBoxRec& B : Sim->Boxes)
	{
		const FVector Size((B.MaxX - B.MinX) * 100, (B.MaxY - B.MinY) * 100, B.Height * 100);
		const FVector At((B.MaxX + B.MinX) * 50, (B.MaxY + B.MinY) * 50, B.Height * 50);
		const bool bWallY = Size.Y > Size.X;
		if (B.Kind == DC::EBox::Building)
		{
			Add(At, Size - FVector(300, 300, 400), FLinearColor(0.012f, 0.01f, 0.01f));   // dark behind the fronts
			Tall.Add({ Blocks.Last(), Blocks.Last()->GetActorLocation(), Blocks.Last()->GetActorScale3D(), At });
		}
		else if (B.Kind == DC::EBox::Car)
		{
			// in the order the battle lays them out, each nose its own way
			const int32 I = Cars++ % 6;
			Blocks.Add(DCProps::Car(GetWorld(), DCProps::ECar(I), FVector(At.X, At.Y, 0), (bWallY ? 90 : 0) + (I == 2 || I == 3 ? 180 : 0)));
		}
		else if (B.Kind == DC::EBox::Barrier && Block.Num())
		{
			const float Length = bWallY ? Size.Y : Size.X, Each = Long(Block);
			const int32 Count = FMath::Max(1, FMath::RoundToInt(Length / Each));
			for (int32 I = 0; I < Count; ++I)
			{
				const float Off = -Length / 2 + Length / Count * (I + 0.5f);
				DCArt::Stand(GetWorld(), Block, FVector(At.X + (bWallY ? 0 : Off), At.Y + (bWallY ? Off : 0), 0),
					(AlongX(Block) != bWallY) ? 0 : 90, Blocks);
			}
		}
		else if (B.Kind == DC::EBox::Sandbag && Bag.Num())
		{
			const float Length = bWallY ? Size.Y : Size.X;
			const int32 Count = FMath::Max(2, FMath::RoundToInt(Length / 58));
			const float High = FMath::Max(8.f, float(DCArt::Bounds(Bag).GetSize().Z) * 0.82f);
			for (int32 Row = 0; Row < FMath::CeilToInt(110 / High); ++Row)
				for (int32 I = 0; I < Count - Row % 2; ++I)
				{
					const float Off = -Length / 2 + Length / Count * (I + 0.5f + 0.5f * (Row % 2));
					DCArt::Stand(GetWorld(), Bag, FVector(At.X + (bWallY ? 0 : Off), At.Y + (bWallY ? Off : 0), Row * High),
						(AlongX(Bag) != bWallY) ? 0 : 90, Blocks);
				}
		}
		else
			Add(At, Size, B.Kind == DC::EBox::Sandbag ? FLinearColor(0.25f, 0.18f, 0.09f)
				: B.Kind == DC::EBox::Barrier ? FLinearColor(0.35f, 0.33f, 0.28f) : FLinearColor(0.04f, 0.07f, 0.1f));
	}
	Sim->bBoxesChanged = false;
}

// How each family of sounds carries: full inside Near (cm), then falling by the same decibels for every metre,
// DropDb down at Far, and duller with distance. Measured by -dcaudio.
namespace
{
	struct FCarry { const TCHAR* Prefix; float Near, Far, DropDb, Hiss, Loud; int32 Most; };
	const FCarry Carries[] =
	{
		{ TEXT("zvoice"), 150,  3200, 48, 900,  0.75f, 4 },
		{ TEXT("zbite"),  150,  2200, 40, 1500, 0.9f,  3 },
		{ TEXT("zdeath"), 150,  2600, 46, 900,  0.8f,  4 },
		{ TEXT("rifle"),  300, 12000, 40, 2500, 1.0f,  10 },
		{ TEXT("reload"), 100,  1500, 40, 3000, 0.8f,  3 },
		{ TEXT("boom"),  1200, 25000, 34, 700,  1.6f,  4 },
	};
	const FCarry& CarryOf(const TCHAR* Name)
	{
		for (const FCarry& C : Carries) if (FCString::Strncmp(Name, C.Prefix, FCString::Strlen(C.Prefix)) == 0) return C;
		return Carries[3];
	}
}

void ADCGameMode::PlaySoundAt(const TCHAR* Name, const FVector& Where, float Volume)
{
	USoundWave* Sound = LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Audio/%s.%s"), Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	if (!Sound) { UE_LOG(LogTemp, Warning, TEXT("DCSOUND missing %s"), Name); return; }
	const FCarry& C = CarryOf(Name);
	static TMap<const FCarry*, TPair<USoundAttenuation*, USoundConcurrency*>> Made;
	TPair<USoundAttenuation*, USoundConcurrency*>& How = Made.FindOrAdd(&C);
	if (!How.Key)
	{
		How.Key = NewObject<USoundAttenuation>();
		How.Key->AddToRoot();
		FSoundAttenuationSettings& A = How.Key->Attenuation;
		A.bAttenuate = true;
		A.bSpatialize = true;
		A.NonSpatializedRadiusStart = 600;   // right beside you is not one ear only
		A.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		A.dBAttenuationAtMax = -C.DropDb;
		A.AttenuationShape = EAttenuationShape::Sphere;
		A.AttenuationShapeExtents = FVector(C.Near);
		A.FalloffDistance = C.Far - C.Near;
		// silent past the far edge instead of holding at DropDb
		A.FalloffMode = ENaturalSoundFalloffMode::Silent;
		A.bAttenuateWithLPF = true;
		A.LPFRadiusMin = C.Near * 2;
		A.LPFRadiusMax = C.Far;
		A.LPFFrequencyAtMin = 20000;
		A.LPFFrequencyAtMax = C.Hiss;
		How.Value = NewObject<USoundConcurrency>();
		How.Value->AddToRoot();
		How.Value->Concurrency.MaxCount = C.Most;
		How.Value->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopFarthestThenPreventNew;
	}
	UGameplayStatics::PlaySoundAtLocation(this, Sound, Where, Volume * C.Loud, FMath::FRandRange(0.95f, 1.05f), 0, How.Key, How.Value);
}

// the player's own noises are in their ears, not out in the street
void ADCGameMode::PlayOwn(const TCHAR* Name, float Volume)
{
	USoundWave* Sound = LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Audio/%s.%s"), Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
	if (Sound) UGameplayStatics::PlaySound2D(this, Sound, Volume * CarryOf(Name).Loud, FMath::FRandRange(0.97f, 1.03f));
}

void ADCGameMode::Draw()
{
	if (FParse::Param(FCommandLine::Get(), TEXT("dchorde")))
	{
		static double Last = FPlatformTime::Seconds(), Worst = 0;
		static int32 Frames = 0;
		static double Since = Last;
		const double Now = FPlatformTime::Seconds();
		Worst = FMath::Max(Worst, Now - Last);
		Last = Now;
		if (++Frames, Now - Since >= 2)
		{
			UE_LOG(LogTemp, Display, TEXT("DCFRAME %.1f ms average, %.0f worst, %d bodies"), 1000 * (Now - Since) / Frames, 1000 * Worst, Bodies.Num());
			Since = Now; Frames = 0; Worst = 0;
		}
	}
	if (Sim->bBoxesChanged) BuildBlocks();
	TSet<int32> Seen;
	auto Body = [this, &Seen](int32 Id, bool bSoldier)
	{
		Seen.Add(Id);
		if (ADCBody** Found = Bodies.Find(Id)) return *Found;
		ADCBody* B = GetWorld()->SpawnActor<ADCBody>();
		B->Dress(bSoldier, Id);
		Bodies.Add(Id, B);
		return B;
	};
	for (const DC::FSoldier& S : Sim->Soldiers)
	{
		ADCBody* B = Body(S.Id, true);
		B->ShowSoldier(S);
		B->SetHidden(S.Id == Sim->Controlled);
	}
	for (const DC::FZombie& Z : Sim->Zombies)
		Body(Z.Id, false)->Show(Z.Pos, Z.Yaw, Z.State, Z.StateTime, Z.State != DC::EZState::Dead, Z.Speed);
	for (auto It = Bodies.CreateIterator(); It; ++It)
		if (!Seen.Contains(It.Key())) { It.Value()->Destroy(); It.RemoveCurrent(); }

	ADCPawn* Pawn = Cast<ADCPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	for (const DC::FEvent& E : Sim->Events)
	{
		const FVector From(E.From.X * 100, E.From.Y * 100, E.From.Z * 100), To(E.To.X * 100, E.To.Y * 100, E.To.Z * 100);
		switch (E.Type)
		{
		case DC::EEvent::Shot:
		{
			// the player's own tracer starts ahead of the sight so it never covers it
			const FVector Start = E.bPlayer ? From + (To - From).GetSafeNormal() * 250 - FVector(0, 0, 18) : From;
			if (!E.bPlayer || ++Shots % 3 == 0) DrawDebugLine(GetWorld(), Start, To, FColor(255, 205, 110), false, 0.06f, 0, 2.2f);
			const DC::FSoldier* S = Sim->Find(E.Id);
			Flash->SetWorldLocation(From + FRotator(0, S ? S->Yaw : 0, 0).Vector() * 90);
			// kept low and small for the player, so it never covers the sights
			if (!E.bPlayer) MuzzleGlow->SetActorLocation(From + FRotator(0, S ? S->Yaw : 0, 0).Vector() * 95 - FVector(0, 0, 22));
			MuzzleGlow->SetActorHiddenInGame(E.bPlayer);
			FlashTime = 0.05f;
			if (!E.bPlayer)
				Puffs.Add({ Soft(From + FRotator(0, S ? S->Yaw : 0, 0).Vector() * 100 - FVector(0, 0, 20), FVector(45), FLinearColor(1.f, 0.6f, 0.18f), 20, 1), FVector::ZeroVector, 0, 0.06f, 0.45f, 0.7f, 0 });
			const FString Crack = FString::Printf(TEXT("rifle%d"), FMath::RandRange(1, 3));
			if (E.bPlayer) PlayOwn(*Crack, 0.8f); else PlaySoundAt(*Crack, From, 0.6f);
			break;
		}
		case DC::EEvent::Bite:
			if (E.bPlayer && Pawn) Pawn->Hit = 0.7f;
			if (E.bPlayer) PlayOwn(*FString::Printf(TEXT("zbite%d"), FMath::RandRange(1, 3)), 0.8f);
			else PlaySoundAt(*FString::Printf(TEXT("zbite%d"), FMath::RandRange(1, 3)), From, 0.8f);
			break;
		case DC::EEvent::ZombieDeath:
			PlaySoundAt(*FString::Printf(TEXT("zdeath%d"), FMath::RandRange(1, 4)), From, 0.8f);
			break;
		case DC::EEvent::ZombieGroan:
			PlaySoundAt(*FString::Printf(TEXT("zvoice%d"), FMath::RandRange(1, 8)), From, 0.8f);
			break;
		case DC::EEvent::SoldierDeath:
			if (const DC::FSoldier* S = Sim->Find(E.Id)) Say(S->Name + TEXT(" is down."));
			break;
		case DC::EEvent::Reload:
			if (E.bPlayer) PlayOwn(TEXT("reload"), 0.8f); else PlaySoundAt(TEXT("reload"), From, 0.5f);
			break;
		case DC::EEvent::Boom:
		{
			Explode(From);
			PlaySoundAt(TEXT("boom"), From, 1.f);
			if (Pawn) Shake = FMath::Max(Shake, 1.f - float(FVector::Dist(Pawn->GetActorLocation(), From)) / 5000.f);
			break;
		}
		case DC::EEvent::Wave:
			Say(FString::Printf(TEXT("Wave %d"), E.Id));
			break;
		default: break;
		}
	}
	Sim->Events.Reset();
}

void ADCGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bAudioTest) { AudioTest(DeltaSeconds); return; }
	if (FParse::Param(FCommandLine::Get(), TEXT("dcgun"))) GunTest();
	if (FParse::Param(FCommandLine::Get(), TEXT("dcposes"))) PoseTest();
	if (FParse::Param(FCommandLine::Get(), TEXT("dccars"))) CarTest();
	MessageTime -= DeltaSeconds;
	Flash->SetIntensity((FlashTime -= DeltaSeconds) > 0 ? 25.f : 0.f);
	if (!bPaused)
	{
		const DC::EPhase Before = Sim->Phase;
		Accumulator = FMath::Min(Accumulator + DeltaSeconds, 0.2f);
		while (Accumulator >= DC::Dt) { Accumulator -= DC::Dt; if (Bot) Bot->Step(*Sim); Sim->Step(); }
		if (Sim->Phase != Before)
		{
			if (Sim->Phase == DC::EPhase::ReadyToPush) Say(TEXT("Block clear. Press G to push the barriers out."), 60);
			if (Sim->Phase == DC::EPhase::Won) Say(TEXT("Both intersections are yours. You win. Press Enter to play again."), 999);
			if (Sim->Phase == DC::EPhase::Lost) Say(TEXT("The line is gone. Press Enter to try again."), 999);
		}
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("dcinput"))) InputTest();
	for (const DC::FEvent& E : Sim->Events) { Booms += E.Type == DC::EEvent::Boom; Deaths += E.Type == DC::EEvent::ZombieDeath; }
	Draw();
	// three whole games through the real drawing, restarting as a player would
	if (Bot && (Sim->Phase == DC::EPhase::Won || Sim->Phase == DC::EPhase::Lost))
	{
		UE_LOG(LogTemp, Display, TEXT("DCBOT game %d: %s at wave %d after %d s, %d soldiers left, %d zombies killed, %d bombs, %d bodies on screen"),
			BotGames + 1, Sim->Phase == DC::EPhase::Won ? TEXT("won") : TEXT("lost"), Sim->Wave, int32(Sim->Time), Sim->SoldiersAlive(), Deaths, Booms, Bodies.Num());
		if (++BotGames >= 3) { FPlatformMisc::RequestExit(false); Bot.Reset(); return; }
		Booms = Deaths = 0;
		Restart();
		Bot = MakeUnique<DC::FBot>(DC::ESkill::Player, BotGames * 7);
	}
	RunEffects(bPaused ? 0.f : DeltaSeconds);
	if (FlashTime <= 0) MuzzleGlow->SetActorHiddenInGame(true);
	const float Now = GetWorld()->TimeSeconds;
	for (const FLick& L : Licks)
	{
		if (!L.Actor.IsValid()) continue;
		if (L.bSmoke)
		{
			// each puff climbs, swells and drifts, then starts again at the bottom
			const float T = FMath::Frac(Now * 0.09f + L.Phase);
			L.Actor->SetActorLocation(L.At + FVector(T * 420, T * T * 260, T * 1500) * L.Size);
			const float Fade = FMath::Min(1.f, (1 - T) * 3.f) * FMath::Min(1.f, T * 8.f);
			L.Actor->SetActorScale3D(FVector((0.7f + T * 3.2f) * L.Size * Fade));
		}
		else
		{
			const float Lick = 0.8f + 0.25f * FMath::Sin(Now * 7 + L.Phase * 3) + 0.15f * FMath::Sin(Now * 17 + L.Phase);
			L.Actor->SetActorScale3D(FVector(L.Size, L.Size, L.Size * 2.3f * Lick) / 100);
			L.Actor->SetActorLocation(L.At + FVector(0, 0, 18 * FMath::Sin(Now * 5 + L.Phase)));
		}
	}
	for (int32 I = 0; I < FireLights.Num(); ++I)
		FireLights[I]->SetIntensity(170 * (0.85f + 0.15f * FMath::Sin(Now * 11 + I * 2) * FMath::Sin(Now * 5 + I)));

	// -dcshot: two pictures for proof, one from each camera, then quit
	if (FParse::Param(FCommandLine::Get(), TEXT("dcshot")))
	{
		ADCPawn* Pawn = Cast<ADCPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
		const float Before = ShotTime;
		ShotTime += DeltaSeconds;
		auto At = [Before, this](float T) { return Before < T && ShotTime >= T; };
		if (FParse::Param(FCommandLine::Get(), TEXT("dchorde")))
		{
			if (At(12)) Sim->Horde(60);
			if (At(16.5f)) Sim->CallStrike(FVector2D(13, 0), 0);
			if (At(19.9f)) Sim->CallStrike(FVector2D(15, 0), 0);
		}
		if (At(17) && Pawn) { if (APlayerController* PC = Cast<APlayerController>(Pawn->GetController())) PC->ConsoleCommand(TEXT("stat unit")); }
		if (At(18)) FScreenshotRequest::RequestScreenshot(TEXT("play_first_person"), true, false);
		if (At(19) && Pawn) Pawn->EnterOverseer();
		if (FParse::Param(FCommandLine::Get(), TEXT("dchorde")) && At(22.5f)) { Sim->Strikes = 1; Sim->CallStrike(FVector2D(12, 0), 0); }
		if (At(25.7f) && FParse::Param(FCommandLine::Get(), TEXT("dchorde"))) FScreenshotRequest::RequestScreenshot(TEXT("play_strike"), true, false);
		if (At(23) && !FParse::Param(FCommandLine::Get(), TEXT("dchorde"))) FScreenshotRequest::RequestScreenshot(TEXT("play_overseer"), true, false);
		if (At(27)) FPlatformMisc::RequestExit(false);
	}
}

void ADCGameMode::Restart()
{
	Sim = MakeUnique<DC::FSim>(FMath::Rand());
	for (auto& Pair : Bodies) Pair.Value->Destroy();
	Bodies.Reset();
	bPaused = false;
	if (ADCPawn* Pawn = Cast<ADCPawn>(UGameplayStatics::GetPlayerPawn(this, 0))) Pawn->EnterSoldier(Sim->Soldiers[0].Id);
	Say(TEXT("Hold the intersection."), 6);
}

// Many whole games played by computer, as fast as they will run: -dcauto [-games=N]
void ADCGameMode::AutoFight()
{
	int32 Games = 100;
	const TCHAR* Line = FCommandLine::Get();
	FParse::Value(Line, TEXT("games="), Games);
	FParse::Value(Line, TEXT("base="), DC::Tune.Base);
	FParse::Value(Line, TEXT("per="), DC::Tune.PerWave);
	FParse::Value(Line, TEXT("count="), DC::Tune.Count);
	FParse::Value(Line, TEXT("hp="), DC::Tune.Health);
	FParse::Value(Line, TEXT("bite="), DC::Tune.Bite);
	FParse::Value(Line, TEXT("runners="), DC::Tune.Runners);
	FParse::Value(Line, TEXT("blast="), DC::Tune.Blast);
	FParse::Value(Line, TEXT("cost="), DC::Tune.SoldierCost);
	FParse::Value(Line, TEXT("squad="), DC::Tune.Squad);
	FParse::Value(Line, TEXT("perkill="), DC::Tune.PerKill);
	const TCHAR* Names[] = { TEXT("idle"), TEXT("commander"), TEXT("player") };
	for (int32 Skill = 0; Skill < 3; ++Skill)
	{
		int32 Won = 0, Lost = 0, Unfinished = 0, Left = 0, Seconds = 0, Stuck = 0, LostAt[8] = {};
		for (int32 Seed = 1; Seed <= Games; ++Seed)
		{
			DC::FSim Game(Seed);
			DC::FBot Tester(DC::ESkill(Skill), Seed);
			// where each of the dead was, to catch any that stop getting anywhere
			TMap<int32, TPair<FVector2D, int32>> Seen;
			int32 Ticks = 0;
			for (; Ticks < 30 * 900 && Game.Phase != DC::EPhase::Won && Game.Phase != DC::EPhase::Lost; ++Ticks)
			{
				Tester.Step(Game);
				Game.Step();
				Game.Events.Reset();
				if (Ticks % 600 == 0)
					for (const DC::FZombie& Z : Game.Zombies)
					{
						if (Z.State == DC::EZState::Dead) continue;
						const TPair<FVector2D, int32>* Was = Seen.Find(Z.Id);
						if (Was && Z.State == DC::EZState::Walk && FVector2D::Distance(Was->Key, Z.Pos) < 1)
						{
							if (++Stuck <= 5) UE_LOG(LogTemp, Display, TEXT("DCSTUCK %s seed %d at %.1f,%.1f"), Names[Skill], Seed, Z.Pos.X, Z.Pos.Y);
						}
						Seen.Add(Z.Id, { Z.Pos, Ticks });
					}
			}
			if (Game.Phase == DC::EPhase::Won) { ++Won; Left += Game.SoldiersAlive(); Seconds += Ticks / 30; }
			else if (Game.Phase == DC::EPhase::Lost) { ++Lost; ++LostAt[FMath::Min(Game.Wave, 7)]; }
			else ++Unfinished;
		}
		UE_LOG(LogTemp, Display, TEXT("DCAUTO %-9s won %d%% lost %d unfinished %d stuck %d | wins: %.1f soldiers left, %d s | lost in wave 1-6: %d %d %d %d %d %d"),
			Names[Skill], Won * 100 / Games, Lost, Unfinished, Stuck, Won ? float(Left) / Won : 0.f, Won ? Seconds / Won : 0,
			LostAt[1], LostAt[2], LostAt[3], LostAt[4], LostAt[5], LostAt[6]);
	}
	FPlatformMisc::RequestExit(false);
}

// ---------------------------------------------------------------- the player

ADCPawn::ADCPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	Gun = CreateDefaultSubobject<USceneComponent>(TEXT("Gun"));
	Gun->SetupAttachment(Camera);
	const TCHAR* Names[] = { TEXT("Body"), TEXT("Barrel"), TEXT("Magazine"), TEXT("Sight") };
	const FVector At[] = { { 38, 0, 0 }, { 66, 0, 1 }, { 40, 0, -10 }, { 36, 0, 7 } };
	const FVector Size[] = { { 34, 6, 9 }, { 26, 2.5f, 2.5f }, { 7, 3.5f, 13 }, { 5, 1.5f, 4 } };
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	for (int32 I = 0; I < 4; ++I)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Names[I]);
		Part->SetStaticMesh(Cube.Object);
		Part->SetupAttachment(Gun);
		Part->SetRelativeLocation(At[I]);
		Part->SetRelativeScale3D(Size[I] / 100);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(false);
	}
}

void ADCPawn::BeginPlay()
{
	Super::BeginPlay();
	FPostProcessSettings& Look2 = Camera->PostProcessSettings;
	Look2.bOverride_AutoExposureMethod = true;
	Look2.AutoExposureMethod = AEM_Manual;
	Look2.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	Look2.AutoExposureApplyPhysicalCameraExposure = false;
	Look2.bOverride_AutoExposureBias = true;
	Look2.AutoExposureBias = 0.5f;
	Look2.bOverride_MotionBlurAmount = true;
	Look2.MotionBlurAmount = 0;
	Look2.bOverride_ColorGain = true;
	Look2.ColorGain = FVector4(1.06f, 1.0f, 0.95f, 1.f);   // warm, as in the mock-ups
	Look2.bOverride_ColorContrast = true;
	Look2.ColorContrast = FVector4(1.06f, 1.06f, 1.06f, 1.f);
	Look2.bOverride_VignetteIntensity = true;
	Look2.VignetteIntensity = 0.5f;
	Look2.bOverride_BloomIntensity = true;
	Look2.BloomIntensity = 0.7f;
	Look2.bOverride_ColorSaturation = true;
	Look2.ColorSaturation = FVector4(1.12f, 1.12f, 1.12f, 1.f);
	DCArt::Scan();
	const TArray<UStaticMesh*> Rifle = DCArt::Models(TEXT("/Game/Casting/rifle"));
	if (!Rifle.Num()) return;
	TArray<USceneComponent*> Boxes = Gun->GetAttachChildren();
	for (USceneComponent* Old : Boxes) Old->DestroyComponent();
	const FBox Box = DCArt::Bounds(Rifle);
	const FRotator Turn(0, -90, 0);
	for (UStaticMesh* Mesh : Rifle)
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetStaticMesh(Mesh);
		Part->SetupAttachment(Gun);
		Part->SetRelativeLocationAndRotation(FVector(44, 0, -4) - Turn.RotateVector(Box.GetCenter()), Turn);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(false);
		Part->RegisterComponent();
		if (Mesh->GetName().Contains(TEXT("magazine"))) { Magazine = Part; MagazineHome = Part->GetRelativeLocation(); }
		if (Mesh->GetName().Contains(TEXT("bolt"))) { Bolt = Part; BoltHome = Part->GetRelativeLocation(); }
		// the optic's glass is a solid material on the model: look through it instead
		UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/FX/M_DCGlass.M_DCGlass"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		const int32 Lens = Part->GetMaterialIndex(TEXT("optic_glass"));
		if (Glass && Lens != INDEX_NONE) Part->SetMaterial(Lens, Glass);
	}
	// where the middle of the optic sits on the gun (3.2, 12.9 in the model's own space)
	Sight = FVector(44, 0, -4) + Turn.RotateVector(FVector(0, 3.2f, 12.9f) - Box.GetCenter());
	Dress();
	bRealRifle = true;
}

// the player's own sleeves and gloves: the soldier's, without his head, legs or kit, hands put on the rifle
void ADCPawn::Dress()
{
	const FString Folder = TEXT("/Game/Casting/soldier/soldier/SkeletalMeshes/");
	auto Mesh = [&Folder](const TCHAR* Name) { return LoadObject<USkeletalMesh>(nullptr, *(Folder + Name + TEXT(".") + Name), nullptr, LOAD_Quiet | LOAD_NoWarn); };
	USkeletalMesh* Body = Mesh(TEXT("soldier_body"));
	UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Anim/s_idle.s_idle"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	if (!Body || !Idle) return;
	Driver = NewObject<USkeletalMeshComponent>(this);
	Driver->SetSkeletalMesh(Body);
	Driver->SetupAttachment(Camera);
	Driver->SetRelativeRotation(FRotator(0, -90, 0));
	Driver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Driver->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Driver->RegisterComponent();
	Driver->SetVisibility(false);
	Driver->PlayAnimation(Idle, false);
	Driver->SetPlayRate(0);
	Arms = NewObject<UPoseableMeshComponent>(this);
	Arms->SetSkinnedAssetAndUpdate(Body);
	Arms->SetupAttachment(Driver);
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Arms->RegisterComponent();
	Arms->SetVisibility(false);
	for (const TCHAR* Name : { TEXT("soldier_uniform"), TEXT("soldier_gloves") })
		if (USkeletalMesh* Cloth = Mesh(Name))
		{
			USkeletalMeshComponent* Piece = NewObject<USkeletalMeshComponent>(this);
			Piece->SetSkeletalMesh(Cloth);
			Piece->SetupAttachment(Arms);
			Piece->SetLeaderPoseComponent(Arms);
			Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Piece->SetCastShadow(false);
			Piece->bUseAttachParentBound = false;
			Piece->SetBoundsScale(4);
			Piece->RegisterComponent();
			Sleeves.Add(Piece);
		}
	ShowArms(false);
}

void ADCPawn::ShowArms(bool bShow)
{
	for (USkeletalMeshComponent* Piece : Sleeves) Piece->SetVisibility(bShow);
}

void ADCPawn::EnterSoldier(int32 Id)
{
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	if (!Mode->Sim->TakeControl(Id)) return;
	bOverseer = false;
	Selected = Id;
	Camera->PostProcessSettings.AutoExposureBias = 0.5f;
	Mode->CutAway(false, FVector2D::ZeroVector);
	ViewYaw = Mode->Sim->Input.Yaw;
	ViewPitch = 0;
	Gun->SetVisibility(true, true);
	ShowArms(true);
	for (USceneComponent* Part : Gun->GetAttachChildren())
		if (!bRealRifle) if (UStaticMeshComponent* Mesh = Cast<UStaticMeshComponent>(Part)) Paint(Mesh, FLinearColor(0.02f, 0.022f, 0.02f));
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->bShowMouseCursor = false;
		PC->SetInputMode(FInputModeGameOnly());
	}
}

void ADCPawn::EnterOverseer()
{
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	if (DC::FSoldier* S = Mode->Sim->Find(Mode->Sim->Controlled)) { Look = S->Pos; Selected = S->Id; }
	Mode->Sim->Release();
	bOverseer = true;
	Camera->PostProcessSettings.AutoExposureBias = 0.45f;
	Gun->SetVisibility(false, true);
	ShowArms(false);
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->bShowMouseCursor = true;
		FInputModeGameAndUI Both;
		Both.SetHideCursorDuringCapture(false);
		Both.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
		PC->SetInputMode(Both);
	}
}

void ADCPawn::Tick(float Delta)
{
	Super::Tick(Delta);
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (!Mode || !Mode->Sim || !PC) return;
	if (FParse::Param(FCommandLine::Get(), TEXT("dcaudio"))) return;
	if (!bStarted) { bStarted = true; EnterSoldier(Mode->Sim->Soldiers[0].Id); }
	Hit = FMath::Max(0.f, Hit - Delta);
	DC::FSim& Sim = *Mode->Sim;
	if (FParse::Param(FCommandLine::Get(), TEXT("dcbot"))) return;   // the computer has the controls

	if (PC->WasInputKeyJustPressed(EKeys::Escape)) PC->ConsoleCommand(TEXT("quit"));
	if (PC->WasInputKeyJustPressed(EKeys::P)) Mode->bPaused = !Mode->bPaused;
	if (PC->WasInputKeyJustPressed(EKeys::Enter) && (Sim.Phase == DC::EPhase::Won || Sim.Phase == DC::EPhase::Lost)) { Mode->Restart(); return; }
	if (PC->WasInputKeyJustPressed(EKeys::G) && Sim.PushOut()) Mode->Say(TEXT("Barriers out. Take the second intersection. 20 seconds."), 8);

	if (!bOverseer && Sim.Controlled < 0)
	{
		Mode->Say(TEXT("You are down. Click another soldier, then press E."), 8);
		EnterOverseer();
		Selected = -1;
	}
	if (bOverseer)
	{
		Overseer(Delta);
		PC->SetAudioListenerOverride(nullptr, Cm(Look, 900), FRotator(0, Camera->GetComponentRotation().Yaw, 0));
	}
	else
	{
		PC->ClearAudioListenerOverride();
		FirstPerson(Delta);
	}
}

void ADCPawn::FirstPerson(float Delta)
{
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	APlayerController* PC = Cast<APlayerController>(GetController());
	DC::FSim& Sim = *Mode->Sim;
	DC::FSoldier* S = Sim.Find(Sim.Controlled);
	if (!S) return;
	if (PC->WasInputKeyJustPressed(EKeys::Tab)) { EnterOverseer(); return; }

	float DX, DY;
	PC->GetInputMouseDelta(DX, DY);
	const bool bAim = PC->IsInputKeyDown(EKeys::RightMouseButton);
	if (PC->WasInputKeyJustPressed(EKeys::RightBracket)) { Sensitivity = FMath::Min(6.f, Sensitivity * 1.2f); Mode->Say(TEXT("Mouse faster"), 1); }
	if (PC->WasInputKeyJustPressed(EKeys::LeftBracket)) { Sensitivity = FMath::Max(0.5f, Sensitivity / 1.2f); Mode->Say(TEXT("Mouse slower"), 1); }
	const float Speed = bAim ? Sensitivity / 2 : Sensitivity;
	ViewYaw = FRotator::NormalizeAxis(ViewYaw + DX * Speed);
	ViewPitch = FMath::Clamp(ViewPitch + DY * Speed, -75.f, 75.f);

	DC::FInput& In = Sim.Input;
	auto Held = [PC](const FKey& Key) { return PC->IsInputKeyDown(Key) ? 1.f : 0.f; };
	In.Move = FVector2D(Held(EKeys::W) - Held(EKeys::S), Held(EKeys::D) - Held(EKeys::A));
	In.bRun = PC->IsInputKeyDown(EKeys::LeftShift);
	In.bAim = bAim;
	In.bFire = PC->IsInputKeyDown(EKeys::LeftMouseButton);
	if (PC->WasInputKeyJustPressed(EKeys::R))
	{
		// R always answers
		if (S->Reload > 0) Mode->Say(TEXT("Already reloading"), 1);
		else if (S->Mag >= 30) Mode->Say(TEXT("Magazine full"), 1);
		else if (S->Reserve <= 0) Mode->Say(TEXT("No spare rounds"), 1.5f);
		else Sim.Reload(*S);
	}
	if (PC->WasInputKeyJustPressed(EKeys::V)) Sim.MeleeBlow(*S);
	if (PC->WasInputKeyJustPressed(EKeys::Q))
	{
		// where the sights are on the ground, or 30 m ahead
		const float Range = ViewPitch < -2 ? FMath::Clamp(1.62f / FMath::Tan(FMath::DegreesToRadians(-ViewPitch)), 8.f, 45.f) : 30.f;
		CallStrike(S->Pos + FVector2D(FMath::Cos(FMath::DegreesToRadians(ViewYaw)), FMath::Sin(FMath::DegreesToRadians(ViewYaw))) * Range, ViewYaw);
	}

	const bool bFiring = In.bFire && S->Mag > 0 && S->Reload <= 0;
	if (bFiring && S->Cooldown <= 0)
	{
		Kick = FMath::Min(Kick + (bAim ? 0.7f : 1.2f), 5.f);
		ViewPitch += bAim ? 0.12f : 0.25f;
		ViewYaw += FMath::FRandRange(-0.15f, 0.15f);
	}
	Kick = FMath::FInterpTo(Kick, 0.f, Delta, 9.f);
	In.Yaw = ViewYaw;
	In.Pitch = ViewPitch;

	const float Moving = In.Move.IsNearlyZero() ? 0.f : 1.f;
	Bob += Delta * Moving * (In.bRun ? 13 : 8);
	SetActorLocationAndRotation(Cm(S->Pos, 162 + FMath::Sin(Bob) * 2.5f * Moving), FRotator(0, ViewYaw, 0));
	Camera->SetRelativeLocation(FVector::ZeroVector);
	const float Rock = Mode->Shake * 1.4f;
	Camera->SetWorldRotation(FRotator(ViewPitch + Kick + FMath::FRandRange(-Rock, Rock), ViewYaw + FMath::FRandRange(-Rock, Rock), 0));
	Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView, bAim && S->Reload <= 0 ? 55.f : 90.f, Delta, 12.f));
	PoseGun(Delta, bAim && S->Reload <= 0, S->Reload > 0 ? 1.f - S->Reload / 2.2f : -1.f);
}

// The rifle in the player's hands. Done is how far through a reload, or below nought when not reloading:
// tilt the gun in, drop the magazine, bring up a fresh one, seat it, work the bolt, back to the shoulder.
void ADCPawn::PoseGun(float Delta, bool bAim, float Done)
{
	auto Step = [Done](float A, float B) { return FMath::SmoothStep(A, B, Done); };
	const float Tilt = Done < 0 ? 0.f : Step(0.f, 0.14f) - Step(0.84f, 1.f);
	// aiming, the optic sits on the middle of the screen
	const FVector Want = bAim ? FVector(27, 0, 0) - Sight : FVector(4, 14, -17);
	GunAt = FMath::VInterpTo(GunAt, Want, Delta, 16.f);
	AimBlend = FMath::FInterpTo(AimBlend, bAim ? 1.f : 0.f, Delta, 16.f);

	// a knock as the magazine seats and a tug on the bolt
	const float Seat = Done < 0 ? 0.f : FMath::Max(0.f, 1 - FMath::Abs(Done - 0.62f) / 0.04f);
	const float Rack = Done < 0 ? 0.f : FMath::Max(0.f, 1 - FMath::Abs(Done - 0.76f) / 0.06f);
	const float Jump = Kick * FMath::Lerp(1.f, 0.15f, AimBlend);
	const FRotator Turn(Jump + 14 * Tilt + 3 * Seat, -16 * Tilt, 32 * Tilt + 5 * Rack);
	// turn about the grip, not about the eye
	const FVector Grip(34, 0, -8);
	const FVector Moved = Tilt * FVector(13, -9, 7) + FVector(-Kick * 1.5f - 3 * Rack, 0, 1.5f * Seat);
	Gun->SetRelativeLocationAndRotation(GunAt + Moved + Grip - Turn.RotateVector(Grip), Turn);

	if (Arms)
	{
		Arms->CopyPoseFromSkeletalComponent(Driver);
		Arms->HideBoneByName(TEXT("mixamorig_Neck"), PBO_None);
		Arms->HideBoneByName(TEXT("mixamorig_LeftUpLeg"), PBO_None);
		Arms->HideBoneByName(TEXT("mixamorig_RightUpLeg"), PBO_None);
		Arms->RefreshBoneTransforms();
		// the shoulders go where they can reach the gun from, out of sight behind and below the eye
		const FTransform Eye = Camera->GetComponentTransform();
		const FVector Right = GunAt + FVector(30, 0, -8) - DCArms::FromShoulder;
		Driver->AddWorldOffset(Eye.TransformPosition(Right) - Arms->GetBoneLocationByName(TEXT("mixamorig_RightArm"), EBoneSpaces::WorldSpace));
		Arms->SetBoneLocationByName(TEXT("mixamorig_LeftArm"), Eye.TransformPosition(Right + FVector(10, -30, -5)), EBoneSpaces::WorldSpace);
		Arms->RefreshBoneTransforms();
		DCArms::Hold(Arms, FTransform(FVector(30, 0, -8)) * Gun->GetComponentTransform(), Eye.GetRotation(), Done);
	}
	if (!Magazine) return;
	// out and down with the old one, up from below with the new
	const float Out = Done < 0 ? 0.f : Step(0.16f, 0.34f) - Step(0.42f, 0.62f);
	Magazine->SetRelativeLocation(MagazineHome + (Arms ? DCArms::MagazineShift(Arms, FTransform(FVector(30, 0, -8)) * Gun->GetComponentTransform(), Done) : FVector(0, 0, -34 * Out)));
	Magazine->SetVisibility(Gun->IsVisible() && !(Done > 0.33f && Done < 0.43f));
	if (Bolt) Bolt->SetRelativeLocation(BoltHome - FVector(6 * Rack, 0, 0));
}

void ADCPawn::CallStrike(const FVector2D& Where, float Yaw)
{
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	Mode->Say(Mode->Sim->CallStrike(Where, Yaw) ? TEXT("Air strike: bombs in 3 seconds. Get clear.") : TEXT("No air strike ready"), 3);
}

bool ADCPawn::CursorOnGround(FVector2D& Out) const
{
	APlayerController* PC = Cast<APlayerController>(GetController());
	FVector From, Way;
	if (!PC || !PC->DeprojectMousePositionToWorld(From, Way) || Way.Z > -0.05f) return false;
	const FVector At = From - Way * (From.Z / Way.Z);
	Out = FVector2D(At.X, At.Y) / 100;
	return true;
}

void ADCPawn::Overseer(float Delta)
{
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	APlayerController* PC = Cast<APlayerController>(GetController());
	DC::FSim& Sim = *Mode->Sim;
	auto Held = [PC](const FKey& Key) { return PC->IsInputKeyDown(Key) ? 1.f : 0.f; };
	const float Turn = 45;
	const FVector Push = FRotator(0, Turn, 0).RotateVector(FVector(Held(EKeys::W) - Held(EKeys::S), Held(EKeys::D) - Held(EKeys::A), 0)) * Zoom * 0.7f * Delta;
	Look.X = FMath::Clamp(Look.X + Push.X, -20.0, 80.0);
	Look.Y = FMath::Clamp(Look.Y + Push.Y, -20.0, 20.0);
	if (PC->WasInputKeyJustPressed(EKeys::MouseScrollUp)) Zoom -= 4;
	if (PC->WasInputKeyJustPressed(EKeys::MouseScrollDown)) Zoom += 4;
	Zoom = FMath::Clamp(Zoom, 24.f, 90.f);
	const FRotator Down(-48, Turn, 0);
	SetActorLocationAndRotation(Cm(Look) - Down.Vector() * Zoom * 100, FRotator::ZeroRotator);
	Camera->SetWorldRotation(Down);
	Camera->SetFieldOfView(40);
	Mode->CutAway(true, Look);

	FVector2D Point;
	const bool bPoint = CursorOnGround(Point);
	if (bPoint && PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))
	{
		int32 Found = -1;
		double Best = 2.5;
		for (const DC::FSoldier& S : Sim.Soldiers)
			if (S.bAlive && FVector2D::Distance(S.Pos, Point) < Best) { Best = FVector2D::Distance(S.Pos, Point); Found = S.Id; }
		const float Now = GetWorld()->TimeSeconds;
		if (Found >= 0 && Found == Selected && Now - LastClick < 0.4f) { EnterSoldier(Found); return; }
		Selected = Found;
		LastClick = Now;
	}
	if (bPoint && PC->WasInputKeyJustPressed(EKeys::RightMouseButton)) Sim.Order(Selected, Point);
	if (bPoint && PC->WasInputKeyJustPressed(EKeys::Q)) CallStrike(Point, 0);
	if (bPoint && PC->WasInputKeyJustPressed(EKeys::B))
		Mode->Say(Sim.BuySoldier(Point) ? TEXT("Soldier placed") : TEXT("Cannot: not enough points, a full squad, or no room"), 2);
	if (bPoint && PC->WasInputKeyJustPressed(EKeys::V))
		Mode->Say(Sim.BuySandbags(Point, Held(EKeys::LeftShift) > 0 ? 90 : 0) ? TEXT("Sandbags placed") : TEXT("Cannot: 60 points and open ground needed"), 2);
	if (PC->WasInputKeyJustPressed(EKeys::Tab) || PC->WasInputKeyJustPressed(EKeys::E))
	{
		int32 Id = Selected;
		if (!Sim.Find(Id) || !Sim.Find(Id)->bAlive)
			for (const DC::FSoldier& S : Sim.Soldiers)
				if (S.bAlive) { Id = S.Id; break; }
		EnterSoldier(Id);
	}
}

// ---------------------------------------------------------------- the readout

void ADCHUD::DrawHUD()
{
	Super::DrawHUD();
	ADCGameMode* Mode = GetWorld()->GetAuthGameMode<ADCGameMode>();
	ADCPawn* Pawn = Cast<ADCPawn>(GetOwningPawn());
	if (!Mode || !Mode->Sim || !Pawn || !Canvas) return;
	DC::FSim& Sim = *Mode->Sim;
	const float W = Canvas->SizeX, H = Canvas->SizeY, S = H / 1080.f;
	const FLinearColor Panel(0.006f, 0.005f, 0.005f, 0.82f), White(0.86f, 0.82f, 0.72f), Dim(0.55f, 0.52f, 0.46f), Coral(1.f, 0.12f, 0.065f), Ink(0.01f, 0.008f, 0.006f);
	// Size is the line height on a 1080p screen
	auto Letters = [S](float Size) { return FCoreStyle::GetDefaultFontStyle("BoldCondensed", Size * S * 0.66f); };
	auto Measure = [&Letters](const FString& T, float Size)
	{
		return float(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, Letters(Size)).X);
	};
	auto Text = [this, &Letters, &Measure](const FString& T, float X, float Y, FLinearColor C, float Size, int32 Align = 0)
	{
		X -= Measure(T, Size) * (Align / 2.f);
		FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(T), Letters(Size), C);
		Item.Font = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
		Canvas->DrawItem(Item);
	};
	auto Box = [this](float X, float Y, float BW, float BH, FLinearColor C) { DrawRect(C, X, Y, BW, BH); };

	// the objective
	const bool bFirst = Sim.Phase <= DC::EPhase::ReadyToPush;
	Box(48 * S, 44 * S, 420 * S, 146 * S, Panel);
	Text(bFirst ? TEXT("Hold the first crossing") : TEXT("Take the second crossing"), 70 * S, 62 * S, White, 36);
	Text(FString::Printf(TEXT("Wave %d, %d still coming"), Sim.Wave, Sim.Alive() + Sim.ToSpawn), 70 * S, 110 * S, White, 27);
	Text(FString::Printf(TEXT("%d points, %d air strike%s"), Sim.Points, Sim.Strikes, Sim.Strikes == 1 ? TEXT("") : TEXT("s")), 70 * S, 147 * S, Dim, 27);
	if (Mode->MessageTime > 0)
	{
		const float MW = Measure(Mode->Message, 30) + 44 * S;
		Box((W - MW) / 2, 210 * S, MW, 58 * S, Coral);
		Text(Mode->Message, W / 2, 222 * S, Ink, 30, 1);
	}
	if (Mode->bPaused) Text(TEXT("PAUSED (P)"), W / 2, H * 0.42f, White, 60, 1);

	if (Pawn->bOverseer)
	{
		// the squad, with a bar each
		const int32 Men = Sim.SoldiersAlive();
		float Y = H - (44 + 30 + Men * 43) * S;
		Box(48 * S, Y, 330 * S, (30 + Men * 43) * S, Panel);
		Y += 22 * S;
		for (const DC::FSoldier& Man : Sim.Soldiers)
		{
			if (!Man.bAlive) continue;
			const bool bPicked = Man.Id == Pawn->Selected;
			Text(Man.Name, 70 * S, Y, bPicked ? Coral : White, 27);
			Box(204 * S, Y + 9 * S, 152 * S, 12 * S, FLinearColor(0.1f, 0.095f, 0.09f));
			Box(204 * S, Y + 9 * S, 152 * S * Man.Health / 100, 12 * S, Man.Health < 40 ? Coral : White);
			Y += 43 * S;
			const FVector At = Project(FVector(Man.Pos.X * 100, Man.Pos.Y * 100, 215));
			Box(At.X - 9 * S, At.Y - 5 * S, 18 * S, 5 * S, bPicked ? Coral : White);
			if (bPicked) Text(Man.Name, At.X, At.Y - 34 * S, White, 24, 1);
		}
		// what can be done from up here
		const FString SoldierLabel = FString::Printf(TEXT("new soldier, %d"), DC::Tune.SoldierCost);
		const TCHAR* Keys[][2] = { { TEXT("Click"), TEXT("pick a soldier") }, { TEXT("Right-click"), TEXT("move him") }, { TEXT("E"), TEXT("take him over") },
			{ TEXT("Q"), TEXT("air strike") }, { TEXT("B"), *SoldierLabel }, { TEXT("V"), TEXT("sandbags, 60") }, { TEXT("G"), TEXT("push out when clear") }, { TEXT("WASD, wheel"), TEXT("look around") } };
		float KY = H - (44 + 62 + 8 * 36) * S;
		Box(W - 448 * S, KY, 400 * S, (62 + 8 * 36) * S, Panel);
		Text(TEXT("Command"), W - 426 * S, KY + 14 * S, White, 31);
		KY += 58 * S;
		for (const auto& Key : Keys)
		{
			Text(Key[0], W - 426 * S, KY, White, 25);
			Text(Key[1], W - 70 * S, KY, Dim, 25, 2);
			KY += 36 * S;
		}
	}
	else if (DC::FSoldier* Man = Sim.Find(Sim.Controlled))
	{
		const float CX = W / 2, CY = H / 2, Gap = 12 * S;
		const FLinearColor Cross(1, 1, 1, 0.8f);
		// a small cross of four ticks for a moment when one you shot goes down
		if (Man->Id != KillsOf) { KillsOf = Man->Id; Kills = Man->Kills; }
		if (Man->Kills > Kills) { Kills = Man->Kills; KillShown = 0.18f; }
		if ((KillShown -= GetWorld()->GetDeltaSeconds()) > 0)
			for (const FVector2D& D : { FVector2D(-1, -1), FVector2D(1, -1), FVector2D(-1, 1), FVector2D(1, 1) })
				DrawLine(CX + D.X * 9 * S, CY + D.Y * 9 * S, CX + D.X * 20 * S, CY + D.Y * 20 * S, FLinearColor(1.f, 0.35f, 0.25f), 2.5f * S);
		// aiming: a red dot in the sight; from the hip: the crosshair
		if (Sim.Input.bAim && Man->Reload <= 0) Box(CX - 3 * S, CY - 3 * S, 6 * S, 6 * S, FLinearColor(1.f, 0.05f, 0.03f));
		else
		{
			Box(CX - 1, CY - 1, 2, 2, Cross);
			Box(CX - Gap - 10 * S, CY - 1, 10 * S, 3 * S, Cross);
			Box(CX + Gap, CY - 1, 10 * S, 3 * S, Cross);
			Box(CX - 1, CY + Gap, 3 * S, 10 * S, Cross);
		}
		Box(48 * S, H - 170 * S, 330 * S, 126 * S, Panel);
		Text(Man->Name, 70 * S, H - 156 * S, White, 28);
		Text(FString::FromInt(FMath::CeilToInt(Man->Health)), 356 * S, H - 156 * S, Man->Health < 40 ? Coral : White, 28, 2);
		Box(70 * S, H - 114 * S, 286 * S, 12 * S, FLinearColor(0.1f, 0.095f, 0.09f));
		Box(70 * S, H - 114 * S, 286 * S * Man->Health / 100, 12 * S, Man->Health < 40 ? Coral : White);
		Text(FString::Printf(TEXT("Tab: command    Q: air strike (%d)"), Sim.Strikes), 70 * S, H - 88 * S, Dim, 23);
		Box(W - 348 * S, H - 112 * S, 300 * S, 68 * S, Panel);
		Text(TEXT("Rifle"), W - 326 * S, H - 90 * S, White, 27);
		if (Man->Reload > 0) Text(TEXT("Reloading"), W - 70 * S, H - 92 * S, Coral, 30, 2);
		else
		{
			const FString Spare = FString::Printf(TEXT(" / %d"), Man->Reserve);
			Text(Spare, W - 70 * S, H - 88 * S, Dim, 27, 2);
			Text(FString::FromInt(Man->Mag), W - 70 * S - Measure(Spare, 27), H - 104 * S, Man->Mag <= 6 ? Coral : White, 48, 2);
		}
	}
	const float Hurt = Pawn->Hit;
	if (Hurt > 0)
	{
		const FLinearColor Edge(0.5f, 0, 0, FMath::Min(0.55f, Hurt));
		const float T = 45 * S;
		DrawRect(Edge, 0, 0, W, T); DrawRect(Edge, 0, H - T, W, T);
		DrawRect(Edge, 0, T, T, H - 2 * T); DrawRect(Edge, W - T, T, T, H - 2 * T);
	}
}
