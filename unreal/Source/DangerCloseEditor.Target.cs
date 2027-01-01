using UnrealBuildTool;

public class DangerCloseEditorTarget : TargetRules
{
	public DangerCloseEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("DangerClose");
	}
}
