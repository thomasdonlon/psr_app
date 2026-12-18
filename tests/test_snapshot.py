"""Exercise the offline retrieval-to-snapshot workflow with known source bytes."""

from hashlib import sha256
from io import BytesIO
from importlib.util import find_spec
import json
import csv
from io import StringIO
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from catalog.build_snapshot import build_snapshot
from catalog.collect import collect
from catalog.coverage_delta import compare_coverage
from catalog.retrieve import retrieve
from catalog.snapshot_check import preflight, verify_snapshot, verify_source_audit
from catalog.source_audit import audit_sources
from database.timing_inventory import read_solution


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.artifacts = self.base / "artifacts"
        self.artifacts.mkdir()
        self.model = b"PSRJ J0000+0000\nF0 100 1 0.01\nF1 -1e-16 1 1e-18\n"
        self.write("timing-source.json", {"releases": [{
            "root": "originals", "patterns": ["*.par"],
            "publication": "https://doi.org/10.example/timing", "artifact_url": "https://example.org/download",
            "version": "test-1", "retrieved": "2026-11-30",
            "files_sha256": {"source.par": sha256(self.model).hexdigest()},
            "files_urls": {"source.par": "https://example.org/download?id=1"},
        }]})
        self.write("table.json", {"tables": [{
            "pulsar": "J0001+0001", "publication": "https://doi.org/10.example/table",
            "artifact_url": "https://example.org/table", "table": "Table 1",
            "columns": [{"label": "published fit"}], "rows": [["P0", "s", "0.01(1)"], ["P1", "s/s", "1(1)e-20"]],
        }]})
        database = b"#CATALOGUE test\nPSRJ J0000+0000\nF0 100\nF1 -1e-16\n@\nPSRJ J0001+0001\nP0 0.01\nP1 1e-20\n@\nPSRJ J0002+0002\nP0 0.01\nP1 1e-20\n@\n"
        with tarfile.open(self.artifacts / "roster.tar.gz", "w:gz") as archive:
            for name, raw in (("psrcat.db", database), ("psrcat_ref", b"***ref ref: Synthetic reference\n")):
                member = tarfile.TarInfo("psrcat_tar/" + name)
                member.size = len(raw)
                archive.addfile(member, BytesIO(raw))
        self.write("roster.json", {"version": "test", "archive_sha256": sha256((self.artifacts / "roster.tar.gz").read_bytes()).hexdigest()})
        self.write("lineage.json", {"links": []})
        self.registry = self.write("registry.json", {"release_manifests": ["timing-source.json"], "tables": ["table.json"],
                                                  "lineage": "lineage.json", "roster": {"manifest": "roster.json", "archive": "roster.tar.gz"}})

    def write(self, name, value):
        path = self.base / name
        path.write_text(json.dumps(value))
        return path

    def stage(self):
        response = BytesIO(self.model)
        response.url = "https://example.org/download?id=1"
        with patch("catalog.retrieve.urlopen", return_value=response):
            retrieve(self.base / "timing-source.json", self.artifacts, self.base / "retrieval.json")

    def build(self):
        self.stage()
        snapshot = self.base / "snapshot"
        build_snapshot(self.registry, self.artifacts, snapshot, False)
        return snapshot

    def repin(self, snapshot, name, value):
        (snapshot / name).write_text(json.dumps(value))
        manifest = json.loads((snapshot / "snapshot.json").read_bytes())
        manifest["files_sha256"][name] = sha256((snapshot / name).read_bytes()).hexdigest()
        (snapshot / "snapshot.json").write_text(json.dumps(manifest))

    def test_retrieve_preflight_build_verify_and_gap_collection(self):
        report = preflight(self.registry, self.artifacts)
        self.assertEqual(report["artifact_status_counts"], {"missing": 1, "available": 1})
        self.assertEqual(report["publication_table_columns"], 1)
        snapshot = self.build()
        self.assertEqual(preflight(self.registry, self.artifacts)["status"], "ready_for_build")
        report = verify_snapshot(snapshot)
        self.assertEqual(report["indexed_pulsars"], 2)
        self.assertEqual(report["coverage_by_field_screen"]["below_threshold"]["with_timing_data"], 2)
        sources = self.write("collection.json", {"known_unretrieved": []})
        collect(snapshot, self.base / "collection", 8, None, True, ("crossref",), sources,
                unindexed=True, field_screen="below_threshold")
        packet = json.loads((self.base / "collection/review.json").read_bytes())
        self.assertEqual(list(packet["pulsars"]), ["J0002+0002"])

    def test_changed_snapshot_is_rejected_before_collection(self):
        snapshot = self.build()
        (snapshot / "timing.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            verify_snapshot(snapshot)
        sources = self.write("collection.json", {"known_unretrieved": []})
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            collect(snapshot, self.base / "run", 8, 1, True, ("crossref",), sources)
        self.assertFalse((self.base / "run").exists())

    def test_model_hash_and_roster_association_checked(self):
        snapshot = self.build()
        timing = json.loads((snapshot / "timing.json").read_bytes())
        timing["solutions"][0]["timing_file"] += "PX 1\n"
        self.repin(snapshot, "timing.json", timing)
        with self.assertRaisesRegex(ValueError, "timing model checksum"):
            verify_snapshot(snapshot)
        timing["solutions"][0]["timing_file"] = self.model.decode()
        self.repin(snapshot, "timing.json", timing)
        roster = json.loads((snapshot / "discovery-roster.json").read_bytes())
        roster["searched_inventories"] = []
        self.repin(snapshot, "discovery-roster.json", roster)
        with self.assertRaisesRegex(ValueError, "different timing inventory"):
            verify_snapshot(snapshot)

    def test_atomic_build_failure_and_existing_snapshot_preserved(self):
        self.stage()
        (self.artifacts / "originals/source.par").write_bytes(b"changed")
        snapshot = self.base / "bad"
        with self.assertRaises(ValueError):
            build_snapshot(self.registry, self.artifacts, snapshot, False)
        self.assertFalse(snapshot.exists())
        self.assertEqual(list(self.base.glob(".pad-snapshot-*")), [])
        snapshot.mkdir()
        with self.assertRaises(FileExistsError):
            build_snapshot(self.registry, self.artifacts, snapshot, False)

    def test_source_audit_retains_partial_scope_and_exact_output_hashes(self):
        reference = self.write("reference.json", {"source": {}, "binary": [], "spin": []})
        context = self.write("context.json", {"evidence_groups": []})
        shared = self.write("shared.json", {"systems": []})
        destination = self.base / "audit"
        report = audit_sources(self.registry, self.artifacts, destination, reference, context, shared)
        self.assertEqual(report["status"], "source_audit_not_a_full_snapshot")
        self.assertEqual(report["timing_files"], 0)
        self.assertEqual(report["publication_table_columns"], 1)
        self.assertEqual(report["source_status_counts"], {"artifacts_incomplete": 1, "indexed": 1})
        for filename, checksum in report["files_sha256"].items():
            self.assertEqual(sha256((destination / filename).read_bytes()).hexdigest(), checksum)
        self.assertFalse((destination / "snapshot.json").exists())
        with self.assertRaises(FileExistsError):
            audit_sources(self.registry, self.artifacts, destination, reference, context, shared)
        self.stage()
        report = audit_sources(self.registry, self.artifacts, self.base / "complete-audit", reference, context, shared)
        self.assertEqual(report["timing_files"], 1)
        self.assertEqual(report["indexed_pulsars"], 2)

    def make_audit(self, with_roster=True):
        reference = self.write("reference.json", {"source": {}, "binary": [], "spin": []})
        context = self.write("context.json", {"evidence_groups": []})
        shared = self.write("shared.json", {"systems": []})
        destination = self.base / "audit"
        audit_sources(self.registry, self.artifacts, destination, reference, context, shared, with_roster)
        return destination

    def test_roster_audit_collection_retains_partial_coverage_scope(self):
        destination = self.make_audit()
        report = verify_source_audit(destination)
        self.assertEqual(report["coverage_scope"], "available_registered_sources_only")
        audit = json.loads((destination / "audit.json").read_bytes())
        self.assertEqual(audit["roster_coverage"]["coverage_by_field_screen"]["below_threshold"]["with_timing_data"], 1)
        sources = self.write("collection.json", {"known_unretrieved": []})
        collect(destination, self.base / "collection", 8, None, True, ("crossref",), sources,
                unindexed=True, field_screen="below_threshold")
        packet = json.loads((self.base / "collection/review.json").read_bytes())
        self.assertEqual(list(packet["pulsars"]), ["J0000+0000", "J0002+0002"])
        self.assertEqual(packet["coverage_scope"], "available_registered_sources_only")
        self.assertEqual(packet["source_audit_sha256"], report["source_audit_sha256"])

    def test_audit_verifier_rejects_unpinned_roster_and_stale_review(self):
        destination = self.make_audit(with_roster=False)
        roster = destination / "discovery-roster.json"
        roster.write_text("{}")
        with self.assertRaisesRegex(ValueError, "roster is not pinned"):
            verify_source_audit(destination)
        roster.unlink()
        path = destination / "primary-review.json"
        primary = json.loads(path.read_bytes())
        primary["input_sha256"]["timing"] = "stale"
        path.write_text(json.dumps(primary))
        audit = json.loads((destination / "audit.json").read_bytes())
        audit["files_sha256"][path.name] = sha256(path.read_bytes()).hexdigest()
        (destination / "audit.json").write_text(json.dumps(audit))
        with self.assertRaisesRegex(ValueError, "different timing inventory"):
            verify_source_audit(destination)

    def test_roster_audit_failure_is_atomic(self):
        (self.artifacts / "roster.tar.gz").unlink()
        with self.assertRaises(FileNotFoundError):
            self.make_audit()
        self.assertFalse((self.base / "audit").exists())
        self.assertEqual(list(self.base.glob(".pad-source-audit-*")), [])

    def test_binary_file_with_par_extension_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "binary data"):
            read_solution("disguised.par", b"PSRJ J0000+0000\n\0ustar\0", {}, {})

    def test_coverage_delta_records_gains_and_losses_on_fixed_roster(self):
        previous = self.build()
        table_path = self.base / "table.json"
        tables = json.loads(table_path.read_bytes())
        tables["tables"].append({**tables["tables"][0], "pulsar": "J0002+0002"})
        table_path.write_text(json.dumps(tables))
        current = self.base / "expanded"
        build_snapshot(self.registry, self.artifacts, current, False)
        report = compare_coverage(previous, current)
        group = report["coverage_by_field_screen"]["below_threshold"]
        self.assertEqual(group["newly_covered"], ["J0002+0002"])
        self.assertEqual(group["previous_with_timing_data"], 2)
        self.assertEqual(group["current_with_timing_data"], 3)
        self.assertEqual(compare_coverage(current, previous)["coverage_by_field_screen"]["below_threshold"]["coverage_lost"], ["J0002+0002"])
        roster = json.loads((current / "discovery-roster.json").read_bytes())
        roster["observed_dipole_threshold_gauss"] = "different"
        self.repin(current, "discovery-roster.json", roster)
        with self.assertRaisesRegex(ValueError, "same observed_dipole_threshold"):
            compare_coverage(previous, current)

    @unittest.skipUnless(find_spec("numpy"), "NumPy is needed for the batch review module")
    def test_review_packet_reuses_rules_and_stale_approval_failure_is_atomic(self):
        from catalog.primary_review import build_review
        from catalog.review_batch import APPROVALS, apply, prepare, verify_packet

        snapshot = self.build()
        review = build_review((snapshot / "timing.json").read_bytes(),
                              json.dumps({"source": {}, "binary": [], "spin": []}).encode())
        primary = self.write("primary.json", review)
        packet = self.base / "packet"
        prepare(primary, packet)
        decisions = json.loads((packet / "rule-decisions.json").read_bytes())
        self.assertTrue(all(row["decision"] == "approve" for row in decisions.values()))
        metadata = json.loads((packet / "packet.json").read_bytes())
        self.assertEqual(metadata["rule_approvals_sha256"], sha256(APPROVALS.read_bytes()).hexdigest())
        self.assertEqual((packet / "rule-approvals.json").read_bytes(), APPROVALS.read_bytes())
        verify_packet(packet)
        sheet = list(csv.DictReader(StringIO((packet / "decisions.csv").read_text())))
        sheet[0].update(decision="defer", rationale="Source evidence remains under review")
        with (packet / "decisions.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=sheet[0].keys())
            writer.writeheader()
            writer.writerows(sheet)
        applied = self.base / "applied"
        apply(packet, packet / "decisions.csv", applied)
        self.assertEqual(json.loads((applied / "decisions.json").read_bytes())["decisions"][0]["decision"], "defer")
        self.assertTrue((applied / "applied-review.json").exists())
        with self.assertRaises(FileExistsError):
            apply(packet, packet / "decisions.csv", applied)
        original = (packet / "grouped-review.json").read_bytes()
        (packet / "grouped-review.json").write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            apply(packet, packet / "decisions.csv", self.base / "tampered-output")
        self.assertFalse((self.base / "tampered-output").exists())
        (packet / "grouped-review.json").write_bytes(original)
        metadata["primary_review_sha256"] = "wrong"
        (packet / "packet.json").write_text(json.dumps(metadata))
        with self.assertRaisesRegex(ValueError, "primary review mismatch"):
            verify_packet(packet)
        stale = json.loads(APPROVALS.read_bytes())
        stale["covariance"]["rule_sha256"] = "stale"
        path = self.write("stale-approvals.json", stale)
        with self.assertRaisesRegex(ValueError, "stale approval"):
            prepare(primary, self.base / "bad-packet", path)
        self.assertFalse((self.base / "bad-packet").exists())
        self.assertEqual(list(self.base.glob(".pad-review-packet-*")), [])


    @unittest.skipUnless(find_spec('flask'), 'Flask needed for snapshot startup checks')
    def test_app_auto_loads_snapshot_sidecars_and_rejects_unpinned_override(self):
        from app import create_catalog_app
        snapshot = self.build()
        config = type('SnapshotConfig',(),{'TESTING':True,'TIMING_INVENTORY':str(snapshot/'timing.json')})
        health = create_catalog_app(config).test_client().get('/health').json
        pins = health['supporting_indexes_sha256']
        for name in ('field-lineage.json','discovery-roster.json'):
            self.assertEqual(pins[name],sha256((snapshot/name).read_bytes()).hexdigest())
        copy = self.base/'lineage-copy.json'
        copy.write_bytes((snapshot/'field-lineage.json').read_bytes())
        config.FIELD_LINEAGE = str(copy)
        self.assertEqual(create_catalog_app(config).test_client().get('/health').status_code,200)
        copy.write_text(json.dumps({'links':[],'note':'unrelated override'}))
        with self.assertRaisesRegex(ValueError,'configured index differs'):
            create_catalog_app(config)


if __name__ == "__main__":
    unittest.main()
