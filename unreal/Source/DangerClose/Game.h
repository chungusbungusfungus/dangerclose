// The two cameras on the one battle (Sim.h): the game mode draws it, the pawn is the player's eyes, the HUD reports it.
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/HUD.h"
#include "Bot.h"
#include "Game.generated.h"

class UCameraComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UAnimSequence;

/** One soldier or zombie as it appears on screen. */
UCLASS()
class ADCBody : public AActor
{
	GENERATED_BODY()
public:
	ADCBody();
	void Dress(bool bSoldier, int32 Id);
	void Show(const FVector2D& Pos, float Yaw, DC::EZState State, float StateTime, bool bAlive, float Speed = 1);
	void ShowSoldier(const DC::FSoldier& S);
	void SetHidden(bool bHide) { SetActorHiddenInGame(bHide); }
private:
	friend class ADCGameMode;
	UPROPERTY() USceneComponent* Hips;
	UPROPERTY() TArray<UStaticMeshComponent*> Parts;
	bool bIsSoldier = false;
	UPROPERTY() USkeletalMeshComponent* Skin;
	UPROPERTY() UAnimSequence* Playing;
	int32 Number = 0;
	UPROPERTY() USceneComponent* Weapon;
	UPROPERTY() class UPoseableMeshComponent* Posed = nullptr;
	UPROPERTY() TArray<USkeletalMeshComponent*> Pieces;
	UPROPERTY() UStaticMeshComponent* Magazine = nullptr;
	FVector MagazineHome;
	float FellAt = -1;
	bool bStill = false;
	UPROPERTY() class UDecalComponent* Blood = nullptr;
	void Fall();
	void Play(const TCHAR* Clip, bool bLoop, float Rate);
	void Hold(bool bFalling);
};

UCLASS()
class ADCGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	void CutAway(bool bAbove, const FVector2D& Look);   // lowers what stands between the high camera and the fight
	ADCGameMode();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	TUniquePtr<DC::FSim> Sim;
	bool bPaused = false;
	FString Message;
	float MessageTime = 0;
	void Say(const FString& Text, float Seconds = 4) { Message = Text; MessageTime = Seconds; }
	void Restart();
	void PlaySoundAt(const TCHAR* Name, const FVector& Where, float Volume);
	void PlayOwn(const TCHAR* Name, float Volume);
	float Shake = 0;

private:
	UPROPERTY() TMap<int32, ADCBody*> Bodies;
	UPROPERTY() TArray<AActor*> Blocks;
	UPROPERTY() UPointLightComponent* Flash;
	struct FTall { TWeakObjectPtr<AActor> Actor; FVector At, Scale, Mid; bool bLow = false; };
	TArray<FTall> Tall;
	UPROPERTY() TArray<UPointLightComponent*> FireLights;
	UPROPERTY() AActor* MuzzleGlow;
	void Burn(const FVector& At, float Size);
	// a soft churning ball: flame, smoke, blast
	AActor* Soft(const FVector& At, const FVector& Size, const FLinearColor& Colour, float Strength, float Opacity);
	struct FLick { TWeakObjectPtr<AActor> Actor; FVector At; float Size, Phase; bool bSmoke; };
	TArray<FLick> Licks;
	UPROPERTY() UPointLightComponent* Flare;
	struct FPuff { TWeakObjectPtr<AActor> Actor; FVector Velocity; float Age = 0, Life = 1, From = 1, To = 1, Gravity = 0; };
	TArray<FPuff> Puffs;
	struct FFlash { TWeakObjectPtr<UPointLightComponent> Light; float Age = 0; };
	TArray<FFlash> Flashes;
	void Explode(const FVector& At);
	void RunEffects(float Delta);
	void InputTest();
	void GunTest();
	void PoseTest();
	void CarTest();
	UPROPERTY() class ACameraActor* TestEye = nullptr;
	void AudioTest(float Delta);
	bool bAudioTest = false;
	TUniquePtr<DC::FBot> Bot;   // -dcbot: a computer plays the real game
	int32 BotGames = 0, Booms = 0, Deaths = 0;
	float TestTime = 0, TestYaw = 0;
	FVector2D TestPos;
	AActor* Glow(const FVector& At, const FVector& Size, const FLinearColor& Colour, float Strength, const TCHAR* Mesh);
	float Accumulator = 0, FlashTime = 0, ShotTime = 0;
	int32 Shots = 0;
	void Light();
	void BuildBlocks();
	void BuildStreet();
	void Draw();
	void AutoFight();
};

UCLASS()
class ADCPawn : public APawn
{
	GENERATED_BODY()
public:
	ADCPawn();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	void EnterSoldier(int32 Id);
	void EnterOverseer();

	bool bOverseer = false;
	int32 Selected = -1;
	float Hit = 0;   // red edge when bitten
private:
	UPROPERTY() UCameraComponent* Camera;
	UPROPERTY() USceneComponent* Gun;
	FVector2D Look = FVector2D(-4, 0);
	float Zoom = 56, Kick = 0, ViewYaw = 0, ViewPitch = 0, Bob = 0, LastClick = -10;
	bool bStarted = false, bRealRifle = false;
	float Sensitivity = 2.2f;
	void CallStrike(const FVector2D& Where, float Yaw);
	bool CursorOnGround(FVector2D& Out) const;
	void FirstPerson(float Dt);
	void PoseGun(float Dt, bool bAim, float ReloadDone);
	UPROPERTY() USkeletalMeshComponent* Driver = nullptr;
	UPROPERTY() class UPoseableMeshComponent* Arms = nullptr;
	UPROPERTY() TArray<USkeletalMeshComponent*> Sleeves;
	void Dress();
	void ShowArms(bool bShow);
	UPROPERTY() UStaticMeshComponent* Magazine = nullptr;
	UPROPERTY() UStaticMeshComponent* Bolt = nullptr;
	FVector MagazineHome, BoltHome, Sight = FVector(36, 0, 12), GunAt = FVector(4, 14, -17);
	float AimBlend = 0;
	void Overseer(float Dt);
};

UCLASS()
class ADCHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;
private:
	int32 KillsOf = -1, Kills = 0;
	float KillShown = 0;
};
