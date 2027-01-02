// The art already in the project (street models, zombie, rifle), fitted onto the gray-box world at run time.
// Everything here is optional: a missing pack leaves plain shapes, and the game still plays.
#pragma once
#include "CoreMinimal.h"

class UStaticMesh;
class USkeletalMesh;

namespace DCArt
{
	void Scan();
	TArray<UStaticMesh*> Models(const FString& Folder);
	TArray<USkeletalMesh*> Skins(const FString& Folder);
	FBox Bounds(const TArray<UStaticMesh*>& Meshes);
	/** One model, its own origin at At. Returns the actors made. */
	void Place(UWorld* World, const TArray<UStaticMesh*>& Meshes, const FTransform& At, TArray<AActor*>& Out);
	/** One model, centred on At with its lowest point at At.Z. */
	void Stand(UWorld* World, const TArray<UStaticMesh*>& Meshes, const FVector& At, float Yaw, TArray<AActor*>& Out);
	void Dress(class UStaticMeshComponent* Part, UStaticMesh* Mesh);
}
