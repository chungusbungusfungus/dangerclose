# Unreal setup notes (Baton U0)

## The machine, checked 2026-12-31
- OMEN laptop 17-ck1xxx, i7-12700H, 32 GB RAM, RTX 3070 Ti Laptop.
- Free space: D: 278 GB, C: 262 GB.
- Git LFS 3.8.1 is installed.
- Unreal Engine: **not found** (no Epic install records, registry entry or engine folder).
- Visual Studio and Windows SDK: **not found**.

## Needed, each only after Nathan says yes
- Unreal Engine 5.9 through the Epic Games Launcher (Epic account and licence).
- Visual Studio 2026 with C++ game development tools and a Windows SDK (licence). Check the exact workload and SDK
  on Epic's "Setting Up Visual Studio" page before installing.

## Driving the editor from a chat (from the docs, none of it tried here)
- Unreal MCP (Experimental): enable the Unreal MCP and All Toolsets plugins. Server at
  `http://127.0.0.1:8000/mcp`, this machine only, no authentication. `ModelContextProtocol.GenerateClientConfig
  ClaudeCode` writes `.mcp.json`. No named screenshot tool is documented.
  https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor
- Python: `-ExecutePythonScript=<file>` runs a script in the full editor; `-run=pythonscript -script=<file>` runs
  headless and does not load a level by itself. `take_high_res_screenshot` needs the editor to tick before the file
  appears.
  https://dev.epicgames.com/documentation/unreal-engine/scripting-the-unreal-editor-using-python
- Command-line builds: not looked up yet.

## Left in U0
Create `unreal/DangerClose.uproject`, then prove it opens, builds and saves a screenshot without clicks.
