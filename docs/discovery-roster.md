# Discovery roster

The [ATNF manifest](../catalog/atnf-2.9.0.json) pins the PSRCAT 2.9.0 package downloaded on November 21, 2026. The roster command verifies the package hash and version, fingerprints the database and reference-file members, and preserves the original PSRCAT spin and identity tokens with line numbers. Keep the original package with any frozen discovery run. The official download URL can advance to a later release. [CSIRO PSRCAT collection](https://data.csiro.au/collection/csiro%3A62107)

```sh
curl -fL https://www.atnf.csiro.au/research/pulsar/psrcat/downloads/psrcat_pkg.tar.gz -o psrcat_pkg.tar.gz
python3 -m catalog.discovery_roster catalog/atnf-2.9.0.json psrcat_pkg.tar.gz \
  inpta.json epta.json > discovery-roster.json
```

The inventory arguments are the outputs of the [InPTA](timing-inventory.md#published-data-pilot) and [EPTA](j1909-validation.md#reproduction) pilot builds. More inventories can be appended. The roster matches timing files against ATNF J and B names, counts the matching files, and lists any other timing names as candidates for identity review.

The provisional discovery screen uses the observed dipole proxy from the PSRCAT package's convention, 3.2 × 10¹⁹ √(P × Pdot) G. The script takes a complete native period pair when present and otherwise derives the pair from spin frequency and its derivative. It keeps every source regardless of screen status, including cluster sources and pulsars with missing or nonpositive spin derivatives. The proxy uses observed spin evolution. It can differ from a proxy corrected for apparent acceleration and does not establish MSP classification or spin-acceleration eligibility. The input columns may be attributed to separate sources within PSRCAT.

## Pilot coverage

| Observed dipole proxy | ATNF entries | Entries with pilot files |
| --- | ---: | ---: |
| Below 10¹¹ G | 607 | 27 |
| At or above 10¹¹ G | 2,291 | 0 |
| Unavailable or nonpositive inputs | 1,605 | 0 |
| Total | 4,503 | 27 |

The two pilot inventories contained 58 files across 27 pulsars. The EPTA pilot contributes four J1909−3744 variants to the two InPTA variants already indexed for that pulsar. All pilot names matched ATNF. Coverage here measures the supplied pilot archives. The 580 remaining below-threshold entries and the 1,605 unclassified entries still need broader source searches, alongside verified discoveries outside ATNF.

## Expanded archival coverage

The [full EPTA DR2 manifest](../catalog/epta-dr2.json) indexes each published model variant in the same checksum-pinned archive used for the J1909−3744 pilot. It preserves the additional J1751−2857 model that omits BON128 as its own record. The [InPTA DR1 manifest](../catalog/inpta-dr1.json) pins the collaboration repository to commit `2c400d51428abd59d6cf842cd8fe7c840e819d0d` and indexes the narrowband and wideband variants separately. [EPTA DR2 archive](https://zenodo.org/records/8300645) · [InPTA DR1 timing paper](https://doi.org/10.1017/pasa.2022.46)

| Release | Files | Distinct pulsars |
| --- | ---: | ---: |
| InPTA DR2 | 54 | 27 |
| EPTA DR2 | 101 | 25 |
| InPTA DR1 | 28 | 14 |
| Combined | 183 | 36 |

All 36 names matched ATNF entries below the provisional observed-field threshold. Nine pulsars are newly covered relative to the pilot; all 14 InPTA DR1 pulsars were already represented by InPTA DR2, with DR1 contributing additional timing variants. The expanded archive search covers 36 of 607 below-threshold entries. The other 571 currently have no files in these three archives.

From the repository root, keep each archive beside its manifest copy and build each inventory. Use the InPTA DR2 commands documented in the [original pilot](timing-inventory.md#published-data-pilot) for `inpta2.json`. Substitute the full EPTA manifest for the one-pulsar manifest in the [EPTA pilot commands](j1909-validation.md#reproduction) to build `epta-full.json`.

```sh
pilot_dir=$(mktemp -d)
cp catalog/inpta-dr1.json "$pilot_dir/"
curl -fL https://codeload.github.com/inpta/InPTA.DR1/tar.gz/2c400d51428abd59d6cf842cd8fe7c840e819d0d \
  -o "$pilot_dir/inpta-dr1.tar.gz"
python3 -m database.timing_inventory build "$pilot_dir/inpta-dr1.json" inpta1.json
python3 -m database.timing_inventory merge expanded.json inpta1.json inpta2.json epta-full.json
python3 -m database.timing_inventory search expanded.json J1909-3744
python3 -m catalog.discovery_roster catalog/atnf-2.9.0.json psrcat_pkg.tar.gz expanded.json \
  > expanded-roster.json
```

The merged inventory uses the input inventories' hashes and deduplicates repeated references to the same archive member. Timing variants at different member paths or from different releases remain separate. Lookup, comparison, and CSV export work on the merged inventory.

## Literature discovery pilot

Run the search tool from the repository root. It writes a timestamped JSON report with the input roster hash, query URLs, reported result counts, returned metadata, and query failures. With a fixed roster, `--limit` and `--offset` select deterministic batches. Use `--all --plan-only` to list the whole uncovered queue without network calls.

```sh
python3 -m catalog.literature_discovery expanded-roster.json literature-plan.json --all --plan-only
python3 -m catalog.literature_discovery expanded-roster.json literature-pilot.json \
  --pulsar B0021-72C --pulsar J0348+0432 --pulsar J0952-0607 --rows 15
```

The default provider is arXiv. It searches canonical names, B names, and verified paper aliases with timing-related terms. For cluster sources it also searches by the cluster name found in the ATNF association. Crossref is available with `--provider crossref`, although the pilot encountered rate limits and broad results. Both providers return candidates for review. Coverage is limited to metadata and to the requested number of results. [arXiv API](https://info.arxiv.org/help/api/user-manual.html) · [Crossref API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)

Live searches save each result to the output JSON as it arrives. Rerun with the same arguments and `--resume` to keep successful results and retry failed or missing queries. Compare the number of saved queries with `planned_query_count` before interpreting coverage. For a fresh literature sweep, write a new report without `--resume`.

On November 21, 2026, the first expanded roster yielded 2,488 planned queries for 2,176 pulsars without staged files and with a below-threshold or unavailable field proxy. The arXiv pilot ran five queries. It surfaced the J0348+0432 CHIME timing paper at rank five and the J0952−0607 gamma-ray and radio timing paper at rank one. I verified Table 1 and Table 2 respectively and recorded their distinct columns in the [pilot evidence register](../catalog/literature-pilot-evidence.json). Those tables are located and ready for structured ingestion. [CHIME timing paper](https://arxiv.org/html/2412.02850#S3) · [J0952−0607 timing paper](https://arxiv.org/html/1905.11352#S3.SS2)

Both exact-name searches for 47 Tuc C returned zero results. The cluster-name query returned 106 metadata hits, of which the command retrieved the first 15. A follow-up check of the authors' timing page located two original parameter files. The page labels the same source as 47 Tuc C and the files use `J0023-7204C` and `0023-7204C`, while ATNF uses `J0024-7204C` and `B0021-72C`. The author page, coordinates, and agreement between the newer file and ATNF spin frequency support linking these spellings. The bytes and declared names remain intact. [Author-hosted timing files](https://www3.mpifr-bonn.mpg.de/staff/pfreire/47Tuc/) · [2003 paper](https://doi.org/10.1046/j.1365-8711.2003.06392.x) · [2017 paper](https://doi.org/10.1093/mnras/stx1533)

```sh
pilot_dir=$(mktemp -d)
cp catalog/47-tuc-c.json "$pilot_dir/"
curl -fL https://www3.mpifr-bonn.mpg.de/staff/pfreire/47Tuc/C_51600.par -o "$pilot_dir/C_51600.par"
curl -fL https://www3.mpifr-bonn.mpg.de/staff/pfreire/47Tuc/47TucC_final3.par -o "$pilot_dir/47TucC_final3.par"
python3 -m database.timing_inventory build "$pilot_dir/47-tuc-c.json" 47-tuc-c.json
python3 -m database.timing_inventory merge literature-expanded.json expanded.json 47-tuc-c.json
```

After this addition the inventory covers 37 pulsars in 185 files. 47 Tuc C is the first indexed timing source in the group whose observed spin inputs do not yield a positive field proxy. The remaining literature searches, broader archive ingestion, and out-of-ATNF discovery are outstanding.

## NANOGrav 15-year releases

The catalog now includes two pinned releases of the NANOGrav 15-year timing data. Their locally computed SHA-256 digests are recorded in the manifests. Both archives also matched the MD5 checksums published by Zenodo. [v1.0.1 archive](https://zenodo.org/records/8104459) · [v2.1.0 archive](https://zenodo.org/records/16051178) · [Timing publication](https://doi.org/10.3847/2041-8213/acda9a)

| Archive contents | v1.0.1 | v2.1.0 |
| --- | ---: | ---: |
| Narrowband primary files | 76 | 76 |
| Wideband primary files | 76 | 76 |
| Alternate TEMPO2 files | 68 | 68 |
| Alternate predictive files | 0 | 68 |
| Alternate no-red-noise files | 0 | 30 |
| Total files | 220 | 318 |
| Distinct pulsars | 68 | 68 |

The 220 original files match by relative path and exact bytes in both releases, and remain citable under both archive versions. The 98 additional files describe alternative models. Observatory-specific model names are mapped to their parent pulsar for lookup, while each file and its declared identity remain intact. The manifests also link the NANOGrav name J0557+1551 to ATNF's J0557+1550 using the collaboration's alias listing. [IPTA pulsar aliases](https://observations.ipta4gw.org/pulsars/) · [Discovery and timing paper](https://doi.org/10.1088/0004-637X/800/2/123)

From the repository root, with `combined.json` from the [published table step](timing-inventory.md#published-timing-tables):

```sh
ng_dir=$(mktemp -d)
cp catalog/nanograv-15yr-v1.0.1.json catalog/nanograv-15yr-v2.1.0.json "$ng_dir/"
curl -fL https://zenodo.org/records/8104459/files/NANOGrav15yr_PulsarTiming_v1.0.1.tar.gz \
  -o "$ng_dir/nanograv-15yr-v1.0.1.tar.gz"
curl -fL https://zenodo.org/records/16051178/files/NANOGrav15yr_PulsarTiming_v2.1.0.tar.gz \
  -o "$ng_dir/nanograv-15yr-v2.1.0.tar.gz"
python3 -m database.timing_inventory build "$ng_dir/nanograv-15yr-v1.0.1.json" ng15-v1.json
python3 -m database.timing_inventory build "$ng_dir/nanograv-15yr-v2.1.0.json" ng15-v2.json
python3 -m database.timing_inventory merge expanded-ng15.json combined.json ng15-v1.json ng15-v2.json
python3 -m catalog.discovery_roster catalog/atnf-2.9.0.json psrcat_pkg.tar.gz expanded-ng15.json \
  > expanded-ng15-roster.json
```

The merged roster contains 723 timing-file records and five table columns across 76 pulsars. Timing data cover 74 of the 607 provisional below-threshold entries and two entries without an available proxy. All mapped to ATNF.

The newer archive also publishes parameter correlation matrices. The index below links each matrix to its embedded timing model and reports differences from the corresponding standalone file. [NANOGrav release change log](https://zenodo.org/records/16051178)

### Parameter correlation products

The [correlation indexer](../catalog/correlation_inventory.py) reads the official v2.1.0 HDF5 products and exposes the embedded timing model with each matrix. Each record carries the source publication and archive, member path and checksum, matrix dimensions, and generation configuration and Git hash. The original matrix, parameter labels, uncertainties and units remain in the downloadable HDF5 file. The HDF5 README in each band describes their ordering. [NANOGrav v2.1.0](https://zenodo.org/records/16051178)

With `h5py` installed, use the archive and inventory from the v2.1.0 build above:

```sh
python3 -m catalog.correlation_inventory build "$ng_dir/nanograv-15yr-v2.1.0.tar.gz" ng15-v2.json ng15-correlations.json
python3 -m catalog.correlation_inventory search ng15-correlations.json J1909-3744
```

The index contains 151 matrices across 68 pulsars. It found 147 same-band, same-basename packaged-model candidates. All 147 differed from their embedded models in at least one noncomment token after whitespace and order were disregarded. The remaining four wideband products lacked a same-name packaged model. For J1909−3744 narrowband, the F0, F1, PBDOT and PX value tokens agree, while their trailing tokens differ. The index records these comparisons and exposes the embedded model as the model supplied with the matrix. The comparisons do not establish interchangeability with a standalone fit.

## Rebuild the current timing snapshot

The [source registry](../catalog/timing-snapshot-sources.json) lists the pinned archives, published tables and field lineage in the current PAD snapshot. Stage the original artifacts in one directory with the filenames specified by the release manifests and the registry. The source links and download commands are recorded in the release sections above. Use Python 3.13 or newer. For the optional matrix index, install `h5py`.

```sh
python3 -m catalog.build_snapshot /path/to/staged-artifacts /path/to/new-pad-snapshot --with-correlations
```

The command checks the pinned inputs, merges the timing files and tables, revalidates field lineage, and recalculates ATNF coverage. It writes `timing.json`, `discovery-roster.json`, `field-lineage.json` and, if requested, `correlations.json`. The resulting `snapshot.json` records the source registry and output checksums. A failed build leaves the requested output directory absent. Choose a new directory for each rebuild.

Use the output files with the [PAD launch instructions](catalog-web.md). This is a source snapshot for reproducible timing lookup and the future [primary acceleration catalog](primary-catalog.md).

## Parkes PTA DR3

The [Parkes manifest](../catalog/ppta-dr3.json) indexes 32 original parameter files in the collaboration's public data-combination repository. The manifest pins commit `fdbe6eb1c86d4c6cf2f1f518711e44ad1a9fd3fa` and records each file's SHA-256. During the acquisition, all downloaded bytes also matched their Git tree blob IDs. [Parkes timing publication](https://doi.org/10.1017/pasa.2023.36) · [Collaboration data repository](https://github.com/danielreardon/PPTA-DR3)

Stage the files alongside the other archives before running the snapshot builder. From the repository root, substitute the directory holding those artifacts for `/path/to/staged-artifacts`.

```sh
python3 - /path/to/staged-artifacts <<'PY'
import json
from pathlib import Path
import sys
from urllib.parse import quote
from urllib.request import urlretrieve

release = json.loads(Path('catalog/ppta-dr3.json').read_text())['releases'][0]
directory = Path(sys.argv[1]) / release['root']
directory.mkdir(parents=True, exist_ok=True)
origin = 'https://raw.githubusercontent.com/danielreardon/PPTA-DR3'
for filename in release['files_sha256']:
    url = f"{origin}/{release['version']}/analysis_codes/data/all/{quote(filename)}"
    urlretrieve(url, directory / filename)
PY
```

The refreshed inventory has 755 timing-file records and five table columns across 89 pulsars. Parkes added timing records for six published acceleration references that previously had none. See the [primary review queue](primary-catalog.md#input-review-queue) for the remaining gaps. Fields such as J1017−7156's reported negative parallax are retained as published. Their presence does not establish a usable distance. [Pinned J1017−7156 timing file](https://github.com/danielreardon/PPTA-DR3/blob/fdbe6eb1c86d4c6cf2f1f518711e44ad1a9fd3fa/analysis_codes/data/all/J1017-7156.par)

## Relativistic binary timing tables

The [relativistic binary transcription](../catalog/relativistic-binary-timing-tables.json) adds seven published table columns for four previously uncovered reference pulsars. The snapshot builder now accepts multiple table manifests, so the earlier two-pulsar transcription retains its original checksum.

- J0737−3039A has the 2021 timing table and its separate 2006 measurement. J0737−3039B has the 2006 B timing column. The latter marks the quantities assumed from A in the timing analysis and leaves the B-column orbital derivative missing. [Kramer et al. 2021, Table IV](https://arxiv.org/html/2112.06795#S6.SS1) · [Kramer et al. 2006, Table 1](https://www.parkes.atnf.csiro.au/people/sar049/papers/JMS_33.pdf)
- J2222−0137 has separate DDGR, DDK, and DDK Bayesian grid records. The DDGR orbital derivative carries the paper's model dependency and the table's native scale. [Guo et al. 2021, Table 4](https://arxiv.org/html/2107.09474#S4.SS3)
- J1518+4904 has the five-telescope timing solution. The PBDOT fit is retained with its uncertainty and the paper's interpretation as a limit. [Janssen et al. 2008, Table 2](https://pure.uva.nl/ws/files/1088874/65596_301869.pdf)

The rebuilt inventory contains 755 timing files and 12 table columns across 93 pulsars. The [review queue](primary-catalog.md#input-review-queue) covers 47 of the 53 published acceleration reference names. The adopted primary catalog will need to represent the double pulsar's shared orbit explicitly. Donlon v3 reports the same binary acceleration and uncertainty under both names. [Pinned Donlon v3 reference](https://github.com/thomasdonlon/Empirical_Model_MSP_Spindown_Accels/blob/6cb4e31f6b2e732f5973b024634507c2e4f59988/v3/data.csv)

## Remaining acceleration reference pulsars

The [Fermi 3PC manifest](../catalog/fermi-3pc-reference.json) adds two original radio parameter files distributed in the Fermi electronic supplement. The [additional source tables](../catalog/reference-gap-tables.json) add five published columns for four remaining pulsars, including a separately labeled EPTA preprint fit. B1913+16 is resolved to its ATNF J-name, J1915+1606, for lookup. Source spellings remain in the publication references. [Fermi 3PC](https://doi.org/10.3847/1538-4357/acee67) · [B1913+16 timing](https://arxiv.org/html/1606.02744#S4) · [J1721−2457 timing](https://openaccess.inaf.it/bitstream/20.500.12386/24582/2/Desvignes2016_arXiv.pdf) · [J1911−1114 IPTA timing](https://doi.org/10.1093/mnras/stz2857) · [EPTA preprint](https://arxiv.org/abs/2611.07363v3) · [J2322−2650 timing](https://doi.org/10.3847/2041-8213/ae157c)

Stage the two original files before rebuilding. The snapshot builder checks their contents against the manifest pins.

```sh
mkdir -p /path/to/staged-artifacts/fermi-3pc-models
curl -fL https://fermi.gsfc.nasa.gov/ssc/data/access/lat/3rd_PSR_catalog/3PC_HTML/3PC_TimingModels/J0218%2B4232_NRT.par \
  -o '/path/to/staged-artifacts/fermi-3pc-models/J0218+4232_NRT.par'
curl -fL https://fermi.gsfc.nasa.gov/ssc/data/access/lat/3rd_PSR_catalog/3PC_HTML/3PC_TimingModels/J1400-1431_GBT_NRT.par \
  -o /path/to/staged-artifacts/fermi-3pc-models/J1400-1431_GBT_NRT.par
```

The refreshed snapshot contains 757 timing files and 18 publication table columns across 99 pulsars. All 53 published reference names have timing records. The Geyer et al. timing tables supply the orbital period and derivative for J1933−6211. The primary review links the double pulsar's shared orbit and tracks the unresolved J0218+4232 derivative provenance. [Primary review queue](primary-catalog.md#input-review-queue)

## 47 Tucanae author-hosted timing fits

The full parameter-file section of the author-hosted archive contributes 37 additional files and 22 newly indexed pulsars. Together with the two files for 47 Tuc C, PAD indexes 39 original timing files for 23 cluster pulsars. The manifest preserves the paper attribution of each column, including the W and X fits from Ridolfi et al. and the historical aa fit from Freire & Ridolfi. It reconciles file and archive-page spellings to the ATNF roster. The 47 Tuc aa file is labeled historical because it uses the earlier spin harmonic identified by the authors. [Author-hosted parameter files](https://www3.mpifr-bonn.mpg.de/staff/pfreire/47Tuc/) · [47 Tuc aa correction](https://github.com/pfreire163/Dracula)

Stage the files in the same directory as the other snapshot artifacts. This downloads the exact filenames in the manifest. The snapshot builder verifies their checksums.

```sh
python3 - /path/to/staged-artifacts <<'PY'
import json
from pathlib import Path
import sys
from urllib.request import urlretrieve

stage = Path(sys.argv[1])
for manifest in ("47-tuc-c.json", "47-tuc-timing.json"):
    for release in json.loads((Path("catalog") / manifest).read_bytes())["releases"]:
        urlretrieve(release["artifact_url"], stage / release["patterns"][0])
PY
```

The expanded snapshot contains 794 files and 18 publication-table columns across 121 pulsars. It covers 105 of 607 entries below the provisional field threshold and 15 entries with unavailable field estimates. The context registry flags the cluster potential, reported spiders, and evidence of possible local perturbations. Cluster timing derivatives require cluster-aware interpretation before use as Galactic accelerations. The release candidate continues to reference the snapshot it was built from. [Cluster acceleration analysis](https://doi.org/10.1093/mnras/stx1533)

## MeerKAT PTA 4.5-year timing release

PAD indexes all 83 released parameter files from the MeerKAT PTA 4.5-year timing archive. The [source manifest](../catalog/meerkat-pta-4.5yr.json) pins the original archive checksum and retains the individual member paths, parameter tokens, and publication link. Stage the archive under the filename below before rebuilding the snapshot. [Data Central release](https://docs.datacentral.org.au/meerkat-pulsar-timing-array/45-year/accessing-the-data/) · [Miles et al. release paper](https://doi.org/10.1093/mnras/stae2572)

```sh
curl -fL https://docs.datacentral.org.au/documents/52/partim.tar.gz \
  -o /path/to/staged-artifacts/mpta-4.5yr-partim.tar.gz
```

The release adds timing coverage for 32 pulsars. The combined snapshot now contains 877 parameter files and 18 publication table columns across 153 pulsars. It covers 132 of 607 below the provisional magnetic-field threshold, plus 20 with unavailable field estimates.

Of the 32 newly indexed pulsars, J1231−1411, J1431−5740, and J1652−4838 have an explicitly fitted orbital period derivative in their MeerKAT file. J1231−1411 and J1652−4838 also report a parallax in the same fit. J1653−2054 and J1946−5403 use fitted orbital-frequency derivatives with higher terms. These are timing candidates for review. The number of newly indexed pulsars measures archival coverage, and the primary review still needs to assess intrinsic orbital effects, source compatibility, and acceleration uncertainty.

## IPTA DR2 combinations

PAD indexes all 260 released parameter files across 65 pulsars. It keeps Combinations A and B and the two time coordinate systems, TCB and TDB, as individually labeled artifacts. IPTA reports that A uses a different dispersion-measure treatment and imports white-noise parameters from earlier releases, while B estimates its white- and red-noise parameters from the combined data. The combinations reuse observations, and the TCB and TDB versions represent the same combination in different time coordinate systems. Treat these as related source records when reviewing or combining parameters. [IPTA data releases](https://www.ipta4gw.org/data-release/#data-release-2) · [Perera et al. 2019](https://doi.org/10.1093/mnras/stz2857)

Stage both original archives before running the snapshot build.

```sh
curl -fL https://ipta4gw.org/files/data/ipta_dr2_A.tar.gz -o /path/to/staged-artifacts/ipta-dr2-A.tar.gz
curl -fL https://ipta4gw.org/files/data/ipta_dr2_B.tar.gz -o /path/to/staged-artifacts/ipta-dr2-B.tar.gz
```

J0621+1002, J1949+3106, and J2019+2425 are newly indexed. The snapshot contains 1,137 timing files and 18 table columns across 156 pulsars, including 135 of 607 below the provisional field threshold. The IPTA fits supply orbital-derivative evidence for J0610−2100, a flagged black widow. Its same-fit record lacks parallax and its orbital derivative still requires interpretation before use as an acceleration. All four IPTA DR2 models for J0218+4232 omit the orbital period derivative, so its original derivative provenance remains open.

## Fermi LAT 3PC timing archive

A six-pulsar arXiv metadata batch returned exact-name matches for two targets. Checking the electronic supplement directly supplied timing files for five of the six. The sixth, J0203−0150, has a published Arecibo and FAST timing table that remains queued for ingestion. [Fermi electronic supplement](https://fermi.gsfc.nasa.gov/ssc/data/access/lat/3rd_PSR_catalog/) · [J0203−0150 timing table](https://academic.oup.com/view-large/382572443)

The [pinned manifest](../catalog/fermi-3pc-timing.json) selects 131 parameter files associated with below-threshold or unavailable ATNF field estimates. It keeps original bytes and all selected sub-epoch files. It leaves out redacted records and the J1023+0038 phase model, whose file has no embedded pulsar identifier. The two previously indexed individual 3PC files are byte-identical to the archive copies. The current build uses the archive copies. [Archive README](https://fermi.gsfc.nasa.gov/ssc/data/access/lat/3rd_PSR_catalog/README_3PC_TimingModels.txt)

```sh
curl -fL https://fermi.gsfc.nasa.gov/ssc/data/access/lat/3rd_PSR_catalog/3PC_TimingModels_20230725.tgz \
  -o /path/to/staged-artifacts/fermi-3pc-timing.tgz
```

The rebuilt snapshot contains 1,266 timing files and 18 publication table columns across 225 pulsars, including 203 of 607 below the provisional threshold. The interface labels the Fermi files as phase ephemerides and distinguishes files named Beyond 3PC. The catalog DOI identifies the distribution. Trace the underlying fit through the archive README, Table 4, and observatory references before adopting parameters from these files. In particular, a phase model's validity interval and fitted derivatives need source review before use in an acceleration estimate. [Fermi 3PC paper](https://doi.org/10.3847/1538-4357/acee67)

## Individual-pulsar literature search

Broad discovery needs a per-pulsar literature pass alongside release ingestion. Include pulsars with existing solutions to find revised fits and standalone timing papers. Search the catalog name and aliases both with and without timing keywords. Use the catalog reference tokens and publisher or bibliographic searches for names missed by metadata queries. Verify any candidate against its paper, supplement, or author-hosted artifact before indexing it. Keep zero results and failed requests in the search record so coverage can be audited.

Plan the complete eligible-roster pass with:

```sh
python3 -m catalog.literature_discovery /path/to/discovery-roster.json individual-plan.json \
  --all --include-indexed --name-only --plan-only
```

Remove `--plan-only` and use disjoint `--limit` and `--offset` batches for the searches. Leave off `--name-only` to include timing keywords and cluster queries. Offset batches should use the same pinned roster.

The first name-only pilot recovered the J2043+1711 discovery and acceleration papers. It returned zero results for J0203−0150, although a publisher search found its timing solution. This is a concrete example of why an empty arXiv result should trigger a search through the catalog citation or publisher. [J2043+1711 discovery paper](https://arxiv.org/abs/1202.1128) · [J2043+1711 acceleration paper](https://doi.org/10.3847/1538-4357/adbf90) · [J0203−0150 timing table](https://academic.oup.com/view-large/382572443)

PAD now indexes four source columns from the Arecibo and FAST follow-up Table 3 for J0203−0150, J0925+6103, J1811−0624, and J1813−0402. The table preserves published spin and orbital parameters. The YMW16 distance is recorded as a DM-model estimate, and the companion mass estimates carry their assumptions. The paper refers requests for intermediate data to the authors. The snapshot now has 229 pulsars, including 207 of 607 below the provisional field threshold. [Follow-up paper](https://doi.org/10.1093/mnras/stac1305) · [Timing table](https://academic.oup.com/view-large/382572443)

### ATNF citation sweep

The discovery snapshot includes the PSRCAT reference index from the same checksum-pinned archive as the roster. The offline citation provider follows the reference codes attached to catalog fields, including spin, orbital, and astrometric values. It reports the citation, reference code, referenced fields, and pulsar name. The report also groups pulsars by reference code so a paper covering multiple objects can be checked once. Each result is a lead until the original publication and its timing data are verified.

```sh
python3 -m catalog.literature_discovery /path/to/discovery-roster.json atnf-citations.json \
  --provider atnf --all --include-indexed
```

The first sweep found 546 distinct references across all 2,212 eligible roster entries. For J0203−0150, the catalog code `mzl+23` points directly to the Arecibo and FAST paper behind its spin frequency, derivative, and orbital period. This recovers the publication missed by the name-only arXiv search. Among below-threshold pulsars without indexed timing data, the largest shared lead for spin derivatives was the FAST GPPS binary survey. ATNF links that paper to 29 of these pulsars, and the paper reports 29 timing solutions. Verify the match and ingest the timing artifacts as a separate source pass. The sweep also retains catalog references for individually studied pulsars for the subsequent literature review. [J0203−0150 timing table](https://academic.oup.com/view-large/382572443) · [FAST GPPS binary survey](https://doi.org/10.1088/1674-4527/ada3b8)

## FAST GPPS binary survey timing solutions

The ATNF citation sweep's 29 matches for `why+25` correspond to all 29 phase-coherent fits in Wang et al. Appendix Table A1. Eighteen catalog identifiers carry an `_P` suffix. The [transcription manifest](../catalog/fast-gpps-viii-tables.json) links the paper spellings to those identifiers. All 29 table spin frequencies agree at printed precision with their ATNF values and cite the same publication token. [Published paper](https://doi.org/10.1088/1674-4527/ada3b8) · [Appendix timing table](https://arxiv.org/html/2412.03062v2#Ax1.T1)

The snapshot uses the source tables. No original parameter files were located in this pass. The table manifest preserves each column as a separate timing solution, identifies derived quantities and dispersion-measure distances, and records the common DE440 ephemeris, TDB units, and TT(TAI) clock. It keeps the J1904+0553 `px` value with its original label and unspecified unit. The preliminary orbits in the discovery table are distinct from the phase-coherent timing solutions.

The rebuilt snapshot has 258 pulsars and 51 publication table columns, including timing coverage for 236 of 607 entries below the provisional threshold. All 29 additions have a reported spin frequency and derivative. Table A1 supplies no orbital period derivatives. These are source timing records pending acceleration input review.

## EPTA black-widow timing study

The snapshot indexes all three published Table 2 columns for J0023+0923, J2214+3000, and J2234+0944. The transcription distinguishes the low-frequency WSRT dispersion-measure fits, the two DM-based distance estimates, and the trial semimajor-axis derivative omitted from the J2214+3000 timing fit. It preserves the journal version, whose J0023+0923 derived orbital derivative differs from the value stated in Section 3.1 of the arXiv version. The rebuilt snapshot contains 1,266 timing files and 56 publication table columns for 258 pulsars. Original parameter files corresponding to these three columns were not located in this pass. [Journal paper and table](https://openaccess.inaf.it/bitstreams/3a19a538-3efd-408e-81ca-a8f90caca0f0/download#page=5) · [arXiv text](https://arxiv.org/html/2003.10352#S3)

The refreshed offline citation sweep covers 2,212 provisional roster entries and 546 references. Among below-threshold pulsars without indexed timing, the largest shared spin-derivative lead is PSRCAT code `kjk+24`, which links 16 pulsars to the MeerKAT Thousand Pulsar Array release. The journal lists the lead author as Keith and explicitly distinguishes the Thousand Pulsar Array from MeerTime's MSP programme. Its ephemerides are leads under the broader magnetic-field scope. The TRAPUM UHF survey is a more direct MSP lead. Eight uncovered roster entries cite `tcb+26` for their spin derivatives, and the journal lists original timing files in its supplement. Verify the coverage and preserve the original files before transcribing individual table values. [MeerKAT TPA paper](https://doi.org/10.1093/mnras/stae937) · [TRAPUM UHF paper and supplement](https://academic.oup.com/mnras/article/547/4/stag406/8501212#supplementary-data)

## TRAPUM UHF survey timing solutions

The [TRAPUM timing manifest](../catalog/trapum-uhf-timing-tables.json) adds all eight published timing columns in Tables 2 and 3. J1346−2610 and J1712−1920 have radio-only fits. The other six have joint radio and gamma-ray fits. Each pulsar matches an existing below-threshold roster entry that previously had no indexed timing record. The snapshot contains 1,266 original timing files and 64 timing-table solutions across 266 pulsars. [TRAPUM UHF journal paper](https://doi.org/10.1093/mnras/stag406) · [Published tables](https://pure.mpg.de/rest/items/item_3695468_3/component/file_3702533/content#page=6)

The journal lists original parameter files in its supporting information. The publisher page redirected to an inaccessible endpoint in the browsing tool, and the local network could not resolve the publisher host. The snapshot therefore uses published table transcriptions. Exact-file ingestion remains open. The ninth MSP, J1910−5320, has no column in Tables 2 and 3. The paper describes a radio fit with two orbital-frequency derivatives, which remains a source lead. [Publisher supplement](https://academic.oup.com/mnras/article/547/4/stag406/8501212#supplementary-data)

The separate Dodge et al. publication supplies Table 1 for the ninth TRAPUM UHF MSP, J1910−5320. PAD now indexes its 218.7-day BTX radio fit. The table retains the authors' adopted Gaia DR3 companion astrometry, including the negative parallax, with field-level roles. The UHF supplement retrieval remains open. [Dodge et al. Table 1](https://pure.mpg.de/rest/items/item_3570822_5/component/file_3592466/content#page=4)

## Catalog-wide collection and review

Use the same run directory to resume against the same pinned snapshot and search settings.

```sh
python3 -m catalog.collect /path/to/snapshot /path/to/collection-run
```

The command combines existing timing records, ATNF citations, arXiv and Crossref searches across canonical names and aliases, and one timing-literature query per cluster. It writes `review.json` and saves each live result to a provider checkpoint. Rate limits and DNS failures pause the affected provider so remaining queries stay pending. Use `--offline` to assemble a packet while leaving live searches pending, and `--limit` for a bounded pilot. For a new snapshot or later search pass, use a new run directory. Add `--previous /path/to/earlier/review.json` to identify newly indexed records. A missing snapshot can be built in the same invocation with `--artifacts /path/to/staged-artifacts`.

A pulsar can have both collected fits and known missing source data. The packet distinguishes indexed records, verified data whose retrieval failed, incomplete searching, and completed searches with no relevant result in the checked sources. Unverified citations and metadata matches remain leads. The current implementation indexes staged, checksum-pinned artifacts and records known retrieval failures from a source ledger. It does not yet resolve new metadata hits to downloadable files or automatically retry the publisher artifacts in that ledger.

### TRAPUM UHF supplement retrieved

The publisher supplement supplied on November 24, 2026 contains eight MSP parameter files, six slow-pulsar parameter files and two observing logs. PAD pins the eight MSP files by SHA-256 in the [supplement manifest](../catalog/trapum-uhf-supplement.json). The six slow-pulsar files lack spin derivatives and remain in the supplied download. The logs describe observations. For a rebuild, stage the eight pinned files in a `stag406_supplemental_files` subdirectory under the artifact directory, preserving the original filenames and bytes.

For the eight MSP records, the file central values of F0, F1 and PB, where PB is present in both records, match the published table rounding in seven cases. J1831−6503 differs for all three fields. Its supplement file has a shorter span than the joint timing analysis described in the paper and provides a distinct record for review. J1346−2610 contains a zero PBDOT without an explicit fit flag or uncertainty. It remains marked for source review. The supplement lacks a J1910−5320 file. Its separately published Dodge et al. table remains indexed. [TRAPUM UHF paper and supplement](https://doi.org/10.1093/mnras/stag406) · [J1910−5320 timing paper](https://doi.org/10.1093/mnras/stae211)

The collection command also writes `publications.json` from the current review packet. This queue merges shared DOI identifiers across providers, retains source URLs and pulsar associations, and identifies publications already indexed for an update check. Cluster-only leads require verification of their member coverage. Regenerate a publication queue from a completed run without network requests using:

```sh
python3 -m catalog.publication_queue "$HOME/pad-collection-run/review.json" /tmp/pad-publications.json
```

### Pinned archive retrieval

`python3 -m catalog.retrieve catalog/nanograv-15yr-v2.1.0.json /path/to/artifacts /path/to/retrieval.json` retrieves archive URLs already verified in a source manifest. It verifies SHA-256 before installing each artifact, checks existing files on resume, and records failures for retry. HTML supplement landing pages require resolution to an actual artifact before they enter this path. Direct individual files and discovery of new download links remain implementation work.

The downloader also supports a single checksum-pinned individual file whose URL filename matches its manifest entry. For multiple individual files, supply `files_urls` with exactly the same relative filename keys as `files_sha256`. URLs may be download endpoints without a filename. The release's `artifact_url` remains the source landing-page citation; retrieval uses each explicit file URL.

```json
{
  "releases": [{
    "root": "published-timing",
    "publication": "https://doi.org/PUBLICATION",
    "artifact_url": "https://publisher.example/supplement",
    "patterns": ["*.par"],
    "files_sha256": {"J0000+0000.par": "REPLACE_WITH_VERIFIED_SHA256"},
    "files_urls": {"J0000+0000.par": "https://publisher.example/download?id=123"}
  }]
}
```

Verify the original bytes and source association before adding real URLs and checksums. Run the same `catalog.retrieve` command above, or pass the manifest to `catalog.collect --retrieve-manifest`. The downloader validates the complete batch before retrieval, rejects conflicting URLs or destinations and paths escaping the artifact directory, and records each file separately. Multiple timing selections from one identical pinned archive share one download. A failed file leaves no partial destination and does not prevent attempts for the other files. On resume, existing files are rehashed and only missing files are downloaded. A changed local file is reported as a failure and retained for investigation. The command exits with status 1 if retrieval remains incomplete. This format makes verified multi-file supplements retrievable; it does not automatically verify links found by the resolver.

### Check staged inputs and snapshot integrity

Check all registered inputs before rebuilding:

```sh
python3 -m catalog.snapshot_check preflight artifacts preflight.json
```

The report lists every missing, unreadable or checksum-mismatched artifact and its source manifests. It also validates all publication-table structures and fingerprints the local manifests. Status 1 means the staged inputs are incomplete; the report is still written. The build still validates archive members, pulsar identities and lineage.

After building, verify the snapshot independently:

```sh
python3 -m catalog.snapshot_check verify /path/to/snapshot snapshot-check.json
```

This checks pinned snapshot files, embedded timing-file checksums, the roster's association with the exact timing inventory, and field lineage. Snapshot builds verify their output before installing the directory. Collection, primary-review generation and the web app also verify an adjacent `snapshot.json` when present. Legacy standalone timing inventories remain supported. Integrity checks do not approve scientific inputs.

### Review available sources while restoring archives

```sh
python3 -m catalog.source_audit artifacts /path/to/new-source-audit
```

When the pinned ATNF archive has been restored, add `--with-roster` to generate a discovery roster from the available sources. The report explicitly labels its coverage `available_registered_sources_only`. Missing registered manifests stay listed. This permits gap-queue preparation and correct cluster metadata while the rest of the archives are restored. It does not establish full-snapshot coverage.

The audit builds all registered publication tables and any complete, checksum-matched timing-release manifests. It writes a merged inventory, primary and sample review evidence, fit proposals, grouped review, preflight results and a checksum report. Missing or changed source artifacts remain listed. The command creates a fresh directory atomically and refuses to replace an existing audit.

This is a partial source audit, not a replacement for the timing snapshot. It omits cross-release field lineage and covariance products, and includes a roster only when requested. It makes no fit adoptions or acceleration calculations. The first November 30 audit indexed 39 restored 47 Tuc timing files and 131 existing table columns for 145 distinct pulsars. The [expanded restoration audit](validation/restored-source-audit.json) indexes 1,922 files and the same 131 table columns for 915 distinct pulsars, with available-source roster coverage of 285 of 607 below-threshold entries. The [latest staging report](validation/restored-source-preflight.json) lists ten missing artifacts. These counts do not replace full-snapshot coverage.

Audit builds verify their pinned outputs and review associations before installation. To verify one independently:

```sh
python3 -m catalog.snapshot_check verify-audit /path/to/source-audit audit-check.json
```

Collection, primary-review generation and the web app automatically verify an adjacent `audit.json` when no `snapshot.json` is present. Collection packets retain the audit fingerprint and partial-coverage scope. Legacy inventories without either manifest remain supported.

Check every source page and timing download without opening a server:

```sh
.venv/bin/python -m catalog.web_check /path/to/source-audit/timing.json web-check.json
```

The checker records rendering failures, missing CSV rows and mismatched parameter-file download checksums, and exits with status 1 on a failure. It also checks the catalog and reference-acceleration landing pages. This is a software check, not validation of acceleration calculations or scientific eligibility.

To build an individual source inventory from a separate artifact directory:

```sh
python3 -m database.timing_inventory build catalog/47-tuc-c.json source-inventory.json --artifacts artifacts
```

### Bound and resume discovery work

Search only uncovered below-threshold entries from an existing snapshot, limiting each invocation to two live requests per provider:

```sh
python3 -m catalog.collect /path/to/snapshot /path/to/new-gap-run \
  --unindexed --field-screen below_threshold --limit 20 --max-queries 2
```

Rerun the same command to continue the saved plan. Successful queries are reused; unrequested queries remain pending. `--max-queries` limits live requests rather than pulsars, because aliases and cluster searches generate extra queries. `--offset` skips selected pulsars before applying `--limit`, so a fresh run directory with `--offset 20 --limit 20` handles the next batch. `--field-screen unavailable` retains a separate path for uncertain field estimates. The default scope continues to include both existing in-scope categories.

Collection now resolves timing names through roster aliases and distinguishes truncated metadata results from complete searches. Cluster-name matches enter the publication queue as cluster leads requiring member verification; they do not establish a timing detection for every member searched. Old cached cluster results without cluster-match evidence are refreshed on their next request-budgeted pass.

Add one or more `--retrieve-manifest catalog/source.json` arguments and `--artifacts /path/to/artifacts` to `catalog.collect` to retrieve verified artifacts before snapshot construction. Each manifest receives a resumable report, and `retrieval.json` summarizes the outcomes. Failed retrievals stop snapshot construction and retain their reports for retry. Use a new snapshot path when newly retrieved sources change the snapshot contents. Existing snapshots retain their pinned inputs.

Run `python3 -m catalog.resolve publications.json resolution.json --limit 10` to check publication landing pages for links to timing files and archives. The report records the source page and candidate URLs. Rerun against the same queue and report to retry failed requests, and raise the limit to extend the batch. Links identified by file extension require source verification and a checksum before ingestion. Supplements served through menus or links without file extensions may require a publisher-specific resolver.

Add `--resolve-limit 10` to a live collection run to inspect the first ten publications in the saved queue. The resolver follows one level of links labeled as supplementary or supporting material, with up to five such links per landing page. It also recognizes timing and archive filenames supplied in download headers. The resolution report is keyed by the publication queue fingerprint and records the parent page for each followed link.

### GBNCC VIII ingestion batch

The completed literature sweep led to the GBNCC VIII survey. The snapshot now indexes 15 timing records transcribed from the arXiv v1 rendering and attributed to the journal publication. The batch follows the provisional roster and includes sources whose ATNF field estimate is unavailable. Six survey entries already at or above the field threshold were outside this batch. The selected fields include spin, sky position, DM-model distances, binary parameters where present, and reported proper motion and parallax. These transcriptions cover selected fields. Retrieval of original parameter files and the HTRU XVI ingestion pass remain open. [Journal publication](https://doi.org/10.3847/1538-4357/aceef7) · [Source tables](https://arxiv.org/html/2305.13624v1)

The verified rebuild increased timing coverage from 267 to 280 distinct pulsars and publication-derived records from 67 to 82. The catalog preserves the 15 survey records separately from earlier fits and ties each record to the source manifest.

### HTRU XVI ingestion batch

The HTRU XVI batch indexes nine phase-connected fits under the provisional field screen. Four are binary solutions from Table 7 and five come from Tables 5 and 6. The transcription retains the spin-derivative scale, labels DM-model distances, and stores absolute Laplace-parameter and eccentricity limits as limits. The verified rebuild increased timing coverage from 280 to 288 distinct pulsars and publication-derived timing records from 82 to 91. Original timing files remain a retrieval lead. [Journal publication](https://doi.org/10.1093/mnras/staa039) · [Source tables](https://arxiv.org/html/2001.01823)

Compare two pinned rosters with `python3 -m catalog.roster_delta OLD.json NEW.json delta.json`. The report identifies new entries, newly in-scope entries, and identity changes using canonical names and aliases. Ambiguous matches stay visible for review. Pass `--previous-roster OLD.json` to `catalog.collect` with a fresh run directory to search the new and newly in-scope entries in the current snapshot. Use a newly built snapshot when adopting a different ATNF release. Publication discovery for pulsars absent from both rosters requires a separate name-independent search.

Run `python3 -m catalog.new_pulsars ROSTER.json new-pulsars.json --since YYYY-MM-DD --until YYYY-MM-DD` to search Crossref without requiring a roster name. The report records pulsar identifiers mentioned in returned titles or abstracts that are absent from the pinned names and aliases. Successful searches are cached for the same inputs. Check both request completion and result truncation before assessing coverage. These are source leads for verification. Pulsars mentioned only in full text or supplementary material require a source inspection.

## Supplemental YMW16 distances

The discovery roster preserves ATNF DM, YMW16 (`DIST_DM`) and NE2001 (`DIST_DM1`) fields. Export the YMW16 supplement from a rebuilt snapshot:

```sh
python3 -m catalog.dm_distances /path/to/snapshot/discovery-roster.json dm-distances.csv
```

The CSV covers the below-threshold ATNF roster, including sources without timing parallaxes. It preserves the signed ATNF parallax where present for comparison. Its presence does not certify an adopted parallax. Each distance carries the ATNF version, database fingerprint, source line and model citation. The first export contains 597 model estimates across 607 candidates. The supplement uses the raw model field. ATNF's composite distance can incorporate other distance information. PAD keeps DM model distances out of primary accelerations. [YMW16 model](https://doi.org/10.3847/1538-4357/835/1/29)

### FAST cluster timing coverage batch

The snapshot registry now includes 14 phase-connected NGC 6517 timing columns from Yin et al. Table 1 and five M3 columns from Li et al. Table 1. The NGC 6517 P, Q and R entries in Yin et al. Table 2 are preliminary spin-frequency measurements with fixed spin derivatives and cluster-center positions. They are excluded from the phase-connected batch. The M3 manifest preserves the published projected angular offsets. The provisional below-threshold roster now has indexed timing for 255 of 607 pulsars, an increase of ten. These are timing records and remain subject to acceleration input review. [NGC 6517 timing solutions](https://doi.org/10.3847/2041-8213/ad534e) · [M3 timing solutions](https://doi.org/10.3847/1538-4357/ad5a82)

The publication queue now also groups unindexed pulsars by ATNF references attached to spin or orbital derivatives. These are verification leads and remain separate from metadata matches with explicit publication URLs. The largest current shared lead is the MeerTime Thousand Pulsar Array for 16 uncovered roster entries. Its publication documents ephemeris downloads. Direct Zenodo resolution failed in the execution environment and the browser returned a rate limit on the archive page. Inspect the downloaded ephemerides and verify member coverage before ingestion. [Timing publication](https://arxiv.org/abs/2404.02051) · [Archive](https://zenodo.org/records/8430591)

### MeerTime Thousand Pulsar Array archive ingested

The local `tpa_data.zip`, `summary.txt` and `pulsars_with_handmade_templates.txt` matched the publisher's listed MD5 checksums. The [input manifest](../catalog/meertime-tpa-2024.json) pins the ZIP by SHA-256. Preserve its bytes and stage it at the root of the artifact directory to rebuild the snapshot. PAD indexes 597 full and 597 simplified timing models from the archive and labels the two versions in the timing interface. The archive fills all 16 then-uncovered ATNF derivative leads linked to the release, plus one additional pulsar. Coverage is now 272 of 607 provisional below-threshold pulsars. The 0.1.0-rc.19 preview is bound to the expanded snapshot. The newly indexed ephemerides enter the batch review for acceleration input checks. [Archive](https://zenodo.org/records/8430591) · [Timing methods and data products](https://arxiv.org/html/2404.02051)

### Terzan 5 and M62 timing coverage batch

PAD 0.1.0-rc.20 indexes ten Terzan 5 and nine M62 source columns. Eight fill previously uncovered entries in the provisional below-threshold sample, bringing that coverage to 280 of 607. Eleven of the 19 columns report an orbital-period derivative. The batch retains BTX higher derivatives as published and records the source's spider classifications for Terzan 5 AQ, AR and AT. Three published Terzan 5 period-domain values disagree with the fitted frequency-domain transformation at their quoted precision. The transcriptions retain them with explicit field-level flags. Apparent unit or scale ambiguities in other parameters are also flagged. The new tables are timing evidence. Their accelerations still need traceable correction inputs and orbit-model checks. [Terzan 5 timing tables](https://arxiv.org/html/2403.17799) · [M62 timing tables](https://arxiv.org/html/2403.12137)


### GBNCC original timing file batch

The survey's [discovery page](https://astro.phys.wvu.edu/GBNCC/) links the collaboration's [published ephemeris repository](https://github.com/GBNCC/data). PAD pins commit `1af36acecb2e609e064d3d7bf870c9920241f574` and the original codeload archive checksum. The source manifests now index 45 files labeled Lynch et al. 2018 (paper III), 11 readable files labeled Swiggum et al. 2023 (VII), and 21 files labeled Fiore et al. 2023 (VIII). The 77 selected originals match their Git blob hashes and retain their own timing tokens and fit context. Published tables remain separate records; archive files should not be assumed to match every rounded table token or uncertainty convention. [Paper III](https://doi.org/10.3847/1538-4357/aabf8a) · [Paper VII](https://doi.org/10.3847/1538-4357/acb43f) · [Paper VIII](https://doi.org/10.3847/1538-4357/aceef7)

At that revision, `J0405+3347_swiggum+22.par` is a binary tar container containing eleven models that are byte-identical to the separately provided files. It contains no J0405+3347 timing model. The file stays preserved in the pinned archive and is excluded from the standalone timing-file patterns. A separate source column transcribes the measured spin and ecliptic position from paper VII Tables 2 and 3, retaining its reported marginal uncertainties, timing context, and separately labeled derived equatorial coordinates. The time standard is recorded as the printed TT(BIPM), without inventing a realization year. No timing file was synthesized. Ingestion now rejects NUL-containing binary files before attempting timing parsing. See [source verification](validation/gbncc-source-verification.json).

The resulting complete registered-source snapshot is `build/gbncc-expanded-snapshot-2026-11-30/`. It has 2,545 timing files and 132 table columns covering 981 pulsars. Its unchanged below-threshold ATNF cohort has timing for **308 of 607** names, up from the verified 292-name baseline. The [coverage delta](validation/gbncc-expanded-coverage-delta.json) lists all 16 newly covered candidates and shows no coverage losses. The above-threshold source records also remain indexed; discovery screening and acceleration eligibility are separate steps.

The reported black-widow classifications of J1221−0633, J1317−0157 and J1641+8049 now accompany their source evidence. They prompt the existing spider-orbit checks and do not automatically exclude a pulsar. Other publication groups in the same archive, including provisional-name cases, remain available for source association checks before ingestion. The eight existing review rules are reused without changing their definitions or making individual fit decisions.

Reproduce the current build and checks in fresh output directories:

```sh
python3 -m catalog.retrieve catalog/gbncc-iii.json artifacts build/gbncc-retrieval.json
.venv/bin/python -m catalog.build_snapshot artifacts build/new-gbncc-snapshot --with-correlations
python3 -m catalog.coverage_delta build/complete-snapshot-2026-11-30 build/new-gbncc-snapshot build/coverage-change.json
python3 -m catalog.primary_review build/new-gbncc-snapshot build/new-primary-review.json
.venv/bin/python -m catalog.review_batch prepare build/new-primary-review.json build/new-review-packet
.venv/bin/python -m catalog.web_check build/new-gbncc-snapshot/timing.json build/new-web-check.json
```

`coverage_delta` verifies both snapshots and requires the same ATNF database bytes, field threshold and roster names. It reports source-coverage gains, losses and record-count changes; comparing different discovery scopes requires a separate roster comparison. The current 299-name missing-source queue is prepared offline at `build/discovery/gbncc-expanded-gap-run/`. The Coverage page and CSV expose the same cohort. See [the current workflow summary](validation/gbncc-workflow-summary.json).


### GBNCC follow-up timing file batch

The follow-up snapshot `build/gbncc-followup-snapshot-2026-11-30/` adds 81 paper IX models whose filenames and embedded pulsar identities agree, the original paper VI model for J1759+5036, and four paper IV models. All 86 match the pinned archive and Git tree. This brings the snapshot to 2,631 timing files and 132 table columns for 1,006 distinct pulsars. Coverage rises from 308 to **314 of 607** below-threshold roster entries, with no losses. The six newly covered names are J0038−2501, J1602−1009, J1759+5036, J1806+2819, J1948−2730 and J2038+3447. [Paper IX](https://doi.org/10.3847/1538-4357/ad11f0) · [Paper VI](https://doi.org/10.3847/1538-4357/ac142b) · [Paper IV](https://doi.org/10.3847/1538-4357/ab0d21)

Paper IV Table 1 positions, timing epochs and TOA counts establish the aliases J0038−25 → J0038−2501, J1917−29 → J1916−2939, J1950+34 → J1949+3426 and J2356+22 → J2355+2246. The last archive filename is J2356+2246, but the published position is RA 23:55:49.8, DEC +22:46:17, epoch 57102 with 34 TOAs. The manifest records this filename discrepancy. The original files explicitly declare UNITS TCB and CLK TT(TAI); no conversion or replacement with printed period-domain values is performed. [Accepted manuscript, Table 1](https://pure.uva.nl/ws/files/59248560/The_Green_Bank_North_Celestial_Cap_Pulsar_Survey_IV_arxiv.pdf#page=3)

The 47 remaining paper IX files use provisional embedded names and need individual association checks before indexing. They are listed with hashes in [source verification](validation/gbncc-followup-source-verification.json) and the [paper IX manifest](../catalog/gbncc-ix.json). Other unselected repository publication groups remain source leads. Timing-page and CSV fields now include CLOCK, higher F/FB derivatives and indexed glitch parameters exactly as reported. Parameter presence alone does not establish a physical glitch or acceleration suitability.

The existing reproduction commands above build the full current registry in a fresh directory. Compare against `build/gbncc-expanded-snapshot-2026-11-30/` to reproduce this batch's six-name gain. Current reviews and the 293-name offline gap queue are linked from [implementation status](implementation-status.md); fingerprints and validation counts are in [the follow-up summary](validation/gbncc-followup-workflow-summary.json). The orbital diagnostic still contains 89 intact fits for 13 systems. No individual fits or new scientific rules were adopted.

New review packets retain `rule-approvals.json` as immutable evidence. Applying a decision sheet verifies packet hashes and sample/timing associations, then atomically writes decisions, the batch CSV and `applied-review.json` provenance. Edits to `decisions.csv` remain expected; `rule-decisions.json` records rule review separately and does not automatically adopt fits. Older packets without the metadata retain their proposal/sample binding checks.


### GBNCC provisional identity verification

The current snapshot is `build/gbncc-checked-snapshot-2026-11-30/`: 2,647 original timing files, 132 table columns, 151 correlation products and 1,019 distinct pulsars. The additional 16 files introduce 13 previously unindexed pulsars. J0557−2948 raises below-threshold coverage to **315 of 607**, leaving 292 gaps; all earlier coverage is retained. [Delta](validation/gbncc-associated-coverage-delta.json) · [Workflow summary](validation/gbncc-associated-workflow-summary.json)

Paper IX Tables 1–2 numerically verify 14 provisional identities through ecliptic longitude, latitude and spin frequency. Comparisons use printed decimal rounding precision, independent of uncertainty sizes. The exact original tokens, HTML cell locators and source hashes are in [the identity report](validation/gbncc-ix-identity-check.json). Nine files are added. Five aliases already name separate pinned ATNF entries: J0054+66, J0419+44, J2203+50, J2213+53 and J2244+63. Those files remain held under `held_identity_associations` in the manifest; no roster entries are merged. Another 33 provisional associations lack both required table rows and remain pending. The v1 position table includes J2319+6411, absent from its spin table. [Paper IX tables](https://arxiv.org/html/2312.07471v1#S4.T1)

Paper II Tables 1–2 identify seven archive models through printed coordinates and timing epochs: J0557−2948, J0930−2301, J1116−2444, J1336−2522, J1806+2819, J1929+3817 and J1954+3852. Their original clock declarations are retained, including CLK UNCORR in six files. This differs from the paper's general TT(BIPM) description and requires compatibility review before acceleration use. The preliminary J1234−3630 file has substantially different coordinates and lacks the published fitted-frequency model. The J2154−2812 file remains pending a naming-discrepancy check. The tenth published model, J1954+1021, is absent from this archive group. The unassociated `akash+22` group remains a source lead. [Paper II](https://doi.org/10.3847/1538-4357/aab61d) · [Original tables](https://pure.manchester.ac.uk/ws/files/69962372/Kawash_2018_ApJ_857_131.pdf#page=5) · [Verification](validation/gbncc-ii-source-verification.json)

Reproduce the numerical IX checks with the saved paper HTML, or download that exact version and check its SHA-256 against the manifest:

```sh
curl --fail --location https://arxiv.org/html/2312.07471v1 --output artifacts/gbncc-ix-arxiv-v1.html
.venv/bin/python -m catalog.gbncc_identity_check artifacts/gbncc-ix-arxiv-v1.html artifacts/gbncc-published-timing.tar.gz catalog/gbncc-ix.json build/ix-identity-recheck.json
```

The normal fresh snapshot build uses the expanded source registry. Compare against `build/gbncc-followup-snapshot-2026-11-30/` to reproduce this batch. The current offline gap queue is `build/discovery/gbncc-associated-gap-run/`; fit decisions in `build/gbncc-associated-review-packet-2026-11-30/` remain blank and all eight recorded rule approvals are reused. The orbital diagnostic still contains 89 intact fits for 13 systems. No new fits, clock conversions or scientific assumptions were adopted. Earlier snapshots and reports are preserved.


### Date-window publication discovery

`catalog.recent_discovery` searches public metadata without requiring names to exist in the pinned roster. It implements the planned date-bounded update workflow alongside the existing ATNF roster comparison. The default query is `pulsar timing`; arXiv uses its Boolean equivalent. Each run pins the verified snapshot, date window, providers and page size. Results are verification leads and do not change timing inventories, field screening or acceleration eligibility.

```sh
.venv/bin/python -m catalog.recent_discovery build/gbncc-checked-snapshot-2026-11-30 build/discovery/new-date-run --start 2026-11-01 --end 2026-11-30 --rows 25 --max-requests 2
```

Repeat the same command to resume. Successful pages are reused after checksum verification; failed pages are retried without advancing. Each invocation makes at most two requests by default (the permitted range is 1–10), with timeouts and inter-request delays. Each raw response is retained beside `run.json` and the rebuilt `publications.json`. `--offline` verifies cached responses and rebuilds the queue without requests. Choose a fresh run directory when changing the snapshot, dates, providers or page size. Run outputs are forbidden inside the immutable snapshot directory.

The queue retains all publications, provider dates, URLs, exact response locators, aliases and roster membership for names found in titles/abstracts. It marks already indexed publication identities and timing coverage separately. Metadata mentions absent from the roster sort first, followed by other named records and nameless results. These are retrieval priorities, not scientific rankings. The output includes the `identifier` and `urls` fields expected by `catalog.resolve`; its usual `--limit` bounds the publications inspected. Do not automatically ingest or adopt resolver candidates.

arXiv dates are initial-submission dates, not revision dates. Crossref dates are publication metadata and can differ from arXiv dates. The selected calendar dates are inclusive; arXiv timestamps use GMT. Provider paging limits or changing metadata can leave omissions or duplicates; use overlapping windows and verify sources. An exhausted query window establishes only that the provider's reported pages were retrieved. Abstracts can omit source names, and metadata can mention unrelated objects. [arXiv date and paging documentation](https://info.arxiv.org/help/api/user-manual.html) · [Crossref API filters](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/)

The bounded live pilot at `build/discovery/recent-2026-11-pilot/` retrieved all 55 reported arXiv results for November 2026 and the first 25 of 867 Crossref results. Its 80 publication identifiers include metadata mentions of J2053+6905, J1912−1215, J1840+1102 and J1912−4410 absent from the pinned roster. The last is a white-dwarf timing paper; none is automatically classified as a new eligible pulsar. Source-paper and supplement verification remain pending. [Pilot evidence and fingerprints](validation/recent-discovery-pilot.json)

Resume the pilot with the same arguments:

```sh
.venv/bin/python -m catalog.recent_discovery build/gbncc-checked-snapshot-2026-11-30 build/discovery/recent-2026-11-pilot --start 2026-11-01 --end 2026-11-30 --rows 25 --max-requests 2
```

This pass changes discovery software and metadata evidence only. The latest timing snapshot remains at 2,647 files and 1,019 pulsars, with 315/607 below-threshold candidates covered and 292 source gaps.


### November primary-source follow-up

The latest snapshot is `build/november-sources-snapshot-2026-11-30/`, with 2,648 original timing files and 135 table columns for 1,022 pulsars. The three additions from the November metadata window are absent from the pinned ATNF roster. They are indexed in the Timing catalog without changing its roster or field screen: below-threshold coverage remains 315/607 with 292 gaps. [Workflow evidence](validation/november-sources-workflow-summary.json)

J1840+1102 has the original parameter file linked by [SCOPE Table 1](https://arxiv.org/html/2611.29523v1#S3.T1) through the [author survey page](https://www.ncra.tifr.res.in/~ymaan/scope.html). The [manifest](../catalog/scope-2026-original.json) pins its bytes and direct download URL. Eleven position, spin and orbital central values match the printed decimal precision. The original explicitly declares UNITS TCB, CLK TT(TAI), EPHEM DE405 and CHI2R 1.6614; the table prints a reduced chi-square of 1.08769. They remain separate records. Unflagged zero PBDOT, PX and SINI values are preserved without claiming measurements. No clock conversion or compatibility decision was made.

[APOLLO Table 1](https://arxiv.org/html/2611.06640v2#S3.T1) supplies the J1912−1215 repeat blind-run/PINT timing solution at epoch 60604. The table reports DM 39.495(1), while its note says the timing fit held DM at 39.48. The measured and fixed values have distinct field names and roles. The source code is linked by the paper; an original model file was not verified in this pass, and no phase-connection calculation was rerun. Derived period and period derivative remain labeled as derived; DM-model distances remain model estimates.

[J2053+6905 Table 3](https://arxiv.org/html/2611.07668v1#S3.T3) supplies the radio fit in its native milliseconds, hours and MJD TDB. Section 3.1 reports no unique phase connection across sessions, arbitrary session phase jumps and an assumed zero eccentricity. No spin or orbital derivative is supplied. The radio mass function and assumed minimum companion mass are labeled as derived/assumption dependent; Table 4 optical masses and distance are not combined with the radio fit. Its reported redback classification uses the existing spider review context. The versioned arXiv table is the transcription source; a journal DOI in metadata does not establish that journal timing values were checked. The paper states raw GBT data become public after January 9, 2027; none were retrieved here.

All three table columns are in [the transcription](../catalog/november-2026-timing-tables.json), with original paper HTML and parameter-file checksums in [source verification](validation/november-source-verification.json). They remain source evidence awaiting individual fit review. Reproduce file retrieval and a fresh build with:

```sh
.venv/bin/python -m catalog.retrieve catalog/scope-2026-original.json artifacts build/scope-retrieval-check.json
.venv/bin/python -m catalog.build_snapshot artifacts build/new-november-snapshot --with-correlations
```

Saved date-window results can now be reassessed without repeating searches:

```sh
.venv/bin/python -m catalog.discovery_reassessment build/november-sources-snapshot-2026-11-30 build/discovery/recent-2026-11-pilot build/discovery/new-reassessment.json
```

Reassessment verifies the new snapshot and all saved response hashes. It retains the original search dates/configuration and incomplete provider coverage separately from the new assessment fingerprints. Output must be outside both input directories. Metadata DOI and URL links let it recognize the J2053 arXiv source despite the queue's DOI identifier. Citation matching does not establish source completeness or scientific fit adoption. The current report is `build/discovery/november-sources-reassessment.json`; the original search run remains unchanged.
