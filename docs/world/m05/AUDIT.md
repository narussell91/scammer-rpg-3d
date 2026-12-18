# M05 audit — Broome and Orchard placement

Audit of the world that `feature/m05-location-placement` inherited. Measurements are in `LOCATION_PLACEMENT.json` and `world/buildings/generated/m05/PILOT_CLOSURES.json`. Surveyed GeoJSON was not edited.

## What is authoritative

Geography is the source of footprints, street edges, and business identity.

- Collision is the extruded `buildings.glb` mesh, claimed by `world_collision.gd` (`authoritative_collision`, layer 1, mask 0). Facades, hero dressing, props, urban dressing, authored placements, and pilot closures are visual. They do not add `StaticBody3D` nodes.
- Entrance markers and the spawn stay on the surveyed points. Gameplay ids are unchanged: `lukes`, `bar_valentina`, `sunday_to_sunday`, `dudleys`, `kallmeyer`.
- Facade meshes are regenerated. `classify_frontages.py` and `build_facades.py` rewrite `STOREFRONT_SLOTS.json`, `FACADE_MANIFEST.json`, and `facades.glb`. A party wall is omitted when the neighbor is taller by more than 0.05 m, or when heights match and the lower bin id draws. Those walls are zero thickness. The omission is coverage, not a missing collision volume.
- `StorefrontAdapter` already instances the five business GLBs from `assets/models/businesses/MANIFEST.json` onto the generated slots, and hides the generic interval only after the replacement is parented. That path has no artist transform, and a regeneration overwrites the slot file.

## Storefront slots

Anchors are the frontage midpoint at ground. Local +Z is the street-facing direction. Height of the ground band is 3.7 m.

| Location | Building | Width m | Yaw | Anchor (x, z) |
| --- | --- | --- | --- | --- |
| sunday_to_sunday | bin:1005274 | 5.487 | -1.941325 | (3.3704, 13.6259) |
| kallmeyer | bin:1005448 | 13.245 | 1.19915 | (-22.6407, 36.9474) |
| bar_valentina | bin:1005447 | 17.515 | 1.199159 | (-15.7645, 19.3051) |
| dudleys | bin:1005447 | 6.737 | 1.199159 | (-11.3611, 8.0068) |
| lukes | bin:1005447 | 12.774 | 2.769955 | (-18.0865, 1.2515) |

Door centers are the shop graphic's local +X from the business manifest: Luke's -1.311, Bar Valentina 3.489, Dudley's 2.151, Sunday to Sunday -0.025, Kallmeyer 0.764. The entrance marker is a separate gameplay point and was not moved.

Luke's +Z in world space is (0.363142, 0, -0.931734), which is Broome's outward direction (east 0.36314, north 0.93173) in Godot axes.

## Sidewalk and curb

The curb is the surveyed sidewalk outer edge. It was not moved. Curb height 0.1524 m is the project's 6 inch estimate, not a new survey.

- Broome faces already meet the sidewalk (gap about 0.05 m, width about 2.25 m on bin 1005447).
- Orchard west of bins 1005447 and 1005448 has about 1.3–1.6 m of neutral ground fill between the footprint and the surveyed sidewalk. That reads as a misaligned strip. The fill is covered by the M03 ground mesh; it is not a hole. This pass adds a visual apron over that strip. The sidewalk polygon stays where it was surveyed.
- Bin 1005274 on Orchard has a narrower gap, about 0.25 m through the middle of the frontage, also aproned.
- Allen Street on bin 1005448 is about 4 m of setback before a sidewalk about 3.55 m wide. That setback is left open. It is outside the apron limit and is not treated as a missing sidewalk.
- The Broome/Orchard outward corner on bins 1005274 and 1005447 is 90 degrees.

## Gaps and missing faces

Within the pilot (hero bins 1005447, 1005274, 1005448, plus footprints inside 42 m), wholly missing party-wall coverage is not the defect. Neighbor walls already draw when the overlap test is 0.40 m. The visible defects are offset slits:

| Bins | Separation | Overlap | Height | Brick | Notes |
| --- | --- | --- | --- | --- | --- |
| 1090650 / 1005448 | 0.094 m | 7.26 m | 19.315 m | brick_buff | Kallmeyer party wall was undrawn because the neighbor is taller |
| 1005271 / 1005275 | 0.078 m | 4.18 m | 12.192 m | brick_dark | `draw_wall` false |
| 1005274 / 1005273 | 0.212 m | 0.44 m | 10.994 m | brick_buff | Tight pinch only; the wider light well stays open |

Passages at or above 0.70 m stay open, including the 1.366 m gap between bin 1005447 edge 2 and bin 1005448. Light wells and wedges wider than 0.38 m on bin 1005274 stay open.

Bin 1005447 edge 7 against 1090650 is a 0–6 cm taper. The street endpoints already meet. The midpoint of that slit falls inside a footprint, so it was not sealed. Collision still uses the surveyed extrusion.

## Atmosphere

The locked M04 world used fog density 0.0045 and aerial perspective 0.4. Density 0.012 had already been rejected because it buried the storefronts. Sky, sun, and ambient were left as that daylight setup. This pass sets density 0.0024 and aerial perspective 0.22.

## Placement gap this milestone closes

Artist transforms had nowhere to live that regeneration would leave alone. The authored scene is `world/lower_east_side/authored_placements.tscn`, outside `world/buildings/generated/`. Generators do not write it.
