// A whole-body ragdoll for a mixamo skeleton. The shapes that came with the models miss heads and arms.
#pragma once
#include "CoreMinimal.h"

class USkeletalMesh;
class UPhysicsAsset;

UPhysicsAsset* DCRagdoll(USkeletalMesh* Body);
