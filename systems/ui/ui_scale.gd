class_name UiScale
extends RefCounted
## project.godot uses stretch mode canvas_items (base 1280x720), so a small
## browser window shrinks every UI pixel. These helpers keep text at a
## readable *physical* size by enlarging the logical font size when the
## window is scaled down. No project settings are changed.

## Smallest on-screen glyph height we allow, in physical pixels.
const MIN_PHYSICAL_FONT_PX := 13.0


## Physical pixels per logical UI pixel (1.0 at 1280x720, 0.5 at 640x360).
static func physical_per_logical(vp: Viewport) -> float:
	var visible := vp.get_visible_rect().size
	if visible.y <= 0.0:
		return 1.0
	var win := Vector2(DisplayServer.window_get_size()) if DisplayServer.get_name() != "headless" else visible
	if win.y <= 0.0:
		return 1.0
	return minf(win.x / visible.x, win.y / visible.y)


static func font_px(vp: Viewport, base_px: int) -> int:
	var s := physical_per_logical(vp)
	return clampi(maxi(base_px, ceili(MIN_PHYSICAL_FONT_PX / maxf(s, 0.05))), base_px, base_px * 2)
