# Timing solution inventory

This command indexes complete UTF-8 parameter files staged from published releases. Each result retains the original file text, SHA-256, relative file path, release version, retrieval date and article and artifact links. The inventory preserves multiple solutions for a pulsar, including when two files contain identical bytes. It is independent of the legacy Flask database.

Place a manifest alongside the staged release directories. Use an immutable release version or commit, the paper's DOI or other article link, the artifact URL, and the date you retrieved the artifact. Choose patterns that match only the parameter files issued as timing solutions. The example names and URLs below illustrate the format.

```json
{
  "aliases": {
    "J1939+2134": ["B1937+21"]
  },
  "releases": [
    {
      "root": "release-directory",
      "patterns": ["timing/*.par"],
      "publication": "https://example.org/paper",
      "artifact_url": "https://example.org/archive",
      "version": "release-id",
      "retrieved": "2026-11-21"
    }
  ]
}
```

```sh
python3 -m database.timing_inventory build /path/to/manifest.json /path/to/inventory.json
python3 -m database.timing_inventory search /path/to/inventory.json 'PSR B1937+21'
```

Search accepts exact pulsar names and aliases. A file declaring multiple distinct names requires a verified alias mapping to resolve them to one identity. An invalid or empty manifest, a pattern matching no files, or an ambiguous file fails the build and leaves the previous inventory available. For a refreshed snapshot, stage new releases alongside the old ones, update the manifest, and write to a new output path.

The manifest records provenance supplied by the curator. At this stage the command checks link format and fingerprints the staged bytes. Live discovery, per-field parsing and verification, precision ranking, and combination proposals remain separate work.

## Published-data pilot

