# Source and workflow validation — November 30, 2026

These reports record implementation checks, not scientific adoption or acceleration validation.

**Current GBNCC expansion:** [gbncc-workflow-summary.json](gbncc-workflow-summary.json) records the latest complete snapshot, review packet and code fingerprints. [gbncc-source-verification.json](gbncc-source-verification.json) checks the 77 original timing files against the pinned Git tree and records the mislabeled tar container. [gbncc-expanded-coverage-delta.json](gbncc-expanded-coverage-delta.json) compares the same ATNF cohort before and after the batch: 292 to 308 covered, with no coverage losses. The [web check](gbncc-expanded-web-check.json) includes all 151 embedded-model downloads, and [coverage UI check](gbncc-coverage-ui-check.json) confirms that its 299 missing-source rows match the CLI queue. All 30 tests pass. The latest source build has 91 verified artifacts, 2,545 timing files and 132 table columns. Previous restoration reports below are historical.

**Latest complete-input check:** [complete-source-preflight.json](complete-source-preflight.json) verifies all 90 staged artifacts, including the user's TRAPUM download. [complete-snapshot-check.json](complete-snapshot-check.json) verifies the rebuilt snapshot; [complete-catalog-web.json](complete-catalog-web.json) checks its source pages and downloads. [complete-workflow-summary.json](complete-workflow-summary.json) records the snapshot and review-packet hashes, current counts and remaining collection scope. Generated products are under `build/complete-snapshot-2026-11-30/`, `build/complete-primary-review-2026-11-30.json` and `build/complete-review-packet-2026-11-30/`. The previous restoration reports below are historical.

Follow-up NANOGrav verification is saved in [nanograv-verification.json](nanograv-verification.json) and [nanograv-source-preflight.json](nanograv-source-preflight.json). Both downloaded archives match their pins and yield the expected timing inventories. All 151 v2.1.0 correlation products and embedded models are readable and pass the existing numerical matrix checks. The latest staging count is 82 available artifacts and eight missing TRAPUM files. The inventories are saved in `build/nanograv-verification/`.

The latest follow-up is recorded in [restored-source-audit.json](restored-source-audit.json), [restored-source-preflight.json](restored-source-preflight.json), [with-roster-audit-integrity.json](with-roster-audit-integrity.json), [restored-catalog-web.json](restored-catalog-web.json), and [restored-workflow-summary.json](restored-workflow-summary.json). The original reports below retain the earlier restoration baseline. `restore-*.json` reports preserve the subsequent archive and PPTA downloads. The [remaining-input guide](../restore-remaining-inputs.md) contains commands and outstanding access limitations.

| Report | Scope |
| --- | --- |
| [47tuc-c-retrieval.json](47tuc-c-retrieval.json) | Two published original files, both matching existing pins |
| [47tuc-retrieval.json](47tuc-retrieval.json) | 37 further original files, all matching existing pins |
| [source-preflight.json](source-preflight.json) | Current registry: 39 staged artifacts available, 51 absent; 131 table columns structurally validated |
| [source-audit.json](source-audit.json) | Available-source inventory and review-output checksums; 145 distinct pulsars, not full-roster coverage |
| [catalog-web.json](catalog-web.json) | Rendering and downloads checked against the exact available-source timing inventory |

Original files are retained in the ignored project `artifacts/` directory. Generated review products are in the ignored `build/source-audit/2026-11-30/` directory. Neither directory should be treated as a published release. Previous staging under `/private/tmp` had directories and broken links but no usable original artifacts at the checked locations. The preflight makes this missing-input state explicit.

Reproduce the source checks from the repository root, choosing a new output directory:

```sh
python3 -m catalog.retrieve catalog/47-tuc-c.json artifacts retrieval-c.json
python3 -m catalog.retrieve catalog/47-tuc-timing.json artifacts retrieval-47tuc.json
python3 -m catalog.snapshot_check preflight artifacts preflight.json
python3 -m catalog.source_audit artifacts build/new-source-audit
.venv/bin/python -m unittest discover -s tests -v
```

Preflight exits with status 1 until all required artifacts are present; it still saves its report. The source audit can proceed while those artifacts are missing. Its checksums bind each generated review product to the input manifest and inventory bytes. The generator checksum identifies the audit implementation. The checked-in table transcriptions are reused unchanged.

For web checks, the isolated environment used Python 3.14.5 and Flask 3.1.3. Tests use Flask's local client without opening a server. The additional actual-source check requested every numbered solution page and pulsar timing CSV from the generated source-audit inventory, then compared the SHA-256 of every downloadable parameter file with its inventory record. It does not test acceleration calculations, covariance reconstruction, full-roster environment classification or publication eligibility.

The follow-up web check is now reproducible with:

```sh
.venv/bin/python -m catalog.web_check build/source-audit/with-roster-2026-11-30/timing.json build/restored-web-check.json
```

It checked 2,053 solution pages, 915 timing CSVs, 1,922 exact parameter downloads and four catalog landing pages. The regression suite has 23 passing tests. The available-source audit can now include an opt-in verified roster, and its scope and checksum associations are checked before collection or serving. It still omits cross-release field lineage and correlation products. Its 285/607 below-threshold coverage is explicitly limited to available sources; it does not replace the unreconciled historical full-snapshot count.
