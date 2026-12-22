# KartaView pilot report

Branch: feature/les-asset-pipeline-upstream.

## CDN resolution — 2026-12-22

- The user captured a successful browser request to `cdn.kartaview.org/insecure/<base64 legacy image URL>`. The adapter now routes validated KartaView legacy photo URLs through that provider CDN.
- [Run 51079957145](https://github.com/narussell91/scammer-rpg-3d/actions/runs/51079957145): seven adapter tests passed, 26 requests, 457 candidates, 12 within 35 m, **five JPEG downloads, zero download errors**.
- [Reference pack artifact](https://github.com/narussell91/scammer-rpg-3d/actions/runs/51079957145/artifacts/17555916976): five full-size processed JPEGs from sequence 1313605, indices 1412–1416, captured 2018-12-11, with hashes and attribution.
- Visual inspection of all five frames confirms overlapping street views with masonry, recessed windows, cornices, front-facing fire escapes, storefronts and corner massing. Oblique camera angles, occlusion and cropped rooflines limit exact facade reconstruction. This is one sequence, not five independent architectural samples; no individual building identification is validated.
- Suitable for preliminary archetype research. No images uploaded to Gemini, no new GLBs produced. Pack approval flags remain false pending reference-specific checks and usage/terms review.
- Next: sample varied sequences, score visibility/diversity, derive independent architectural specifications, and generate a small comparison block before scaling. Preserve the surveyed geometry and hero storefront overrides.

## Historical diagnostic results

- Anonymous geographic and paginated sequence API calls work in GitHub Actions.
- First run [50909223371](https://github.com/narussell91/scammer-rpg-3d/actions/runs/50909223371): 15 nearby seeds, 9 sequence pages, 457 distinct photo candidates, 12 within 35 m of at least one pilot frontage anchor, 20 requests, 0 downloaded images.
- Retry [50909790892](https://github.com/narussell91/scammer-rpg-3d/actions/runs/50909790892): same discovery numbers, 36 requests, five selected frames, 0 downloaded images. Each approved processed/thumbnail rendition returned a network failure at storage9.openstreetcam.org. Cause not established; do not infer an authentication requirement or absent photos.
- Sequence 1313605, around indices 1413–1415, has shot timestamps 2018-12-11 20:42:18–20 and coordinates near the user's screenshot. The sequence viewer returned "Sequence cannot be loaded" in the assistant browser; the user had previously supplied a visible KartaView screenshot near this location.
- Six adapter tests and one reference catalog test passed locally; adapter tests passed in both Actions runs.
- No Gemini calls, no new textured models, no production building claims, no changes to main.

Candidate metadata is not a guarantee of visibility. The historical failed runs above are diagnostic; the CDN run resolves delivery for the tested sequence only.

## Usage

```bash
python tools/les_pipeline/kartaview_adapter.py \
  --manifest tools/les_pipeline/contract_pilot/manifest.json \
  --out /tmp/les-kartaview-review
python tools/les_pipeline/reference_catalog.py \
  --pack /tmp/les-mapillary-review --pack /tmp/les-kartaview-review \
  --out /tmp/les-reference-catalog.json
```

The output root must not already exist for acquisition. The catalog rechecks hashes and resets all approval flags. Both provider pack directories must contain references.json. A completed acquisition process may yield zero images; explicitly inspect references count and errors before model generation.
