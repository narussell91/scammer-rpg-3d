extends SceneTree
## M04-QA mechanism probe for the status-panel anomaly. Instantiates the
## production StatusPanel (unmodified) in isolation, binds a fresh GameState,
## and logs the label width / label minimum height / panel height on the bind
## frame and the frames after it. Then it calls the panel's own refresh() once
## and logs again. Read-only; valid headless (UI layout runs without a GPU).
##   godot --headless --path . -s res://tests/visual/ui/status_panel_mechanism.gd -- --out=/abs/mechanism.json

var log_rows: Array = []
var panel: PanelContainer
var label: Label
var sp: StatusPanel


func _initialize() -> void:
	_run.call_deferred()


func _row(tag: String) -> void:
	var r := {
		"tag": tag, "frame": Engine.get_process_frames(),
		"label_width": label.size.x, "label_min_height": label.get_minimum_size().y,
		"label_y_in_panel": label.position.y,
		"panel_height": panel.size.y, "panel_min_height": panel.get_combined_minimum_size().y,
	}
	log_rows.append(r)
	print("[mechanism] %-28s frame=%d label_w=%.0f label_min_h=%.0f panel_h=%.0f panel_min_h=%.0f" % [tag, r.frame, r.label_width, r.label_min_height, r.panel_height, r.panel_min_height])


func _run() -> void:
	sp = StatusPanel.new()
	root.add_child(sp)
	panel = sp.get_node(^"Root/Status")
	label = panel.get_node(^"Text")
	_row("after _ready, before bind")
	var content := GameContent.load_from()
	var state := GameState.new(content)
	sp.bind(content, state)
	_row("immediately after bind")
	for i in 3:
		await process_frame
		_row("bind + %d frame(s)" % (i + 1))
	sp.refresh()
	_row("immediately after refresh()")
	for i in 2:
		await process_frame
		_row("refresh + %d frame(s)" % (i + 1))
	# Assertion: one frame after bind (before any explicit refresh) the panel
	# must already equal its minimum height, i.e. no stale 1-px-wrap height.
	var after_bind: Dictionary = log_rows[2]
	var ok: bool = absf(after_bind.panel_height - after_bind.panel_min_height) <= 1.0 and after_bind.panel_height < 600.0
	var doc := {
		"status": "PASS" if ok else "FAIL",
		"assertion": "panel height == minimum height one frame after bind, without refresh()",
		"tool": "tests/visual/ui/status_panel_mechanism.gd",
		"engine": Engine.get_version_info().string,
		"display": DisplayServer.get_name(),
		"rows": log_rows,
	}
	var out := "user://m04_qa/status_panel_mechanism.json"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out = a.substr(6)
	DirAccess.make_dir_recursive_absolute(out.get_base_dir())
	var f := FileAccess.open(out, FileAccess.WRITE)
	f.store_string(JSON.stringify(doc, "  "))
	f.close()
	print("[mechanism] %s" % doc.status)
	quit(0 if ok else 1)
