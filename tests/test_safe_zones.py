import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from explainer_studio.cli import main
from explainer_studio.common import ProjectError
from explainer_studio.quality import region_qa_plan
from explainer_studio.safe_zones import project_profile, validate_profile
from explainer_studio.templates import caption_region, scene_stage


class SafeZoneProfileTest(unittest.TestCase):
    def test_default_profile_tracks_format(self):
        self.assertEqual(project_profile({"width": 1080, "height": 1920})["name"], "vertical-social")
        self.assertEqual(project_profile({"width": 1920, "height": 1080})["name"], "full")

    def test_invalid_custom_profile_fails_with_actionable_error(self):
        with self.assertRaisesRegex(ProjectError, "content bounds x"):
            validate_profile({"version": 1, "name": "custom", "bounds": {"x": -0.1, "y": 0, "width": 1, "height": 1}})

    def test_layout_checks_report_protected_region_and_scene_time(self):
        project = {
            "width": 1080, "height": 1920,
            "safe_zone_profile": {
                "version": 1, "name": "lesson-capture",
                "bounds": {"x": 0, "y": 0, "width": 1, "height": 1},
                "protected": [{"id": "caption-area", "x": .45, "y": .58, "width": .36, "height": .12}],
            },
        }
        plan = region_qa_plan(project, {"scenes": [{"start": 1.25, "end": 3.0}]}, 1080, 1920)
        self.assertIn({"scene": 1, "time": 1.25, "element": "caption", "region": "caption-area"}, plan["profile_findings"])

    def test_scene_stage_is_clipped_to_project_bounds(self):
        project = {
            "width": 1080, "height": 1920,
            "safe_zone_profile": {
                "version": 1, "name": "demo", "bounds": {"x": .05, "y": .3, "width": .9, "height": .5},
                "protected": [],
            },
        }
        caption = caption_region(project, 1080, 1920)
        self.assertEqual(scene_stage(1080, 1920, caption, project), {"x": .13, "y": .3, "width": .66, "height": .26})

    def test_safe_zones_command_saves_and_reads_project_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "lesson"
            data = root / "studio-data" / "explainer"
            data.mkdir(parents=True)
            project = {"width": 1920, "height": 1080}
            (data / "project.json").write_text(json.dumps(project), encoding="utf-8")
            output = io.StringIO()
            with patch("sys.stdout", output):
                self.assertEqual(main(["safe-zones", str(root), "--profile", "title-safe", "--json"]), 0)
            saved = json.loads((data / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["safe_zone_profile"]["name"], "title-safe")
            self.assertEqual(json.loads(output.getvalue())["data"]["source"], "project")
