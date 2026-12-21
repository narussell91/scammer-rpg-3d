# Reference-driven generation: two evidence levels

Owner direction: preserve surveyed neighborhood geography, aim for recognizable
streets and architectural character, not a one-to-one facade reconstruction
for every ordinary building. Hero storefronts and distinctive buildings remain
individual overrides. Unobserved details must be labeled interpretation.

## Evidence scope

* **Archetype reference:** representative LES photography (including neighboring
  buildings or oblique views). Useful for palette, proportions, storefront
  composition, fenestration, masonry, cornice and ironwork vocabulary. Does not
  certify specific BINs, floor counts, fire escapes or signage.
* **Building reference:** imagery whose target facade and surveyed BIN have been
  visually verified. Cite specific source and distinguish visible, occluded
  and inferred features.
* **Geometry:** existing NYC survey data is still source of footprint, roof
  height and placement. Never resize to match generated art.

## Initial architectural vocabulary (research targets, not approved models)

From the user-shared KartaView view near Orchard/Broome, dated 2018-12-11
(look along the street, not a measured elevation), we can distinguish ornate
light masonry tenements, brown/red brick tenements with ironwork, dark
ground-floor commercial alterations, and a larger modern slab in the distance.
The photo is oblique and partly occluded; do not assign those observations to
specific pilot BINs without checking them.

Start with four design families:
1. Narrow ornate masonry/stone-trim tenement, vertically emphasized openings,
   deep cornice, individually articulated retail base.
2. Red/brown brick tenement, repeated sash-window bays, stone sill/lintel
   accents, restrained roofline.
3. Painted or altered mixed-use masonry, commercial conversion distinct from
   upper stories; restrained signage unless a hero storefront is verified.
4. Larger newer infill with wider spans, contemporary glazing and different
   cornice treatment; never randomly attach exterior iron escape.

For fire escapes, a generic archetype may document a plausible coherent layout
as an **interpretation**, but exact building manifests can claim a fire escape
only after matching documented wall/coverage. Until Claude extends the contract
to allow explicitly interpretive features, keep unknown escapes out of asset
deliveries and do not infer their absence. Do not put escape ladders on party
walls. Heroes override all generated art.

## Catalog and model gate

Use reference_catalog.py to merge downloaded provider packs, preserving
provenance and hashes. The catalog defaults all entries to
needs_visual_review, with model_upload_approved=false. It is intentionally
separate from the existing per-facade verified_image gate. Review source and
derivative rights before sending provider photos to Gemini; keep credits and
applicable share-alike terms for derivative assets. Generic designs can also
be generated from independently authored architectural specifications without
uploading photos. No Google Street View scraping or reference import.

The next art gate is an orthographic facade study and a Blender preview
before attempting to generate all 71 surveyed parcels.
