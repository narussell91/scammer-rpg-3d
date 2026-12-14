# G5 — character, wardrobe and animation interfaces

These are interfaces only. M03 adds **no** final models, staff likenesses or clothing art. The player keeps the M01 `PlaceholderAndroid`. NPCs use a generic grey capsule mannequin (`NpcInteractable._build_placeholder`) with only a name/role tag.

## Wardrobe slot contract (`player/wardrobe_attachments.gd`, class `WardrobeAttachments`)

The script is attached to the existing `Player/VisualRoot/Attachments` node.

| Slot ID (stable) | Mount node name | Placeholder mount (local, m) |
|---|---|---|
| `headwear` | `Headwear` | (0, 1.74, 0) |
| `top` | `Top` | (0, 1.05, 0) |
| `pants` | `Pants` | (0, 0.50, 0) |
| `shoes` | `Shoes` | (0, 0.04, 0) |

API:
- `equip(slot, item: Node3D) -> bool` mounts `item` at the slot (identity local transform) and detaches any previous item. Unknown slots, `null`, a missing mount, or an item whose `wardrobe_slot` metadata names another slot are all rejected, with the reason in `last_error`.
- `unequip(slot) -> Node3D` detaches the item and hands it back to the caller. The caller owns it.
- `get_equipped(slot)`, `get_mount(slot)`, `missing_mounts()` (empty means the contract is satisfied).
- Signals: `equipped(slot, item)`, `unequipped(slot, item)`.

Item node contract (for the future asset owner):
- Root is a `Node3D`. Its origin sits at the mount point, forward is −Z, +Y is up, and units are meters.
- Optional metadata: `wardrobe_slot: String` (validated) and `style_tags: PackedStringArray`. The tags are informational only. There is **no price-to-style coupling** and no reputation effect. Style scoring, NPC preferences and hiring effects are unapproved and not implemented.
- Inventory linkage, wardrobe UI and persistence of equipped items are deferred. They are not in the v1 save format.

## Shared-skeleton design (future)

1. One humanoid skeleton is shared by the player and any staff NPC models (Godot `Skeleton3D`, glTF import, a consistent bone naming scheme agreed with the art owner).
2. Replace the four `Marker3D` mounts with `BoneAttachment3D` nodes that **keep the same node names** (`Headwear` → head bone, `Top` → upper spine/chest, `Pants` → hips, `Shoes` → root or feet). `WardrobeAttachments` resolves mounts by name and accepts any `Node3D`, so callers don't change.
3. Skinned garments (tops, pants) should be authored against the shared skeleton and parented under the character's `Skeleton3D` instead of a bone attachment. When that happens, extend `equip()` with a "skinned" branch keyed on item metadata. Rigid items (headwear) keep using the bone attachments.
4. The final model replaces `VisualRoot/PlaceholderAndroid` only. It must keep feet at y = 0 and forward = −Z. `VisualRoot` keeps turning toward movement, and `CameraPivot` stays independent.

## Animation adapter (`player/animation_adapter.gd`, class `AnimationAdapter`)

- This is a child node of `Player`. Each physics frame it derives `current_state` (`idle` / `walk` / `run`) from horizontal speed (thresholds 0.2 and 4.0 m/s).
- It finds the first `AnimationPlayer` under `VisualRoot`. Call `refresh()` after swapping the model.
- Clip names come from the exported `clips` map (`idle`/`walk`/`run` by default). Fallbacks are run → walk → idle, and walk → idle.
- It degrades gracefully. With no `AnimationPlayer`, or no matching clips, it plays nothing and raises no warnings. This is test C01.

## Input

No new InputMap actions are needed, so there are no `project.godot` changes. Modal UI routes keys locally:
- The dialogue uses the built-in `ui_up`/`ui_down`/`ui_accept`/`ui_cancel` plus raw digit keys, and it swallows `interact` while open.
- The director handles raw F5/F9/Tab.
- `Player.set_gameplay_input_enabled(bool)` gates movement, camera and interaction together. It leaves yaw, pitch and zoom untouched, so control resumes exactly where it stopped.
