# Scammer RPG II — engineering instructions

Read `docs/ENGINEERING_CONTRACT.json` before editing. It is the shared contract for both agents. The owner is Nate. This is a new Godot project, not an RPG Maker plugin or conversion of engine code.

## Rules
- Use Godot 4.8 as installed, GDScript, Compatibility renderer; verify actual binary version and project settings. No engine modifications, new paid dependencies or renderer changes without approval.
- Work only on your assigned branch and paths. Do not merge, force push, or overwrite another agent's files. Report conflicts and proposed interface changes before implementing them.
- World units are meters; Y up, +X east, -Z north. Geometry comes from documented geographic sources; no made-up footprints presented as accurate.
- Prefer small composable scenes, typed scripts and signals; no speculative systems. Do not add combat, pedestrians, procedural filler, quests or wardrobe UI in milestone 1.
- Use GLB for authored meshes, retain source files separately, record texture/geometry provenance. Do not commit `.godot/`, credentials, or unrelated Luke's operational data. No unlicensed game assets.
- Run actual Godot import and headless checks, then interactive playtest when possible. A screenshot or static test alone is not proof of playable behavior. Record commands, outputs and limitations.
- Commit focused changes; push only your branch if authorized. Deliver commit SHA, changed paths, run instructions, test evidence, screenshots, known flaws and assumptions. Do not claim visual approval.
