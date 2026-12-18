"""Exercise batch retrieval without contacting a publisher."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from catalog.retrieve import retrieve


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.manifest = self.base / "source.json"
        self.directory = self.base / "artifacts"
        self.report = self.base / "retrieval.json"
        self.contents = {"a.par": b"PSRJ J0000+0000\n", "nested/b.par": b"PSRJ J1111+1111\n"}
        self.release = {
            "publication": "https://doi.org/10.example/timing",
            "artifact_url": "https://example.org/supplement",
            "root": "timing",
            "files_sha256": {name: sha256(raw).hexdigest() for name, raw in self.contents.items()},
            "files_urls": {name: f"https://example.org/download?id={i}" for i, name in enumerate(self.contents)},
        }

    def save(self, releases=None):
        self.manifest.write_text(json.dumps({"releases": releases or [self.release]}))

    @staticmethod
    def response(raw):
        response = BytesIO(raw)
        response.url = "https://example.org/resolved"
        return response

    def test_partial_failure_and_resume(self):
        self.save()
        with patch("catalog.retrieve.urlopen", side_effect=[self.response(self.contents["a.par"]), self.response(b"wrong bytes")]):
            state = retrieve(self.manifest, self.directory, self.report)
        self.assertEqual([row["status"] for row in state["artifacts"].values()], ["available", "retrieval_failed"])
        self.assertFalse((self.directory / "timing/nested/b.par").exists())
        self.assertEqual(list((self.directory / "timing/nested").iterdir()), [])
        with patch("catalog.retrieve.urlopen", return_value=self.response(self.contents["nested/b.par"])) as download:
            state = retrieve(self.manifest, self.directory, self.report)
        download.assert_called_once_with(self.release["files_urls"]["nested/b.par"], timeout=30)
        self.assertTrue(all(row["status"] == "available" for row in state["artifacts"].values()))
        # Resume must verify disk bytes rather than trusting a saved success.
        (self.directory / "timing/a.par").write_bytes(b"changed")
        with patch("catalog.retrieve.urlopen") as download:
            state = retrieve(self.manifest, self.directory, self.report)
        download.assert_not_called()
        self.assertEqual(state["artifacts"][self.release["files_urls"]["a.par"]]["status"], "retrieval_failed")

    def test_validates_whole_batch_before_downloading(self):
        invalid = {**self.release, "root": "../outside"}
        self.save([self.release, invalid])
        with patch("catalog.retrieve.urlopen") as download, self.assertRaises(ValueError):
            retrieve(self.manifest, self.directory, self.report)
        download.assert_not_called()
        self.assertFalse(self.directory.exists())

    def test_missing_url_and_duplicate_url_rejected(self):
        for links in ({"a.par": "https://example.org/a"}, dict.fromkeys(self.contents, "https://example.org/a")):
            self.release["files_urls"] = links
            self.save()
            with self.assertRaises(ValueError):
                retrieve(self.manifest, self.directory, self.report)

    def test_legacy_archive_and_single_file(self):
        raw = b"pinned source bytes"
        digest = sha256(raw).hexdigest()
        releases = [
            {"publication": "paper", "artifact_url": "https://example.org/source.zip", "archive": "source.zip", "archive_sha256": digest},
            {"publication": "paper", "artifact_url": "https://example.org/a.par", "root": "single", "files_sha256": {"a.par": digest}},
        ]
        self.save(releases)
        with patch("catalog.retrieve.urlopen", side_effect=[self.response(raw), self.response(raw)]):
            state = retrieve(self.manifest, self.directory, self.report)
        self.assertTrue(all(row["status"] == "available" for row in state["artifacts"].values()))
        self.assertEqual((self.directory / "single/a.par").read_bytes(), raw)

    def test_manifest_and_report_cannot_be_overwritten(self):
        self.save()
        for report in (self.manifest, self.directory / "timing/a.par"):
            with self.assertRaises(ValueError):
                retrieve(self.manifest, self.directory, report)

    def test_shared_archive_downloaded_once_for_separate_patterns(self):
        raw = b"shared archive bytes"
        release = {"publication": "paper", "artifact_url": "https://example.org/shared.zip",
                   "archive": "shared.zip", "archive_sha256": sha256(raw).hexdigest(), "patterns": ["a/*.par"]}
        self.save([release, {**release, "patterns": ["b/*.par"], "publication": "second paper"}])
        with patch("catalog.retrieve.urlopen", return_value=self.response(raw)) as download:
            state = retrieve(self.manifest, self.directory, self.report)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(len(state["artifacts"]), 1)
        self.assertEqual(state["artifacts"][release["artifact_url"]]["publications"], ["paper", "second paper"])


if __name__ == "__main__":
    unittest.main()
