// The one battle, ported from sim/*.ts. Plain C++, no actors: both cameras only read it and send it orders.
// Metres. X north, Y east. Yaw in degrees, 0 = north, positive turns right (as Unreal does).
#pragma once
#include "CoreMinimal.h"

namespace DC
{
	constexpr float Dt = 1.f / 30.f;
	constexpr float BodyRadius = 0.35f;
	constexpr float BlockHalf = 8.f;      // half a street's width
	constexpr float SecondCross = 55.f;   // the second intersection's X

	enum class EBox : uint8 { Building, Sandbag, Barrier, Car };
	struct FBoxRec { EBox Kind; float MinX, MaxX, MinY, MaxY, Height; };

	enum class EPhase : uint8 { HoldFirst, ReadyToPush, HoldSecond, Won, Lost };

	struct FSoldier
	{
		int32 Id; FString Name; FVector2D Pos; float Yaw = 0, Pitch = 0, Health = 100; bool bAlive = true;
		int32 Mag = 30, Reserve = 180, Kills = 0; float Reload = 0, Cooldown = 0, AimDelay = 0, Melee = 0, SinceHurt = 99;
		int32 Target = -1; FVector2D Post; float PostYaw = 0; bool bPlayer = false, bMoving = false;
		TArray<FVector2D> Path; FVector2D PathFor = FVector2D(1e9, 1e9);
	};

	enum class EZState : uint8 { Walk, Lunge, Attack, Dead };
	struct FZombie
	{
		int32 Id; FVector2D Pos; float Yaw = 0, Health = 0, Speed = 1.1f; EZState State = EZState::Walk;
		float StateTime = 0, Cooldown = 0, Stun = 0; bool bRunner = false, bBit = false;
		FVector2D Mark = FVector2D::ZeroVector; float MarkTime = 0, Detour = 0;   // to shake loose one that snags
	};

	enum class EEvent : uint8 { Shot, Bite, ZombieDeath, SoldierDeath, ZombieGroan, Melee, Reload, Wave, Boom };

	struct FStrike { FVector2D Where; float Yaw = 0, Timer = 0; int32 Left = 0; };
	struct FEvent { EEvent Type; FVector From, To; int32 Id = -1; bool bPlayer = false; };

	/** How hard it is. Tests override these from the command line. */
	struct FTune
	{
		float Count = 1.2f, Health = 170, Bite = 18, Runners = 0.07f, Blast = 420;
		int32 Base = 6, PerWave = 10;
		int32 SoldierCost = 400, Squad = 7, PerKill = 6;
	};
	extern FTune Tune;

	struct FInput { FVector2D Move = FVector2D::ZeroVector; bool bRun = false, bAim = false, bFire = false; float Yaw = 0, Pitch = 0; };

	class FSim
	{
	public:
		TArray<FBoxRec> Boxes;
		TArray<FSoldier> Soldiers;
		TArray<FZombie> Zombies;
		TArray<FEvent> Events;   // cleared by whoever draws them
		EPhase Phase = EPhase::HoldFirst;
		int32 Wave = 0, Points = 0, ToSpawn = 0, Controlled = -1;
		float NextTime = 5, Time = 0;
		bool bBoxesChanged = true;
		FInput Input;
		FStrike Strike;          // the one on its way, if any
		int32 Strikes = 1;       // how many can still be called

		explicit FSim(int32 Seed = 1);
		void Step();

		FSoldier* Find(int32 Id);
		int32 Alive() const;                       // living zombies
		int32 SoldiersAlive() const;
		bool TakeControl(int32 Id);
		void Release();
		void Order(int32 Id, FVector2D Where);
		void Reload(FSoldier& S);
		void MeleeBlow(FSoldier& S);
		bool PushOut();                            // move the barriers; only when the block is clear
		bool BuySoldier(FVector2D Where);          // 150 points
		bool BuySandbags(FVector2D Where, float Yaw); // 60 points
		bool Clear(FVector2D A, FVector2D B, float Height) const;  // nothing taller than Height between
		bool Walkable(FVector2D P, bool bDead = false, float Margin = 0.2f) const;   // the dead clamber over barriers
		bool CallStrike(FVector2D Where, float Yaw);             // five bombs in a line; they hurt anyone
		void Horde(int32 Count);                                 // for measuring only

		static constexpr int32 SandbagCost = 60, LastWaveFirst = 3, LastWaveSecond = 6;

	private:
		FRandomStream Random;
		int32 NextId = 1;
		bool bResting = false;
		TArray<uint16> Field;   // steps to the nearest living soldier
		float FieldAge = 99, GroanTime = 2;
		int32 Barriers = -1;    // index of the first barrier box

		void BuildLevel();
		void AddSoldier(const TCHAR* Name, FVector2D Pos, float Yaw);
		void RunWaves();
		void Spawn();
		void StepSoldier(FSoldier& S);
		void StepZombie(FZombie& Z);
		void Separate();
		void BuildField();
		bool Downhill(FVector2D From, FVector2D& Out) const;
		void PushFromBoxes(FVector2D& P, float Radius, bool bDead = false) const;
		void Walk(FVector2D& P, FVector2D To, float Speed, bool bDead = false) const;
		void Fire(FSoldier& S);
		void FindPath(FVector2D From, FVector2D To, TArray<FVector2D>& Out) const;
		void RunStrike();
		void Hurt(FZombie& Z, float Amount, int32 By);
		void HurtSoldier(FSoldier& S, float Amount);
	};
}
