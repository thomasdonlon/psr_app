"""Check discovery coverage, resumability and cluster lead classification."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from catalog.collect import build_packet, collect
from catalog.literature_discovery import crossref_candidate, run_queries
from catalog.publication_queue import build_queue


def roster_entry(status="below_threshold", indexed=0):
    return {"field_screen": {"status": status}, "atnf_fields": {},
            "timing_files_in_searched_inventories": indexed,
            "timing_table_columns_in_searched_inventories": 0}


class DiscoveryTests(unittest.TestCase):
    def test_cluster_metadata_retained_without_claiming_member_detection(self):
        candidate = crossref_candidate({"title": ["Timing pulsars in NGC6517"],
                                       "DOI": "10.example/cluster"}, 1, "J1801-0857A", "NGC 6517")
        self.assertFalse(candidate["name_in_title_or_abstract"])
        self.assertTrue(candidate["cluster_in_title_or_abstract"])
        report = {"pulsars": {"J1801-0857A": {"indexed_records": [], "metadata_queries": [
            {"status": "searched", "provider": "crossref", "match_scope": "cluster", "candidates": [candidate]},
        ]}}}
        row = build_queue(json.dumps(report).encode())["publications"][0]
        self.assertEqual(row["status"], "cluster_lead_requires_member_verification")
        self.assertEqual(row["pulsars"], [])
        self.assertEqual(row["cluster_search_members"], ["J1801-0857A"])
        unrelated = crossref_candidate({"title": ["Timing NGC65170 pulsars"]}, 1, "J1801-0857A", "NGC 6517")
        self.assertFalse(unrelated["cluster_in_title_or_abstract"])

    def test_query_budget_and_resume_skip_successful_queries(self):
        queries = [{"name": name, "query": name} for name in ("J0000+0000", "J0001+0001", "J0002+0002")]
        def search(query, rows):
            return {**query, "status": "searched", "candidates": [], "reported_total_results": 0}
        with patch("catalog.literature_discovery.search_crossref", side_effect=search) as request:
            first = run_queries(queries, 8, "crossref", max_requests=1)
            self.assertEqual(request.call_count, 1)
            second = run_queries(queries, 8, "crossref", previous=first, max_requests=1)
            self.assertEqual(request.call_count, 2)
        self.assertEqual([row["query_index"] for row in second], [0, 1])
        with self.assertRaises(ValueError):
            run_queries(queries, 8, "crossref", max_requests=0)

    def test_alias_coverage_and_truncation_are_explicit(self):
        name = "J0000+0000"
        roster = {"pulsars": {name: roster_entry()}, "references": {}, "aliases": {"B0000+00": name}}
        source = {"publication": "https://doi.org/10.example/fit"}
        timing = {"solutions": [{"pulsar": "B0000+00", "source": source, "path": "a.par", "sha256": "pin"}]}
        plans = {"crossref": [{"pulsar": name, "query": name}]}
        reports = {"crossref": [{"query_index": 0, "status": "searched", "reported_total_results": 9, "candidates": []}]}
        known = [{"publication": "doi:10.example/fit", "pulsars": ["B0000+00"]}]
        packet = build_packet(roster, timing, plans, reports, [name], known)
        row = packet["pulsars"][name]
        self.assertIn("collected", row["statuses"])
        self.assertIn("search_results_truncated", row["statuses"])
        self.assertNotIn("known_data_unretrieved", row["statuses"])

    def test_old_cluster_cache_is_refreshed_with_cluster_evidence(self):
        query = {"name": "J1801-0857A", "query": "NGC 6517 timing", "cluster": "NGC 6517"}
        previous = [{"query_index": 0, "status": "searched", "candidates": [{"title": "Cluster timing"}]}]
        current = {**query, "status": "searched", "candidates": [{"cluster_in_title_or_abstract": True}]}
        with patch("catalog.literature_discovery.search_crossref", return_value=current) as request:
            result = run_queries([query], 8, "crossref", previous=previous, max_requests=1)
        request.assert_called_once()
        self.assertTrue(result[0]["candidates"][0]["cluster_in_title_or_abstract"])

    def test_gap_selection_offset_empty_scope_and_resume_guard(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            snapshot = base / "snapshot"
            snapshot.mkdir()
            entries = {"J0000+0000": roster_entry(indexed=1), "J0001+0001": roster_entry(),
                       "J0002+0002": roster_entry(), "J0003+0003": roster_entry("unavailable"),
                       "J0004+0004": roster_entry("at_or_above_threshold")}
            (snapshot / "discovery-roster.json").write_text(json.dumps({"pulsars": entries, "references": {"ref": "citation"}}))
            (snapshot / "timing.json").write_text(json.dumps({"solutions": []}))
            registry = base / "registry.json"
            registry.write_text('{"known_unretrieved": []}')
            run = base / "run"
            kwargs = dict(snapshot=snapshot, run=run, rows=8, limit=1, offline=True,
                          providers=("crossref",), registry=registry, unindexed=True,
                          offset=1, field_screen="below_threshold")
            collect(**kwargs)
            packet = json.loads((run / "review.json").read_bytes())
            self.assertEqual(list(packet["pulsars"]), ["J0002+0002"])
            self.assertEqual(packet["pulsars"]["J0002+0002"]["statuses"], ["search_incomplete"])
            collect(**kwargs)  # Same inputs resume without changing scope.
            with self.assertRaisesRegex(ValueError, "saved run"):
                collect(**{**kwargs, "offset": 0})
            collect(**{**kwargs, "run": base / "empty", "offset": 99})
            self.assertEqual(json.loads((base / "empty/review.json").read_bytes())["scope_count"], 0)


if __name__ == "__main__":
    unittest.main()
