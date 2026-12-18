# J1909−3744 timing provenance and reference check

Pilot run November 21, 2026. The [InPTA manifest](../catalog/inpta-dr2-pilot.json) pins an immutable Git revision. The [EPTA manifest](../catalog/epta-dr2-j1909-pilot.json) pins the archive and its SHA-256. The EPTA archive also matched the MD5 published by Zenodo. This pilot checks field lineage and reconstructs central values from the published Donlon tables. All published fits remain separate.

## Orbital field lineage

EPTA DR2full+ contains the exact PBDOT value token `5.090221078341412e-13` and uncertainty token `9.4114110990746982153e-16` on line 19. The same tokens appear on line 17 of InPTA DR2 DMX and line 19 of InPTA DR2 DM12. Both InPTA variants also match EPTA DR2full+ exactly for the values and uncertainty tokens of M2, SINI, PMRA, PMDEC, XDOT, TASC, EPS1 and EPS2. Parallax differs. DMX omits the fit flag on the matched orbital-decay line, whereas DR2full+ and DM12 include it.

The exact agreement across linked parameters, the earlier release date, and InPTA's stated use of EPTA+InPTA ephemerides as starting points support EPTA DR2full+ as the antecedent for these fields. This is an inference from the files and methods. The public record examined here does not include an explicit field-by-field inheritance manifest. Treat the three occurrences as linked evidence and retain the EPTA measurement citation alongside both InPTA artifact citations. [EPTA timing paper](https://www.aanda.org/articles/aa/full_html/2023/10/aa46841-23/aa46841-23.html) · [InPTA timing paper](https://doi.org/10.1017/pasa.2025.10066) · [InPTA noise analysis](https://arxiv.org/html/2512.20455#S4)

