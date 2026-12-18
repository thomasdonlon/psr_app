# Primary acceleration catalog

PAD will publish a central, versioned catalog with one row per pulsar that has an adopted acceleration. Each row will describe the current synthesized timing inputs and the associated binary or spin acceleration. When both methods are available, keep both results and their method labels in the same row. Retain the original source fits in the timing inventory so each adopted value can be traced back to its published measurement.

A primary release will provide one science CSV, a version identifier and a changelog. Changes to adopted parameters, provenance, or accelerations will produce a new version and changelog entry, with prior releases retained. The release metadata should identify the input snapshot, CSV checksum and methods revision.

The CSV should carry coordinates and reference frame or epoch, spin and orbital values, proper motion, the adopted parallax or distance and its method, orbital masses or eccentricity where applicable, the correction terms and acceleration values, and reported uncertainties or limits. Include the source fit and publication identifiers needed to recover the adopted values and their available covariance products. Use explicit units and distinguish missing values from measured zeros. For statistical modeling, preserve the reported parallax and its uncertainty, units, and source fit, including zero or negative estimates when reported. Preserve any available parameter correlations with their original fit. A distance is useful for quick use and for cases with a better independent distance constraint. Report it separately with its estimator, inputs and any prior. A distance derived from parallax represents the same measurement.

The published Donlon v3 lists serve as a comparison set. The first primary release is a new catalog that can include updated measurements, technical improvements and pulsars absent from Donlon v3. Recalculate accelerations from reviewed inputs and investigate discrepancies with Donlon v3, including possible inconsistencies between the published accelerations and input values. The primary release follows an adopted-input review and validation of the binary and spin calculations, including review of nonstandard substitutions and combinations. PAD currently displays those published lists and the source timing inventory. It has no primary release yet.

