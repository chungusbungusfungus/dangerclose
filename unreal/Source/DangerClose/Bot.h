// Computer players for testing: they play through the same inputs and orders a person has.
#pragma once
#include "Sim.h"

namespace DC
{
	/** Idle touches nothing but the barriers; Commander buys and calls strikes from above; Player also fights as a soldier. */
	enum class ESkill : uint8 { Idle, Commander, Player };

	struct FBot
	{
		ESkill Skill;
		FRandomStream Random;
		int32 Target = -1;
		float React = 0, Think = 0;
		FBot(ESkill InSkill, int32 Seed) : Skill(InSkill), Random(Seed + 999) {}
		void Step(FSim& Game);   // call once before each FSim::Step
	private:
		void Command(FSim& Game);
		void Fight(FSim& Game);
	};
}