The four EPTA archive variants give distinct formal PBDOT uncertainties. DR2full+ gives the smallest in this archive. EPTA-only DR2full reports `5.12160e-13 ± 2.31636e-15`. That fit shares EPTA observations with DR2full+, so the two are model and dataset comparisons with overlapping observations. The independent Parkes timing analysis reports `5.093(7)e-13` and a separately fitted parallax distance of 1.157 kpc with +0.014/−0.013 kpc uncertainty. Its Shapiro mass constraints are 1.486(11) and 0.2081(9) solar masses. [Parkes DR2 Table A6](https://academic.oup.com/view-large/298269117)

## Astrometry and mass evidence for review

| Evidence | Status for a future binary calculation |
| --- | --- |
| EPTA DR2full+ archive parallax of 0.92659 ± 0.01730 mas. The InPTA DMX and DM12 variants report 0.75935 ± 0.04614 and 0.76956 ± 0.04348 mas. | Preserve the three values with their source fits. Resolving the parallax differences matters because the Shklovskii term is nearly as large as the observed PBDOT. |
| Liu et al. 2020 Nançay timing parallax of 0.861(13) mas. EPTA's published Shklovskii analysis used Liu et al.'s parallax for this pulsar. | Candidate with an explicit published precedent. Check Nançay observation overlap with the proposed base fit before applying any cross-fit uncertainty model. [Nançay timing](https://doi.org/10.1093/mnras/staa2993) · [EPTA section 5.3](https://www.aanda.org/articles/aa/full_html/2023/10/aa46841-23/aa46841-23.html) |
| Parkes DR2 annual-parallax distance and its masses, quoted above. | Preserve as an intact alternative benchmark. The same table separately lists the 1.152(3) kpc Shklovskii distance, which uses orbital decay. Using that distance to correct the same orbital derivative would feed the target observable into its correction. [Parkes DR2 Table A6](https://academic.oup.com/view-large/298269117) |
| MeerKAT Shapiro masses of 1.45(3) and 0.205(3) solar masses. | Candidate independent mass pair for review. Preserve the pair jointly and confirm the original fit inputs and mass covariance before propagation. [MeerKAT Shapiro analysis](https://arxiv.org/abs/2212.04051) |

The pilot did not establish a stand-alone VLBI distance for J1909−3744. No cross-fit astrometry or masses were adopted.

## Donlon reference values

The diagnostic uses the signed residual of the printed period derivatives, multiplied by the exact SI speed of light and converted using a Julian year. The 2024 table does not list the period in the acceleration row, so the diagnostic uses the nearly identical period from the 2025 v3 CSV as a numerical scale. The bounds below reflect printing precision and hold the listed periods fixed. They are distinct from measurement uncertainties.

| Reference | Published (mm/s/yr) | Recomputed from printed terms (mm/s/yr) |
| --- | ---: | ---: |
| 2024 Table 1 binary | +1.2 ± 1.0 | +1.2782 |
| 2025 v3 binary | −0.02776 ± 3.15476 | −0.00714 |
| 2025 v3 spin | −2.07037 ± 3.21364 | −2.08661 |

The v3 binary and spin central values both fall within their respective printed-derivative rounding ranges, [−0.07890, +0.06462] and [−2.42368, −1.74954] mm/s/yr. Independently computing both v3 Shklovskii terms from its listed distance and proper motion reproduces the printed terms to their shown precision. The shift in the binary central value between publications is explained at table precision by the different Shklovskii terms, about 4.94 × 10⁻¹³ versus 5.12 × 10⁻¹³. The reference check does not validate the reported uncertainties or establish why the distance changed for this row. [2024 Table 1](https://arxiv.org/html/2401.15808) · [Pinned 2025 v3 reference](https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/blob/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv)

## Reproduction

Use the [InPTA pilot commands](timing-inventory.md#published-data-pilot) to build its inventory. For the EPTA comparison and Donlon diagnostic, run these commands from the repository root.

```sh
pilot_dir=$(mktemp -d)
cp catalog/epta-dr2-j1909-pilot.json "$pilot_dir/"
curl -fL https://zenodo.org/records/8300645/files/EPTA-DR2.zip -o "$pilot_dir/epta-dr2.zip"
python3 -m database.timing_inventory build "$pilot_dir/epta-dr2-j1909-pilot.json" "$pilot_dir/epta.json"
python3 -m database.timing_inventory compare "$pilot_dir/epta.json" J1909-3744 PBDOT M2 SINI PMRA PMDEC XDOT TASC EPS1 EPS2 PX
curl -fL https://raw.githubusercontent.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv -o "$pilot_dir/donlon-v3.csv"
python3 catalog/check_j1909_donlon.py "$pilot_dir/donlon-v3.csv"
```

## Combination review and intact-fit check

The [review inputs](../catalog/j1909-review.json) record the EPTA DR2full+ file and field locators, the intact Parkes Table A6 inputs, and the candidate supplements. Generate a JSON review report from the repository root.

```sh
python3 -m catalog.review_binary catalog/j1909-review.json
```

The report generates two pending proposals from the curated evidence. One proposes the Nançay annual parallax for the Shklovskii correction and flags overlapping observations and covariance for review. The other proposes the MeerKAT Shapiro masses as a pair and asks for a comparison with a mass-function derivation using the intact EPTA fit. The Parkes distance derived from orbital decay is flagged as circular for an orbital-decay correction. The circularity check uses the dependencies supplied in the evidence file. No proposal is adopted by generating the report. [Nançay annual parallax](https://doi.org/10.1093/mnras/staa2993) · [MeerKAT Shapiro masses](https://arxiv.org/abs/2212.04051) · [Parkes Table A6](https://academic.oup.com/view-large/298269117)

Using only the Parkes Table A6 row, the calculator gives a Shklovskii contribution of +5.10330 × 10⁻¹³, a GR contribution of −2.77249 × 10⁻¹⁵, and a residual of +1.74220 × 10⁻¹⁵, equivalent to **+0.1244 mm/s/yr**. This uses the published annual-parallax distance, both proper-motion components, and the Shapiro mass pair from the same analysis. Positive is away from the observer. [Parkes Table A6](https://academic.oup.com/view-large/298269117) · [Binary acceleration equations](https://arxiv.org/html/2401.15808)

At fixed timing inputs, increasing the distance by 0.01 kpc changes the residual acceleration by −0.3150 mm/s/yr. This sensitivity exceeds the central residual and shows why the distance treatment matters for this pulsar. It is a derivative with respect to distance. A validated interval on the residual requires an approved treatment of the joint timing and mass uncertainties.