The [rebuildable timing snapshot](discovery-roster.md#rebuild-the-current-timing-snapshot) supplies a pinned input for that work. It has its own manifest and checksums. Its fingerprint identifies a build of source records.

## Input review queue

Generate the review queue from a [rebuilt timing snapshot](discovery-roster.md#rebuild-the-current-timing-snapshot):

```sh
python3 -m catalog.primary_review /path/to/pad-snapshot primary-review.json
```

The output has one entry per pulsar in the union of the timing snapshot and the published reference lists. It keeps both published accelerations where available and includes the provisional magnetic-field screen from the discovery roster when present. It reports each timing file or publication-table column separately with the input values and their locators, fit and uncertainty tokens, available field lineage, and references to correlation products and their own embedded models. Input hashes identify the exact timing snapshot, reference data, and optional supporting indexes. It records timing field presence without deciding whether a parameter was fitted, inherited, measured with sufficient precision, or compatible with a different fit.

| Donlon v3 comparison coverage in the current PAD snapshot | Pulsars |
| --- | ---: |
| Published reference values | 53 |
| At least one indexed timing record | 53 |
| No indexed timing record | 0 |
| Binary reference and orbital period/derivative representation in the same record | 25 of 27 |
| Binary reference with orbital inputs linked through a shared system | 1 of 27 |
| Spin reference and spin period/derivative representation in the same record | 41 of 41 |
| Indexed parameter correlation products | 35 |

The J1933−6211 timing record now links the Parkes and MeerKAT T2 fit to the original spin, astrometric and orbital tables. The orbital period is `12.819406716(1) day` and the observed derivative is `7(1) × 10^-13 s/s`. The tables give both timing parallax and distances derived using orbital decay. Those distances depend on the observable used to estimate the binary acceleration. [Geyer et al. 2023, Tables 2 and 3](https://doi.org/10.1051/0004-6361/202244654)

The review links J0737−3039A and B to their shared orbit while preserving both pulsar timing records. The Donlon reference has identical binary acceleration and uncertainty for both entries. Treat the two entries as one orbital acceleration measurement in science samples. [Kramer et al. 2006, Table 1](https://doi.org/10.1126/science.1132305) · [Kramer et al. 2021, Table IV](https://doi.org/10.1103/PhysRevX.11.041050)

J0218+4232 is the remaining binary reference entry without an indexed orbital pair or shared-orbit link. Donlon v3 lists `PBDOT = (1.40 ± 0.20) × 10^-13 s/s`. The original fit for that derivative remains unverified. The indexed Fermi ephemeris and the checked EPTA and IPTA tables do not report it. [EPTA timing fit, Table 2](https://academic.oup.com/view-large/45559018) · [IPTA DR2, Table A1](https://academic.oup.com/view-large/170082973)

Astrometry, masses, uncertainties, and dependencies still require review before adoption. The B1913+16 transcription also flags the printed Einstein-delay unit for verification.

## Binary input evidence

Each orbital-pair candidate now lists the proper-motion pairs, separate parallax and distance fields, mass-related observables, and readable uncertainty tokens in that same record. The report preserves original values, units, roles, and source locators. Distance estimates explicitly derived from orbital decay are flagged separately because they depend on the acceleration observable. A listed parallax may be fixed, inherited, weakly measured, or correlated with other fit parameters. An uncertainty token records what the source file or table supplies, and its interpretation still depends on the source.

Of the 25 entries with an orbital pair in a single record, 21 also have parallax or distance and a proper-motion pair in at least one such record. The four entries without that same-record combination are J1518+4904, J1738+0333, B1913+16 (J1915+1606), and J2222−0137. These are targets for tracing astrometry and reviewing compatibility with the orbital fit.

Three entries report both component masses in at least one orbital-pair record (J0737−3039A, J1933−6211, and J2222−0137). The report also surfaces Shapiro-delay, mass-function, and other orbital observables for review. The reported component masses may be derived from the timing fit and statistically dependent on each other.

All 25 entries with a same-record orbital pair have at least one candidate with readable uncertainty tokens for both orbital inputs. This check covers the reported marginal tokens. Joint uncertainty information remains tied to its original fit and requires separate verification.

## Candidates for new accelerations

The current snapshot has timing records for 99 pulsars, including 46 outside both Donlon v3 lists. All 46 have a spin period and derivative in one record, and 17 also have an orbital period and derivative representation in one record. Of those 17, 16 are below the provisional magnetic-field threshold and one has an unavailable screen. Across all 99 pulsars, 26 with orbital pairs are absent from the Donlon binary list, including nine in its spin list.

These counts track fields for discovery. An orbital derivative can include changes from binary dynamics, and a spin derivative contains intrinsic spin-down. Each proposed acceleration requires source-model and correction checks. Review scope includes finding more source records for the roster beyond the current 99 indexed pulsars.

### Orbital derivative audit for the 17 candidates outside both Donlon lists

| Indexed evidence | Pulsars |
| --- | --- |
| Explicit `PBDOT` fit flag in at least one timing file | J1446−4701, J1719−1438, J2043+1711 |
| Published `PBDOT` in timing tables | J0348+0432 |
| Explicit `FB1` fit flag with higher orbital-frequency derivatives | J0023+0923, J0636+5128, J1705−1903, J2214+3000 |
| Only unflagged zero `PBDOT` in the indexed orbital-pair records | J0605+3757, J0614−3329, J0709+0458, J1312+0051, J1630+3734, J1643−1224, J1903+0327, J1918−0642, J1955+2908 |

The review preserves each fit flag and higher-order term with its source record. A flag applies to the given timing file. For example, J2043+1711 has a fitted derivative in the NANOGrav timing solution and a fixed copy in the predictive ephemeris. Unflagged zero entries do not establish measurements. An epoch-dependent frequency expansion with higher derivatives requires checking the orbital model and physical interpretation before using its first derivative for a line-of-sight acceleration. [NANOGrav 15-year timing release](https://doi.org/10.3847/2041-8213/acda9a)

The four pulsars with an explicit `PBDOT` fit flag or a published `PBDOT` value are below the provisional magnetic-field threshold. They are candidates for a source-by-source check of orbital dynamics, correction inputs, and parallax provenance. [Parkes PTA DR3](https://doi.org/10.1017/pasa.2023.36) · [J0348+0432 timing fit](https://doi.org/10.3847/2041-8213/adc25e)

### Correction and parallax review for the four new binary candidates

| Pulsar and reviewed fit | Reported parallax | Correction inputs and dependencies |
| --- | --- | --- |
| J2043+1711, NANOGrav 15-year narrowband | 0.6430 ± 0.0431 mas, same fit | The fit reports both proper-motion components and the Shapiro parameters. Donlon et al. (2025) report the derived masses and correction terms, and discuss possible local sources of acceleration. The Gaia parallax of the nearby star belongs to a separate object. [NANOGrav fit release](https://doi.org/10.3847/2041-8213/acda9a) · [Donlon et al. 2025, Table 1 and Sections 2 and 4](https://doi.org/10.3847/1538-4357/adbf90) |
| J1446−4701, Parkes PTA DR3 T2 | 0.4268 ± 0.1846 mas, same fit | Proper motion is from the same fit. The reported orbital derivative, (0.73 ± 3.78) × 10⁻¹⁴ s/s, is consistent with zero. The fit has a projected semi-major axis but lacks measured component masses. Companion mass estimates based on assumed inclination and pulsar mass require review. This black widow also needs a check for intrinsic orbital variations. [Parkes PTA DR3](https://doi.org/10.1017/pasa.2023.36) · [HTRU timing study](https://academic.oup.com/mnras/article/439/2/1865/1014482) |
| J1719−1438, NANOGrav 15-year wideband | −4.1125 ± 0.9153 mas, same fit | Retain the signed parallax and investigate fit systematics before distance inference. Published NE2001 and YMW16 distances differ, and the discovery and HTRU timing studies give a minimum companion mass under assumptions. The derivative and correction inputs need a source-model review before interpretation. [NANOGrav fit release](https://doi.org/10.3847/2041-8213/acda9a) · [HTRU timing study](https://academic.oup.com/mnras/article/439/2/1865/1014482) · [Published DM distance comparison](https://doi.org/10.1093/mnras/stx3157) |
| J0348+0432, combined CHIME and archival fit | −0.035 ± 0.784 mas from Gaia DR3, reported by Saffer et al. | The paper uses a separate 2.1(1) kpc distance from Antoniadis et al. for its kinematic calculation. Preserve the Gaia parallax and the separate distance provenance. The revised masses depend on orbital decay via the GR model, so feeding them back into the GR correction would reuse the target observable. The original spectroscopy-based masses avoid that dependency but have a reported modeling discrepancy that requires review. [Saffer et al., Sections III–IV](https://doi.org/10.3847/2041-8213/adc25e) · [Antoniadis et al. 2013](https://doi.org/10.1126/science.1233232) |

J2043+1711 has the most complete evidence for a first binary benchmark among these four. The current snapshot has NANOGrav correlation products for J2043+1711 and J1719−1438. Their embedded timing models have distinct checksums from the indexed standalone files. Check the embedded parameter values and matrix labels before assigning a covariance product to a candidate.

Reproduce the central-value diagnostic from the rounded Table 1 inputs with `python3 -m catalog.review_binary catalog/j2043-review.json`. The calculation gives Shklovskii and GR terms of `7.283e-14` and `−2.856e-15 s/s`, consistent with the printed terms at their precision. The reconstructed line-of-sight acceleration is 2.37 mm/s/yr, compared with 2.2 ± 0.8 mm/s/yr in Section 2. The central-value difference remains unresolved. The diagnostic uses the reported distance directly and propagates no uncertainty. The paper's peculiar acceleration subtracts a Galactic-model contribution and is a different observable. [Donlon et al. 2025, Section 2 and Table 1](https://doi.org/10.3847/1538-4357/adbf90)

#### J2043+1711 correlation-product and rounding checks

The NANOGrav v2.1.0 narrowband and wideband HDF5 products each contain exactly one label for each of `PB`, `PBDOT`, `PX`, the two proper-motion components, `A1`, `M2`, `SINI`, `EPS1`, and `EPS2`. The checked central-value tokens agree exactly between each product's embedded model and its corresponding standalone fit. The trailing tokens differ. The published parallax–orbital-derivative correlation coefficients are −0.146 (narrowband) and −0.102 (wideband).

The index now retains the matrix labels, sigmas, and unit strings verbatim in matrix order (with sigmas stored as numbers). The narrowband HDF5 labels the sigma units as `1 / (Hz mas)` for `PX` and `1 / Hz` for `PBDOT`. The numerical sigmas are close to the standalone formal errors in mas and s/s, respectively. This supports correspondence of the central timing inputs and leaves a units question for reconstruction of dimensional covariance. Keep the matrix and its embedded model linked and verify the sigma convention before forming a dimensional covariance. [NANOGrav v2.1.0 release](https://zenodo.org/records/16051178)

Using the three printed orbital derivative terms directly gives 2.354 mm/s/yr. Allowing each printed term to vary independently by half its last printed digit at fixed orbital period gives a rounding-only interval of 2.279–2.428 mm/s/yr. This interval excludes the printed central value 2.2 mm/s/yr, even allowing for rounding of that value to one decimal place. The result is consistent within the paper's reported 0.8 mm/s/yr uncertainty. The source of the central-value difference remains open. The same benchmark command emits both the recomputed correction terms and the rounding check. [Donlon et al. 2025, Section 2 and Table 1](https://doi.org/10.3847/1538-4357/adbf90)

## Acceleration context and discrepancy review

The [acceleration context registry](../catalog/acceleration-context.json) records source-linked evidence for systems that may need special handling. The first pass covers 23 pulsars, including 14 reported black widows and four reported redbacks. Three of the redbacks also have observed accretion-state transitions. Other flags cover unusually low-mass companions, a wide companion, a hierarchical triple, and a proposed local perturber. Ten of these pulsars have entries in the current timing review. The remaining thirteen retain their evidence in the same review output so future timing searches can pick them up. The registry is an initial literature pass with incomplete spider coverage.

Each flag carries its source and locator, evidence status, and the acceleration methods for which it warrants review. For spiders, check whether intrinsic orbital changes can contribute to the apparent orbital acceleration. For transitional systems, check the state and epoch of each timing fit. Historical recycling alone does not establish current mass exchange. For J2043+1711, the stellar flyby and wide third companion are competing explanations for a possible local gravitational contribution. The flag does not establish either cause. A context flag prompts review and does not automatically exclude a pulsar from PAD.

Compute PAD accelerations from reviewed, traceable inputs. Record discrepancies against comparable legacy or published values alongside the source, observable, difference, and available uncertainty. Flag large or consequential discrepancies for individual review. Review priorities should also account for shared input data and uncertainty because two estimates need not be statistically independent. Leave the J2043+1711 central-value discrepancy in the benchmark as a low-priority comparison item. Its size relative to the reported uncertainty does not block a traceable PAD estimate.

### J2043+1711 candidate from a single timing fit

Rebuild the input review from a snapshot with correlations, then run the candidate calculation.

```sh
python3 -m catalog.primary_review /path/to/pad-snapshot /tmp/pad-primary-review.json
python3 -m catalog.review_binary catalog/j2043-review.json \
  --primary-review /tmp/pad-primary-review.json
```

The review pins the NANOGrav 15-year narrowband ELL1 file by path, publication, and SHA-256. It keeps the exact fitted parallax, orbital derivative, and other input tokens with their line locations. The calculation uses the reciprocal of the fitted positive parallax as a central-value distance diagnostic (1.5553 kpc). It takes the magnitude of the two fitted ecliptic proper-motion components, computes eccentricity to first order from the Laplace–Lagrange parameters, and derives the pulsar mass (1.5881 solar masses) using the mass function and the same fit's Shapiro parameters.

The resulting line-of-sight acceleration is **2.4055 mm/s/yr**, after the Shklovskii and GR corrections. It differs from the published 2.2 mm/s/yr central value by 0.21 mm/s/yr. The report retains the low-priority discrepancy, the possible local gravitational contribution, and the links to the correlation products. The candidate carries the fitted input uncertainties as reported tokens. Its acceleration uncertainty remains unset pending a reviewed treatment of parallax and joint timing uncertainties. The candidate is pending review for the primary catalog. [NANOGrav v2.1.0](https://zenodo.org/records/16051178) · [Published comparison](https://doi.org/10.3847/1538-4357/adbf90)

## First end-to-end release candidate

Version `0.1.0-rc.1` exercises the export and the Accelerations tab with two rows. J2043+1711 is the intact-fit binary estimate (+2.4055 mm/s/yr) and is absent from Donlon v3. J1909−3744 is a spin benchmark (−2.0390 mm/s/yr) that recomputes the Shklovskii correction from the published distance and proper motion and uses the published intrinsic spin-down model term. Both the benchmark and the published spin acceleration lie inside the rounding interval from the printed derivative terms. This tests the residual and unit conversion. Validation of the intrinsic calibration from a selected source fit and joint uncertainty propagation are pending. The two acceleration uncertainty cells are blank.

```sh
python3 -m catalog.primary_review /path/to/pad-snapshot /tmp/pad-primary-review.json
python3 -m catalog.release_candidate /tmp/pad-primary-review.json \
  /path/to/pinned-donlon-v3/data.csv /tmp/0.1.0-rc.1
```

The command checks the [pinned Donlon v3 CSV](https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/blob/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv). It writes one row per pulsar with distinct binary and spin columns and per-method provenance. The manifest records input and method checksums and the changelog. Use a new output directory for a build. See the [local preview command](catalog-web.md#preview-a-versioned-science-release). This candidate is for review before primary adoption.

### Spin calibration in 0.1.0-rc.2

The second candidate computes J1909−3744's spin acceleration from the pinned NANOGrav 15-year narrowband fit. The calculation converts fitted frequency and its derivative to period and period derivative, computes the Shklovskii term using reciprocal parallax as a central-value diagnostic, and applies the published equations 9, 10, and 12. The field and age proxies are 9.54 × 10⁷ G and 15.47 Gyr, inside the published calibration domain. The candidate is **+0.6014 mm/s/yr**, with no acceleration uncertainty assigned. [Donlon et al. 2025, Section IV](https://arxiv.org/html/2501.03409v2#S4) · [NANOGrav timing release](https://zenodo.org/records/16051178)

The Donlon v3 spin value is −2.0704 ± 3.2136 mm/s/yr. The +2.67 mm/s/yr difference changes the central-value sign and is flagged for review. Applying the same equations to the printed v3 spin, motion, and distance inputs gives +0.5577 mm/s/yr, while using the v3 intrinsic term gives −2.0390 mm/s/yr. The difference therefore persists with the same printed timing and astrometric inputs. The CSV retains the comparison terms for later review. The candidate uses the published calibration without refitting it, and the input field and age thresholds govern only this spin diagnostic. Primary adoption and uncertainty propagation remain pending.

Use the same build command with a fresh output path ending in `0.1.0-rc.2`. The release manifest retains both changelog entries.

The catalog owner confirmed that the J1909−3744 spin-calibration discrepancy is known and will be addressed at primary catalog launch. Keep the comparison evidence with the candidate and defer further diagnosis to the launch review.

## New binary candidates from MeerKAT

**J1231−1411** has the strongest case for the next binary candidate. The MeerKAT 4.5-year file fits the orbital derivative, parallax, proper motion, and Shapiro parameters together. Its orbital derivative is `(3.84 ± 3.91)e-13 s/s`. A separate 14.77-year GBT and Nançay study reports `(7.6 ± 0.5)e-13 s/s` and `1.7 ± 0.3 mas` in the same linear-regression fit. PAD now indexes that table alongside the MeerKAT fit. The longer fit reports a substantially smaller marginal error on the derivative and is the priority for acceleration review. [MeerKAT release](https://doi.org/10.1093/mnras/stae2572) · [GBT and Nançay fit](https://doi.org/10.3847/1538-4357/ae3d95)

Cromartie et al. explicitly prefer the mass and inclination inference in Section 4.3 to the linear-regression values in Table 1. The Zenodo manifest documents separate fixed-noise and jointly sampled timing/noise products. Both distribute samples for `M1`, `M2`, `SINI`, and `PX`. The listed samples do not include `PBDOT`, so the products alone cannot propagate its covariance with parallax and mass. Preserve that limitation and review the documented mass priors before using a posterior summary or combining it with the table. [Fit and mass methods](https://doi.org/10.3847/1538-4357/ae3d95) · [Posterior products](https://doi.org/10.5281/zenodo.17596801)

The MeerKAT file for **J1652−4838** gives `PBDOT = (1.55 ± 0.33)e-11 s/s` and `PX = 1.25 ± 0.20 mas`. Its file lacks Shapiro-based masses, and the large derivative merits a timing and noise model check. The **J1431−5740** file gives `PBDOT = (4.60 ± 1.00)e-12 s/s` and lacks parallax and Shapiro mass parameters. Its discovery table reports a DM-model distance and a minimum companion mass based on assumptions. Keep both pulsars in review while tracing correction inputs. [MeerKAT release](https://doi.org/10.1093/mnras/stae2572) · [J1431−5740 discovery timing table](https://academic.oup.com/view-large/92651961)

### J1231−1411 diagnostic in 0.1.0-rc.3

The release candidate uses the GBT and Nançay Table 1 values as one fit. It leaves the paper's separately inferred masses and inclinations out of the calculation. With reciprocal parallax as a central-value distance of 0.588 kpc and the Table 1 Shapiro parameters, the Shklovskii and GR terms are `+8.832e-13` and `−1.957e-15 s/s`. The resulting line-of-sight diagnostic is **−7.139 mm/s/yr**. The Accelerations tab labels it **Diagnostic** and the science CSV carries its status, source tokens, reported marginal errors, and posterior link. [Radio fit and mass discussion](https://doi.org/10.3847/1538-4357/ae3d95)

Holding the other inputs fixed, the result changes sign at about 0.507 kpc, corresponding to about 1.97 mas. That parallax is within the published marginal error of 1.7 ± 0.3 mas. This is a sensitivity check. The candidate carries no acceleration error bar or sign inference. Mass selection and treatment of timing–parallax covariance are pending review. Build this candidate using a primary review from a snapshot containing the Cromartie table and a fresh output directory ending in `0.1.0-rc.3`.

## Fit selection and release review

Use the intact, jointly fitted solution as the starting point. Record the artifact hash and file member or table column, observing span, model, time and coordinate conventions, and available correlation or posterior products. Compare precision for the specific observable and follow up on fixed or inherited values, overlapping observations, alternate noise models, and time-coordinate variants before preferring one fit.

A proposed external measurement should identify its source and the fields it would replace or supplement. Keep these checks with the proposal:

- **Astrometry.** Record the reference frame and epoch, and document any transformations. Preserve parallax and proper-motion covariance where supplied. A parallax-derived distance represents the same measurement as its parallax. Check whether an external distance used the orbital derivative or a Galactic model that would feed the target signal back into the correction.
- **Binary parameters.** Preserve the jointly fitted orbit as a unit. For external mass or inclination constraints, retain their joint product and trace any dependence on the timing data, orbital-decay measurement, or model priors. Identify whether the new information warrants a joint inference or a source-supported substitution.
- **Other cross-fit substitutions.** Record the rationale, affected inputs, overlap, conventions, and covariance implications. Keep the intact fit and the proposed combination separately reproducible. Apply approved compatibility rules to recurring combinations. Send cases outside those rules for individual approval before primary adoption.
- **Release decision.** Record the approved fit and field sources, reviewer decision, outstanding uncertainty limitations, and relevant environment flags. Keep published comparisons as review evidence. Catalog releases require a new version and changelog when adopted values or provenance change.

Run the provenance check against the exact review used to build the candidate:

```sh
python3 -m catalog.release_review /path/to/0.1.0-rc.3 /tmp/pad-primary-review.json \
  /tmp/pad-release-review.json
```

The check verifies release checksums, exact input-fit identity, copied timing field tokens, and agreement of the CSV acceleration with its provenance payload. It reports fit-level review items and position fields available in each fit and in the acceleration provenance. For rc.3, three estimates pass the provenance checks. All three await fit adoption and uncertainty review. J1231−1411 also awaits review of its mass and inclination inputs, and the J1909−3744 calibration discrepancy is a known launch item. The source fits carry position fields that are still missing from the acceleration provenance export.

### Sky positions in 0.1.0-rc.4

The science CSV carries method-specific `sky_lon_deg`, `sky_lat_deg`, `sky_frame`, `sky_epoch_mjd`, and `sky_epoch_timescale` fields. Each position comes from the fit used for that method. The NANOGrav positions use the files' ecliptic IERS2010 convention. J1231−1411 uses its published J2000 equatorial position with right ascension converted from hours to degrees. The export retains the native frame and epoch, and the provenance retains the original coordinate and uncertainty tokens.

Regenerate the input review before building rc.4 so it captures the ecliptic convention token. The release checker verifies the source fields and checks that the flat position columns agree with the position in the provenance payload.

### Scientific context in 0.1.0-rc.5

Build this candidate from a fresh primary review and use a new output directory ending in `0.1.0-rc.5`. The CSV reports the distance method, review status, environment, available projected cluster offset, shared binary identifier, and source-linked system notes, including black-widow classifications where applicable. `data-dictionary.json` defines the full CSV schema and is checksummed in the release manifest.

This release carries forward the three candidate central values and their pending uncertainty review. Matching correlation packages to timing records adds evidence to the review. Adopting a fit and propagating its joint uncertainties remain separate scientific decisions.

## Before the first primary catalog release

### Joint uncertainty data product

Release a companion data product that preserves the joint uncertainty in each pulsar's distance, sky position or derived spatial location, and line-of-sight acceleration. Require joint draws for every binary and spin estimate in the final acceleration catalog, including estimates whose uncertainty spans zero and estimates based on lower-precision astrometry. The preview's parallax signal-to-noise cutoff applies only to its reciprocal-parallax sampling method. Keep the science CSV as the quick-use summary with one reference value per parameter and link its rows to the companion product by pulsar, acceleration method, and catalog version. Provide per-pulsar 68% and 95% marginal intervals and aligned joint realizations, with location and acceleration recalculated from the same draw of parallax, proper motion, and other inputs to the acceleration model. Preserve the measured sky coordinates and signed parallax alongside derived distances and positions.

Use verified source covariance or posterior draws tied to the adopted timing model where available. Label products based on the approved diagonal-only timing fallback and retain the dependence induced by shared inputs even in that case. Record the source inputs, distance model, coordinate frame, interval definition, and treatment of shared calibration uncertainty. Keep alternate-fit sensitivity separate from the uncertainty propagated within the reference model. For weak timing parallax, first search for independent astrometry, such as VLBI or a verified Gaia companion parallax. Adopt a compatible measurement with its published uncertainty and provenance, preserving the original timing parallax separately. Exclude orbital-decay-derived distances. Cases without usable independent astrometry require a reviewed distance model before final joint draws. J1231−1411 is the first validation case. Check final-release coverage for every published pulsar–method pair.

Vary all uncertain inputs used by each acceleration model. For binary draws this includes both proper-motion components, the orbital period and its derivative, and the mass, inclination, and orbital-shape parameters used in the GR correction. Recompute derived masses from the same orbital realization. For spin draws, vary the spin timing parameters and astrometry together, and propagate the approved coefficient covariance and predictive scatter. Record which inputs were sampled, derived, or fixed and preserve shared calibration coefficient draws across pulsars when exporting catalog-wide realizations.

### Signed parallax and catalog distances

Use timing parallax or verified independent astrometry as the distance source for binary and spin accelerations and for spin-calibration training. For a positive parallax, the quick-use central distance in kpc is the reciprocal of the parallax in mas. Retain the parallax and its uncertainty for analyses that model distance and acceleration jointly. Check whether any adopted or fixed astrometry in a timing file ultimately depends on an orbital-decay distance.

Shklovskii and orbital-decay distances, including estimates that combine parallax with orbital decay, are ineligible for the acceleration calculation. Dispersion-measure distances are also outside the approved distance sources. Retain these measurements as source evidence. When no eligible distance is available, leave the acceleration pending.

Keep signed measurements, uncertainties, and provenance in the timing records. A nonpositive parallax cannot yield a reciprocal catalog distance. Flag it for distance review, with particular attention to Gaia companion measurements. A positive Gaia parallax for a verified companion is desirable as an independent constraint after checking source association and measurement quality. Distance adoption and any statistical treatment of signed parallaxes remain part of the science review.

### GR screening when component masses are missing

Replace the Donlon et al. (2024) five-day orbital-period shortcut with a per-system sensitivity check. Use measured masses when available. For each missing component mass, use the object type if established by a cited source. Use 1.8 solar masses for a neutron star, 1.0 for a white dwarf, and 0.4 for a light companion. Use 1.8 solar masses per unclassified component, including 1.8 plus 1.8 when both types and masses are unknown. These are screening assumptions. [Donlon et al. 2024](https://arxiv.org/html/2401.15808)

Compute the estimated GR correction from the orbital period and eccentricity, and evaluate how much it changes the inferred acceleration. Start with a strict 5% threshold relative to the overall acceleration. When the effect is below the threshold, the central estimate can omit the GR term and the magnitude of the estimated effect contributes to the reported uncertainty. At or above the threshold, retain the system for a mass and correction review. Before implementing the rule, specify the denominator and handling near zero, and document how to report the GR contribution alongside the statistical uncertainty. Retain the assumed masses and their justification, the trial GR correction, the fractional effect, and the decision for each pulsar. Validate these on systems with measured masses before applying the rule to the full review queue.

### Black-widow orbital stability and CSV notes

Review black-widow systems individually. Some have sufficiently stable orbits for acceleration work. Develop and validate an eligibility criterion using the available phase-connected baseline, the consistency of the fitted orbital derivative across subspans or independent studies, evidence for higher orbital derivatives or orbital variability, and checks for eclipse or dispersion-measure contamination. Use published stable and variable cases to test which criteria work when the timing baseline or precision is limited. Preserve the evidence and outcome for each decision. [Prager et al. 2017 and cited work](https://doi.org/10.3847/1538-4357/aa7ed7) · [Timing stability of three black widow pulsars](https://academic.oup.com/mnras/article/494/2/2591/5817360)

Include a source-linked black-widow classification note in the science CSV for every relevant released pulsar. The classification and the orbital-stability decision are distinct. Link the classification to the acceleration context registry and preserve the review outcome for the applicable method.

## Publication preparation

Maintain the publication record as the catalog develops. For each scientific decision, capture the rule, rationale, alternatives considered, sources, validation evidence, and consequences for sample membership or estimates. Keep the release version, input snapshot, method revision, and commands tied to each reported number or figure.

- **Catalog contents and coverage.** Keep the scope and measured coverage, source hierarchy, single-pulsar search methods, and unresolved gaps in the [discovery roster](discovery-roster.md). Record counts by method, environment, and review status for each primary release.
- **Methods and decisions.** Record fit selection, compatibility and approval decisions, parallax and covariance treatment, acceleration formulas and limits, GR screening, and black-widow eligibility in the review records and this plan.
- **Validation and limitations.** Preserve numerical benchmarks and discrepancy dispositions, published comparisons, uncertainty limitations, and examples of systems with local or cluster contributions. Tie any claimed improvement to the reproducible result for that release.
- **Release artifacts.** Use the science CSV and data dictionary to describe columns and units. Keep the manifest and changelog available for citation. Assemble the manuscript from these records once the primary release is validated.

#### Black-widow evidence pilot

| System | Evidence for orbital review |
| --- | --- |
| J0610−2100 | The published 16-year fit reports `PBDOT = (−7 ± 3)e-14 s/s`. Fits in 180-, 360-, and 720-day segments found no significant orbital period variations, with a limit of `abs(ΔPB)/PB < 3.3e-8`. The paper reports a possible weak trend in ascending-node time and a marginal full-span derivative. PAD indexes the intact timing table. [van der Wateren et al. 2022](https://doi.org/10.1051/0004-6361/202142741) |
| J2214+3000 and J2234+0944 | The 2020 EPTA study reports no significant orbital variations within its 8.37- and 7.22-year spans. Later indexed NANOGrav wideband and MeerKAT fits, respectively, contain higher orbital-frequency terms. Compare the fitted spans, model selection, and parameter errors before assigning a PAD stability decision. [EPTA study](https://doi.org/10.1093/mnras/staa874) · [NANOGrav release](https://zenodo.org/records/16051178) · [MeerKAT release](https://doi.org/10.1093/mnras/stae2572) |
| J0023+0923 | The 2020 study reports orbital variations despite the absence of detected eclipses. It and the NANOGrav release use higher orbital-frequency derivatives. A phase-connected fit can describe this variability while leaving the dynamical interpretation of the first derivative unresolved. [EPTA study](https://doi.org/10.1093/mnras/staa874) |
| B1957+20 and J2051−0827 | Published long-term comparisons report substantial orbital variations. Use them as comparison cases when validating the stability review. [Published comparison and its references](https://doi.org/10.1051/0004-6361/202142741) |

The pilot supports carrying the fit span, the observed derivative with its marginal error, evidence for or limits on intrinsic orbital changes, and the observing or model checks that support those limits. For a release decision, compare the plausible intrinsic contribution with the uncertainty and magnitude of the acceleration residual. A review needs a criterion that accounts for limited sensitivity and overlapping observations. No eligibility threshold has been adopted. The context registry now records the literature evidence separately from each black-widow classification.

#### Missing-mass GR screening pilot

Run the comparison on the pinned fits using:

```sh
python3 -m catalog.gr_screen /tmp/pad-primary-review.json /tmp/pad-gr-screen-pilot.json
```

The report preserves source tokens and assumed masses and gives both fractional comparisons, using the absolute central values with and without the trial term. A zero denominator gives an unavailable fraction. The orbital-derivative error converted to acceleration units is reported as a scale for comparison. It is one measurement term rather than the propagated acceleration uncertainty.

| Pulsar | Assumed masses (solar masses) | Trial GR change (mm/s/yr) | Fraction relative to no-GR estimate |
| --- | --- | ---: | ---: |
| J1652−4838 | 1.8 and 1.8 | +0.00612 | 0.00452% |
| J1431−5740 | 1.8 and 1.8 | +0.348 | Unavailable from this fit |
| J1446−4701 | 1.8 and 0.4 | +40.26 | 2,966% |

The trial correction is small by either definition for J1652−4838. Its no-GR diagnostic is about +135 mm/s/yr and still needs the timing and noise model review. J1431−5740 lacks a parallax in the pinned fit, so the ratio awaits an adopted distance constraint. The trial term is large by both definitions for J1446−4701, and the black-widow orbital behavior also warrants review. These examples leave the fractional-denominator and uncertainty rules open for the batch decision. They do not add acceleration rows to the release candidate. [MeerKAT timing release](https://doi.org/10.1093/mnras/stae2572) · [Parkes PTA DR3](https://doi.org/10.1017/pasa.2023.36)

### Black-widow timing evidence in 0.1.0-rc.6

This preview is bound to the timing snapshot with the three Bak Nielsen et al. Table 2 solutions. Their J0023+0923 fit includes FB2 and FB3. The table's derived orbital-period derivative is marked as derived in both the timing export and the primary review. J2214+3000 and J2234+0944 lack an orbital-period derivative in this table. The paper reports no detected orbital variability for the two pulsars during their respective 8.37- and 7.22-year baselines. The staged NANOGrav wideband fit for J2214+3000 and EPTA DR2 fit for J2234+0944 include higher orbital-frequency terms. These records give the batch review a fit-by-fit comparison to investigate, including the effect of observing span and model choice. The three preview acceleration calculations carry forward. [Bak Nielsen et al. 2020](https://doi.org/10.1093/mnras/staa874)

### TRAPUM UHF timing evidence in 0.1.0-rc.7

This preview links to eight new timing records. All eight report a spin frequency and derivative. The tables provide neither a parallax nor a secular orbital-period derivative. The table preserves the authors' DM-model distances and labels their Galactic-model-corrected intrinsic spin derivatives as derived quantities. Recomputing the observed spin-period derivative from the rounded frequency and frequency derivative agrees with the published period derivative to within 0.65% across the eight records.

The source reports three black widows and three redbacks. It finds orbital-period variability in J1831−6503 and models it with a Matérn Gaussian process. It finds no evidence of orbital-period variability for J1259−8148 and J1356+0230 during the study. These classifications and fit-specific findings are available for batch review. The preview carries the same three acceleration values as rc.6. [TRAPUM UHF journal paper](https://doi.org/10.1093/mnras/stag406)

### J1910−5320 in 0.1.0-rc.8

The published BTX timing record carries two orbital-frequency derivatives and the signed Gaia DR3 companion parallax of −0.42 ± 0.26 mas. The paper adopted the companion astrometry in the timing fit. The review reports the astrometry roles alongside the corresponding field names. The source reports ascending-node deviations of a few seconds, so interpretation of the orbital derivative requires stability review. PAD did not invert the parallax or compute an acceleration for this system. [Dodge et al., Section 2.1 and Table 1](https://doi.org/10.1093/mnras/stae211)

For a future mass review, the UHF survey summary quotes a companion mass of 0.28 solar masses, while the cited optical analysis reports 0.45 ± 0.04 and 0.43 (+0.04, −0.03) solar masses for its two diffusion-plus-convection models. Keep the model-specific Table 3 mass pairs linked to their assumptions. No optical mass model has been adopted. [UHF survey, Section 3.3](https://doi.org/10.1093/mnras/stag406) · [Dodge et al., Table 3](https://doi.org/10.1093/mnras/stae211)

### Batch distance review

Regenerate the primary review from the current timing snapshot, then export the review CSV.

```sh
python3 -m catalog.primary_review /path/to/snapshot /tmp/pad-primary-review.json
python3 -m catalog.distance_review /tmp/pad-primary-review.json /tmp/pad-distance-review.csv
```

The CSV includes every indexed parallax and distance field for pulsars with at least one nonpositive parallax. It preserves the reported tokens, source roles, record hashes, and timing-file line numbers. Repeated values can reflect different formats or releases of the same fit. The orbital-pair column reports field presence. Review fit lineage, dependence on orbital decay, and compatibility before treating any entry as a distance constraint. Unindexed literature alternatives remain outside this export.

J0348+0432 illustrates the distinction. Saffer et al. discuss a Gaia DR3 companion parallax of −0.035 ± 0.784 mas and use a 2.1(1) kpc optical distance from Antoniadis et al. for their kinematic calculation. PAD records both in a separate evidence entry linked to Section III and preserves the published timing columns. [Saffer et al.](https://arxiv.org/html/2412.02850v1#S3) · [Antoniadis et al.](https://doi.org/10.1126/science.1233232)

### Batch orbital input review

Run `python3 -m catalog.orbital_review /tmp/pad-primary-review.json /tmp/pad-orbital-review.json` against a fresh primary review. The JSON preserves per-fit input tokens, source identity, derivative fit evidence, astrometry flags, shared-orbit links, and system context. A pair recorded in one fit is a presence check. Repeated releases and alternate models can carry the same evidence.

The current queue has 93 pulsars and 497 records with orbital input pairs. It includes 66 pulsars outside the Donlon v3 binary list. J0737−3039B points to the shared-orbit inputs indexed under J0737−3039A. For J0218+4232, CHIME–IPTA period differencing yields an orbital derivative of 0.14(2) × 10⁻¹² s/s. PAD stores it separately as a cross-epoch estimate. The reported 6.7 ± 1.0 kpc distance depends on that derivative, so it cannot serve as an independent distance constraint for an acceleration calculated from it. The source reports that CHIME fitted negative timing parallaxes before fixing parallax and using VLBI proper motions. The review preserves these dependencies without adopting an acceleration. [CHIME binary timing study, Section IV.2.1](https://doi.org/10.3847/1538-4357/ad28b2)

### Batch spin input review

Run `python3 -m catalog.spin_review /tmp/pad-primary-review.json /tmp/pad-spin-review.json` against a fresh primary review. This export preserves the source record, spin and proper-motion pairs, available distance fields, astrometry roles and signed values, position and fit-span tokens, and any indexed correlation products. Correlation products are listed at pulsar level and still require a fit-identity check.

The current queue has 267 pulsars with spin pairs in 1,328 records. It includes 226 pulsars outside the Donlon v3 spin list. Of those, 128 have a spin pair, a proper-motion pair, and a parallax in the same indexed record. For 93 of the 128, at least one such record contains a single positive parallax token. These are input-availability counts. Fixed, inherited, and externally adopted astrometry remain visible in the original tokens and roles. Assess provenance, measurement quality, and the calibration domain before calculating or adopting a spin acceleration. The report applies no new eligibility criteria and leaves the science release unchanged.

### Publication status in 0.1.0-rc.9

The timing snapshot records independently verified publication status alongside the exact indexed source. Timing pages and CSV exports link to the journal record and status evidence where available. The status registry supports published, accepted and in press, and preprint. Unchecked records have an empty status. A journal link does not imply that PAD has verified the timing values against that version. When a published version supersedes the same fit, prefer that version once its timing values have been compared. Preserve distinct fits and review consequential differences before adoption.

The initial registry covers the two indexed arXiv source IDs. A&A lists the Liu et al. study as forthcoming, accepted November 3, 2026. The InPTA collaboration lists its DR2 noise analysis as published in Journal of High Energy Astrophysics. The source identifiers for the staged timing artifacts are preserved. [A&A journal record](https://doi.org/10.1051/0004-6361/202662612) · [InPTA publication list](https://inpta.iitr.ac.in/publications.html)

## Current implementation priorities

1. Complete source retrieval. Consolidate publication identities, resolve timing supplements and verified direct artifact URLs, download with checksums and resumable outcome reports, and accept locally supplied files through the same provenance checks.
2. Connect retrieval to ingestion and coverage reporting. Build snapshots from collected artifacts and carry unresolved publications, inaccessible files and incomplete searches into one batch packet.
3. Add update discovery. Compare ATNF releases and fresh publication searches with the previous run, including discoveries absent from the current roster.
4. Prepare concrete scientific decisions. Compare intact fits and independent astrometry, document dependencies, and propose primary fits and substitutions for batch review.
5. Complete validated acceleration and uncertainty calculations after the applicable scientific choices are approved. Assemble the versioned primary science CSV, release checks, changelog and publication record.

The next scientific review covers primary fit adoption, nonstandard combinations, the GR screening denominator and uncertainty treatment, spin calibration, and spider eligibility. Collection and source verification can progress ahead of those decisions.

### Milestones after the literature sweep

1. Expand timing coverage in verified batches. The GBNCC VIII batch added 15 records and 13 newly covered pulsars. Continue with HTRU XVI and other survey packages, recover original parameter files where available, and record unresolved sources. ATNF release comparison and [date-bounded metadata discovery](discovery-roster.md#date-window-publication-discovery) are implemented; continue with fresh source verification, including names absent from the pinned roster.
2. Build the primary acceleration sample. Regenerate the orbital, spin, and distance reviews from the expanded snapshot. Prepare fit, astrometry, mass, and eligibility proposals with source evidence for one batch review. Apply approved choices and validate both acceleration methods and their uncertainties across the adopted sample.
3. Deliver the first primary release. Validate the combined Accelerations view against the versioned science CSV, verify provenance and checksums, and publish the changelog, data dictionary, methods, and coverage.

### Primary sample evidence packet

Run `python3 -m catalog.sample_review /path/to/primary-review.json /path/to/sample-review.json` to combine the orbital and spin input reviews with the distance evidence for pulsars flagged by the parallax review. The packet pins the primary review and timing snapshot by SHA-256. Flags describe indexed evidence and help prioritize fit comparisons. For example, a missing same-record positive parallax and proper-motion pair can prompt a search for compatible external astrometry. It does not decide eligibility.

The HTRU XVI snapshot yielded a packet for 288 pulsars. Across the sample, 156 have indexed spin pairs but lack a fit containing both a positive parallax token and a proper-motion pair, 51 have a nonpositive parallax in indexed evidence, and 21 have indexed orbital records with higher orbital-frequency derivatives. Fit adoption and approved substitutions are separate decisions documented against the pinned evidence.

Generate the preliminary fit shortlists with `python3 -m catalog.fit_proposals sample-review.json fit-proposals.json`. Each option preserves its exact fit identity and the result of each input check. For spin, the shortlist checks for a positive parallax token and a proper-motion pair in the same record. For orbital fits, it checks for same-record distance and proper-motion inputs, a fitted or context-dependent published derivative, and the absence of higher orbital-frequency terms. Predictive ephemerides are omitted from the shortlist workflow. These checks group records for review. Positive tokens can still be fixed or inherited, published derivatives require source checks, and records involving higher derivatives or shared orbits remain in the sample evidence. The shortlist neither ranks fits by precision nor decides eligibility.

### Recording batch fit decisions

Run `python3 -m catalog.fit_decisions fit-proposals.json decisions.json validated-decisions.json` to validate explicit decisions. The input contains `proposals_sha256` (the SHA-256 of the exact proposal file) and a `decisions` array. Each row gives the `pulsar`, `method` (`spin` or `orbital`), `decision`, and `rationale`. Use `adopt_intact_fit` with the complete `identity` copied from a proposal option, or `defer` to leave the choice open. Partial batches are supported. The validated output also records the timing snapshot SHA-256. Nonstandard parameter combinations require a separate decision format.

After recording fit decisions, run `python3 -m catalog.adopted_inputs sample-review.json fit-proposals.json decisions.json adopted-inputs.json` to bind each adoption to its exact fields in the sample evidence. The command revalidates decisions and checks the sample and timing fingerprints. Deferred choices remain visible in the output, along with system context and review flags for adopted records. The output is an input to the acceleration calculation stage.

Run `python3 -m catalog.adopted_spin adopted-inputs.json spin-results.json` to compute review-only spin central values from adopted timing files. The calculation reuses the existing spin calibration and reciprocal-parallax diagnostic. It supports one equatorial or ecliptic proper-motion pair and reports input-review statuses for unsupported records. Published tables and uncertainty propagation remain separate calculation work. The J1909−3744 benchmark reproduces the preview central value of 0.6014026140350037 mm/s/yr.

Run `python3 -m catalog.adopted_orbital adopted-inputs.json orbital-results.json` for review-only orbital central values. The initial path uses intact ELL1 parameter files with an explicitly fitted orbital-period derivative and its error token, a single proper-motion pair, positive parallax, and the mass and inclination inputs required by the existing GR calculation. The report retains fit identity, raw fields, and the individual correction terms. Records with higher orbital-frequency derivatives, published tables, or missing inputs remain flagged for review. The J2043+1711 benchmark reproduces the preview value of 2.405516355240307 mm/s/yr.

Run `python3 -m catalog.batch_accelerations orbital-results.json spin-results.json batch-accelerations.csv` to combine the two review-only reports. The command requires matching adopted-input and timing snapshot fingerprints. It writes one row per pulsar with separate acceleration, status, and provenance columns for each method. Blank values indicate that a central value was unavailable for that method. The CSV is a batch diagnostic for reviewing calculations before preparing a primary release.

The spin batch diagnostic also accepts publication-table records with supported units, a positive reported parallax, and one proper-motion pair. It accepts frequency and derivative or period and derivative, converts milliseconds to seconds, and retains original unit and value tokens. Limits and unsupported units return an input-review status. The diagnostic applies the existing calibration-domain checks.

The orbital batch command also supports the pinned J1231−1411 publication-table diagnostic. It uses the same linear-regression column and checksum as the release preview and retains the published marginal timing errors. Its mass and covariance review status stays attached to the result.

To calculate and export a reviewed batch in one step, run `python3 -m catalog.batch_accelerations fit-proposals.json decisions.json batch-accelerations.csv --sample sample-review.json`. The command validates the decisions, binds their source inputs, runs both central-value calculations, and writes the combined CSV. Deferred choices appear with their rationale and an empty acceleration cell.

The combined batch CSV has an uncertainty status for each calculation method. It identifies missing formal error tokens, published table errors that require review, and the presence and model agreement of indexed correlation products. These statuses help locate missing or ambiguous inputs ahead of covariance propagation.

### Single batch review

Prepare one packet from the pinned primary input review, then apply the reviewed sheet in one command.

```sh
python3 -m catalog.review_batch prepare primary-review.json review-packet
python3 -m catalog.review_batch apply review-packet review-packet/decisions.csv reviewed-results
```

In `decisions.csv`, fill in only `decision`, `option_number`, and `rationale`. Options are numbered from one in the corresponding pulsar and method's `options` array in `fit-proposals.json`. Use `adopt_intact_fit` with an option number or `defer` with a rationale and an empty option number. Blank rows remain pending. Review the exact values and fit evidence in the companion JSON files. The packet verifies the proposal fingerprint before applying the sheet. Apply writes the exact decisions JSON and the diagnostic CSV in a fresh directory. Scientific policy decisions and cross-source combinations still require explicit approval and documentation.

For the first release review, start with these three pinned fits and record the shared scientific decisions alongside them.

| Source | Review evidence | Proposed disposition |
| --- | --- | --- |
| J2043+1711 orbital | +2.4055 mm/s/yr. The indexed matrix covers all ten inputs and passes numerical checks. Nine reported standard deviations differ numerically from the standalone fit error tokens. A possible local perturber is documented. | Adopt the intact fit for a central-value diagnostic. Retain the local-perturber note and hold the uncertainty for covariance review. |
| J1909−3744 spin | +0.6014 mm/s/yr. All five raw error values agree, and the embedded model tokens differ. The spin calibration discrepancy is a known release item. | Retain the fit as a benchmark and defer the release spin estimate until the calibration decision. |
| J1231−1411 orbital | −7.1393 mm/s/yr in the published linear-regression column. The diagnostic depends on mass and inclination choices and is sensitive to parallax. Published marginal errors are available. | Defer release adoption pending a mass, inclination, and joint uncertainty decision. |

- Covariance. Decide whether to evaluate the matrix with its embedded model as a fixed source bundle after verifying units and observable identities. Hold standalone-fit uncertainties where the association remains unresolved. Decide separately how to handle published marginal errors when cross-covariances are unavailable.
- Missing masses. Confirm the trial GR correction divided by the magnitude of the GR-included result as the proposed 5% screen, with near-zero cases reviewed individually. Confirm how to carry the estimated correction into the reported uncertainty.
- Black widows. Review secular derivative stability across fits or subspans, higher orbital terms, and eclipse or DM systematics. Preserve the classification for every relevant CSV row. An orbit with no detected variability over one baseline still needs evidence that the unmodeled contribution is small at the precision of the acceleration.
- Spin calibration. Resolve the J1909−3744 benchmark discrepancy before approving the calibration for release rows. Review the calibration domain and uncertainty treatment together.

### Reusable scientific rules and individual exceptions

The batch packet contains `grouped-review.json` and an editable `rule-decisions.json`. Preparation now reuses `catalog/approved-review-rules.json` by default, retaining the eight recorded approvals and their rationales. `--approvals PATH` selects a different recorded rule sheet. Rule definitions must still match their approved fingerprints. Stale approvals fail before the packet is installed; preparation is atomic and records source and evidence hashes in `packet.json`. These approvals direct candidate source checks and do not adopt individual fits.

Review any new proposed rule once, using the listed source checks to define when it applies. Record `approve`, `defer`, or `reject` plus a rationale. Leave both fields blank for pending decisions and keep the rule checksum. To apply the same decisions to a new snapshot's evidence, run:

```sh
python3 -m catalog.grouped_review sample-review.json grouped-review.json --approvals rule-decisions.json
```

The command verifies that approved rule text and checks have the same fingerprint. For pulsars routed to that rule the report directs review to the approved requirements. The rule can be reused across snapshots. A changed rule requires review of the revised text. A candidate's source checks still need to be supported by evidence before adopting its inputs. Circumstances outside a rule's scope, including unresolved dependencies and unusual systems, go to individual review.

The current batch routes 69 systems with orbital input pairs and no screened same-record mass combination to the external-mass and missing-mass GR decisions. This count is a source-tracing workload estimate. Some of the 69 may have no compatible external mass measurement. Astrometry routing includes 170 pulsars with a nonpositive indexed value or a same-record input gap. The spider and orbital-variability rule has 29 pulsars, and cluster treatment has 26. Eleven pulsars have explicit individual exception flags, including the J0218+4232 cross-epoch derivative and the possible local perturber for J2043+1711. Groups can overlap.

The external-mass rule was approved in the batch interview. Preserve the external product's joint mass and inclination inference, verify compatibility with the same binary, and exclude inferences that reuse the orbital derivative being corrected. Shared observations or unclear dependencies remain individual review cases.

The batch interview approved the missing-mass GR screen. Divide the magnitude of the trial GR correction by the magnitude of the trial GR-corrected acceleration. Strictly below 5%, omit the correction from the central value and report its magnitude as a separate systematic uncertainty component. Review individually if the corrected acceleration is consistent with zero or the correction reaches 5%.

The batch interview approved verified covariance with its embedded model as the preferred timing uncertainty source. Use diagonal-only propagation of verified marginal errors when a usable covariance product is unavailable. The fallback is valid for the science catalog and needs no individual approval solely because it uses marginal errors. Record the method and source per estimate. This decision concerns timing-input uncertainty. Separate systematic components retain their own provenance and treatment.

The batch interview approved compatible VLBI pulsar and Gaia companion astrometry. Verify association, measurement quality, frame and epoch, covariance, and independence from the period derivative being corrected. Preserve the timing fit and the external astrometry, including the signed parallax. Reciprocal distances require positive parallaxes. The reusable approvals for external astrometry, external masses, the missing-mass GR screen, and covariance are stored in `catalog/approved-review-rules.json`.

The batch interview approved method-specific intact-fit selection. Select the highest-precision compatible fit separately for spin and orbital acceleration when the evidence supports a clear choice. Compare uncertainties for the same observable and preserve exact fit provenance for each method. Consequential disagreement and incomparable uncertainties require individual review.

The batch interview approved reporting cluster pulsars' line-of-sight accelerations after the standard method corrections. The catalog retains the contribution from the cluster potential and records the cluster association and projected offset where available.

The batch interview approved the spider-orbit rule. Use an orbital acceleration when timing evidence bounds the contribution of intrinsic orbital variability below the statistical acceleration uncertainty. Use published limits or comparable fits or subspans and account for overlapping data, higher derivatives, eclipses, and dispersion-measure effects where applicable.

The batch interview approved the published spin calibration equations within their verified domain, including when they yield a central value that differs from the legacy catalog. Preserve the discrepancy and its input provenance. The calibration uncertainty treatment remains a primary spin release decision. All eight reusable rules from the interview are recorded in `catalog/approved-review-rules.json`.

### Reproducing the published spin calibration

Run `python3 -m catalog.spin_calibration /path/to/pinned-v3/data.csv spin-calibration-baseline.json`. The script verifies the final paper data checksum, reconstructs the binary braking target with Equation 6 and the field proxy with Equation 9, then fits Equation 12 below the published field cutoff. It profiles the likelihood in Appendix B over nonnegative intrinsic scatter. Both fits use the archived marginal braking-error column and treat the field proxy as fixed. A comparison fit on the archived field and braking columns isolates differences between the available input representations. The report preserves the source tokens, exact sample membership, and fit coefficients.

The no-scatter equation reconstruction uses 15 pulsars and gives a slope of 5.777e-29 per gauss and intercept of −2.589e-21 s/s. The paper prints 5.9e-29 per gauss and −2.8e-21 s/s. The reconstructed Appendix B scatter is 4.698e-22 s/s, compared with 6.2e-22 s/s in the paper. Fitting the reported columns gives scatter of 7.527e-22 s/s from 14 pulsars. The reconstructed sample includes J0740+6620 because its calculated field is 1.039e8 G, while the archived field column contains −999. These differences remain open for baseline reconciliation before fitting the expanded PAD calibration sample. [Published calibration and Appendix B](https://arxiv.org/html/2501.03409v2#S4) · [Pinned publication data](https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/tree/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3)

The expanded PAD spin-calibration training sample requires verified proper motion and distance for each binary system so the Shklovskii term and Equation 9 field proxy can be computed. A measurable Equation 6 braking target alone does not qualify a system for calibration training. Use these same astrometry requirements when defining the validation sample for spin predictions.

The batch interview approved the Appendix B predictive uncertainty approach for spin accelerations. Retain timing and astrometry, joint coefficient uncertainty, and intrinsic scatter as separate components. Propagate the timing inputs through the Shklovskii correction and field proxy together. Publish the coefficient covariance or joint draws with the calibration version and use binary-system holdouts to validate predictive coverage before release. The first-order component calculation is available in `catalog.propagation.spin_predictive_uncertainty` for a pulsar held out of the calibration, conditional on independent calibration and timing inputs. Fit validation and integration into release rows remain implementation steps.

### First orbital uncertainty and training-input pilot

Generate the fit comparison with `python3 -m catalog.orbital_fit_audit PRIMARY_REVIEW.json ORBITAL_AUDIT.json`. The audit covers 47 calculable intact ELL1 records for seven pulsars in the current snapshot. Seven records can be evaluated using the associated embedded-model covariance and 40 use reported marginal errors. Both methods use converged local sensitivities to the full timing calculation, including the reciprocal-parallax, Shklovskii and GR terms. The full-covariance path checks source identity, parameter labels, units, error scale and agreement of central inputs. For NANOGrav narrowband products with unresolved unit labels, the diagnostic uses the approved diagonal fallback. The calculation audit carries its inputs and the reason for each fallback.

The orbital pilot applies the approved fit-selection rule to J0613−0200 and J1614−2230. The primary NANOGrav v2.1.0 wideband fits give +0.926 ± 0.704 and +0.256 ± 0.874 mm/s/yr respectively, with timing covariance. Each has a more precise fitted orbital derivative than the other calculable intact ELL1 records in the audit. These are reviewed-input pilot rows. The current export does not constitute a primary catalog release. [NANOGrav data and covariance products](https://zenodo.org/records/16051178)

For J0740+6620, the primary NANOGrav narrowband and wideband fits give +5.13 ± 7.28 and +1.96 ± 7.51 mm/s/yr respectively. The wideband formal orbital derivative is more precise and the narrowband diagonal diagnostic has a slightly smaller propagated error. The indexed InPTA analysis file gives +14.39 ± 8.30 mm/s/yr and requires a timing-model provenance check before it could inform fit selection. The pilot defers this system.

The audit also evaluates the Equation 6 braking target and Equation 9 field proxy when the same binary timing record contains the required spin and astrometric inputs. Six pulsars have an option inside the published field cut, prior to training eligibility and uncertainty review. The archived Donlon baseline now includes leave-one-binary-out residuals under the published likelihood assumptions. Thirteen of fifteen targets are within one conditional predictive standard deviation, and fourteen are within two. J0613−0200 is the sole residual beyond two standard deviations at 4.34. Its archived braking target agrees closely with the value reconstructed from the archived timing columns. The updated compatible ELL1 options also yield comparable targets. The archived check fixes the field proxy and conditions on fitted scatter. Review the shared predictor and target uncertainty in the expanded PAD calibration before making a scientific decision on this residual. [Published calibration](https://arxiv.org/html/2501.03409v2#S4)

The batch interview subsequently selected the primary NANOGrav v2.1.0 narrowband fit for J0740+6620 as the preferred initial timing profile. The narrowband and wideband central values differ by less than either reported one-sigma uncertainty. The updated orbital pilot records the approved narrowband estimate of +5.13 ± 7.28 mm/s/yr with the diagonal-only timing uncertainty. The fit audit preserves the wideband and InPTA comparisons.

### Joint calibration training evidence and approved GR screen

The orbital audit now calculates the joint timing covariance of the Equation 9 field proxy and Equation 6 braking target by applying their sensitivities to the same timing inputs. The approved diagonal fallback acts on the timing inputs. It can still produce covariance between the derived field and braking values because they share inputs. The review records the methods, units implied by the ordered quantities, and matching matrix fingerprints.

Run `python3 -m catalog.calibration_training ORBITAL_AUDIT.json SAMPLE_REVIEW.json FIT_PROPOSALS.json DECISIONS.json TRAINING.json` to bind those calibration quantities to the adopted orbital fits. The current orbital pilot produces three candidates with signed parallax and proper motion and joint input uncertainties. This is a training-input pilot before the expanded calibration refit.

The pinned missing-mass pilot now applies the approved 5% fraction with the trial GR-corrected result as its denominator, and reports whether zero is within one statistical standard deviation. It records the no-GR statistical uncertainty and the separate omitted-GR systematic for qualifying diagnostic cases. J1652−4838 yields +135.34 ± 28.90 mm/s/yr with a 0.00612 mm/s/yr trial GR component, or 0.00452%. Its Equation 6 braking target from the same fit is −4.35e-20 s/s. The MeerKAT source models a chromatic Gaussian event, and the orbit diagnostic warrants separate review before primary adoption. J1431−5740 still needs a distance input, while J1446−4701 exceeds the GR fraction threshold. [MeerKAT timing and noise paper](https://doi.org/10.1093/mnras/stae2572)

The batch interview excluded J1652−4838 from PAD's Galactic acceleration sample. Retain its orbital acceleration diagnostic for investigation and flag it in the individual review. Its negative Equation 6 braking target points to an unresolved issue with interpreting the orbital derivative as an acceleration shared by the spin and orbit. The source data and GR screen remain available.

### Expanded orbital and joint spin-calibration pilot

The intact orbital audit also accepts TEMPO2 T2 fits with a fitted orbital derivative, a supported eccentricity representation, and either a numeric SINI or SINI explicitly linked to KIN. It propagates a fitted KIN in its native angular units. The expanded audit contains 89 records for 13 pulsars. The J1125−6014 pilot uses the pinned PPTA DR3 fit and gives +4.85 ± 1.54 mm/s/yr with diagonal timing errors. [TEMPO2 parameter definitions](https://www.atnf.csiro.au/research/pulsar/psrcat/mnras0369-0655.pdf) · [PPTA DR3](https://doi.org/10.1017/pasa.2023.36)

Run `python3 -m catalog.joint_spin_calibration TRAINING.json FIT.json` to fit the candidate linear calibration with the measured covariance of field and braking target. The residual variance includes the slope-dependent predictor and cross-covariance terms, and the likelihood retains its normalization. The pilot fit records coefficient covariance conditional on its fitted residual weights. Synthetic measurements recovered the input relation and exercised binary holdouts. The four-system observational pilot placed scatter at the zero boundary. Holding out one binary leaves three measurements for three calibration parameters, so the pilot cannot validate predictive scatter. Use the published calibration for candidate calculations while the traceable training sample grows.

J1713+0747 is flagged as potentially problematic for binary acceleration and remains deferred from orbital adoption and spin-calibration training by the approved review decision. The standalone EPTA DR2full and DR2new fits give +0.17 ± 0.17 and −2.00 ± 0.39 mm/s/yr with diagonal timing errors. Their observations overlap, and DR2full spans two large chromatic timing events while DR2new spans only the second. Treat the difference as a check on sensitivity to the timing baseline and noise model. [EPTA DR2 Paper III](https://doi.org/10.1051/0004-6361/202346844)

Use the published marginalized orbital-period derivative of 264 (+73/−72) × 10⁻¹⁵ s/s as the J1713+0747 benchmark. Table 4 also reports a Shklovskii term of 642 ± 7 × 10⁻¹⁵ s/s. Before adopting a PAD binary acceleration, verify the fit lineage and the compatibility of its astrometry, including the distance or parallax and proper motion used to derive that correction. The two standalone timing fits remain available for comparison. [EPTA DR2 Paper I, §5.3 and Table 4](https://arxiv.org/abs/2306.16224)

### Conditional spin predictions and orbital review exceptions

The adopted spin calculation can now evaluate a snapshot-matched joint calibration as a separate diagnostic. Run the batch command with `--sample SAMPLE.json --calibration-diagnostic FIT.json` to include it in the spin provenance column. Each prediction propagates timing and astrometry using the slope of its prediction model and reports coefficient uncertainty and intrinsic scatter separately. A system in the training sample uses its own leave-one-binary-out model. Reports without holdouts yield a pending diagnostic. The main acceleration continues to use the published relation. This diagnostic uses the conditional coefficient covariance and assumes independent training and prediction measurements after holding out the system. Coverage validation is required for a primary calibration. Synthetic checks exercised both prediction paths, the insufficient-holdout status, and rejection of a stale calibration report.

The orbital audit on the TRAPUM original-file snapshot (timing SHA-256 `06b923144c6b65f62fb634d97d841c8a266021d53cba60f9419be61e2484aa74`) reproduces 89 intact-file calculations for 13 systems. Use the primary review, sample review, fit proposals and orbital audit commands above to regenerate the comparison. Two cases for the scientific review are:

- **J1909−3744**. The intact PPTA DR3, Fermi 3PC Nançay, and NANOGrav 15-year narrowband files give +3.89 ± 0.35, +0.49 ± 0.29, and +1.21 ± 0.63 mm/s/yr. Their parallaxes are 0.9560, 0.9126, and 0.8909 mas, respectively, and the orbital derivatives differ as well. These are timing uncertainty diagnostics. The approved reference selection is recorded below. The published Parkes Table A6 comparison is documented in the separate validation note. [J1909 validation](j1909-validation.md)

J1909−3744 illustrates the case of several plausible fits with no clear scientific preference. An independence-weighted average of the three diagnostics would be +1.77 ± 0.21 mm/s/yr, with a residual chi-square of 56.6 for two degrees of freedom under that assumption. This is a sensitivity check. The approved treatment is to select the intact reference fit with the smallest comparable propagated uncertainty. The Fermi 3PC Nançay fit has the smallest uncertainty of the three audited examples (+0.49 ± 0.29 mm/s/yr). Retain the within-fit uncertainty and report the alternate values and their range (+0.49 to +3.89 mm/s/yr for these three examples) separately as a fit-sensitivity diagnostic. Keep the independence-weighted result and its chi-square for the publication write-up. A combined estimate would require a joint model or justified cross-fit covariance and an adequate account of the disagreement. [Measurement combinations with uncertain correlations](https://doi.org/10.1140/epjc/s10052-014-2717-6)

The approved J0437−4715 disposition excludes the MeerKAT PTA 4.5-year orbital fit from primary binary acceleration and spin-calibration training. Its timing parallax and orbital derivative drive shifts of +8.67 and +10.04 mm/s/yr relative to the standalone PPTA DR3 fit. The independent VLBI parallax is eligible external astrometry for a compatible timing solution. Prefer conditioning the timing fit on the VLBI measurement or reweighting its joint timing posterior when available. An external-astrometry calculation from marginal timing estimates can be informative if sensitivity to the astrometric substitution and the changed covariance is documented. [VLBI astrometry](https://arxiv.org/abs/0808.1594) · [Dedicated Parkes timing analysis](https://arxiv.org/html/2407.07132)
- **J0437−4715**. The intact MeerKAT and PPTA DR3 files give +16.56 ± 2.12 and −2.17 ± 0.74 mm/s/yr. Both the parallax and orbital derivative differ. Both calculations used free timing-parallax parameters (PX fit flag 1), 7.05019 ± 0.06689 mas for MeerKAT and 6.21760 ± 0.06096 mas for PPTA DR3, corresponding to 141.84 and 160.83 pc by reciprocal parallax. These are separate fit parameters from PBDOT and may covary with it. Prioritize the dedicated Parkes analysis for source tracing. It reports a Shklovskii distance of 156.96 ± 0.11 pc derived from the orbital derivative. The same paper's parallax-based result is a candidate to trace back to its joint fit for an acceleration calculation. The dedicated timing fit is the approved binary reference described below. [Dedicated Parkes timing analysis](https://arxiv.org/abs/2407.07132)

The approved J0437−4715 binary reference is the dedicated Parkes Table 1 PPTA-DR3 column. Both published columns are indexed in the [timing manifest](../catalog/j0437-timing-tables.json). The adopted column gives PX = 6.43 ± 0.05 mas and observed PBDOT = (3.733 ± 0.003) × 10⁻¹² s/s. With its own proper motion and orbital parameters, PAD obtains +0.234 ± 0.555 mm/s/yr using diagonal propagation of the published marginal errors. The calculation uses reciprocal timing parallax (155.52 pc). The separate VLBI and Shklovskii distances remain source evidence. The adopted-input batch was verified through CSV export. [Dedicated Parkes Table 1](https://arxiv.org/html/2407.07132#S3.T1)

### Release candidate 0.1.0-rc.11

The versioned preview now binds the [approved reference fits](../catalog/primary-fit-decisions.json) to the current review. J0437−4715 uses the dedicated Parkes PPTA-DR3 column and J1909−3744 uses the reviewed Fermi 3PC Nançay fit for its binary estimate. Both rows include source coordinates and diagonal timing uncertainty. J1909−3744 retains its separate NANOGrav-based spin preview and exports the range of the three reviewed binary fits in dedicated sensitivity columns. The release verifier checks the reference timing fields, uncertainty method and value, and sensitivity provenance.

Build from a snapshot containing the dedicated Parkes Table 1 manifest, a primary review generated from that snapshot, and the pinned Donlon v3 CSV used by earlier previews.

```sh
python3 -m catalog.release_candidate PRIMARY_REVIEW.json DONLON_V3.csv /path/to/0.1.0-rc.11
python3 -m catalog.release_review /path/to/0.1.0-rc.11 PRIMARY_REVIEW.json release-review.json
```

The joint data product still needs a distance-inference rule. For a first version, consider a declared high-precision timing-parallax domain where inverse-parallax sampling is insensitive to the positive-distance boundary. Keep weaker or nonpositive parallaxes in the timing records and leave their joint distance products pending until an explicit distance model is approved. Define the domain and interval coverage before publishing.

### Release candidate 0.1.0-rc.12

The companion product contains 10,000 aligned draws per approved binary fit and a summary with equal-tailed 68% marginal intervals. Start with positive timing parallaxes at signal-to-noise of at least 10, where the negative tail of the local Gaussian approximation is negligible. The product labels local Gaussian timing-error realizations and records the random seed, NumPy version, fit identities and release checksums. Each realization transforms the same timing draw into reciprocal distance, native-frame Cartesian position relative to the Solar System barycentre, and line-of-sight acceleration. Equatorial angular errors are sampled separately when their marginal errors and units are available with the diagonal timing fallback. The summary labels any position with fixed angular coordinates. This product represents uncertainty within the reference fit. Alternate-fit sensitivity stays in the science CSV.

Follow the rc.11 build and verification commands with an output directory for `0.1.0-rc.12`. The release includes `joint-draws.csv` and `joint-uncertainty.json`, both also available from the Accelerations tab. Join on catalog version, pulsar and method. The first preview includes J0437−4715 and J1909−3744 binary draws, both using reported marginal timing errors. Their sampled distance–acceleration correlations are approximately −0.995 and −0.893, respectively. The summary lists the pending estimates separately. Validation covered deterministic reproduction, reciprocal-parallax and Cartesian-distance identities, weak-parallax handling, integrity checks and both web downloads.

The next individual adoption decision is J1231−1411. The radio Table 1 solution has a parallax signal-to-noise of about 5.7, below the first companion product's domain. The published mass and astrometry samples omit the orbital-period derivative. Keep the intact-fit diagnostic and defer primary use unless the timing solution and uncertainty assumptions for this system are explicitly approved.

### Release candidate 0.1.0-rc.13

The joint uncertainty summary now also reports the 2.5th, 50th and 97.5th percentiles in `intervals_95`. The existing `intervals` field retains the 16th, 50th and 84th percentiles. Both summaries use the same aligned draws.

### Release candidate 0.1.0-rc.14

The approved J1231−1411 binary result uses the intact GBT and Nançay radio linear-regression column, including its observed orbital-period derivative and timing parallax. Diagonal propagation of the Table 1 marginal errors gives −7.14 ± 9.64 mm/s/yr (one standard uncertainty), consistent with zero. The reference fit and uncertainty method are recorded in the science CSV. The companion draw product still follows the high-precision parallax scope. J1231−1411 has parallax signal-to-noise about 5.7 and is listed as pending in that product. [Published timing solution, Table 1](https://arxiv.org/html/2511.10529v2)

### Release candidate 0.1.0-rc.15

The versioned release includes a separate `dm-distances.csv` from the exact discovery roster used in the primary review. It is available under Supplemental YMW16 distances in the Accelerations tab. The first bundle contains 597 model estimates for 607 below-threshold ATNF candidates. Release generation rejects mismatched rosters, and both the release verifier and web app check the supplement checksum. The science estimates are unchanged from rc.14.

```sh
python3 -m catalog.release_candidate PRIMARY_REVIEW.json DONLON_V3.csv /path/to/0.1.0-rc.15 --roster SNAPSHOT/discovery-roster.json
```

J1231−1411 has published optical distance evidence from its white dwarf companion. The approximately 0.35–0.51 kpc range is an allowable range under helium white dwarf models fitted to optical and radio constraints. The numerical range comes from Testa et al. Table 6. The paper supplies neither a trigonometric parallax nor a standalone distance likelihood. No compatible VLBI or Gaia parallax was verified in this search. The initial review retained the timing-based binary estimate pending a distance-model decision. [Companion study](https://doi.org/10.1093/mnras/stv1908) · [Radio timing discussion](https://arxiv.org/html/2511.10529v2)

### Release candidate 0.1.0-rc.16

The approved J1231−1411 calculation adopts the 0.35–0.51 kpc helium white dwarf model range from Testa et al. Table 6 as a central 95% interval. The source reports an allowable range under an age limit of 10 Gyr and does not assign it a coverage probability. PAD approximates the range with a Gaussian centered at 0.430 kpc with standard deviation 0.0408 kpc and treats it as independent of the adopted timing marginals for propagation. The timing parallax stays in the science CSV as source evidence. Joint draws use the adopted distance and vary the Table 1 timing parameters, with nonphysical orbital draws rejected. The draw file parallax column is the reciprocal of the adopted distance. The timing-only estimate from rc.14 remains archived. [Published white dwarf model constraints](https://doi.org/10.1093/mnras/stv1908)

### Release candidate 0.1.0-rc.17

All five preview pulsar–method estimates now have 10,000 aligned draws per estimate. Three are approved binary reference fits and two remain diagnostics. J2043+1711 uses the approved diagonal fallback after checking fit-matched timing products. Its 95% interval is approximately +0.51 to +4.23 mm/s/yr for the apparent acceleration. J1909−3744 spin draws condition on the published calibration and propagate timing uncertainties only, with a 95% interval of approximately +0.56 to +0.71 mm/s/yr. The spin product still needs the approved coefficient uncertainty and intrinsic scatter before primary release.

The remaining J2043+1711 decision concerns the interpretation of the orbital result. Retain it as a source-linked apparent acceleration with a potential local-contribution flag. The published analysis recommends omitting it from Galactic-field fits. Decide whether to keep it out of the default Galactic acceleration sample and spin-calibration training. [Dedicated J2043+1711 analysis](https://doi.org/10.3847/1538-4357/adbf90)

### Release candidate 0.1.0-rc.18

The reviewed J2043+1711 disposition keeps its apparent binary acceleration and draws with the possible local-contribution flag, and excludes the pulsar from the default Galactic sample and spin-calibration fit. The full science CSV and joint uncertainty summary record `galactic_sample_excluded`. The Accelerations page provides an explicit control to include the diagnostic. Its default download omits the excluded pulsar. The full, checksum-pinned science CSV remains available from the same page. [Dedicated J2043+1711 analysis](https://doi.org/10.3847/1538-4357/adbf90)

### Expanded spin-calibration validation

The training builder now traces spin and orbital inputs to the same publication-table column as well as intact timing files. It propagates the joint field and braking-target measurement covariance. For J0437−4715, the dedicated Parkes column supplies the matched spin inputs and timing parallax. For J1231−1411, the builder can evaluate the approved companion distance in the field proxy alongside the matching radio timing column. The result is an eligible-field candidate awaiting a separate training disposition because the external photometric distance influences the calibration predictor. Galactic-sample exclusions are applied before constructing training rows.

The six-system pilot combines the four [recorded pilot fit choices](../catalog/spin-calibration-pilot-decisions.json) with the approved J1909−3744 and J0437−4715 orbital references. Bind those decisions to the current proposal checksum before assembling training. Supply `--distance-decisions catalog/primary-fit-decisions.json` to include the J1231−1411 held-pending evidence. The fitted intrinsic scatter is 6.84 × 10⁻²² s/s. The leave-one-binary-out residuals for J0437−4715 and J0613−0200 are −6.09 and +6.45 in conditional predictive standard deviations. Both refits reach the zero-scatter boundary. This small-sample validation does not support promotion of the pilot to a primary spin calibration. Keep the published relation as a preview and expand the traceable training evidence before selecting a revised scatter model or considering exclusions.

The approved J1231−1411 sensitivity test adds its approved helium white dwarf distance and radio Table 1 covariance approximation to the six-system pilot. Run the same calibration twice from one training packet, using `--include-external J1231-1411` for the second run. Both fits and every leave-one-binary-out refit estimate nonnegative intrinsic scatter. Including J1231−1411 changes the slope from 5.993 to 5.971 × 10⁻²⁹ per gauss, the intercept from −2.841 to −2.902 × 10⁻²¹ s/s, and the intrinsic scatter from 6.844 to 7.106 × 10⁻²² s/s. Its held-out residual is −1.39 conditional predictive standard deviations. The J0437−4715 and J0613−0200 holdouts still reach zero scatter and have residuals of −5.95 and +6.49 conditional standard deviations. The test supports retaining J1231−1411 as a candidate for the expanded calibration but does not validate the small pilot for release.

### Catalog coverage before revisiting spin scatter

Defer comparisons of Gaussian and longer-tailed intrinsic scatter, and any residual-based training exclusions, until the broader catalog has supplied its eligible calibration binaries. Keep J0437−4715 and J0613−0200 in the validation record. The current rc.18 primary review matches indexed timing to 245 of 607 provisional below-threshold ATNF pulsars. The remaining 362 are a search and retrieval queue. Indexed timing indicates source coverage and still requires a separate acceleration eligibility assessment. Prioritize batch retrieval and fit review, including individual timing papers and traceable independent astrometry, before returning to the scatter model.

### Cluster astrometry for raw acceleration calculations

The Terzan 5 and M62 batch adds 11 source columns with PBDOT. Where individual astrometry is missing, consider a verified host-cluster distance and systemic proper motion for the Shklovskii correction. Review using the cluster proper motion as an approximation for a member and carry shared astrometric uncertainty across cluster members. Preserve timing astrometry where verified and record each adopted external input. The existing cluster rule retains the cluster gravitational contribution in the reported apparent line-of-sight acceleration.

The catalog owner approved the cluster-astrometry rule. Run `python3 -m catalog.cluster_orbital PRIMARY_REVIEW.json cluster-orbital-review.json` to reproduce the Terzan 5 and M62 pilot from the rc.20 snapshot. The [astrometry manifest](../catalog/cluster-astrometry.json) pins the published 6.62 ± 0.15 kpc (Terzan 5) and 6.03 ± 0.09 kpc (M62, kinematic) distances and the systemic proper motions. Member proper-motion components are preferred where measured. The pilot samples reported marginal uncertainties and reuses each cluster astrometric draw across members. It exports the apparent pre-GR acceleration and its between-member covariance and applies the approved trial-GR screen as a separate check. The pilot does not subtract the cluster potential.

Nine of 11 timing columns pass the provisional GR omission screen using two 1.8-solar-mass trial components. The omitted GR magnitude is recorded separately. M62C needs a component-mass check because the trial GR term can change its sign. M62F needs a source check on the printed eccentricity component before applying the GR screen. The report is a batch calculation diagnostic. [Terzan 5 timing](https://arxiv.org/html/2403.17799) · [M62 timing](https://arxiv.org/html/2403.12137)
