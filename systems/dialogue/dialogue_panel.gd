class_name DialoguePanel
extends CanvasLayer
## Keyboard-navigable dialogue box: speaker, text and selectable options.
## Controls while open:
##   Up/Down (ui_up/ui_down) move focus, Enter/Space (ui_accept) select,
##   1–9 select directly, Esc (ui_cancel) closes. Mouse clicks also work.
## While open, the `interact` action (F) is swallowed, so a repeated F press
## cannot start a second interaction. Uses only built-in ui_* actions and
## raw keys, so project.godot needs no changes.

signal option_selected(index: int)
signal cancel_requested

const BASE_FONT_PX := 18

var _root: Control
var _panel: PanelContainer
var _speaker: Label
var _text: Label
var _options: VBoxContainer
var _hint: Label
var _buttons: Array[Button] = []
## Process frame before which option presses are ignored (prevents a held
## Enter from racing through several nodes).
var _armed_after_frame: int = 0
var _last_scale: float = -1.0


func _ready() -> void:
	layer = 20
	_root = Control.new()
	_root.name = "Root"
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	_panel = PanelContainer.new()
	_panel.name = "Panel"
	_panel.anchor_left = 0.08
	_panel.anchor_right = 0.92
	_panel.anchor_top = 1.0
	_panel.anchor_bottom = 1.0
	_panel.offset_bottom = -16
	_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.06, 0.07, 0.09, 0.92)
	sb.border_color = Color(0.95, 0.6, 0.15)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(4)
	sb.set_content_margin_all(14)
	_panel.add_theme_stylebox_override(&"panel", sb)
	_root.add_child(_panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override(&"separation", 8)
	_panel.add_child(box)
	_speaker = Label.new()
	_speaker.name = "Speaker"
	_speaker.add_theme_color_override(&"font_color", Color(1.0, 0.7, 0.25))
	box.add_child(_speaker)
	_text = Label.new()
	_text.name = "Text"
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_text)
	_options = VBoxContainer.new()
	_options.name = "Options"
	box.add_child(_options)
	_hint = Label.new()
	_hint.text = "↑/↓ choose · Enter select · 1–9 quick pick · Esc close"
	_hint.modulate = Color(1, 1, 1, 0.6)
	box.add_child(_hint)
	visible = false
	get_viewport().size_changed.connect(_apply_font_size)
	_apply_font_size()


func is_open() -> bool:
	return visible


## view = DialogueRunner.current()
func show_view(view: Dictionary) -> void:
	_speaker.text = str(view.get("speaker", ""))
	_text.text = str(view.get("text", ""))
	for b in _buttons:
		b.queue_free()
	_buttons.clear()
	var opts: Array = view.get("options", [])
	for i in opts.size():
		var b := Button.new()
		b.name = "Option%d" % (i + 1)
		b.text = "%d. %s" % [i + 1, opts[i].text]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_ALL
		b.pressed.connect(_on_button.bind(i))
		_options.add_child(b)
		_buttons.append(b)
	_apply_font_size()
	visible = true
	_armed_after_frame = Engine.get_process_frames() + 2
	if not _buttons.is_empty():
		_buttons[0].grab_focus.call_deferred()


func hide_panel() -> void:
	visible = false
	for b in _buttons:
		b.queue_free()
	_buttons.clear()


func option_texts() -> PackedStringArray:
	var out: PackedStringArray = []
	for b in _buttons:
		out.append(b.text)
	return out


func focused_index() -> int:
	for i in _buttons.size():
		if _buttons[i].has_focus():
			return i
	return -1


func panel_rect() -> Rect2:
	return _panel.get_global_rect()


func current_font_px() -> int:
	return _text.get_theme_font_size(&"font_size")


func _process(_delta: float) -> void:
	if visible and not is_equal_approx(UiScale.physical_per_logical(get_viewport()), _last_scale):
		_apply_font_size()


func _on_button(i: int) -> void:
	if Engine.get_process_frames() < _armed_after_frame:
		return
	option_selected.emit(i)


func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event.is_action(&"interact"):
		get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and event.echo:
		# No key-repeat selection or cancel.
		if event.is_action(&"ui_accept") or event.is_action(&"ui_cancel"):
			get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed(&"ui_cancel"):
		get_viewport().set_input_as_handled()
		cancel_requested.emit()
		return
	if event is InputEventKey and event.pressed:
		var k: int = (event as InputEventKey).physical_keycode
		if k >= KEY_1 and k <= KEY_9:
			var idx := k - KEY_1
			get_viewport().set_input_as_handled()
			if idx < _buttons.size() and Engine.get_process_frames() >= _armed_after_frame:
				option_selected.emit(idx)


func _apply_font_size() -> void:
	if _text == null:
		return
	_last_scale = UiScale.physical_per_logical(get_viewport())
	var px := UiScale.font_px(get_viewport(), BASE_FONT_PX)
	for c: Control in [_speaker, _text, _hint]:
		c.add_theme_font_size_override(&"font_size", px)
	for b in _buttons:
		b.add_theme_font_size_override(&"font_size", px)
