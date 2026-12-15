# M05 authored storefronts — additional five studies

Status: authored source recipes committed, awaiting local Blender build and artist review. Luke's pilot remains unchanged. These are based on the owner's supplied Nano Banana visual concepts, not measured site surveys. No production game files or existing models have been replaced.

## Build all five
```bash
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
for asset in bar_valentina scarrs colbo sunday_to_sunday leisure_centre; do
  "$BLENDER" --background --factory-startup --python-exit-code 1 \
    --python tools/art/m05/generate_authored_storefronts.py \
    -- --asset "$asset" --revision v001 --render || break
done
```
Omit --render for editable source files and JSON only. Each revision refuses to overwrite an existing BLEND. Save artist edits to a different filename. If regenerating, choose a fresh revision. All outputs are under art_source/blender/m05/<asset>/.

## Individual designs
- Bar Valentina: 5.65 m nominal frontage, 6.15 m cropped upper facade, stone arches and cornice, inclined fire escape, black awnings, dark timber, bottle shelves and planters.
- Scarr's: 5.10 m nominal frontage, aged brass, double entrance, separate blue/red emissive signs, shallow pizza counter with round pizzas and stacked boxes, oven.
- Colbo: 4.45 m nominal frontage, dark angular canopy, projecting sign, aluminum framing, clothing displays, bench and stools.
- Sunday to Sunday: 6.10 m main frontage with 4 m perpendicular return, clipped upper corner, pale brick, striped canopies, cafe counter and furniture. The return is genuine geometry rather than a flat illustration. Clipped corner, roof and upper floor are concept studies, not the surveyed footprint.
- Leisure Centre: 5.25 m nominal frontage, layered white scalloped canopy, dark frame, adjacent portal, garment racks and angular scooter display. Gold emblem is a blank replacement plaque.

## Artist finishing
Each study has independently selectable collections for masonry, framing, doors, signs, interior displays, fixtures, optional glass, upper facade, street props, preview sidewalk and review camera/lights. Packed 256px diffuse images are first-pass textures. Replace lettering, paint and localized weathering, tune the depth/composition of the displays, and enable glazing only after configuring its material. The neon material is a deliberate exception for Scarr's signage. Characters are not baked into static assets.

The source recipes do not enforce a triangle ceiling; report base mesh counts by collection, excluding editable fonts, and optimize after owner approval. Especially for multi-level facade and interior studies, do not assume the original 800–2500 triangle target has been met. Rendered evidence, actual bounds and evaluated export metrics still need to be collected locally.

## World integration is deferred
Do not integrate these cropped models as complete buildings. Resolve real frontage dimensions, party-wall continuity, tenant entries, upper floor count, roofline and ground contact first. Match the actual surveyed corner angle rather than assuming the 90-degree concept is correct. Scarr's, Colbo and Leisure Centre may require future geographic coverage; this work does not expand the playable area. No GLB export, collision changes, new quests or runtime placement are part of this assignment.
