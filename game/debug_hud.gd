class_name DebugHud
extends CanvasLayer
## Minimal engineering overlay: controls, current interaction target and the
## last game event. Not final UI.

const CONTROLS := "WASD / arrows: move   Shift: run   Q/E or right-drag: orbit   Wheel: zoom   F: interact   Esc: release mouse"

var _controls: Label
var _target: Label
var _event: Label
var _mouse: Label


func _ready() -> void:
	_controls = _make_label(Vector2(12, 10), CONTROLS)
	_target = _make_label(Vector2(12, 34), "")
	_event = _make_label(Vector2(12, 58), "")
	_mouse = _make_label(Vector2(12, 82), "")


func _make_label(pos: Vector2, text: String) -> Label:
	var label := Label.new()
	label.position = pos
	label.text = text
	label.add_theme_color_override(&"font_outline_color", Color.BLACK)
	label.add_theme_constant_override(&"outline_size", 4)
	add_child(label)
	return label


func show_target(target: Interactable) -> void:
	_target.text = "" if target == null else "Target: %s  [F]" % target.get_prompt()


func show_event(text: String) -> void:
	_event.text = text


func show_mouse_capture(captured: bool) -> void:
	_mouse.text = "Mouse captured (Esc to release)" if captured else ""
