#include "Ragdoll.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/StrongObjectPtr.h"

UPhysicsAsset* DCRagdoll(USkeletalMesh* Body)
{
	static TMap<FName, TStrongObjectPtr<UPhysicsAsset>> Made;
	if (const TStrongObjectPtr<UPhysicsAsset>* Found = Made.Find(Body->GetFName())) return Found->Get();

	const FReferenceSkeleton& Bones = Body->GetRefSkeleton();
	TArray<FTransform> Pose = Bones.GetRefBonePose();   // each from the model's own space
	for (int32 I = 1; I < Pose.Num(); ++I) Pose[I] *= Pose[Bones.GetParentIndex(I)];

	UPhysicsAsset* Asset = NewObject<UPhysicsAsset>();
	// bone, the bone its shape runs to, thickness (cm), how far the joint to its parent bends (degrees)
	struct FPart { const TCHAR* Bone; const TCHAR* To; float Radius, Bend; };
	static const FPart Parts[] = {
		{ TEXT("Hips"), TEXT("Spine1"), 13, 0 }, { TEXT("Spine1"), TEXT("Spine2"), 13, 10 }, { TEXT("Spine2"), TEXT("Neck"), 13, 10 },
		{ TEXT("Head"), TEXT("HeadTop_End"), 10, 25 },
		{ TEXT("LeftArm"), TEXT("LeftForeArm"), 6, 100 }, { TEXT("LeftForeArm"), TEXT("LeftHand"), 5, 130 },
		{ TEXT("RightArm"), TEXT("RightForeArm"), 6, 100 }, { TEXT("RightForeArm"), TEXT("RightHand"), 5, 130 },
		{ TEXT("LeftUpLeg"), TEXT("LeftLeg"), 9, 45 }, { TEXT("LeftLeg"), TEXT("LeftFoot"), 7, 55 },
		{ TEXT("RightUpLeg"), TEXT("RightLeg"), 9, 45 }, { TEXT("RightLeg"), TEXT("RightFoot"), 7, 55 },
	};
	auto Index = [&Bones](const TCHAR* Name) { return Bones.FindBoneIndex(FName(*(FString(TEXT("mixamorig_")) + Name))); };
	TArray<int32> Done;
	for (const FPart& Part : Parts)
	{
		const int32 Bone = Index(Part.Bone), To = Index(Part.To);
		if (Bone == INDEX_NONE) continue;
		const FVector End = To != INDEX_NONE ? Pose[Bone].InverseTransformPosition(Pose[To].GetLocation())
			: Pose[Bone].InverseTransformVector(FVector(0, 0, 18));
		USkeletalBodySetup* Setup = NewObject<USkeletalBodySetup>(Asset);
		Setup->BoneName = Bones.GetBoneName(Bone);
		// the model may be scaled, so sizes are brought into the bone's own units
		const float Unit = 1.f / Pose[Bone].GetScale3D().X;
		FKSphylElem Capsule(Part.Radius * Unit, FMath::Max(1.f, float(End.Size()) - Part.Radius * Unit));
		Capsule.Center = End / 2;
		Capsule.Rotation = FRotationMatrix::MakeFromZ(End).Rotator();
		Setup->AggGeom.SphylElems.Add(Capsule);
		Asset->SkeletalBodySetups.Add(Setup);

		int32 Up = Bones.GetParentIndex(Bone);
		while (Up != INDEX_NONE && !Done.Contains(Up)) Up = Bones.GetParentIndex(Up);
		Done.Add(Bone);
		if (Up == INDEX_NONE) continue;
		UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(Asset);
		FConstraintInstance& J = Joint->DefaultInstance;
		J.ConstraintBone1 = Setup->BoneName;
		J.ConstraintBone2 = Bones.GetBoneName(Up);
		const FTransform Along(FRotationMatrix::MakeFromX(End).ToQuat());
		FTransform InParent = Along * Pose[Bone].GetRelativeTransform(Pose[Up]);
		InParent.SetScale3D(FVector::OneVector);
		J.SetRefFrame(EConstraintFrame::Frame1, Along);
		J.SetRefFrame(EConstraintFrame::Frame2, InParent);
		J.SetAngularSwing1Limit(ACM_Limited, Part.Bend);
		J.SetAngularSwing2Limit(ACM_Limited, Part.Bend);
		J.SetAngularTwistLimit(ACM_Limited, 25);
		J.SetDisableCollision(true);
		Asset->ConstraintSetup.Add(Joint);
	}
	Asset->UpdateBodySetupIndexMap();
	// a body's own parts never push each other apart
	for (int32 A = 0; A < Asset->SkeletalBodySetups.Num(); ++A)
		for (int32 B = A + 1; B < Asset->SkeletalBodySetups.Num(); ++B) Asset->DisableCollision(A, B);
	Asset->UpdateBoundsBodiesArray();
	Made.Add(Body->GetFName(), TStrongObjectPtr<UPhysicsAsset>(Asset));
	return Asset;
}
