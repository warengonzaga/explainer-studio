import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from explainer_studio.cli import main
from explainer_studio.common import ProjectError
from explainer_studio.music import attach_music, search_catalog


class MusicCatalogTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.beds = self.root / "beds"
        self.beds.mkdir()
        (self.beds / "quiet.wav").write_bytes(b"quiet bed")
        (self.beds / "reveal.wav").write_bytes(b"bright bed")
        self.catalog = self.root / "music-catalog.json"
        self.catalog.write_text(json.dumps({
            "format_version": 1,
            "tracks": {
                "quiet": {
                    "purpose_tags": ["tutorial", "under-speech"],
                    "file": "beds/quiet.wav", "title": "Quiet Bed", "source": "synthetic",
                    "license_or_plan": "test fixture", "usage_limits": "test use",
                },
                "bright": {
                    "purpose_tags": ["reveal"],
                    "file": "beds/reveal.wav", "source": "synthetic",
                    "license_or_plan": "test fixture", "usage_limits": "test use",
                },
            },
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_search_filters_by_purpose_and_resolves_audition_paths(self):
        matches = search_catalog(self.catalog, "TUTOR")

        self.assertEqual([entry["id"] for entry in matches], ["quiet"])
        self.assertEqual(matches[0]["file"], str((self.beds / "quiet.wav").resolve()))
        self.assertTrue(matches[0]["available"])

    def test_search_reports_missing_source_without_hiding_catalog_metadata(self):
        (self.beds / "reveal.wav").unlink()

        entry = search_catalog(self.catalog, "reveal")[0]

        self.assertFalse(entry["available"])
        self.assertEqual(entry["source"], "synthetic")

    def test_search_validates_optional_provenance_and_normalizes_blank_values(self):
        document = json.loads(self.catalog.read_text(encoding="utf-8"))
        document["tracks"]["quiet"].update({"title": None, "attribution": None, "source_url": None})
        self.catalog.write_text(json.dumps(document), encoding="utf-8")
        entry = search_catalog(self.catalog, "tutorial")[0]
        self.assertEqual(entry["title"], "quiet")
        self.assertIsNone(entry["attribution"])
        self.assertIsNone(entry["source_url"])

        for field in ("title", "attribution", "source_url"):
            with self.subTest(field=field):
                document["tracks"]["quiet"][field] = []
                self.catalog.write_text(json.dumps(document), encoding="utf-8")
                with self.assertRaisesRegex(ProjectError, rf"{field} must be a string"):
                    search_catalog(self.catalog, "tutorial")
                document["tracks"]["quiet"][field] = "  "
        document["tracks"]["quiet"].update({"title": "  ", "attribution": "  ", "source_url": "  "})
        self.catalog.write_text(json.dumps(document), encoding="utf-8")
        entry = search_catalog(self.catalog, "tutorial")[0]
        self.assertEqual(entry["title"], "quiet")
        self.assertIsNone(entry["attribution"])
        self.assertIsNone(entry["source_url"])

    def test_cli_uses_default_studio_catalog_and_emits_json_results(self):
        output = StringIO()
        with patch.dict(os.environ, {"EXPLAINER_STUDIO_HOME": str(self.root)}), redirect_stdout(output):
            result = main(["music-catalog", "--purpose", "reveal", "--json"])

        self.assertEqual(result, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["data"]["tracks"][0]["id"], "bright")

    def test_project_import_stays_playable_after_catalog_source_moves(self):
        source = self.beds / "quiet.wav"
        projects = [self.root / "project-a", self.root / "project-b"]
        for project in projects:
            data = project / "studio-data" / "explainer"
            data.mkdir(parents=True)
            (data / "project.json").write_text(json.dumps({"version": 1, "music": None}), encoding="utf-8")
            _relative, metadata = attach_music(
                project, source, source_name="synthetic", license_or_plan="test fixture",
                usage_limits="test use", intended_use=project.name, title="Quiet Bed",
            )
            self.assertEqual(metadata["rights_review"], "pending")
        source.unlink()

        for project in projects:
            self.assertTrue((project / "assets" / "music" / "quiet.wav").is_file())
        self.assertFalse(search_catalog(self.catalog, "tutorial")[0]["available"])

    def test_rejects_catalog_symlink_and_invalid_metadata(self):
        link = self.root / "linked.json"
        link.symlink_to(self.catalog)
        with self.assertRaisesRegex(ProjectError, "must not be a symlink"):
            search_catalog(link)

        self.catalog.write_text(json.dumps({"format_version": 2, "tracks": {}}), encoding="utf-8")
        with self.assertRaisesRegex(ProjectError, "format_version 1"):
            search_catalog(self.catalog)


if __name__ == "__main__":
    unittest.main()
