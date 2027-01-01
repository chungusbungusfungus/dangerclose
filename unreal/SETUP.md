# Unreal setup (Baton U0, finished 2026-12-31)

## The machine
- OMEN laptop 17-ck1xxx, i7-12700H, 32 GB RAM, RTX 3070 Ti Laptop. Git LFS 3.8.1.
- Unreal Engine 5.9.0 in `D:\Unreal\UE_5.9`. Epic installed it under `C:\Users\natha\Epic Games\UE_5.9`; it was
  moved and a junction left there. An engine update may need the junction checked.
- Visual Studio Community 2026 in `D:\VisualStudio\2026`, MSVC 14.50, Windows SDK 10.0.26100 (on C:).
- Derived data cache: user variable `UE-LocalDataCachePath` = `D:\Unreal\DDC`. Programs that were already open when it
  was set (Epic Games Launcher) need a restart to see it.

## Driving the editor from a chat
- Build: `powershell -ExecutionPolicy Bypass -File unreal/Tools/build.ps1` (tried).
- Script and screenshot: `powershell -ExecutionPolicy Bypass -File unreal/Tools/screenshot.ps1` (tried; writes
  `unreal/Saved/Proof/start.png`, copy of the first one in `unreal/Proof/U0.png`). It passes `-ExecCmds="py ..."` so
  the editor stays open until the script quits it.
- Unreal MCP (Experimental): the editor started its server by itself on `http://127.0.0.1:8000/mcp`. It has no
  authentication. Not connected to a chat yet; the All Toolsets plugin is not enabled.
  https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor

## Not checked
- `stat unit` / `stat fps` numbers, play in editor, packaging a standalone game.
