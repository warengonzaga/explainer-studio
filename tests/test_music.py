import json
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from explainer_studio.common import ProjectError
from explainer_studio.cli import main
from explainer_studio.music import attach_music


class BackgroundMusicTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "film"
        data = self.root / "studio-data" / "explainer"
        data.mkdir(parents=True)
        (data / "project.json").write_text(json.dumps({"version": 1, "music": None}), encoding="utf-8")
        self.source = Path(self.temp.name) / "Bed.wav"
        self.source.write_bytes(b"audio bytes")

    def tearDown(self):
        self.temp.cleanup()

    def attach(self, **overrides):
        fields = {
            "source_name": "Suno",
            "license_or_plan": "Pro download",
            "usage_limits": "Commercial use subject to current provider terms",
            "intended_use": "monetized explainer video",
            "source_url": "https://suno.com/song/example",
            "attribution": "None required",
        }
        fields.update(overrides)
        return attach_music(self.root, self.source, **fields)

    def test_copies_track_and_records_provenance_and_pending_rights_review(self):
        relative, metadata = self.attach(title="Calm Bed")
        project = json.loads((self.root / "studio-data" / "explainer" / "project.json").read_text(encoding="utf-8"))

        self.assertEqual(relative, "assets/music/Bed.wav")
        self.assertEqual((self.root / relative).read_bytes(), b"audio bytes")
        self.assertEqual(project["music"], relative)
        self.assertEqual(project["music_metadata"], metadata)
        self.assertEqual(metadata["title"], "Calm Bed")
        self.assertEqual(metadata["source_url"], "https://suno.com/song/example")
        self.assertEqual(metadata["rights_review"], "pending")

    def test_records_only_the_users_explicit_rights_review_confirmation(self):
        _relative, metadata = self.attach(rights_reviewed=True)

        self.assertEqual(metadata["rights_review"], "user_confirmed")
        self.assertEqual(metadata["intended_use"], "monetized explainer video")

    def test_does_not_overwrite_a_project_track_or_replace_existing_music(self):
        self.attach()
        self.source.write_bytes(b"new audio")

        with self.assertRaisesRegex(ProjectError, "already has background music"):
            self.attach()
        self.assertEqual((self.root / "assets" / "music" / "Bed.wav").read_bytes(), b"audio bytes")

    def test_rejects_music_source_from_the_project_music_directory(self):
        music_dir = self.root / "assets" / "music"
        music_dir.mkdir(parents=True)
        source = music_dir / "existing.wav"
        source.write_bytes(b"existing audio")

        with self.assertRaisesRegex(ProjectError, "source must be outside"):
            attach_music(
                self.root, source, source_name="user-supplied", license_or_plan="unknown",
                usage_limits="unknown", intended_use="personal video",
            )
        self.assertEqual(source.read_bytes(), b"existing audio")

    def test_rejects_symlinked_music_directory_without_writing_outside_project(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.root / "assets").symlink_to(outside, target_is_directory=True)

        with self.assertRaisesRegex(ProjectError, "must not be symlinks"):
            self.attach()
        self.assertEqual(list(outside.iterdir()), [])

    def test_requires_rights_metadata_and_https_source_url(self):
        with self.assertRaisesRegex(ProjectError, "usage limits is required"):
            self.attach(usage_limits=" ")
        with self.assertRaisesRegex(ProjectError, "must use https"):
            self.attach(source_url="http://suno.com/song/example")

    def test_rejects_unsupported_file_types(self):
        invalid = self.source.with_suffix(".mp4")
        invalid.write_bytes(b"video")
        with self.assertRaisesRegex(ProjectError, "must be MP3, WAV, M4A, FLAC, or OGG"):
            attach_music(
                self.root, invalid, source_name="local", license_or_plan="unknown",
                usage_limits="unknown", intended_use="personal video",
            )

    def test_cli_import_reports_rights_review_state(self):
        output = io.StringIO()
        with redirect_stdout(output):
            result = main([
                "music-add", str(self.root), str(self.source), "--source", "user-supplied",
                "--license-or-plan", "unknown", "--usage-limits", "unknown",
                "--intended-use", "personal video", "--json",
            ])

        self.assertEqual(result, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["data"]["metadata"]["rights_review"], "pending")


if __name__ == "__main__":
    unittest.main()
