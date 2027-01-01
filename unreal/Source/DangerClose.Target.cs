using UnrealBuildTool;

public class DangerCloseTarget : TargetRules
{
	public DangerCloseTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("DangerClose");
	}
}
