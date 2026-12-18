# M05b frontage fit

Run `python3 tools/art/m02/install_frontages.py` before the first Godot import in a fresh worktree. The large mesh is shipped as a checksum-verified XZ archive due to upload size limits. This intentionally leaves the tracked facades.glb modified. Include the expanded GLB in the integration commit before merging. Until installed the older building holes will not match the new inserts.

![Blender preview of generated geometry only](frontage-preview.jpg)

Keep surveyed footprints, heights, collision and interaction positions. Split long elevations into upper window groups with alternating paired and single treatments, piers and cornice profiles. Fit shop widths separately. Keep building entries separate and divide remaining commercial runs into seeded bays. Small remnants under 1.96 m stay masonry. Residential and exception buildings retain their own rules.

Use world/buildings/generated/m02/STOREFRONT_SLOTS.json for current openings and assets/models/businesses/MANIFEST.json for local door offsets. The earlier M05 placement report and captures describe the previous build. Named widths are art estimates. The five fit models are provisional, with the same geometry as their shell fallback. Replace each using a ground midpoint origin, +Z outward, unit scale and the same local door X. Luke's also uses authored_placements.tscn. Keep its transform in sync if editing the layout. No authored interiors or new collisions.

For regeneration use the M02 build dependencies with Pillow 10.1 or newer and run `python3 tools/art/m02/build_facades.py` without arguments. Run `python3 tests/world/test_m05b_frontages.py`. Repack the archive and update the installer digest if distributing another compressed version. Review in the full game with M04 dressing and check doors on foot before integration.