The [pilot manifest](../catalog/inpta-dr2-pilot.json) pins InPTA DR2 to commit `e2806fcb2c238ec38dd80784dfcb1e6c82f54728` and records the downloaded archive SHA-256. The two manifest entries associate deterministic DMX and alternate DM12 files with their respective papers. The DM12 noise paper describes generating these parameter files as starting points for its noise-model analysis. Fields may carry forward earlier values. [Deterministic timing paper](https://doi.org/10.1017/pasa.2025.10066) · [Noise analysis, section 4](https://arxiv.org/html/2512.20455#S4)

Run from the repository root with Python 3.13 or newer for archive glob support. Place the archive alongside a copy of the manifest.

```sh
pilot_dir=$(mktemp -d)
cp catalog/inpta-dr2-pilot.json "$pilot_dir/"
curl --fail --location \
  https://codeload.github.com/inpta/InPTA.DR2/tar.gz/e2806fcb2c238ec38dd80784dfcb1e6c82f54728 \
  -o "$pilot_dir/inpta-dr2.tar.gz"
python3 -m database.timing_inventory build \
  "$pilot_dir/inpta-dr2-pilot.json" "$pilot_dir/inventory.json"
python3 -m database.timing_inventory compare \
  "$pilot_dir/inventory.json" J1909-3744 F1 PX PBDOT
```

The pilot indexed 54 files, two per pulsar across all 27 reported sources. The archive reader verifies the checksum and reads selected member bytes directly. The comparison reports source links, file paths, parameter line numbers, original tokens, and timing context. For unambiguous TEMPO2 entries, it displays positive formal errors in file-native units. Other dialects and publication tables require their own uncertainty interpretation. A file's fit flag indicates how the parameter is configured in that file. The flag alone cannot establish where the measurement was estimated.

| J1909−3744 field | DMX value ± formal error | DM12 value ± formal error |
| --- | --- | --- |
| F1 (Hz/s, file-native TCB) | −1.6147333 × 10⁻¹⁵ ± 8.0400 × 10⁻²¹ (line 5) | −1.6148412 × 10⁻¹⁵ ± 8.9558 × 10⁻²¹ (line 5) |
| PX (mas) | 0.75935 ± 0.04614 (line 12) | 0.76956 ± 0.04348 (line 14) |
| PBDOT (s/s) | 5.0902211 × 10⁻¹³ ± 9.4114 × 10⁻¹⁶ (line 17) | 5.0902211 × 10⁻¹³ ± 9.4114 × 10⁻¹⁶ (line 19) |

DMX reports the smaller formal F1 uncertainty, while DM12 reports the smaller parallax uncertainty. The PBDOT value and uncertainty tokens are identical. The noise paper describes retaining earlier non-DMX parameters as a starting point, so the matching orbital entries provide no evidence of independent precision. Confirm the original measurement paper before adopting those entries for an acceleration. This comparison makes no fit selection and produces no accelerations. The next pilot step is to trace inherited orbital parameters and add an independent timing release and cited mass or distance constraints for comparison.

## Export published values

Use `export` for bulk access to the original parameter tokens. Omit `--pulsar` for all pulsars in the inventory. Names and aliases accepted by `search` also work with `--pulsar`.

```sh
python3 -m database.timing_inventory export "$pilot_dir/inventory.json" \
  F0 F1 PB PBDOT PX PMRA PMDEC PMELONG PMELAT BINARY A1 EPS1 EPS2 M2 \
  PEPOCH POSEPOCH EPHEM UNITS CLK > timing-values.csv
```

Each row is a parameter occurrence in one published file. It includes the file's publication, release, checksum, and line number. Value and trailing tokens retain their source spelling. Read these columns as text to keep all digits and exponent notation. The trailing tokens may include fit flags and uncertainty values, according to the source dialect. Use `search` to retrieve the entire timing file, and `compare` to inspect a single pulsar's variants side by side.

The publication column identifies the source of the file. Earlier papers that measured inherited parameters require separate lineage evidence, as in the [J1909−3744 pilot](j1909-validation.md#orbital-field-lineage).

### Include earlier measurement evidence

Supply a curated lineage manifest and its source inventory together. In the command below, `inpta.json` and `epta.json` are the outputs of the [InPTA](#published-data-pilot) and [EPTA](j1909-validation.md#reproduction) builds, respectively.

```sh
python3 -m database.timing_inventory export inpta.json \
  PBDOT M2 SINI PMRA PMDEC XDOT TASC EPS1 EPS2 PX --pulsar J1909-3744 \
  --lineage catalog/j1909-field-lineage.json --source-inventory epta.json
```

For each linked field the exporter checks both file hashes, the pulsar identity and the exact value and uncertainty tokens. Validated links appear as `inferred_exact_match`, with the earlier paper, file, line and supporting evidence. This status records the strength of the inference. Fields without a curated link appear as `file_source_only`. The export keeps the publication and original value from each timing file.

## Published timing tables

The [curated table transcription](../catalog/published-timing-tables.json) adds five published timing columns to the inventory. It retains the original numeric precision and uncertainty notation, with scientific exponents rendered as text such as `-2.17(7)e-13`. Each record identifies the paper, table, column and transcription checksum. Table fields retain their native units, and blank cells remain missing. Each original `.par` file remains a separate source record.

```sh
python3 -m catalog.table_inventory catalog/published-timing-tables.json tables.json
python3 -m database.timing_inventory merge combined.json literature-expanded.json tables.json
python3 -m database.timing_inventory compare combined.json J0952-0607 F1 A1 TASC DM
python3 -m database.timing_inventory export combined.json F1 PB PBDOT A1 TASC
```

The J0348+0432 entries preserve the combined, Antoniadis archival, and CHIME-only columns. The archival column carries the original paper attribution. The J0952−0607 entries preserve the gamma-ray and radio columns. The gamma-ray entries for A1 and TASC identify the radio column as their fixed input, and the table's DE405 and TDB context accompanies both records. The transcription includes the timing parameter sections and selected spin and eccentricity quantities reported as derived. It does not include pulse-template parameters or the combined astrophysical properties in the J0952−0607 table. [J0348+0432 Table 1](https://arxiv.org/html/2412.02850v1#S3) · [J0952−0607 Table 2](https://arxiv.org/html/1905.11352v2#S3.SS2)

Search, comparison, and CSV export include these records alongside file-based solutions. In the CSV, select `source_type` to distinguish the two record types and read `reported` as text for table entries. Table row and column citations accompany the values. The build checks table shape, unique column labels, and explicit cross-column references. New publications require a curated transcription.

The merged pilot now has 185 timing files plus five table columns across 39 pulsars. The ATNF coverage report distinguishes access to timing files from access to any timing data. Two additional below-threshold pulsars have table coverage.
