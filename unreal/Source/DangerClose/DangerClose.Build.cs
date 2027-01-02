using UnrealBuildTool;

public class DangerClose : ModuleRules
{
	public DangerClose(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AssetRegistry", "Slate", "SlateCore", "AudioMixer" });
	}
}
