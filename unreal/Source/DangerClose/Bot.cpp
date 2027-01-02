#include "Bot.h"

namespace DC
{
	static float YawOf(FVector2D D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }

	void FBot::Step(FSim& Game)
	{
		if (Game.Phase == EPhase::ReadyToPush && Game.PushOut() && Skill != ESkill::Idle)
		{
			// bring the squad up to the second crossing
			int32 I = 0;
			for (const FSoldier& S : Game.Soldiers)
				if (S.bAlive) { Game.Order(S.Id, FVector2D(52 + (I % 2) * 2, -5 + (I % 6) * 2)); ++I; }
		}
		if (Skill == ESkill::Idle) return;
		if ((Think -= Dt) <= 0) { Think = 1.f; Command(Game); }
		if (Skill == ESkill::Player) Fight(Game);
	}

	void FBot::Command(FSim& Game)
	{
		const float Front = Game.Phase == EPhase::HoldSecond ? SecondCross : 0;
		if (Game.Points >= Tune.SoldierCost)
			Game.BuySoldier(FVector2D(Front + Random.FRandRange(-2.f, 1.f), Random.FRandRange(-4.f, 4.f)));
		if (Game.Strikes <= 0) return;
		// the thickest bunch that is clear of our own people
		const FZombie* Best = nullptr;
		int32 Most = 7;
		for (const FZombie& Z : Game.Zombies)
		{
			if (Z.State == EZState::Dead) continue;
			bool bSafe = true;
			for (const FSoldier& S : Game.Soldiers)
				if (S.bAlive && FVector2D::Distance(S.Pos, Z.Pos + FVector2D(FMath::Clamp(float(S.Pos.X - Z.Pos.X), 0.f, 16.f), 0)) < 7) bSafe = false;
			if (!bSafe) continue;
			int32 Near = 0;
			for (const FZombie& O : Game.Zombies) Near += O.State != EZState::Dead && FVector2D::Distance(O.Pos, Z.Pos) < 8;
			if (Near > Most) { Most = Near; Best = &Z; }
		}
		if (Best) Game.CallStrike(Best->Pos, 0);
	}

	// an ordinary shooter: takes a moment to react, misses sometimes, backs off when crowded
	void FBot::Fight(FSim& Game)
	{
		if (Game.Controlled < 0)
		{
			for (const FSoldier& S : Game.Soldiers)
				if (S.bAlive) { Game.TakeControl(S.Id); break; }
		}
		FSoldier* Me = Game.Find(Game.Controlled);
		if (!Me) return;
		const FZombie* Near = nullptr;
		double Best = 40;
		for (const FZombie& Z : Game.Zombies)
		{
			const double D = FVector2D::Distance(Me->Pos, Z.Pos);
			if (Z.State != EZState::Dead && D < Best && Game.Clear(Me->Pos, Z.Pos, 1.4f)) { Best = D; Near = &Z; }
		}
		FInput& In = Game.Input;
		In.bFire = false;
		In.Move = FVector2D::ZeroVector;
		if (!Near)
		{
			if (Me->Mag < 20) Game.Reload(*Me);
			return;
		}
		if (Near->Id != Target) { Target = Near->Id; React = Random.FRandRange(0.35f, 0.8f); }
		const FVector2D To = Near->Pos - Me->Pos;
		In.Yaw = YawOf(To) + Random.FRandRange(-2.5f, 2.5f);
		In.Pitch = FMath::RadiansToDegrees(FMath::Atan2(1.25f - 1.6f, float(Best))) + Random.FRandRange(-2.f, 2.f);
		In.bAim = Best > 12;
		if (Best < 5) In.Move = FVector2D(-1, 0);
		if (Best < 1.8) Game.MeleeBlow(*Me);
		if ((React -= Dt) <= 0) In.bFire = true;
	}
}
