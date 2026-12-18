# Public app production plan

Agreed with the catalog owner on November 30, 2026. Prioritize displaying existing compiled data; additional candidate collection can run later.

1. Unify the pulsar page: show both available acceleration methods, their recorded uncertainties and review status alongside source timing fits. Display recorded correction components (observed period derivative, Shklovskii, GR or intrinsic-spin correction), units, distance method and acceleration provenance. Include exact provenance downloads. Do not recompute values, invent missing components, or imply that the currently selected timing record was used for an acceleration.
2. Add side-by-side timing-fit comparison with raw values, uncertainty/fit tokens, native units, source identifiers and context. Retain duplicate parameter occurrences, missing values and measured zeros. Comparison is evidence display; it must not rank or adopt fits.
3. Add a release browser: version history, readable changelogs, metadata and downloads of retained compiled releases. Historical releases may use other timing snapshots; preserve their fingerprints and keep the active release explicitly configured.
4. Improve catalog navigation with pagination, sorting and useful filters while retaining complete exports. Surface compiled provenance and status clearly.
5. Integrate existing compiled position/field-map products with the catalog where compatible products exist. Scientific recalculation, new mapping assumptions or new acceleration choices remain separate approved work.
6. Prepare eventual public hosting through ordinary app/server configuration and read-only data serving. Publishing is a later explicit action.

Review and adoption remain agent/CLI workflows; no browser decision interface is required. No dedicated installer or browser-level testing project is required. Use focused unit tests, Flask route checks and compiled-data integrity checks to verify implementation. No new scientific fit, physical model, uncertainty treatment or source combination is authorized by this display work.

Implementation status and remaining items are updated below as development proceeds.


## Implemented display phase

- Unified pulsar pages show both recorded acceleration methods, uncertainties, review status and Galactic-sample exclusion labels. Expandable component tables show the recorded period derivatives, Shklovskii/GR/intrinsic-spin terms, distances and methods with native units. Expandable provenance retains original source-fit/input JSON and offers per-method JSON downloads. The selected timing record is explicitly independent of acceleration inputs.
- Fit comparison is available at `/pulsars/<name>/compare`, with selectors for any two indexed records. It retains raw file tokens, duplicate occurrences, line locators, table uncertainty notation, units, missing fields, hashes, citations and published context. It performs no numerical ranking or conversion.
- `/releases` browses an optional retained-release archive and the configured active release. Pages show changelogs and input fingerprints; downloads preserve exact metadata/science CSV/data dictionary bytes. `/releases/compare` displays recorded central values, uncertainties and statuses side by side. Archive releases retain their original snapshot identity and cannot silently become active. Checksums and duplicate versions/pulsar rows are checked before serving.
- The Timing index supports 25/50/100 records per page, deterministic name or record-count sorting, and timing-file/publication-table filters combined with existing query and environment filters. Per-pulsar timing exports remain complete.

Validation: 47 unit/Flask tests; full compiled-catalog checks include 1,022 comparison pages, 2,783 solution pages, 1,022 timing CSVs, 2,648 exact parameter downloads and 151 embedded-model downloads. All 68 reference-method provenance exports preserve their reported acceleration and uncertainty strings. [Validation summary](validation/production-display-summary.json)

The existing rc.20 preview has now been reproduced at `build/releases/0.1.0-rc.20/` using the recorded decisions and validated through the real app. It is opt-in; the default configuration continues to display Donlon v3 reference values. See the reproduction section below.

Remaining: configure compatible compiled map products when supplied, and eventual public hosting/publication. The legacy field mapper still performs live calculations and remains separate from catalog mode. Additional collection is deferred while app development is the priority. Further display refinements can be made without scientific adoption decisions.


## Compiled evidence and hosting entry point

Correlation products now have detail pages with archived parameter labels, scales and units, selected coefficients, stored numerical diagnostics, standalone-model token comparisons and embedded timing fields. JSON exports retain the complete compiled index record. The original full HDF5 matrix remains linked through its source archive; no new covariance is inferred. All 151 indexed products are checked through Flask routes and exact evidence-record comparisons.

Acceleration cards display compiled sky longitude/latitude, reference frame, epoch and timescale when supplied. Values are not transformed. A source-fit link appears only when the provenance's full identity uniquely matches an indexed file or table; partial names, ambiguous duplicates and mismatched fingerprints do not produce a link.

Historical release pages also offer declared distance and joint-uncertainty companions. Distance checksums and joint-product release/science/draw bindings are verified before serving. Companion filenames cannot escape the retained bundle or overwrite another download identity.

`catalog_wsgi:application` is the read-only public-host entry point. It requires `PSR_TIMING_INVENTORY` and never falls back to the legacy calculator or field mapper. `/health` reports compiled-catalog readiness, inventory fingerprint, counts and active-release identity without exposing filesystem paths. Importing the entry point verifies data but starts no server. Public hosting/publication remains a later action.

Validation: 51 unit/Flask tests and the full 1,022-pulsar route check, including all 151 correlation pages, JSON evidence exports and exact embedded-model downloads. [Evidence validation](validation/compiled-evidence-summary.json)


## Compiled maps and stored interval display

The map-display integration is implemented. `/maps` lists explicitly configured compiled plots; detail pages preview PNG/JPEG products and offer original PNG/JPEG/PDF downloads plus provenance JSON. `PAD_MAP_PRODUCTS` selects a manifest whose plot hashes and timing/acceleration dataset fingerprints must match the active catalog. Files stay within the manifest directory, IDs are unique, and image/document signatures are checked. The app neither generates maps nor interprets generic galaxy backgrounds as scientific products. No compatible map bundle is currently present, so the gallery shows its empty state.

Pulsar acceleration cards now display stored joint-uncertainty summaries when supplied by a verified compiled release. Quantile labels, numerical entries, status and model text are reproduced from the companion report. A complete exact matching source-fit identity is required before interval values are attached to an estimate. Mismatched fits or incompatible table layouts are reported without constructing replacement intervals. No samples, confidence intervals or covariance treatments are calculated by this display path.

`/health` now includes the exact acceleration dataset fingerprint and configured compiled-map count. Existing data are unchanged. Validation: 55 unit/Flask tests and the full compiled-catalog route check. Map/interval displays use fixtures because no corresponding compiled bundle is configured. [Current product-display validation](validation/compiled-products-summary.json)

Remaining production work is supplying the intended existing compiled release/map bundles and choosing the future public host. Those artifacts and hosting choices are external inputs; the read-only display and WSGI entry point are ready for them. Scientific generation/adoption and actual publication remain separate actions.


## Navigation and complete filtered exports

Acceleration browsing now combines name/alias search, environment and method filters, optional separate rows for both methods, and 25/50/100-row pages. The default remains one row per pulsar with binary first and spin as fallback; that ordering is display behavior, not scientific fit adoption. List values now retain their exact compiled strings without four-decimal float formatting.

**Download filtered selection CSV** exports the complete matching scope independently of pagination. Reference exports retain the chosen displayed method rows; compiled-release selection exports retain one original-schema row per selected pulsar, including both method columns and full provenance. Existing complete science-CSV downloads remain byte-for-byte unchanged. Filtered responses identify their source acceleration and timing hashes in HTTP headers.

Coverage now paginates its HTML list without reducing CSV scope. Release comparison supports pulsar-name search, pagination and a filter for literal recorded-row differences, including provenance. This comparison makes no numerical significance or scientific preference claim.

Pulsars appearing only in the compiled acceleration dataset now have detail/provenance pages even when no timing record is indexed. Timing comparison and original-fit downloads remain unavailable for those entries. Visiting these pages leaves the timing snapshot counts unchanged.

Validation: 59 unit/Flask tests; full compiled-catalog route checks pass. On the current real snapshot, selection CSV retains all 68 reference-method values/uncertainties exactly and the missing-coverage CSV retains all 292 rows even when paging arguments are supplied. [Navigation validation](validation/catalog-navigation-summary.json)

The defined read-only display/navigation features are implemented. Remaining production inputs are the intended existing compiled acceleration/map bundles and the future hosting configuration/publication action. No scientific products were generated to fill missing inputs; candidate collection remains deferred.


