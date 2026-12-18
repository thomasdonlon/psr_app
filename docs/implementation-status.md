# Implementation status — November 30, 2026

Current priority is **public app display using existing compiled data**, per [the agreed production plan](production-plan.md). Reviews remain agent/CLI workflows; no browser decision interface, dedicated installer or browser-level validation project is required. Candidate collection can resume later.

The app now has unified pulsar acceleration/provenance panels, raw timing-fit comparison, retained-release browsing and comparison, and paginated/sortable timing navigation. Components are displayed from compiled exports with their native units; no new accelerations or missing corrections are calculated. [Display validation](validation/production-display-summary.json)


The active plan is in [the project audit](audit.md), [primary catalog requirements and decisions](primary-catalog.md), and [discovery coverage](discovery-roster.md). The ignored `project_plan.md` is absent from this checkout. Scientific calibration changes remain outside the display implementation scope.

The latest complete timing snapshot is **`build/november-sources-snapshot-2026-11-30/`**. All **92 registered artifacts** pass their checksums. It contains **2,648 timing files, 135 publication-table columns and 151 correlation products**, covering **1,022 distinct pulsars**. Against the unchanged ATNF roster and field threshold, **315 of 607 below-threshold candidates have indexed timing**, leaving **292 source gaps**. This measures timing-source coverage, not acceleration eligibility or global literature completeness.

The November search led to three primary-source additions outside the pinned roster: J1840+1102, J1912−1215 and J2053+6905. PAD now indexes an author-linked SCOPE parameter file and three separately attributed timing-table columns. Source discrepancies and model context are retained: the SCOPE original declares TCB/TT(TAI)/DE405 and differs from its table's fit-quality value; its unflagged zero PBDOT remains flagged. APOLLO's table DM measurement and fixed timing-fit DM are recorded separately. J2053's radio fit is not uniquely phase connected, uses session jumps and assumes zero eccentricity; its reported redback classification accompanies the existing spider review. No optical masses or distances were merged into the radio fit. [Source verification](validation/november-source-verification.json)

Earlier GBNCC evidence is preserved. Five numerically matched provisional names collide with separate pinned ATNF identities and remain held; another 33 paper IX associations and two paper II model associations remain pending. No roster entries were merged. [GBNCC identity evidence](validation/gbncc-ix-identity-check.json) · [Collection record](discovery-roster.md#gbncc-provisional-identity-verification)

The Coverage tab and CSV retain the 607-name cohort and its 292 missing sources. New sources outside ATNF are accessible through the Timing catalog without assigning a roster field screen. The current offline gap queue is `build/discovery/november-sources-gap-run/`. [Launch the latest snapshot](catalog-web.md#launch-the-latest-timing-snapshot).

Date-window discovery retains exact provider responses, hashes, request budgets and incomplete searches. The November pilot has 55/55 arXiv query results and 25/867 Crossref results, totaling 80 publication identifiers. `catalog.discovery_reassessment` now reuses those responses against a newer verified snapshot without network requests or changes to the original search run. It preserves the search configuration separately from the assessment snapshot, checks raw response hashes, and recognizes indexed citations through both metadata DOIs and arXiv URLs. Current reassessment is `build/discovery/november-sources-reassessment.json`.

Current primary evidence is **`build/november-sources-reviewed-context-2026-11-30.json`**, with **`build/november-sources-review-packet-2026-11-30/`**. All eight recorded rule approvals are reused; individual fit decisions remain blank. The existing orbital diagnostic still evaluates 89 intact fits for 13 systems. No primary fits were newly adopted, no spin calibration was refitted, and no primary acceleration release was published. The latest acceleration preview remains rc.20, with its existing exclusions and review dispositions preserved.

Validation: **68 tests pass** with `.venv/bin/python -m unittest discover -s tests -q`. The full web check passes **1,022 comparison pages, 2,783 solution pages, 1,022 timing CSVs, 2,648 exact parameter downloads, 151 exact embedded-model downloads, 151 correlation detail pages and evidence exports, and thirteen catalog/coverage/release/health/map/selection/overview requests**. Source, code and output fingerprints are in [the workflow summary](validation/november-sources-workflow-summary.json). Earlier snapshots, search runs and validation reports remain intact.


The latest display pass adds correlation evidence pages/JSON, exact provenance-to-fit links, recorded sky-position fields and verified historical-release companions. `catalog_wsgi:application` requires catalog configuration and exposes no legacy live-calculation routes. `/health` reports data readiness and fingerprints. The current snapshot passed all correlation and embedded-model checks. [Current display/hosting evidence](validation/compiled-evidence-summary.json)


Compiled map display is now implemented with an optional fingerprint-bound PNG/JPEG/PDF manifest, original downloads and provenance. The gallery is empty until a compatible existing bundle is configured. Acceleration cards also display stored joint-uncertainty quantiles with their original labels/model/status, bound to a complete exact fit identity. Neither path generates scientific products. [Latest compiled-product validation](validation/compiled-products-summary.json)


Acceleration browsing now has alias search, pagination and optional rows for both methods. Filtered selection CSVs remain complete across pages and preserve compiled provenance columns; list values retain exact recorded precision. Coverage and release comparison also paginate, with name/difference filtering for release comparisons. Acceleration-only records have details pages without changing timing counts. [Latest navigation validation](validation/catalog-navigation-summary.json)


Startup now auto-loads and checksum-binds adjacent evidence indexes. The real bundle loads all 151 correlation products and 18 lineage links with only the timing-inventory setting. Active/historical release views and downloads share one validated cache; malformed CSV structure and embedded JSON fail startup. Recorded scientific values remain unchanged. [Latest startup validation](validation/catalog-startup-summary.json)


The public overview (`/about`, `/catalog.json`) now identifies configured datasets, record counts, verification and fingerprints. Release dictionaries are readable with version/column bindings verified against the compiled CSV. Current data remain explicitly labeled as reference acceleration values. [Latest overview validation](validation/catalog-overview-summary.json)


The existing rc.20 preview has been reproduced using recorded scientific decisions and verified through the real app: four pulsars, five method estimates and 50,000 stored joint draws. Three binary references retain approved status; the J1909 spin and J2043 apparent-binary diagnostics retain their existing gates/exclusion. A real CSV field-size failure was fixed without truncating provenance. All six compiled downloads and all five component/provenance/interval displays pass. [Current reproduction evidence](validation/rc20-reproduction-summary.json) · [Launch the real preview](catalog-web.md#launch-the-reproduced-rc20-preview)

Next, supply a compatible existing scientific map bundle and select/configure the future public host before explicit deployment. The compiled release display is now validated with real products, not just fixtures. No new scientific fit choices, calibration assumptions or primary release were adopted. Candidate collection remains deferred.
