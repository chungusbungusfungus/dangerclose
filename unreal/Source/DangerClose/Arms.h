// Puts a soldier's two hands on the rifle: the gun is placed first, then the arms reach to it.
#pragma once
#include "CoreMinimal.h"

class UPoseableMeshComponent;

namespace DCArms
{
	/** Where a rifle's origin sits from the right shoulder, in the aiming frame (cm). The stock lands in the shoulder. */
	const FVector FromShoulder(32.5f, -5.f, -6.f);

	/** One arm, by two bones: the wrist to Wrist, knuckles along Fingers, thumb side along Across, elbow toward Pole. World space. */
	void Reach(UPoseableMeshComponent* Man, const TCHAR* Side, FVector Wrist, FVector Fingers, FVector Across, FVector Pole);

	/** Both hands onto the rifle whose world transform is Gun. Done is how far through a reload, below nought if not. */
	void Hold(UPoseableMeshComponent* Man, const FTransform& Gun, const FQuat& Aim, float Done);

	/** Where the magazine is from its place in the gun (gun space) while the left hand has it. Call after Hold. */
	FVector MagazineShift(UPoseableMeshComponent* Man, const FTransform& Gun, float Done);

	/** How far the magazine is out of the gun during a reload, 0 to 1. */
	float MagazineOut(float Done);
}
