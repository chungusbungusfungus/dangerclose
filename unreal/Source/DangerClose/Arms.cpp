#include "Arms.h"
#include "Components/PoseableMeshComponent.h"

namespace
{
	FName Bone(const TCHAR* Side, const TCHAR* Part) { return FName(*FString::Printf(TEXT("mixamorig_%s%s"), Side, Part)); }
	FVector At(UPoseableMeshComponent* Man, FName Name) { return Man->GetBoneLocationByName(Name, EBoneSpaces::WorldSpace); }
	void Turn(UPoseableMeshComponent* Man, FName Name, const FQuat& By)
	{
		const FQuat Now = Man->GetBoneRotationByName(Name, EBoneSpaces::WorldSpace).Quaternion();
		Man->SetBoneRotationByName(Name, (By * Now).Rotator(), EBoneSpaces::WorldSpace);
		Man->RefreshBoneTransforms();
	}
}

void DCArms::Reach(UPoseableMeshComponent* Man, const TCHAR* Side, FVector Wrist, FVector Fingers, FVector Across, FVector Pole)
{
	const FName Upper = Bone(Side, TEXT("Arm")), Lower = Bone(Side, TEXT("ForeArm")), Hand = Bone(Side, TEXT("Hand"));
	const FVector Shoulder = At(Man, Upper);
	FVector Elbow = At(Man, Lower);
	const double A = FVector::Dist(Shoulder, Elbow), B = FVector::Dist(Elbow, At(Man, Hand));
	const FVector Way = (Wrist - Shoulder).GetSafeNormal();
	const double D = FMath::Clamp(FVector::Dist(Shoulder, Wrist), FMath::Abs(A - B) + 0.1, A + B - 0.1);
	const FVector Out = FVector::VectorPlaneProject(Pole - Shoulder, Way).GetSafeNormal();
	const double Cos = FMath::Clamp((A * A + D * D - B * B) / (2 * A * D), -1.0, 1.0);
	const FVector Bend = Shoulder + Way * (A * Cos) + Out * (A * FMath::Sqrt(1 - Cos * Cos));
	Turn(Man, Upper, FQuat::FindBetweenVectors(Elbow - Shoulder, Bend - Shoulder));
	Elbow = At(Man, Lower);
	Turn(Man, Lower, FQuat::FindBetweenVectors(At(Man, Hand) - Elbow, Shoulder + Way * D - Elbow));

	// the hand, and half of its twist taken up by the forearm so the wrist does not wring
	const FQuat Want = FRotationMatrix::MakeFromXY(Fingers.GetSafeNormal(), Across.GetSafeNormal()).ToQuat();
	auto Needed = [&]()
	{
		const FVector Wrist0 = At(Man, Hand);
		const FQuat Have = FRotationMatrix::MakeFromXY((At(Man, Bone(Side, TEXT("HandMiddle1"))) - Wrist0).GetSafeNormal(),
			(At(Man, Bone(Side, TEXT("HandIndex1"))) - At(Man, Bone(Side, TEXT("HandPinky1")))).GetSafeNormal()).ToQuat();
		return Want * Have.Inverse();
	};
	FQuat Swing, Twist;
	Needed().ToSwingTwist((At(Man, Hand) - At(Man, Lower)).GetSafeNormal(), Swing, Twist);
	Turn(Man, Lower, FQuat::Slerp(FQuat::Identity, Twist, 0.5f));
	Turn(Man, Hand, Needed());
}

float DCArms::MagazineOut(float Done)
{
	return Done < 0 ? 0.f : FMath::SmoothStep(0.16f, 0.34f, Done) - FMath::SmoothStep(0.42f, 0.62f, Done);
}

FVector DCArms::MagazineShift(UPoseableMeshComponent* Man, const FTransform& Gun, float Done)
{
	if (Done < 0.18f || Done > 0.64f) return FVector::ZeroVector;
	return Gun.InverseTransformPosition(At(Man, Bone(TEXT("Left"), TEXT("Hand")))) - FVector(3, -6, -15);
}

void DCArms::Hold(UPoseableMeshComponent* Man, const FTransform& Gun, const FQuat& Aim, float Done)
{
	auto Point = [&Gun](float X, float Y, float Z) { return Gun.TransformPosition(FVector(X, Y, Z)); };
	auto Dir = [&Gun](float X, float Y, float Z) { return Gun.TransformVectorNoScale(FVector(X, Y, Z)); };
	// right: round the pistol grip, which does not leave it
	Reach(Man, TEXT("Right"), Point(-10.5f, 3.5f, -1.5f), Dir(0.9f, -0.3f, -0.25f), Dir(0.1f, 0, 1),
		At(Man, Bone(TEXT("Right"), TEXT("Arm"))) + Aim.RotateVector(FVector(-2, 10, -50)));

	// left: under the handguard, and away to the magazine, the pouch and the bolt in a reload
	FVector Wrist = Point(21, -6.5f, 2), Fingers = Dir(0.45f, 0.8f, 0.4f), Across = Dir(1, -0.35f, 0);
	if (Done >= 0)
	{
		auto Step = [Done](float From, float To) { return FMath::SmoothStep(From, To, Done); };
		const float ToMagazine = Step(0.06f, 0.18f) - Step(0.64f, 0.74f);
		const float ToBolt = Step(0.68f, 0.75f) - Step(0.84f, 0.94f);
		Wrist = FMath::Lerp(Wrist, Point(3, -6, -15), ToMagazine);
		Fingers = FMath::Lerp(Fingers, Dir(0.7f, 0.65f, 0.1f), ToMagazine);
		const FVector Pouch = At(Man, Bone(TEXT("Right"), TEXT("Arm"))) + Aim.RotateVector(FVector(14, -22, -42));
		Wrist = FMath::Lerp(Wrist, Pouch, MagazineOut(Done));
		const float Pull = 6 * FMath::Max(0.f, 1 - FMath::Abs(Done - 0.78f) / 0.05f);
		Wrist = FMath::Lerp(Wrist, Point(-10 - Pull, -8, 8), ToBolt);
		Fingers = FMath::Lerp(Fingers, Dir(0.3f, 0.9f, 0.3f), ToBolt);
	}
	Reach(Man, TEXT("Left"), Wrist, Fingers, Across,
		At(Man, Bone(TEXT("Left"), TEXT("Arm"))) + Aim.RotateVector(FVector(0, -25, -40)));

	// chin up off his chest, so he looks along the sights and not at his boots (less while he watches a reload)
	const float Down = Done < 0 ? 0.f : FMath::SmoothStep(0.f, 0.14f, Done) - FMath::SmoothStep(0.84f, 1.f, Done);
	Turn(Man, Bone(TEXT(""), TEXT("Neck")), FQuat(Aim.GetRightVector(), FMath::DegreesToRadians(-20.f + 12.f * Down)));
}
