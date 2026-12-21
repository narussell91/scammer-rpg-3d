extends SceneTree
## Checks a delivery without opening the game. Exit code 1 on any error.
##   godot --headless --path . -s res://systems/les_pipeline/validate_block.gd -- \
##     --manifest=res://path/manifest.json [--overrides=...] [--json=/abs/report.json]
## The manifest may be outside the project: use an absolute path.


func _initialize() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var parts := a.trim_prefix("--").split("=", true, 1)
		args[parts[0]] = parts[1] if parts.size() > 1 else ""
	if not args.has("manifest"):
		printerr("usage: -- --manifest=<path> [--overrides=<path>] [--json=<path>]")
		quit(2)
		return
	var loader := LesBlockLoader.new()
	loader.load_on_ready = false
	loader.manifest_path = args["manifest"]
	loader.overrides_path = args.get("overrides", "")
	root.add_child(loader)
	loader.load_block()
	for entry in loader.diagnostics.entries:
		print(LesDiagnostics.format(entry))
	var rows := {}
	for id: String in loader.report:
		var r: Dictionary = loader.report[id]
		var s: Dictionary = r["stats"]
		rows[id] = {"status": r["status"], "path": r["path"], "storefronts": r["storefronts"]}
		for key in ["triangles", "surfaces", "mesh_instances", "texture_bytes"]:
			if s.has(key):
				rows[id][key] = s[key]
		print("[LES] %s %s %s" % [id, r["status"], "%d tris, %d surfaces, %.2f MB texture" % [s["triangles"], s["surfaces"], s["texture_bytes"] / 1048576.0] if s.has("triangles") else ""])
	var errors := loader.diagnostics.count(LesDiagnostics.ERROR)
	var warnings := loader.diagnostics.count(LesDiagnostics.WARNING)
	print("[LES] %s: %d buildings, %d errors, %d warnings" % ["FAIL" if errors else "PASS", rows.size(), errors, warnings])
	print("[LES] Automated checks do not judge appearance. Likeness, signage and style need a visual review.")
	if args.has("json"):
		var f := FileAccess.open(args["json"], FileAccess.WRITE)
		f.store_string(JSON.stringify({"manifest": args["manifest"], "errors": errors, "warnings": warnings, "buildings": rows, "diagnostics": loader.diagnostics.entries, "needs_visual_review": true}, "  ") + "\n")
	loader.free()
	quit(1 if errors else 0)
