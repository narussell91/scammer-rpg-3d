# Visual comparison: ref:m03_integrated vs linux_xvfb_llvmpipe

Changed-pixel fractions are **diagnostics, not artistic quality scores**.

Environment match: **False** — Capture environments differ (renderer/adapter/OS/engine) or are unknown for a reference set: pixel differences include driver/GPU rasterisation differences and are not attributable to content changes.

Matched poses: 24; only in A: none; only in B: ['07_lukes', '08_orchard_shops', '09_sunday_kallmeyer', '11_windows', '12_oblique', '13_furniture', '14_wide_player', '15_seam', 'ui_hud_spawn']

| pose | changed (> 24) | mean abs diff | A warnings | B warnings |
|---|---|---|---|---|
| 01_overhead | 0.00% | 0.373 | sky-coloured pixels in floor region (39.5%); possible void | sky-coloured pixels in floor region (39.5%); possible void |
| 02_orchard_north | 0.01% | 0.272 | - | - |
| 03_orchard_south | 0.01% | 0.299 | - | - |
| 04_broome_east | 0.02% | 0.314 | - | - |
| 05_broome_west | 0.01% | 0.271 | - | - |
| 06_corner | 0.01% | 0.33 | - | - |
| boundary | 0.00% | 0.334 | sky-coloured pixels in floor region (89.0%); possible void | sky-coloured pixels in floor region (89.0%); possible void |
| shop_sunday_to_sunday_front | 0.01% | 0.19 | - | - |
| shop_sunday_to_sunday_oblique | 0.01% | 0.246 | - | - |
| shop_kallmeyer_front | 0.00% | 0.276 | - | - |
| shop_kallmeyer_oblique | 0.01% | 0.316 | - | - |
| shop_bar_valentina_front | 0.01% | 0.244 | - | - |
| shop_bar_valentina_oblique | 0.01% | 0.288 | - | - |
| shop_dudleys_front | 0.01% | 0.344 | - | - |
| shop_dudleys_oblique | 0.01% | 0.346 | - | - |
| shop_lukes_front | 0.00% | 0.181 | - | - |
| shop_lukes_oblique | 0.00% | 0.208 | - | - |
| prop_orchard_broome_sign | 0.01% | 0.312 | sky-coloured pixels in floor region (3.0%); possible void | sky-coloured pixels in floor region (3.0%); possible void |
| prop_intercom_6 | 0.00% | 0.159 | - | - |
| prop_sedan | 0.00% | 0.176 | - | - |
| prop_street_tree_a | 0.01% | 0.281 | - | - |
| prop_trash_bag_cluster | 0.03% | 0.4 | - | - |
| decal_fictional_tag_00 | 0.00% | 0.241 | - | - |
| 10_spawn_player | 37.83% | 22.052 | - | - |
