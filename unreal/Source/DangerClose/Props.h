// Vehicles and traffic lights built from plain shapes: our own, no outside models.
#pragma once
#include "CoreMinimal.h"

namespace DCProps
{
	enum class ECar { ArmyTruck, Wreck, Red, White, Police, Cab };

	/** 4.6 m long and 2 m wide, to fill a car's box in the battle; At is on the ground, Yaw points the bonnet. */
	AActor* Car(UWorld* World, ECar Kind, const FVector& At, float Yaw);
	/** A pole on a street corner with an arm reaching Reach cm along Y, and two signal heads on it. */
	AActor* Signal(UWorld* World, const FVector& At, float Reach);
}
