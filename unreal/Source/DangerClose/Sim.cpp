#include "Sim.h"

namespace DC
{
	FTune Tune;

	// the district: one avenue running north with two cross streets
	static constexpr float MinX = -30, MaxX = 90, MinY = -32, MaxY = 32;
	static constexpr int32 NX = int32(MaxX - MinX), NY = int32(MaxY - MinY);
	static constexpr float RifleRange = 60;

	static FVector2D Dir(float Yaw) { return FVector2D(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw))); }
	static float YawTo(FVector2D D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }

	FSim::FSim(int32 Seed) : Random(Seed)
	{
		BuildLevel();
		AddSoldier(TEXT("Hale"), FVector2D(-2, 0), 0);
		AddSoldier(TEXT("Ortiz"), FVector2D(1.9f, -3.2f), 0);
		AddSoldier(TEXT("Baker"), FVector2D(1.9f, 3.2f), 0);
	}

	void FSim::BuildLevel()
	{
		auto Add = [this](EBox Kind, float X0, float X1, float Y0, float Y1, float H) { Boxes.Add({ Kind, X0, X1, Y0, Y1, H }); };
		// the blocks on both sides of the avenue
		for (float Side : { -1.f, 1.f })
		{
			const float Y0 = Side < 0 ? MinY : BlockHalf, Y1 = Side < 0 ? -BlockHalf : MaxY;
			Add(EBox::Building, MinX, -BlockHalf, Y0, Y1, 10);
			Add(EBox::Building, BlockHalf, SecondCross - BlockHalf, Y0, Y1, 10);
			Add(EBox::Building, SecondCross + BlockHalf, MaxX, Y0, Y1, 10);
		}
		// sandbags round the first intersection
		Add(EBox::Sandbag, 2.65f, 3.35f, -5.2f, -1.6f, 1.1f);
		Add(EBox::Sandbag, 2.65f, 3.35f, 1.6f, 5.2f, 1.1f);
		Add(EBox::Sandbag, -3.4f, 0.2f, -5.9f, -5.2f, 1.1f);
		Add(EBox::Car, -16, -11.4f, 1.5f, 3.5f, 1.5f);
		Add(EBox::Car, 13, 17.6f, -4.5f, -2.5f, 1.5f);
		Add(EBox::Car, 2, 4, 11.5f, 16.1f, 1.5f);
		Add(EBox::Car, 38, 42.6f, 2.5f, 4.5f, 1.5f);
		Add(EBox::Car, 54, 56, -21, -16.4f, 1.5f);
		Add(EBox::Car, 72, 76.6f, -5, -3, 1.5f);
		// barriers last, so they can be moved: south, north, and the ends of the cross street
		Barriers = Boxes.Num();
		Add(EBox::Barrier, -27, -26, -BlockHalf, BlockHalf, 1.3f);
		Add(EBox::Barrier, 27, 28, -BlockHalf, BlockHalf, 1.3f);
	}

	void FSim::AddSoldier(const TCHAR* Name, FVector2D Pos, float Yaw)
	{
		FSoldier S;
		S.Id = NextId++; S.Name = Name; S.Pos = Pos; S.Post = Pos; S.Yaw = Yaw; S.PostYaw = Yaw;
		Soldiers.Add(S);
	}

	FSoldier* FSim::Find(int32 Id) { return Soldiers.FindByPredicate([Id](const FSoldier& S) { return S.Id == Id; }); }
	int32 FSim::Alive() const { int32 N = 0; for (const FZombie& Z : Zombies) N += Z.State != EZState::Dead; return N; }
	int32 FSim::SoldiersAlive() const { int32 N = 0; for (const FSoldier& S : Soldiers) N += S.bAlive; return N; }

	bool FSim::TakeControl(int32 Id)
	{
		FSoldier* S = Find(Id);
		if (!S || !S->bAlive) return false;
		Release();
		S->bPlayer = true;
		Controlled = Id;
		Input = FInput();
		Input.Yaw = S->Yaw;
		return true;
	}

	void FSim::Release()
	{
		if (FSoldier* S = Find(Controlled))
		{
			S->bPlayer = false;
			S->Post = S->Pos; S->PostYaw = S->Yaw;   // he holds where you left him
		}
		Controlled = -1;
	}

	void FSim::Order(int32 Id, FVector2D Where)
	{
		if (FSoldier* S = Find(Id); S && Walkable(Where))
		{
			S->PostYaw = YawTo(Where - S->Pos);
			S->Post = Where;
		}
	}

	bool FSim::Walkable(FVector2D P, bool bDead, float Margin) const
	{
		if (P.X <= MinX + 0.5f || P.X >= MaxX - 0.5f || P.Y <= MinY + 0.5f || P.Y >= MaxY - 0.5f) return false;
		for (const FBoxRec& B : Boxes)
			if (!(bDead && B.Kind == EBox::Barrier) && P.X > B.MinX - Margin && P.X < B.MaxX + Margin && P.Y > B.MinY - Margin && P.Y < B.MaxY + Margin) return false;
		return true;
	}

	void FSim::PushFromBoxes(FVector2D& P, float R, bool bDead) const
	{
		for (const FBoxRec& B : Boxes)
		{
			const float Left = P.X - (B.MinX - R), Right = (B.MaxX + R) - P.X, Down = P.Y - (B.MinY - R), Up = (B.MaxY + R) - P.Y;
			if (bDead && B.Kind == EBox::Barrier) continue;
			if (Left <= 0 || Right <= 0 || Down <= 0 || Up <= 0) continue;
			const float Least = FMath::Min(FMath::Min(Left, Right), FMath::Min(Down, Up));
			if (Least == Left) P.X -= Left; else if (Least == Right) P.X += Right; else if (Least == Down) P.Y -= Down; else P.Y += Up;
		}
		P.X = FMath::Clamp(P.X, double(MinX + 0.5f), double(MaxX - 0.5f));
		P.Y = FMath::Clamp(P.Y, double(MinY + 0.5f), double(MaxY - 0.5f));
	}

	bool FSim::Clear(FVector2D A, FVector2D B, float Height) const
	{
		const FBox Seg(FVector(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y), 0), FVector(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y), 1));
		for (const FBoxRec& Box : Boxes)
		{
			if (Box.Height <= Height) continue;
			const FBox Solid(FVector(Box.MinX, Box.MinY, -1), FVector(Box.MaxX, Box.MaxY, 2));
			if (!Solid.Intersect(Seg)) continue;
			const FVector Start(A.X, A.Y, 0.5f), End(B.X, B.Y, 0.5f);
			if (FMath::LineBoxIntersection(Solid, Start, End, End - Start)) return false;
		}
		return true;
	}

	void FSim::Walk(FVector2D& P, FVector2D To, float Speed, bool bDead) const
	{
		const FVector2D D = To - P;
		const float Length = D.Size();
		if (Length < 1e-3f) return;
		P += D / Length * FMath::Min(Length, Speed * Dt);
		PushFromBoxes(P, BodyRadius, bDead);
	}

	// --- finding the way: steps from every cell to the nearest living soldier ---

	static int32 CellOf(FVector2D P)
	{
		return FMath::Clamp(int32(P.X - MinX), 0, NX - 1) + FMath::Clamp(int32(P.Y - MinY), 0, NY - 1) * NX;
	}
	static FVector2D CellCentre(int32 C) { return FVector2D(MinX + C % NX + 0.5f, MinY + C / NX + 0.5f); }

	void FSim::BuildField()
	{
		Field.Init(MAX_uint16, NX * NY);
		TArray<int32> Queue;
		for (const FSoldier& S : Soldiers)
			if (S.bAlive) { const int32 C = CellOf(S.Pos); Field[C] = 0; Queue.Add(C); }
		for (int32 Head = 0; Head < Queue.Num(); ++Head)
		{
			const int32 C = Queue[Head], X = C % NX, Y = C / NX;
			const int32 Next[4] = { X > 0 ? C - 1 : -1, X < NX - 1 ? C + 1 : -1, Y > 0 ? C - NX : -1, Y < NY - 1 ? C + NX : -1 };
			for (int32 N : Next)
			{
				if (N < 0 || Field[N] != MAX_uint16) continue;
				// low cover does not stop the dead for ever: they claw round it
				if (!Walkable(CellCentre(N), true, BodyRadius + 0.04f)) continue;
				Field[N] = Field[C] + 1;
				Queue.Add(N);
			}
		}
	}

	bool FSim::Downhill(FVector2D From, FVector2D& Out) const
	{
		const int32 C = CellOf(From), X = C % NX, Y = C / NX;
		uint16 Best = Field.Num() ? Field[C] : MAX_uint16;
		bool bFound = false;
		for (int32 DX = -1; DX <= 1; ++DX)
			for (int32 DY = -1; DY <= 1; ++DY)
			{
				const int32 A = X + DX, B = Y + DY;
				if (A < 0 || B < 0 || A >= NX || B >= NY) continue;
				if (DX && DY && (Field[A + Y * NX] == MAX_uint16 || Field[X + B * NX] == MAX_uint16)) continue;
				if (Field[A + B * NX] < Best) { Best = Field[A + B * NX]; Out = CellCentre(A + B * NX); bFound = true; }
			}
		return bFound;
	}

	void FSim::FindPath(FVector2D From, FVector2D To, TArray<FVector2D>& Out) const
	{
		Out.Reset();
		if (Clear(From, To, 0.5f)) return;   // nothing in the way
		TArray<uint16> Steps;
		Steps.Init(MAX_uint16, NX * NY);
		TArray<int32> Queue = { CellOf(To) };
		Steps[Queue[0]] = 0;
		const int32 Start = CellOf(From);
		for (int32 Head = 0; Head < Queue.Num() && Steps[Start] == MAX_uint16; ++Head)
		{
			const int32 C = Queue[Head], X = C % NX, Y = C / NX;
			const int32 Next[4] = { X > 0 ? C - 1 : -1, X < NX - 1 ? C + 1 : -1, Y > 0 ? C - NX : -1, Y < NY - 1 ? C + NX : -1 };
			for (int32 N : Next)
				if (N >= 0 && Steps[N] == MAX_uint16 && (N == Start || Walkable(CellCentre(N)))) { Steps[N] = Steps[C] + 1; Queue.Add(N); }
		}
		for (int32 C = Start; Steps[C] != MAX_uint16 && Steps[C] > 0;)
		{
			const int32 X = C % NX, Y = C / NX;
			const int32 Next[4] = { X > 0 ? C - 1 : C, X < NX - 1 ? C + 1 : C, Y > 0 ? C - NX : C, Y < NY - 1 ? C + NX : C };
			int32 Best = C;
			for (int32 N : Next) if (Steps[N] < Steps[Best]) Best = N;
			if (Best == C) break;
			C = Best;
			Out.Add(CellCentre(C));
		}
		if (Out.Num()) Out.Last() = To;
	}

	// --- the air strike ---

	bool FSim::CallStrike(FVector2D Where, float Yaw)
	{
		if (Strikes <= 0 || Strike.Left > 0) return false;
		--Strikes;
		Strike = { Where, Yaw, 3.f, 5 };
		return true;
	}

	void FSim::RunStrike()
	{
		if (Strike.Left <= 0 || (Strike.Timer -= Dt) > 0) return;
		const FVector2D At = Strike.Where + Dir(Strike.Yaw) * ((3 - Strike.Left) * 4.f);
		Strike.Timer = 0.18f;
		--Strike.Left;
		for (FZombie& Z : Zombies)
		{
			const float D = FVector2D::Distance(Z.Pos, At);
			if (Z.State != EZState::Dead && D < 5.5f) Hurt(Z, Tune.Blast * (1 - D / 7), -1);
		}
		for (FSoldier& S : Soldiers)
		{
			const float D = FVector2D::Distance(S.Pos, At);
			if (S.bAlive && D < 5 && Clear(At, S.Pos, 2)) HurtSoldier(S, 110 * (1 - D / 6));
		}
		Events.Add({ EEvent::Boom, FVector(At.X, At.Y, 0), FVector::ZeroVector });
	}

	void FSim::Horde(int32 Count)
	{
		ToSpawn = 0;
		for (int32 I = 0; I < Count; ++I)
		{
			Spawn();
			Zombies.Last().Pos = FVector2D(Random.FRandRange(8.f, 24.f), Random.FRandRange(-6.f, 6.f));
		}
	}

	// --- waves ---

	void FSim::RunWaves()
	{
		if (Phase == EPhase::Won || Phase == EPhase::Lost) return;
		if (!SoldiersAlive()) { Phase = EPhase::Lost; return; }
		const int32 Last = Phase == EPhase::HoldFirst ? LastWaveFirst : LastWaveSecond;
		if (!ToSpawn && !Alive() && Phase != EPhase::ReadyToPush)
		{
			if (Wave >= Last) { Phase = Phase == EPhase::HoldFirst ? EPhase::ReadyToPush : EPhase::Won; return; }
			if (!bResting) { bResting = true; NextTime = FMath::Max(NextTime, Time + (Wave ? 8.f : 5.f)); }   // a breather
			if (Time < NextTime) return;
			bResting = false;
			++Wave;
			if (Wave % 2 == 0) ++Strikes;
			ToSpawn = FMath::RoundToInt((Tune.Base + Tune.PerWave * Wave) * (Phase == EPhase::HoldFirst ? 1.f : 1.25f) * Tune.Count);
			Events.Add({ EEvent::Wave, FVector::ZeroVector, FVector::ZeroVector, Wave });
			for (FSoldier& S : Soldiers)
				if (S.bAlive) { S.Reserve = 180; }
		}
		if (ToSpawn && Time >= NextTime && Alive() < 45)
		{
			NextTime = Time + FMath::Max(0.2f, 1.0f - Wave * 0.13f);
			--ToSpawn;
			Spawn();
		}
	}

	void FSim::Spawn()
	{
		// the far side of each barrier, and the ends of the cross streets
		TArray<FVector2D> Ends = { { -29, 0 }, { 0, -30 }, { 0, 30 } };
		if (Phase == EPhase::HoldFirst) Ends.Add({ 33, 0 });
		else Ends.Append({ { 88, 0 }, { SecondCross, -30 }, { SecondCross, 30 } });
		const FVector2D End = Ends[Random.RandRange(0, Ends.Num() - 1)];
		const bool bAlongY = FMath::Abs(End.Y) > 1;
		FZombie Z;
		Z.Id = NextId++;
		Z.Pos = End + (bAlongY ? FVector2D(Random.FRandRange(-5, 5), 0) : FVector2D(0, Random.FRandRange(-5, 5)));
		Z.bRunner = Random.FRand() < FMath::Min(0.45f, Tune.Runners * Wave);
		Z.Health = Wave < 3 ? 135.f : Tune.Health;   // the first two waves go down easier
		Z.Speed = Z.bRunner ? Random.FRandRange(2.6f, 3.3f) : Random.FRandRange(0.9f, 1.4f);
		Z.Yaw = YawTo(-Z.Pos);
		Zombies.Add(Z);
	}

	bool FSim::PushOut()
	{
		if (Phase != EPhase::ReadyToPush) return false;
		// south barrier stays; the north one moves past the second intersection
		FBoxRec& North = Boxes[Barriers + 1];
		North.MinX = 82; North.MaxX = 83;
		bBoxesChanged = true;
		Phase = EPhase::HoldSecond;
		Points += 150;
		++Strikes;
		NextTime = Time + 20;
		bResting = true;
		FieldAge = 99;
		return true;
	}

	bool FSim::BuySoldier(FVector2D Where)
	{
		static const TCHAR* Names[] = { TEXT("Reed"), TEXT("Nowak"), TEXT("Imani"), TEXT("Park"), TEXT("Vale"), TEXT("Cole"), TEXT("Shaw"), TEXT("Ruiz") };
		if (Points < Tune.SoldierCost || !Walkable(Where) || SoldiersAlive() >= Tune.Squad) return false;
		Points -= Tune.SoldierCost;
		AddSoldier(Names[Soldiers.Num() % 8], Where, 0);
		return true;
	}

	bool FSim::BuySandbags(FVector2D Where, float Yaw)
	{
		if (Points < SandbagCost || !Walkable(Where)) return false;
		Points -= SandbagCost;
		const bool bAcross = FMath::Abs(FMath::Cos(FMath::DegreesToRadians(Yaw))) > 0.7f;  // facing north or south
		const float HX = bAcross ? 0.35f : 1.8f, HY = bAcross ? 1.8f : 0.35f;
		Boxes.Insert({ EBox::Sandbag, float(Where.X) - HX, float(Where.X) + HX, float(Where.Y) - HY, float(Where.Y) + HY, 1.1f }, Barriers);
		++Barriers;
		bBoxesChanged = true;
		FieldAge = 99;
		return true;
	}

	// --- shooting and dying ---

	void FSim::Reload(FSoldier& S)
	{
		if (S.Reload > 0 || S.Mag >= 30 || S.Reserve <= 0) return;
		S.Reload = 2.2f;
		Events.Add({ EEvent::Reload, FVector(S.Pos.X, S.Pos.Y, 1.4f), FVector::ZeroVector, S.Id, S.bPlayer });
	}

	void FSim::Hurt(FZombie& Z, float Amount, int32 By)
	{
		if (Z.State == EZState::Dead) return;
		Z.Health -= Amount;
		if (Z.Health > 0) { Z.Stun = FMath::Max(Z.Stun, 0.18f); return; }
		Z.State = EZState::Dead;
		Z.StateTime = 0;
		Points += Tune.PerKill;
		if (FSoldier* S = Find(By)) ++S->Kills;
		Events.Add({ EEvent::ZombieDeath, FVector(Z.Pos.X, Z.Pos.Y, 1), FVector::ZeroVector, Z.Id });
	}

	void FSim::HurtSoldier(FSoldier& S, float Amount)
	{
		S.Health -= Amount;
		S.SinceHurt = 0;
		Events.Add({ EEvent::Bite, FVector(S.Pos.X, S.Pos.Y, 1.5f), FVector::ZeroVector, S.Id, S.bPlayer });
		if (S.Health > 0) return;
		S.bAlive = false;
		S.Health = 0;
		if (Controlled == S.Id) { S.bPlayer = false; Controlled = -1; }
		Events.Add({ EEvent::SoldierDeath, FVector(S.Pos.X, S.Pos.Y, 1), FVector::ZeroVector, S.Id });
	}

	void FSim::Fire(FSoldier& S)
	{
		if (S.Cooldown > 0 || S.Reload > 0) return;
		if (S.Mag <= 0) { Reload(S); return; }
		--S.Mag;
		S.Cooldown = S.bPlayer ? 0.11f : 0.8f;
		const float Spread = S.bPlayer ? (Input.bAim ? 0.15f : 0.7f) : 2.6f;
		const float Yaw = S.Yaw + Random.FRandRange(-Spread, Spread), Pitch = S.Pitch + Random.FRandRange(-Spread, Spread);
		const FVector From(S.Pos.X, S.Pos.Y, 1.6f);
		const FVector Ray = FRotator(Pitch, Yaw, 0).Vector();
		float Best = RifleRange;
		for (const FBoxRec& B : Boxes)
		{
			const FBox Solid(FVector(B.MinX, B.MinY, 0), FVector(B.MaxX, B.MaxY, B.Height));
			FVector Hit, Normal; float T;
			if (FMath::LineExtentBoxIntersection(Solid, From, From + Ray * Best, FVector::ZeroVector, Hit, Normal, T)) Best *= T;
		}
		if (Ray.Z < -1e-3f) Best = FMath::Min(Best, float(From.Z / -Ray.Z));
		FZombie* Struck = nullptr;
		bool bHead = false;
		for (FZombie& Z : Zombies)
		{
			if (Z.State == EZState::Dead) continue;
			// closest point of the ray to the zombie's upright axis
			const FVector2D Flat(Ray.X, Ray.Y);
			const double Len2 = Flat.SizeSquared();
			const double T = FVector2D::DotProduct(Z.Pos - S.Pos, Flat) / Len2;
			if (T <= 0 || T >= Best) continue;
			if (FVector2D::Distance(S.Pos + Flat * T, Z.Pos) > 0.3f) continue;
			const double Height = From.Z + Ray.Z * T;
			if (Height < 0 || Height > 1.85) continue;
			Best = T; Struck = &Z; bHead = Height >= 1.5;
		}
		Events.Add({ EEvent::Shot, From, From + Ray * Best, S.Id, S.bPlayer });
		if (Struck) Hurt(*Struck, bHead ? 150 : 45, S.Id);
	}

	void FSim::MeleeBlow(FSoldier& S)
	{
		if (S.Melee > 0) return;
		S.Melee = 0.8f;
		for (FZombie& Z : Zombies)
		{
			const FVector2D D = Z.Pos - S.Pos;
			if (Z.State == EZState::Dead || D.Size() > 2 || FVector2D::DotProduct(D.GetSafeNormal(), Dir(S.Yaw)) < 0.6f) continue;
			Z.Stun = 0.6f;
			Z.State = EZState::Walk;
			Z.Pos += Dir(S.Yaw) * 0.6f;
			PushFromBoxes(Z.Pos, BodyRadius, true);
			Hurt(Z, 70, S.Id);
		}
		Events.Add({ EEvent::Melee, FVector(S.Pos.X, S.Pos.Y, 1.4f), FVector::ZeroVector, S.Id, S.bPlayer });
	}

	// --- each tick ---

	void FSim::StepSoldier(FSoldier& S)
	{
		S.Cooldown -= Dt; S.Melee -= Dt; S.SinceHurt += Dt;
		const FVector2D Was = S.Pos;
		if (S.Reload > 0 && (S.Reload -= Dt) <= 0)
		{
			const int32 Take = FMath::Min(30 - S.Mag, S.Reserve);
			S.Mag += Take; S.Reserve -= Take;
		}
		if (S.SinceHurt > 5 && S.Health < 100) S.Health = FMath::Min(100.f, S.Health + 6 * Dt);

		if (S.bPlayer)
		{
			S.Yaw = Input.Yaw; S.Pitch = Input.Pitch;
			if (!Input.Move.IsNearlyZero())
			{
				const float Speed = Input.bAim ? 1.3f : Input.bRun ? 4.2f : 2.2f;
				const FVector2D Way = Dir(S.Yaw) * Input.Move.X + Dir(S.Yaw + 90) * Input.Move.Y;
				Walk(S.Pos, S.Pos + Way.GetSafeNormal(), Speed);
			}
			if (Input.bFire) Fire(S);
			S.bMoving = FVector2D::DistSquared(Was, S.Pos) > 1e-5;
			return;
		}

		const bool bArrived = FVector2D::Distance(S.Pos, S.Post) < 0.3f;
		if (!bArrived)
		{
			if (S.PathFor != S.Post) { S.PathFor = S.Post; FindPath(S.Pos, S.Post, S.Path); }
			while (S.Path.Num() && FVector2D::Distance(S.Pos, S.Path[0]) < 0.45f) S.Path.RemoveAt(0);
			Walk(S.Pos, S.Path.Num() ? S.Path[0] : S.Post, 2.8f);
		}
		S.bMoving = FVector2D::DistSquared(Was, S.Pos) > 1e-5;
		FZombie* Near = nullptr;
		double NearD = 26;
		for (FZombie& Z : Zombies)
		{
			if (Z.State == EZState::Dead) continue;
			const double D = FVector2D::Distance(S.Pos, Z.Pos) - (Z.Id == S.Target ? 3 : 0);
			if (D < NearD && Clear(S.Pos, Z.Pos, 1.4f)) { NearD = D; Near = &Z; }
		}
		if (!Near)
		{
			S.Target = -1;
			S.Pitch = 0;
			if (bArrived) S.Yaw = S.PostYaw;
			else S.Yaw = YawTo(S.Post - S.Pos);
			if (S.Mag <= 8) Reload(S);
			return;
		}
		if (S.Target != Near->Id) { S.Target = Near->Id; S.AimDelay = Random.FRandRange(0.3f, 0.6f); }
		const FVector2D To = Near->Pos - S.Pos;
		S.Yaw = YawTo(To);
		S.Pitch = FMath::RadiansToDegrees(FMath::Atan2(1.3f - 1.6f, float(To.Size())));
		// holds fire when a friend is in the way
		for (const FSoldier& F : Soldiers)
		{
			if (&F == &S || !F.bAlive) continue;
			const double Along = FVector2D::DotProduct(F.Pos - S.Pos, Dir(S.Yaw));
			if (Along > 0 && Along < To.Size() && FMath::PointDistToSegment(FVector(F.Pos.X, F.Pos.Y, 0), FVector(S.Pos.X, S.Pos.Y, 0), FVector(Near->Pos.X, Near->Pos.Y, 0)) < 0.5f) return;
		}
		if ((S.AimDelay -= Dt) <= 0) Fire(S);
	}

	void FSim::StepZombie(FZombie& Z)
	{
		Z.StateTime += Dt;
		if (Z.State == EZState::Dead) return;
		Z.Cooldown -= Dt;
		if (Z.Stun > 0) { Z.Stun -= Dt; return; }
		FSoldier* Prey = nullptr;
		double D = 1e9;
		for (FSoldier& S : Soldiers)
			if (S.bAlive && FVector2D::Distance(Z.Pos, S.Pos) < D) { D = FVector2D::Distance(Z.Pos, S.Pos); Prey = &S; }
		if (!Prey) return;

		if (Z.State == EZState::Lunge)
		{
			// a committed dive: it goes where it was aimed, so stepping aside works
			if (Z.StateTime < 0.55f) Walk(Z.Pos, Z.Pos + Dir(Z.Yaw), 3.6f, true);
			if (!Z.bBit && D < 1.1f && Clear(Z.Pos, Prey->Pos, 1.2f)) { Z.bBit = true; HurtSoldier(*Prey, Tune.Bite * 1.5f); }
			if (Z.StateTime > 1.1f) { Z.State = EZState::Walk; Z.StateTime = 0; Z.Cooldown = 1.5f; }
			return;
		}
		const bool bOpen = Clear(Z.Pos, Prey->Pos, 1.2f);
		const float Reach = Clear(Z.Pos, Prey->Pos, 0.9f) ? 1.15f : 1.8f;
		if (D < Reach && bOpen)
		{
			Z.Yaw = YawTo(Prey->Pos - Z.Pos);
			if (Z.State != EZState::Attack) { Z.State = EZState::Attack; Z.StateTime = 0; Z.bBit = false; }
			if (!Z.bBit && Z.StateTime > 0.45f) { Z.bBit = true; HurtSoldier(*Prey, Reach > 1.2f ? Tune.Bite * 0.35f : Tune.Bite); }
			if (Z.StateTime > 1.3f) { Z.StateTime = 0; Z.bBit = false; }
			return;
		}
		if (Z.State == EZState::Attack) { Z.State = EZState::Walk; Z.StateTime = 0; }
		if (D < 3.2f && D > 1.4f && Z.Cooldown <= 0 && Clear(Z.Pos, Prey->Pos, 0.9f))
		{
			Z.State = EZState::Lunge; Z.StateTime = 0; Z.bBit = false;
			Z.Yaw = YawTo(Prey->Pos - Z.Pos);
			return;
		}
		// one that has hardly moved in two seconds steps off sideways and tries again
		if ((Z.MarkTime += Dt) > 2)
		{
			if (FVector2D::Distance(Z.Pos, Z.Mark) < 0.4f) { Z.Detour = 0.9f; Z.Yaw = Random.FRandRange(-180.f, 180.f); }
			Z.Mark = Z.Pos; Z.MarkTime = 0;
		}
		if (Z.Detour > 0) { Z.Detour -= Dt; Walk(Z.Pos, Z.Pos + Dir(Z.Yaw), Z.Speed, true); return; }
		FVector2D Goal = Prey->Pos;
		// straight at them only when the whole width of a body has a clear way
		const FVector2D Wide = (Prey->Pos - Z.Pos).GetSafeNormal().GetRotated(90) * BodyRadius;
		const bool bStraight = D < 10 && Clear(Z.Pos + Wide, Prey->Pos + Wide, 0.5f) && Clear(Z.Pos - Wide, Prey->Pos - Wide, 0.5f);
		if (!bStraight && !Downhill(Z.Pos, Goal)) return;
		Z.Yaw = YawTo(Goal - Z.Pos);
		Walk(Z.Pos, Goal, Z.Speed, true);
	}

	void FSim::Separate()
	{
		auto Apart = [](FVector2D& A, FVector2D& B, float WeightA, float WeightB)
		{
			const FVector2D D = B - A;
			const double D2 = D.SizeSquared();
			if (D2 >= 0.49 || D2 < 1e-8 || WeightA + WeightB <= 0) return;
			const double L = FMath::Sqrt(D2);
			const FVector2D Push = D / L * (0.7 - L);
			A -= Push * (WeightA / (WeightA + WeightB));
			B += Push * (WeightB / (WeightA + WeightB));
		};
		for (int32 I = 0; I < Zombies.Num(); ++I)
		{
			if (Zombies[I].State == EZState::Dead) continue;
			for (int32 J = I + 1; J < Zombies.Num(); ++J)
				if (Zombies[J].State != EZState::Dead) Apart(Zombies[I].Pos, Zombies[J].Pos, 1, 1);
			for (FSoldier& S : Soldiers)
				if (S.bAlive) Apart(Zombies[I].Pos, S.Pos, 1, S.bPlayer ? 0 : 0.25f);
			PushFromBoxes(Zombies[I].Pos, BodyRadius, true);
		}
		for (FSoldier& S : Soldiers)
			if (S.bAlive) PushFromBoxes(S.Pos, BodyRadius);
	}

	void FSim::Step()
	{
		Time += Dt;
		if ((FieldAge += Dt) > 0.33f) { BuildField(); FieldAge = 0; }
		for (FSoldier& S : Soldiers)
			if (S.bAlive) StepSoldier(S);
		for (FZombie& Z : Zombies) StepZombie(Z);
		Separate();
		RunStrike();
		// only a few of them are heard at any moment
		if ((GroanTime -= Dt) <= 0 && Alive())
		{
			GroanTime = Random.FRandRange(1.5f, 4.f);
			const FZombie& Z = Zombies[Random.RandRange(0, Zombies.Num() - 1)];
			if (Z.State != EZState::Dead && Z.Id % 4 != 0)
				Events.Add({ EEvent::ZombieGroan, FVector(Z.Pos.X, Z.Pos.Y, 1.6f), FVector::ZeroVector, Z.Id });
		}
		// old bodies are cleared away
		int32 Dead = 0;
		for (const FZombie& Z : Zombies) Dead += Z.State == EZState::Dead;
		for (int32 I = 0; Dead > 30 && I < Zombies.Num(); ++I)
			if (Zombies[I].State == EZState::Dead) { Zombies.RemoveAt(I--); --Dead; }
		RunWaves();
	}
}
