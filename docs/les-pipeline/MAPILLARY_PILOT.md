# LES Mapillary metadata pilot

Only the five actual Orchard Street survey-frontage anchors from contract_pilot/manifest.json are queried, in one bounded bbox, with at most 2,000 metadata rows. The ranker filters by distance (2–60 m), camera location in front of the facade (within 65 degrees of its outward normal), and heading toward the frontage for non-panos. It uses computed camera positions/headings when present and original metadata otherwise. These are heuristics and cannot verify line of sight, exact field of view, photo age suitability, occlusions or the identity of a building in an image. Candidate count is not verified coverage. A capped response is flagged and not paginated.

## Local test

```sh
# Set MAPILLARY_ACCESS_TOKEN securely in your environment first.
(cd tools/les_pipeline && python3 -m unittest -v test_mapillary_probe.py)
python3 tools/les_pipeline/mapillary_probe.py --manifest tools/les_pipeline/contract_pilot/manifest.json --out /tmp/les-coverage
```

The report contains public image IDs, view links, capture dates, rank scores and distances only, no image bytes, contributor accounts, raw response, credentials or API download URLs. Authentication is carried in an OAuth request header, never a query parameter. HTTP failures are redacted. Results are not approved image references.

## Actions

The owner explicitly approved a one-time metadata-only workflow run on feature/les-asset-pipeline-upstream. The new workflow is restricted to that branch and a matching commit message plus the workflow path. No recurring schedule, pull request trigger, image download or Gemini credentials/calls. GitHub's normal manual dispatch requires a workflow file on the default branch; no changes to main have been authorized. Once merged by the owner, dispatch the workflow on the upstream branch. Artifacts contain only sanitized candidate reports, are public in this public repo, and expire in seven days.

## Before image generation

Visually confirm each candidate actually shows the corresponding frontage; verify attribution and review Mapillary terms and CC BY-SA requirements, including whether downstream derivative licensing and model upload are appropriate. Do not send any image to Gemini without explicit rights and visual review. Use owner photos if coverage or usage rights fail.

Sources: https://www.mapillary.com/developer/api-documentation/ (requires login), https://mapillary.github.io/mapillary-python-sdk/docs/mapillary.config.api/mapillary.config.api.entities/; license explanation https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data . GitHub dispatch requirements: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow .
