# Pulsar Acceleration Database (PAD)

The Flask app can serve a local research catalog from a staged timing inventory. It offers name and alias lookup, source-specific timing values and citations, CSV export, and original parameter-file downloads. With the optional supporting indexes, pulsar pages also show inferred field-level provenance and link correlation products to their embedded timing models.

Install Flask and run the existing app entry point with the path to a built inventory. Generate that snapshot through the [archive and table build commands](discovery-roster.md#nanograv-15-year-releases).

```sh
python3 -m pip install 'flask>=2.3.0'
PSR_TIMING_INVENTORY=expanded-ng15.json \
PSR_CORRELATION_INVENTORY=ng15-correlations.json \
PSR_FIELD_LINEAGE=catalog/j1909-field-lineage.json \
python3 -m flask --app app run --host 127.0.0.1 --port 5059
```

Open `http://127.0.0.1:5059/`. On macOS, AirPlay Receiver can answer `localhost:5000` with an empty HTTP 403. The launch command uses a different port and binds Flask to the IPv4 loopback address.

Adjacent `correlations.json`, `field-lineage.json` and `discovery-roster.json` are loaded automatically. An isolated timing inventory without those indexes still provides timing access. Explicit index paths are optional; when the inventory belongs to a verified snapshot, their bytes must match the bundle fingerprints. The lineage manifest requires both cited and antecedent timing records. The app caches validated inputs at startup; restart to load changed inputs.

The timing catalog is read-only and requires no legacy database. This mode makes the catalog the main page and omits the field-mapping routes. Existing installations without a timing inventory continue to use the legacy application. The catalog displays published inputs and data products. Its pilot coverage and the status of scientific validation are documented in the [discovery roster](discovery-roster.md).

## Launch the latest timing snapshot

The current snapshot includes automatically loaded roster, field-lineage and correlation indexes:

```sh
PSR_TIMING_INVENTORY=build/november-sources-snapshot-2026-11-30/timing.json \
.venv/bin/python -m flask --app app run --host 127.0.0.1 --port 5059
```

Open `http://127.0.0.1:5059/coverage` for the new **Coverage** tab. Its default includes all 607 below-threshold roster entries: 315 with indexed timing and 292 without it. The filters select indexed or missing timing, uncertain/unavailable field estimates, individual clusters, field pulsars, and names or aliases. **Download selection CSV** uses the same filters and includes derivative citations, the ATNF database fingerprint and timing-inventory fingerprint. The roster's field screen describes discovery scope; acceleration eligibility requires its own checks. Unavailable field estimates remain accessible in their filter.

Coverage is available when a discovery roster is configured or present beside `timing.json`; it is hidden for a standalone timing inventory. A roster built against a different timing inventory is rejected. The existing Timing and Accelerations defaults remain field pulsars. Coverage defaults to the full environment so its counts match the selected discovery cohort.

## Published acceleration lists

The **Accelerations** tab has **Binary** and **Spin** checkboxes and a CSV download for the current selection. Both are checked by default, giving one result per pulsar across 53 pulsars. The combined view uses the binary result when available and the spin result otherwise. Select just one method to see the corresponding 27 binary or 41 spin entries. The values preserve the numeric strings from Donlon et al. v3. Links to PAD timing records are shown where available. The values and uncertainties come from the pinned publication dataset, and may differ from values calculated using a newer timing fit. [Reference paper](https://arxiv.org/abs/2501.03409) · [Pinned dataset](https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/blob/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv)

The reference pages use the checked-in [reference snapshot](../catalog/donlon-v3-accelerations.json) and require no additional launch option. To reproduce it from the source CSV, run:

```sh
curl -fL https://raw.githubusercontent.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv -o donlon-v3.csv
python3 -m catalog.reference_accelerations donlon-v3.csv reproduced-accelerations.json
cmp catalog/donlon-v3-accelerations.json reproduced-accelerations.json
```

## Preview a versioned science release

Build the review and candidate with the [release candidate commands](primary-catalog.md#first-end-to-end-release-candidate). Start PAD with both paths from that build.

```sh
PSR_TIMING_INVENTORY=/path/to/pad-snapshot/timing.json \
PAD_ACCELERATION_RELEASE=/path/to/0.1.0-rc.10 \
python3 -m flask --app app run --host 127.0.0.1 --port 5059
```

In **Accelerations**, the checkboxes filter the page. **Download science CSV** exports the complete candidate with both methods. Release metadata documents the version, input hashes, export checksums, and changelog. The data dictionary describes the CSV columns and units. PAD verifies the exports and timing snapshot at startup. With `PAD_ACCELERATION_RELEASE` unset, the page and CSV serve the Donlon v3 reference.

## Filter field and cluster pulsars

Timing and Accelerations default to **Field pulsars**. The **Environment** dropdown also offers each indexed cluster, **All clusters**, and **Full catalog**. Timing search combines the selected environment with the name or alias query. The Donlon reference CSV follows the selection. The versioned science CSV remains a complete release download.

PAD automatically reads `discovery-roster.json` alongside `timing.json`. Set `PSR_DISCOVERY_ROSTER` if the roster is stored elsewhere. Rebuild the snapshot to populate the position records and offset provenance.

Cluster timing pages and their CSV exports show the projected angular separation from the published center when both positions are available. PAD uses a great-circle separation of the reported J2000 coordinates. For 47 Tucanae, the roster has usable offsets for 22 of the 23 indexed pulsars. The ATNF position for 47 Tuc aa coincides with the cited cluster center, so PAD marks that offset unavailable pending a verified pulsar position. [47 Tuc center used in the timing analysis](https://doi.org/10.1093/mnras/stx1533)


## Unified pulsar details and fit comparison

Each pulsar page shows both acceleration methods when present in the configured acceleration dataset. It preserves exact central-value/uncertainty strings, status and exclusion labels. Recorded correction components appear in expandable tables with native units: observed period derivative, Shklovskii contribution, GR or intrinsic-spin contribution, parallax, distance and estimator, and uncertainty method. Full source-fit/input provenance is expandable and downloadable as method-specific JSON. Selecting a timing record does not change the acceleration's recorded inputs.

With no compiled release configured, Donlon v3 reference values and their citation/dataset provenance are displayed. Those reference records do not contain correction components; the app explicitly marks them unavailable. It does not infer components from whichever timing fit is currently selected.

Use **Compare timing fits** to select any two records for a pulsar. The comparison retains file fit/error tokens and line numbers, all duplicate parameter occurrences, native units, publication-table roles/notes, source hashes and published context. It reports missing fields distinctly from measured zero. No unit normalization, fit ranking or adoption is performed.

The Timing index now has source-type filters, name or record-count sorting and 25/50/100-row pages. Filters are preserved in paging links. Per-pulsar timing CSVs retain all indexed records.

## Retained compiled releases

`/releases` displays the active compiled release, when configured, and optional historical releases. Configure `PAD_RELEASE_ARCHIVE` as a directory containing one subdirectory per retained release, each with `release.json` and `science.csv`, plus `data-dictionary.json` when declared in the manifest. Checksums, version uniqueness and unique pulsar rows are verified at startup. No release is made active by its archive position or version number.

`PAD_ACCELERATION_RELEASE` continues to select the active release and must match the configured timing snapshot. Historical releases may reference older snapshots: their detail pages preserve those fingerprints and provide exact downloads without relabeling them as current. The release comparison displays recorded values, uncertainties and statuses for both methods, with links to each version's full metadata and downloads. The history browser also serves declared distance and joint-uncertainty companions after checksum and release-binding checks. Companion paths must stay within the retained bundle.

The existing rc.20 preview is now reproduced at `build/releases/0.1.0-rc.20/` and has been verified with the real app. It is opt-in; the default still uses reference values. It retains its previously approved and diagnostic dispositions and is not a primary release. [Production plan](production-plan.md)


## Correlation evidence and recorded positions

Each correlation product on a pulsar page links to **Correlation evidence**. The detail page displays the compiled parameter labels/scales with their archived units, selected correlation coefficients, stored numerical checks and packaged-model comparison. Embedded timing-model fields retain their raw values and flags. **Download indexed evidence JSON** exports the original compiled record and the active timing fingerprint; **Exact embedded model** retains the existing byte-checked model download. These fields belong to that product's embedded fit, and do not imply compatibility with the selected standalone timing record.

Acceleration cards show recorded sky coordinates, reference frame, position epoch and timescale when present in the compiled science CSV. They perform no coordinate transformation. **Exact source timing record** appears only when the provenance includes a complete identity matching exactly one indexed timing record. A filename alone is insufficient.

## Read-only hosting entry point

For future public hosting, load the WSGI callable `catalog_wsgi:application` with the existing catalog environment variables. The timing inventory setting is mandatory; missing configuration fails before any legacy database or live calculation route is initialized. The ordinary local Flask launch remains available. Loading the WSGI callable does not start or publish a server.

`GET /health` returns readiness, compiled-record counts, timing fingerprint and active acceleration dataset/version. It contains no local paths and performs no scientific calculations. Startup retains the existing snapshot/release integrity checks. The local entry point was verified against the current 1,022-pulsar snapshot; deployment and compatible compiled field-map integration remain future work.


## Display existing compiled maps

The **Maps** tab lists configured compiled plots and links their original files and provenance. PNG/JPEG plots have inline previews; PDFs are downloadable. With no products configured, the page shows an explicit empty state. Legacy galaxy background images are not automatically presented as scientific maps.

Set `PAD_MAP_PRODUCTS` to an existing JSON manifest, with plot files beside it. The manifest shape is:

```json
{
  "inputs": {
    "timing_inventory_sha256": "SHA256_OF_THE_INPUT_TIMING_INVENTORY",
    "acceleration_dataset_sha256": "SHA256_OF_THE_INPUT_ACCELERATION_DATASET"
  },
  "products": [{
    "id": "face-on",
    "title": "Recorded product title",
    "caption": "Recorded description, units and coordinate convention",
    "file": "field-face-on.png",
    "sha256": "SHA256_OF_THE_EXISTING_PLOT",
    "provenance": {"origin": "Recorded publication or generating-run identity", "review_status": "Recorded status"}
  }]
}
```

Use fingerprints from the product's recorded inputs. The app requires them to match the current `/health` timing and acceleration fingerprints. The acceleration fingerprint is the active science CSV hash, or the checked-in Donlon reference JSON hash when no release is active. Product files must remain within the manifest directory, including after symlink resolution. A changed file, incompatible input binding or unsupported format fails startup before serving. JSON provenance downloads include the original product record, input bindings and manifest fingerprint. This is evidence of byte/input association, not scientific approval of a map.

## Display stored joint-uncertainty summaries

When a configured release includes a verified joint-uncertainty companion, acceleration cards show its recorded quantile tables, model text and status. Quantity labels retain their stored units and coordinate conventions; quantiles are labeled with the exact probabilities from the report. Full interval metadata remains expandable and in the provenance export. No resampling, quantile calculation or coordinate transformation occurs.

Interval values require the companion's complete fit identity to equal the estimate's recorded fit identity. A mismatch is visible without attaching those intervals to another fit. Reports with pending status retain that status and reason. Missing products remain unavailable rather than being estimated from marginal errors or a different timing record.


## Acceleration search and filtered downloads

The Accelerations view supports name/alias search, environment/method filters and 25/50/100-row pages. Choose **Both methods as separate rows** to view every selected method, or retain the default **One per pulsar (binary first)** display. The default is a display order and does not adopt a preferred scientific fit. Recorded acceleration and uncertainty strings retain their original precision on the list.

**Download filtered selection CSV** exports all matches across every page. With reference data, it exports the selected displayed method rows. With a compiled release, it preserves the science-CSV schema and both methods/provenance for every selected pulsar; selecting both methods does not duplicate compiled rows. Excluded apparent accelerations follow the view's existing inclusion control. Empty selections export headers only. The original complete science CSV remains a separate exact-byte download.

`X-PAD-Acceleration-Dataset-SHA256` and `X-PAD-Timing-Inventory-SHA256` response headers identify the filtered export's source datasets. These are input fingerprints, not a claim that a filtered subset has the full source file's checksum.

Coverage pagination likewise leaves **Download selection CSV** complete. Release comparison offers name search, paging and **Recorded rows differ (including provenance)**. The difference filter compares stored CSV entries literally; it does not test statistical significance or normalize quantities across different scientific contexts.

Acceleration-only pulsars have unified detail and provenance pages even if their timing records are not indexed. Such pages explicitly state the missing timing coverage and do not provide invented timing records or fit-comparison links.


## Startup validation and cached releases

Verified bundles bind explicitly configured supporting indexes to their manifest checksums, including relocated files. A different index requires a correspondingly rebuilt/pinned bundle; it cannot silently replace evidence for the active snapshot. `/health` lists supporting-index fingerprints, correlation-product count and lineage-field count.

Compiled science CSVs are checked for duplicate headers, malformed/ragged rows, missing or duplicate pulsar identifiers and malformed embedded provenance/context JSON. Provenance JSON must be an object; context JSON must be an object or array. Original string tokens and missing values remain unchanged. Active releases must supply both methods' acceleration/uncertainty columns, even when individual values are empty. Structural failures are reported before pages are served.

The active release, history pages and downloads share one validated in-memory cache. Editing a bundle while the app is running does not switch or partially refresh the displayed release. Restart after supplying a changed bundle so its checksums and input bindings are verified together. No scientific recalculation takes place on startup or refresh.


## Understand the configured data

**About the data** shows timing-record counts, source-verification status, supporting-index fingerprints and the active acceleration dataset. The JSON counterpart is `/catalog.json` (`schema_version: 1`). Counts describe inventory records and exact citation identifiers; alternate fits and overlapping releases are not silently treated as independent measurements. Reference-value displays are explicitly identified as published comparison values rather than recalculations from the currently selected timing fit.

A retained release with a declared data dictionary has a **Read the data dictionary** link on its detail page, at `/releases/<version>/dictionary`. The app displays the original column definitions and missing-value convention and keeps the exact dictionary JSON download. Startup checks the dictionary's release version, unique column descriptions and complete column set against its science CSV. No descriptions or units are inferred for releases without a dictionary.


## Launch the reproduced rc.20 preview

The current checkout now contains a real compiled preview with correction components, exact provenance, source-fit links and stored joint intervals:

```sh
PSR_TIMING_INVENTORY=build/november-sources-snapshot-2026-11-30/timing.json \
PAD_ACCELERATION_RELEASE=build/releases/0.1.0-rc.20 \
PAD_RELEASE_ARCHIVE=build/releases \
.venv/bin/python -m flask --app app:create_catalog_app run --host 127.0.0.1 --port 5059
```

This preview contains four pulsars and five method estimates under the recorded decisions. J2043+1711 remains excluded from the default Galactic view and is available through the existing inclusion control and its pulsar page. J1909−3744's spin result remains diagnostic. Omitting `PAD_ACCELERATION_RELEASE` retains the published reference view. No default dataset has been silently switched.

Validate the real bundle through Flask's local client without starting a browser or public server:

```sh
.venv/bin/python -m catalog.web_check build/november-sources-snapshot-2026-11-30/timing.json build/rc20-display-check.json --release build/releases/0.1.0-rc.20
```

To reproduce the existing preview in a fresh directory, use the already pinned reference input and recorded review:

```sh
mkdir -p build/reproduced-releases
.venv/bin/python -m catalog.release_candidate build/november-sources-reviewed-context-2026-11-30.json artifacts/donlon-v3-pinned.csv build/reproduced-releases/0.1.0-rc.20 --roster build/november-sources-snapshot-2026-11-30/discovery-roster.json
```

The builder retains its scientific configuration, recorded fit decisions and seed. It now reads large provenance CSV fields without the Python default-size failure. Reproduction evidence, input/output hashes and method statuses are in [the reproduction summary](validation/rc20-reproduction-summary.json). Existing primary-release scientific review requirements still apply.