## Startup and compiled-input consistency

Only the timing-inventory setting is needed to load a complete snapshot bundle: adjacent field-lineage, correlation and roster indexes are now loaded automatically. Explicit overrides remain supported, but a verified bundle requires the index bytes to match its declared fingerprints. Relocating identical files is supported; unrelated overrides fail startup. Standalone inventory configurations retain their existing source-record checks. Readiness reports the index fingerprints, correlation-product count and resolved lineage-field count.

Active-release pages, historical views and downloads now consume the same validated cached records and byte payloads. Release loading rejects duplicate CSV columns, short/extra cells, duplicate normalized names and malformed embedded provenance/context JSON. An active release must also supply its method value/uncertainty columns. These are structural checks: no values, units, uncertainties or eligibility rules are changed. Already running apps keep their validated cached release consistent if source files are changed on disk; a fresh startup verifies the new inputs.

Validation: 64 unit/Flask tests and the full compiled-catalog route check pass. With only `PSR_TIMING_INVENTORY`, the real snapshot loads all 151 correlation products and 18 lineage-field links and preserves all 68 reference-method export values. [Current startup validation](validation/catalog-startup-summary.json)


## Dataset context and readable definitions

**About the data** (`/about`) describes the configured timing and acceleration datasets, inventory record counts, input verification and supporting-index fingerprints. `/catalog.json` supplies the same profile as schema-versioned JSON. The page explicitly distinguishes published Donlon reference values from an active compiled release and explains that alternate fits/counts are not independent measurements or adoption decisions. It exposes no local filesystem paths.

Compiled release pages now link to readable data dictionaries. Definitions, units and missing-value descriptions are reproduced from the release's original dictionary, whose exact JSON remains downloadable. Dictionary checks bind the version and complete column set to the science CSV and reject duplicate or malformed descriptions. These are schema/association checks, not changes to any scientific values or definitions.

Validation: 67 unit/Flask tests and full catalog route checks pass, including the new overview routes. The current real overview correctly identifies Donlon v3 reference acceleration data, 1,022 timing pulsars, 2,648 parameter files, 135 table columns, 151 correlation products and 18 lineage links. [Overview validation](validation/catalog-overview-summary.json)

The app-side production display plan is implemented. The remaining inputs are actual compatible compiled acceleration/map bundles and the selected public hosting configuration; public deployment remains a separate action. No scientific products were generated to fill absent inputs.


## Existing rc.20 preview reproduced with real app validation

The approved preview builder and recorded `primary-fit-decisions.json` were sufficient to reproduce `build/releases/0.1.0-rc.20/` against the current timing snapshot. No new scientific fit, model or uncertainty choice was made. The original pinned Donlon CSV was retrieved and its expected checksum enforced by the builder. Existing seed 0 and 10,000 joint draws per estimate were retained.

This uncovered a real software failure: expanded provenance fields exceeded Python CSV's 128 KiB default. A shared large-field reader now preserves these fields across joint export, release validation and app loading. The largest real field exceeds the former limit; no provenance was shortened or discarded. The parser helper is included in the generated methods fingerprints.

The real bundle contains four pulsars and five method estimates: three already approved binary references (J0437−4715, J1231−1411, J1909−3744), the existing J1909−3744 spin diagnostic and the excluded apparent J2043+1711 binary diagnostic. The app checks now verify actual components, position metadata, exact fit links, stored intervals and all six original downloads against the compiled files. All 50,000 stored joint draws retain their existing roles. This remains a candidate preview, not a newly approved primary release.

Validation: 68 tests and the full real-release catalog check pass. The reusable checker now accepts `--release` to test actual compiled bundle downloads and method-provenance exports in addition to timing and correlation routes. [Reproduction and app evidence](validation/rc20-reproduction-summary.json)

Remaining production work: supply a compatible existing scientific map bundle and select/configure the future host before explicit publication. The original scientific gates for any primary release remain unchanged. The absence of a map bundle is not addressed by inventing a map or rerunning the legacy field model.
