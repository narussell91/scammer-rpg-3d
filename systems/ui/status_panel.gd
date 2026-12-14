class_name StatusPanel
extends CanvasLayer
## Simple status view: active objective, inventory, cash, per-staff
## reputation and employment, plus short toasts for game feedback.
## Tab toggles between the full and compact view (handled by the director).
## Draft UI. Final reputation UI / in-game phone are later work.

const BASE_FONT_PX := 15
const TOAST_SECONDS := 4.0

var content: GameContent
var state: GameState
var expanded: bool = true

var _panel: PanelContainer
var _label: Label
var _toast_panel: PanelContainer
var _toast: Label
var _toast_left: float = 0.0
var _last_scale: float = -1.0
## Panel width in logical px (set by _layout) and a coalescing flag for _fit.
var _width: float = 0.0
var _fit_queued: bool = false
const MARGIN := 10.0


func _ready() -> void:
	layer = 15
	var root := Control.new()
	root.name = "Root"
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	_panel = PanelContainer.new()
	_panel.name = "Status"
	_panel.anchor_left = 1.0
	_panel.anchor_right = 1.0
	_panel.offset_right = -10
	_panel.offset_top = 10
	_panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.add_theme_stylebox_override(&"panel", _box(Color(0.05, 0.06, 0.08, 0.78)))
	root.add_child(_panel)
	_label = Label.new()
	_label.name = "Text"
	_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_panel.add_child(_label)
	# The autowrap label's minimum height depends on its width, which is only
	# known after the container sorts it (a frame after any text or font
	# change). A Control grows to its minimum but never shrinks by itself, so
	# re-fit the panel every time its minimum changes (M04-QA fix: the panel
	# otherwise kept a 1-px-wide wrap height, e.g. 4367 px at boot).
	_panel.minimum_size_changed.connect(_queue_fit)

	_toast_panel = PanelContainer.new()
	_toast_panel.name = "Toast"
	_toast_panel.anchor_left = 0.5
	_toast_panel.anchor_right = 0.5
	_toast_panel.offset_top = 110
	_toast_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_toast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast_panel.add_theme_stylebox_override(&"panel", _box(Color(0.1, 0.25, 0.12, 0.9)))
	_toast_panel.visible = false
	root.add_child(_toast_panel)
	_toast = Label.new()
	_toast_panel.add_child(_toast)

	get_viewport().size_changed.connect(_layout)
	_layout()


func bind(game_content: GameContent, game_state: GameState) -> void:
	content = game_content
	state = game_state
	state.quest_stage_changed.connect(refresh.unbind(3))
	state.cash_changed.connect(refresh.unbind(1))
	state.reputation_changed.connect(refresh.unbind(2))
	state.employment_changed.connect(refresh.unbind(2))
	state.state_replaced.connect(refresh)
	state.inventory.changed.connect(refresh.unbind(2))
	refresh()


func toggle() -> void:
	expanded = not expanded
	refresh()


func show_toast(text: String) -> void:
	_toast.text = text
	_toast_panel.visible = true
	_toast_left = TOAST_SECONDS
	_layout()


func _process(delta: float) -> void:
	# Window resizes (browser or desktop) change the physical scale; re-lay out.
	var sc := UiScale.physical_per_logical(get_viewport())
	if not is_equal_approx(sc, _last_scale):
		_layout()
	if _toast_left > 0.0:
		_toast_left -= delta
		if _toast_left <= 0.0:
			_toast_panel.visible = false


func refresh() -> void:
	if state == null:
		return
	_label.text = build_text()
	_layout()


func build_text() -> String:
	var lines: PackedStringArray = []
	var q := state.active_quest_id()
	if q.is_empty():
		lines.append("Objective: talk to the staff at Luke's")
	else:
		lines.append("%s: %s" % [content.quests[q].title, state.objective_text(q)])
	lines.append("Cash: $%d" % state.cash)
	if expanded:
		var inv := state.inventory.to_dict()
		var items: PackedStringArray = []
		for id in content.item_order:
			if inv.has(id):
				items.append("%s ×%d" % [content.item_name(id), inv[id]])
		lines.append("Items: " + (", ".join(items) if not items.is_empty() else "none"))
		lines.append("Reputation:")
		var row: PackedStringArray = []
		for staff in content.npc_order:
			row.append("%s %d" % [content.npc_name(staff), state.get_reputation(staff)])
		lines.append("  " + " · ".join(row.slice(0, 3)))
		lines.append("  " + " · ".join(row.slice(3)))
		var emp := state.employment.replace("_", " ").capitalize()
		if state.employment == "unemployed":
			emp += " (trial needs %d with all six)" % content.trial_threshold
		lines.append("Employment: " + emp)
		lines.append("Tab hide · F5 save · F9 load")
	else:
		lines.append("Tab: details")
	return "\n".join(lines)


func panel_rect() -> Rect2:
	return _panel.get_global_rect()


func current_font_px() -> int:
	return _label.get_theme_font_size(&"font_size")


func _layout() -> void:
	if _label == null:
		return
	_last_scale = UiScale.physical_per_logical(get_viewport())
	var px := UiScale.font_px(get_viewport(), BASE_FONT_PX)
	_label.add_theme_font_size_override(&"font_size", px)
	_toast.add_theme_font_size_override(&"font_size", px + 2)
	var vp := get_viewport().get_visible_rect().size
	# Width tracks font size, but never more than 46% of the visible width.
	_width = minf(px * 22.0, vp.x * 0.46)
	_panel.custom_minimum_size = Vector2(_width, 0)
	_fit()
	_queue_fit()


func _queue_fit() -> void:
	if not _fit_queued:
		_fit_queued = true
		_fit.call_deferred()


## Sets the panel rect to exactly (width x current minimum height), anchored
## to the top-right corner. Shrinks as well as grows.
func _fit() -> void:
	_fit_queued = false
	if _panel == null:
		return
	var h := _panel.get_combined_minimum_size().y
	_panel.offset_right = -MARGIN
	_panel.offset_left = -MARGIN - _width
	_panel.offset_top = MARGIN
	_panel.offset_bottom = MARGIN + h


func _box(c: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = c
	sb.set_corner_radius_all(4)
	sb.set_content_margin_all(10)
	return sb
