import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import explainer_studio.avatar as avatar
from explainer_studio.avatar import FORMAT_V2, draw_avatar, pointing_direction, validate_direction_cues, validate_pack
from explainer_studio.common import ProjectError
from explainer_studio.timing import content_pointing_pose


class AvatarStandardTest(unittest.TestCase):
    def make_pack(self, root: Path) -> Path:
        pack = root / "sample"
        pack.mkdir()
        (pack / "README.md").write_text("Sample avatar pack\n", encoding="utf-8")
        (pack / "LICENSE").write_text("Sample terms\n", encoding="utf-8")
        Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(pack / "preview.png")
        manifest = {
            "format_version": 2, "id": "sample", "name": "Sample", "version": "1.0.0",
            "creator": "Test", "license": "MIT", "license_file": "LICENSE",
            "sheets": {"poses": {}, "eyes": {}, "mouth": {}},
            "face": {"eyes": [20, 25, 24, 10], "mouth": [28, 40, 8, 6]},
        }
        sizes = {"poses": (64, 96), "eyes": (24, 10), "mouth": (8, 6)}
        for group, categories in FORMAT_V2.items():
            for category, names in categories.items():
                width, height = sizes[group]
                path = f"{group}/{category}.png"
                (pack / group).mkdir(exist_ok=True)
                sheet = Image.new("RGBA", (width * len(names), height), (0, 0, 0, 0))
                frames = {}
                for index, name in enumerate(sorted(names)):
                    rect = [index * width, 0, width, height]
                    frames[name] = rect
                    cell = Image.new("RGBA", (width, height), (255, 0, 0, 255))
                    cell.putpixel((0, 0), (0, 0, 0, 0))
                    sheet.paste(cell, (rect[0], 0))
                sheet.save(pack / path)
                manifest["sheets"][group][category] = {"path": path, "frames": frames}
        (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return pack

    def test_valid_standard_pack_renders_layers(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            self.assertEqual(validate_pack(pack.parent, pack.name)["format_version"], 2)
            canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "point_viewer", "rest", 1.0, (0, 0, 200, 200))
            self.assertGreater(canvas.getchannel("A").getbbox()[2], 0)
            with self.assertRaises(ProjectError):
                validate_pack(pack.parent, "missing")

    def test_opaque_sheet_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            path = pack / "poses/talking.png"
            with Image.open(path) as image:
                image = image.copy()
            image.paste((255, 0, 0, 255), (0, 0, 64, 96))
            image.save(path)
            with self.assertRaisesRegex(ProjectError, "transparent pixels"):
                validate_pack(pack.parent, pack.name)

    def test_emotion_pose_blinks_with_closed_talking_eyes(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            with patch("explainer_studio.avatar._is_blinking", return_value=True), patch(
                "explainer_studio.avatar._crop_sheet", wraps=avatar._crop_sheet
            ) as crop_sheet:
                draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "emotion_smile", "rest", 1.0, (0, 0, 200, 200))
            closed_eyes = manifest["sheets"]["eyes"]["talking"]["frames"]["closed"]
            self.assertTrue(any(
                call.args[1]["path"] == "eyes/talking.png" and call.args[2] == closed_eyes
                for call in crop_sheet.call_args_list
            ))

    def test_gaze_override_on_emotion_pose_uses_talking_eye_frame(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            with patch("explainer_studio.avatar._crop_sheet", wraps=avatar._crop_sheet) as crop_sheet:
                draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "emotion_smile", "rest", 1.0,
                            (0, 0, 200, 200), gaze="viewer")
            self.assertTrue(any(
                call.args[1]["path"] == "eyes/talking.png"
                and call.args[2] == manifest["sheets"]["eyes"]["talking"]["frames"]["open"]
                for call in crop_sheet.call_args_list
            ))

    def test_gaze_override_changes_only_eyes_and_preserves_body_pose(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            rendered = []
            for gaze in ("up", "right", "viewer"):
                canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
                with patch("explainer_studio.avatar._crop_sheet", wraps=avatar._crop_sheet) as crop_sheet:
                    draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "idle", "small", 1.0,
                                (0, 0, 200, 200), gaze=gaze)
                rendered.append(crop_sheet.call_args_list)

            for calls in rendered:
                pose = next(call for call in calls if call.args[1]["path"] == "poses/talking.png")
                self.assertEqual(pose.args[2], manifest["sheets"]["poses"]["talking"]["frames"]["idle"])
            eyes = [next(call for call in calls if call.args[1]["path"] == "eyes/talking.png") for calls in rendered]
            self.assertEqual(eyes[0].args[2], manifest["sheets"]["eyes"]["talking"]["frames"]["up"])
            self.assertEqual(eyes[1].args[2], manifest["sheets"]["eyes"]["talking"]["frames"]["right"])
            self.assertEqual(eyes[2].args[2], manifest["sheets"]["eyes"]["talking"]["frames"]["open"])

    def test_direction_cue_validation_checks_range_overlap_and_pack_support(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            valid = {"direction_cues": [
                {"target": "question", "start": 0.2, "end": 0.5, "gaze": "left"},
                {"target": "reveal", "start": 0.5, "end": 1.0, "pose": "point_right", "gaze": "right"},
            ]}
            validate_direction_cues(valid, 1, 1.0, manifest)
            with self.assertRaisesRegex(ProjectError, "overlaps or is out of order"):
                validate_direction_cues({"direction_cues": [
                    {"target": "first", "start": 0, "end": 0.6, "gaze": "left"},
                    {"target": "second", "start": 0.5, "end": 0.8, "gaze": "right"},
                ]}, 1, 1.0, manifest)
            with self.assertRaisesRegex(ProjectError, "within the scene"):
                validate_direction_cues({"direction_cues": [
                    {"target": "outside", "start": 0.8, "end": 1.1, "gaze": "right"},
                ]}, 1, 1.0, manifest)
            with self.assertRaisesRegex(ProjectError, "unsupported gaze direction"):
                validate_direction_cues({"direction_cues": [
                    {"target": "unsupported", "start": 0.1, "end": 0.5, "gaze": "behind"},
                ]}, 1, 1.0, manifest)
            with self.assertRaisesRegex(ProjectError, "unsupported body pose"):
                validate_direction_cues({"direction_cues": [
                    {"target": "unsupported", "start": 0.1, "end": 0.5, "pose": "point_sideways"},
                ]}, 1, 1.0, manifest)
            with self.assertRaisesRegex(ProjectError, "version 2 avatar pack"):
                validate_direction_cues({"direction_cues": [
                    {"target": "legacy", "start": 0.1, "end": 0.5, "gaze": "left"},
                ]}, 1, 1.0, {"format_version": 1, "poses": {"idle": "idle.png"}})

    def test_schema_frame_names_match_runtime_format(self):
        schema = json.loads((Path(__file__).parents[1] / "docs/avatar-pack.schema.json").read_text(encoding="utf-8"))
        for group, categories in FORMAT_V2.items():
            for category, names in categories.items():
                sheet = schema["$defs"]["sheetGroups"][group]["properties"][category]
                frame_ref = sheet["properties"]["frames"]["$ref"].rsplit("/", 1)[1]
                frame_schema = schema["$defs"][frame_ref]
                self.assertEqual(set(frame_schema["required"]), names, (group, category))
                self.assertFalse(frame_schema["additionalProperties"], (group, category))
        self.assertEqual(schema["properties"]["format_version"]["const"], 2)

    def test_missing_required_frame_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            del manifest["sheets"]["eyes"]["emotion"]["frames"]["sad"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "sad"):
                validate_pack(pack.parent, pack.name)

    def test_point_up_uses_vertical_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            with patch("explainer_studio.avatar._crop_sheet", wraps=avatar._crop_sheet) as crop_sheet:
                draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "point_up", "rest", 1.0, (0, 0, 200, 200))
            used = [(call.args[1]["path"], call.args[2]) for call in crop_sheet.call_args_list]
            self.assertIn(("poses/pointing.png", manifest["sheets"]["poses"]["pointing"]["frames"]["up"]), used)
            self.assertIn(("eyes/talking.png", manifest["sheets"]["eyes"]["talking"]["frames"]["up"]), used)
            self.assertNotIn(("eyes/talking.png", manifest["sheets"]["eyes"]["talking"]["frames"]["top_right"]), used)
            self.assertNotIn(("poses/pointing.png", manifest["sheets"]["poses"]["pointing"]["frames"]["top_right"]), used)

    def test_point_down_uses_vertical_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest = validate_pack(pack.parent, pack.name)
            canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            with patch("explainer_studio.avatar._crop_sheet", wraps=avatar._crop_sheet) as crop_sheet:
                draw_avatar(canvas, pack.parent, {"avatar_pack": "sample"}, "point_down", "rest", 1.0, (0, 0, 200, 200))
            used = [(call.args[1]["path"], call.args[2]) for call in crop_sheet.call_args_list]
            self.assertIn(("poses/pointing.png", manifest["sheets"]["poses"]["pointing"]["frames"]["down"]), used)
            self.assertIn(("eyes/talking.png", manifest["sheets"]["eyes"]["talking"]["frames"]["down"]), used)
            self.assertNotIn(("eyes/talking.png", manifest["sheets"]["eyes"]["talking"]["frames"]["bottom_right"]), used)

    def test_missing_vertical_frame_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            del manifest["sheets"]["poses"]["pointing"]["frames"]["up"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "up"):
                validate_pack(pack.parent, pack.name)
            manifest["sheets"]["poses"]["pointing"]["frames"]["up"] = [0, 0, 64, 96]
            del manifest["sheets"]["eyes"]["talking"]["frames"]["down"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "down"):
                validate_pack(pack.parent, pack.name)

    def test_format_version_one_is_rejected_even_with_vertical_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn("up", manifest["sheets"]["eyes"]["talking"]["frames"])
            manifest["format_version"] = 1
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "expected 2"):
                validate_pack(pack.parent, pack.name)

    def test_format_version_three_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["format_version"] = 3
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "expected 2"):
                validate_pack(pack.parent, pack.name)

    def test_unknown_extra_frame_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = self.make_pack(Path(temp))
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["sheets"]["poses"]["pointing"]["frames"]["wave"] = [0, 0, 64, 96]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "wave"):
                validate_pack(pack.parent, pack.name)

    def test_bundled_packs_validate(self):
        root = Path(__file__).parents[1] / "library" / "avatars"
        for name in ("emo", "waren"):
            manifest = validate_pack(root, name)
            self.assertEqual(manifest["format_version"], 2)
            self.assertEqual(manifest["id"], name)
            pointing = manifest["sheets"]["poses"]["pointing"]["frames"]
            eyes = manifest["sheets"]["eyes"]["talking"]["frames"]
            self.assertEqual(pointing["up"], [1536, 512, 512, 512])
            self.assertEqual(pointing["down"], [0, 1024, 512, 512])
            self.assertEqual(eyes["up"], [0, 256, 256, 128])
            self.assertEqual(eyes["down"], [256, 256, 256, 128])

    def test_pointing_aims_above_and_below_and_ignores_the_speech_bubble(self):
        avatar = {"x": 0.10, "y": 0.58, "width": 0.32, "height": 0.18}
        bubble = {"x": 0.46, "y": 0.59, "width": 0.34, "height": 0.10}
        above = {"x": 0.13, "y": 0.26, "width": 0.66, "height": 0.30}
        below = {"x": 0.12, "y": 0.80, "width": 0.40, "height": 0.12}
        upper_right = {"x": 0.70, "y": 0.10, "width": 0.20, "height": 0.20}
        self.assertEqual(pointing_direction(avatar, above, bubble=bubble), "up")
        self.assertEqual(pointing_direction(avatar, below, bubble=bubble), "down")
        self.assertIsNone(pointing_direction(avatar, bubble, bubble=bubble))
        self.assertEqual(pointing_direction(avatar, upper_right, bubble=bubble), "top_right")
        self.assertEqual(content_pointing_pose({"width": 1080, "height": 1920}), "point_up")
        self.assertEqual(content_pointing_pose({"width": 1920, "height": 1080}), "point_bottom_right")

    def test_legacy_user_pack_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp) / "legacy"
            pack.mkdir()
            (pack / "manifest.json").write_text('{"poses":{"idle":"idle.png"}}', encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "legacy avatar pack"):
                validate_pack(pack.parent, pack.name)


if __name__ == "__main__":
    unittest.main()
