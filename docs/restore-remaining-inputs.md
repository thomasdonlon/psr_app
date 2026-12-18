# Restored pinned inputs and continuation

The November 30 restoration is complete: all 90 staged artifacts match their existing pins, including the user's NANOGrav downloads and TRAPUM supplement. Originals remain in the project's ignored `artifacts/` directory. See [the final preflight](validation/complete-source-preflight.json) and [complete snapshot summary](validation/complete-workflow-summary.json). The complete snapshot is `build/complete-snapshot-2026-11-30/`; its fresh review packet is `build/complete-review-packet-2026-11-30/`. This is input restoration; no scientific selection or primary adoption has changed. The earlier retrieval instructions and partial-run notes below are retained for reproduction and history.

## NANOGrav archives

Both archives are now downloaded and verified, at 551,135,371 bytes (v1.0.1) and 638,719,668 bytes (v2.1.0). They yield 220 and 318 indexed timing models, respectively, and v2.1.0 supplies 151 readable correlation products. All checksums and matrix numerical checks pass. See [the verification report](validation/nanograv-verification.json). The original time estimate was conservative; the user reports both downloads completed in less than five minutes. The commands below can be rerun to verify the installed bytes without redownloading them.

Run from the repository root:

```sh
python3 -m catalog.retrieve catalog/nanograv-15yr-v1.0.1.json artifacts docs/validation/restore-nanograv-v1.json
python3 -m catalog.retrieve catalog/nanograv-15yr-v2.1.0.json artifacts docs/validation/restore-nanograv-v2.json
```

Each command installs only checksum-matched bytes and returns status 1 if unsuccessful. Rerunning verifies an installed archive without redownloading it. An interrupted, uninstalled download currently restarts from the beginning; byte-range resume is not implemented.

## TRAPUM supplement

The eight pinned original parameter files are now present and verified. The user downloaded the supplement through the publisher page and extracted it to `artifacts/stag406_supplemental_files/`. The registered eight MSP files match their SHA-256 pins. The six additional slow-pulsar files and observing logs remain in the downloaded directory and are outside the current ingestion patterns. The earlier publisher access failure is preserved in the [resolution report](validation/trapum-supplement-resolution.json). No replacement timing values were inferred.

If the original supplement is available locally, place the eight unchanged files under `artifacts/stag406_supplemental_files/` with the filenames in `catalog/trapum-uhf-supplement.json`. The preflight checks their existing SHA-256 pins. If direct public file URLs become available, add a `files_urls` mapping with those same filename keys, retain the pinned hashes and source landing page, then use `catalog.retrieve`.

## Continue from the complete snapshot

The complete roster has timing coverage for 292 of 607 below-threshold names. Its remaining 315-name queue is prepared offline at `build/discovery/complete-gap-run/`. Start bounded live work against this exact snapshot with:

```sh
python3 -m catalog.collect build/complete-snapshot-2026-11-30 build/discovery/complete-gap-run \
  --unindexed --field-screen below_threshold --max-queries 2
```

This matches the new run's default arXiv and Crossref provider plan. The earlier partial-audit run below is retained as historical evidence and should not be relabeled as a complete-snapshot search.

## Earlier partial-restoration run

The completed available-source audit is in `build/source-audit/with-roster-2026-11-30/`. Its 285 covered below-threshold ATNF entries leave 322 in the current partial gap queue. The older rc.20 documentation records 280 covered entries; the difference is not yet reconciled to a complete historical snapshot and should not be interpreted as newly discovered pulsars.

The bounded Crossref pass made two successful metadata requests and produced no exact-name publication matches among the returned items. Its queue groups 322 uncovered names into 142 ATNF derivative-reference leads, all requiring source verification. One query's results are truncated, and 321 pulsars still have incomplete query plans. Resume the saved plan with:

```sh
python3 -m catalog.collect build/source-audit/with-roster-2026-11-30 build/discovery/restored-gap-run \
  --unindexed --field-screen below_threshold --provider crossref --max-queries 2
```

The audit fingerprint and partial-source scope stay in the collection packet. A new audit requires a new collection run directory. Do not copy a previous run's metadata to force it onto changed inputs.

After restoring inputs, choose fresh output directories:

```sh
python3 -m catalog.snapshot_check preflight artifacts build/restoration-preflight.json
.venv/bin/python -m catalog.build_snapshot artifacts build/restored-snapshot --with-correlations
python3 -m catalog.snapshot_check verify build/restored-snapshot build/restored-snapshot-check.json
python3 -m catalog.primary_review build/restored-snapshot build/restored-primary-review.json
.venv/bin/python -m catalog.web_check build/restored-snapshot/timing.json build/restored-web-check.json
```

The isolated environment already includes Flask, NumPy and h5py. Correlation indexing still checks the embedded timing models and preserves their uncertainty metadata. Rebuilding and passing software checks do not adopt new acceleration fits or approve a spin-calibration refit.
