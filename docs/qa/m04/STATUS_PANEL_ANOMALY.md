# Status-panel resize anomaly: reproduction and analysis (M04-QA)

**No production file was modified.** Everything here comes from external test scripts in `tests/visual/ui/`. The fix belongs to the owner of `systems/ui/status_panel.gd`, the gameplay track.

## Summary

The M03 integration recorded `status_panel` at 330 × 4367 px at 1280×720, while a 640×360 measurement passed. The behaviour is **not tied to a resize and not tied to 1280×720**. It is deterministic, independent of the world, and has two classes:

| Class | When | Panel height | What the player sees |
|---|---|---|---|
| `boot_tall` | **Every fresh boot or relaunch**, at any window size | 4367 px (new game, 1280×720), 4667 px (after loading a save), 6803 px (booting at 640×360) | A dark translucent strip down the whole right edge. **The status text is not visible**: the label is centred in the tall panel (label y = 2082 px at 1280×720). |
| `stale_tall` | Window shrinks (e.g. 1280→640) and then grows back | 126–140 px of empty panel below the text | A status box taller than its text, with the text vertically centred. |

Both persist until the status text next changes or the player presses Tab. Any `StatusPanel.refresh()` (quest progress, cash, reputation, Tab, F9) restores the correct height.

The M03 runs that "passed" all happened to trigger a refresh or re-layout before measuring. M03 test I05 pressed Tab twice before measuring, and the 640×360 integration measurement ran after a resize-driven re-layout.

## Reproduction

| Environment | Steps | Result | Evidence |
|---|---|---|---|
| Linux, Xvfb, llvmpipe, Godot 4.8.stable.official.6b1d9928d | `tests/visual/ui/status_panel_repro.gd`, 16 steps, default world | boot_tall at A1, A2, D1, E1; stale_tall at B3, B4, C4, D3, E2 | `evidence/status_panel/repro_default.json`, screenshots `evidence/status_panel/shots/*.png` (A1, A3, B3, D1, E1) |
| Same | Same, `--world=res://tests/game/gameplay_fixture.tscn` | Identical heights at every step | `evidence/status_panel/repro_fixture.json` |
| Headless (layout only) | `tests/visual/ui/status_panel_mechanism.gd` | 4367 px after bind, 242 after one refresh | `evidence/status_panel/mechanism_headless.json` |
| macOS (M03 integration, reported by the integrating agent) | `tests/integration/ui_sizes.gd` | 330 × 4367 at 1280×720 | `docs/integration/m03/ui_sizes.json` |

Minimal manual reproduction on any desktop:
1. Launch the game normally (no save present, or with a save, since both reproduce).
2. Look at the top-right corner immediately. **Expected:** a status box with the objective, cash and reputation. **Actual:** a dark strip down the right edge with no readable text.
3. Press **Tab** twice. The box snaps to its correct size, with the text visible.
4. Resize the window to roughly 640×360 and back to 1280×720. The box is now about 130 px taller than its text.
5. Accept the Coffee Run (any status change). The box is correct again.

Step table (default world, from `repro_default.json`):

| Step | Window | Panel h | Slack beyond text | Class |
|---|---|---|---|---|
| A1 boot, no resize | 1280×720 | 4367 | 4125 | boot_tall |
| A2 same-size resize request | 1280×720 | 4367 | 4125 | boot_tall |
| A3 after Tab ×2 (refresh) | 1280×720 | 242 | 0 | ok |
| B1 dialogue open | 1280×720 | 242 | 0 | ok |
| B2 dialogue open | 640×360 | 368 | 0 | ok |
| B3 back to 1280 | 1280×720 | 368 | 126 | stale_tall |
| B4 dialogue closed | 1280×720 | 368 | 126 | stale_tall |
| C1 quest accepted (text changes) | 1280×720 | 267 | 0 | ok |
| C2 after F5 save and F9 load | 1280×720 | 267 | 0 | ok |
| C3 after load | 640×360 | 407 | 0 | ok |
| C4 back to 1280 | 1280×720 | 407 | 140 | stale_tall |
| D1 relaunch, autoload save | 1280×720 | 4667 | 4400 | boot_tall |
| D2 | 640×360 | 407 | 0 | ok |
| D3 back to 1280 | 1280×720 | 407 | 140 | stale_tall |
| E1 boot at 640×360 | 640×360 | 6803 | 6435 | boot_tall |
| E2 grow to 1280 | 1280×720 | 368 | 126 | stale_tall |

## Mechanism

These are facts from the mechanism probe. Each row is one logged moment.

| Moment | Label width | Label min height | Panel height | Panel min height |
|---|---|---|---|---|
| After `_ready`, before `bind` | 1 | 22 | 42 | 42 |
| Immediately after `bind()` | **1** | **4347** | **4367** | 4367 |
| Next frame | 310 | 222 | **4367** | 242 |
| Immediately after `refresh()` | 310 | 222 | 242 | 242 |

1. `StatusPanel.bind()` calls `refresh()`, which sets the label text and then calls `_layout()`. At that moment the autowrap Label has never been sorted by its container, so its width is 1 px. Word-wrapped at 1 px, the text needs 4347 px. `_layout()` sets `_panel.size = Vector2(w, 0)`, and the Control clamps the panel up to its 4367 px minimum.
2. On the next frame the PanelContainer sorts the label to 310 px. The label's minimum height drops to 222 and the panel's minimum to 242. A Control grows to its minimum size but **does not shrink** when the minimum later decreases, and nothing calls `_layout()` again, so the panel stays 4367 px. The label (fill/centre in the container) is drawn in the middle of the tall panel, below the visible screen.
3. Any later `refresh()` runs `_layout()` while the label already has its real width, so `size = (w, 0)` clamps to the correct 242 px.

`stale_tall` is consistent with the same grow-only behaviour. When the window grows, `_layout()` (triggered by the scale poll in `_process`) resets the size while the label still has its previous wider wrap and larger font metrics. The panel takes that stale minimum and does not shrink after the label re-sorts. This was inferred from the B/C/D/E rows, and was **not separately instrumented**.

## Suggested fix (for the gameplay owner; not applied)

Re-clamp the panel after the container has sorted the label, not only at the moment the text changes. Two possible forms:
- In `_layout()`, after setting the size, also call `_panel.reset_size.call_deferred()` (or set the size again deferred).
- Or connect the panel's `minimum_size_changed` signal to a handler that sets `_panel.size = Vector2(_panel.size.x, 0)`.

Regression tests should then measure **at boot, with no Tab, refresh or resize first**. Use step A1 of `status_panel_repro.gd`, or the `ui_hud_spawn` capture, whose `status_panel_rect` is recorded in `capture.json`. The current M03 I05 test cannot catch this because it toggles Tab before measuring.
