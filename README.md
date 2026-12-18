# Scammer RPG 3D

Open project.godot in Godot 4.8. The current branch starts on the M07 twelve-block district at Broome and Orchard. All active models are checked in. No Blender build or facade installer is needed for M07.

![Four Blender views of the M06 street geometry](docs/world/m06/streets.jpg)

## Run on a Mac

From the project root, use a separate save while comparing branches.

```sh
GODOT=/Applications/Godot.app/Contents/MacOS/Godot
"$GODOT" --headless --path "$PWD" --editor --import &&
"$GODOT" --path "$PWD" -- --new-game --save-path=user://m07_playtest.json
```

## Where to work

| Task | Source |
| --- | --- |
| Launch, HUD and game composition | game/main.tscn and game/main.gd |
| Quests, NPCs, dialogue and items | game/content/ |
| Movement and camera | player/ |
| Gameplay services | systems/ |
| Current world | world/m06/broome_orchard.tscn |
| Storefronts and building shells | world/m06/shops/ and world/m06/kit/ |
| Layout and asset production | [M07 guide](docs/world/m06/README.md) |
| Street and gameplay smoke test | tests/world/validate_m06.gd and tests/world/validate_m07.gd |
| Earlier surveyed environment | world/lower_east_side/ |
| Local review files | .local-review/ (ignored) |

Godot .import and .uid files are project metadata. Keep them with the corresponding assets. The editor cache under .godot/ is disposable. The M07 scene is generated. Make permanent layout changes in tools/art/m06/build.py before regenerating it.
