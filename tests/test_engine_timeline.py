import json
import math
import os
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from explainer_studio.audio import map_phonetic_cues, phonetic_mouth_track
from explainer_studio.common import ProjectError, file_hash
from explainer_studio.engine import (
    _register_render_asset,
    aivee_version_gap,
    avatar_intervals,
    avatar_keyframes,
    custom_scene_clips,
    parse_aivee_version,
    render_with_engine,
)
from explainer_studio.avatar import validate_direction_cues
from explainer_studio.timing import validate_words


class EngineTimelineTest(unittest.TestCase):
    def test_custom_scene_compositions_keep_storyboard_timing(self):
        scenes = [
            {"start": 0, "end": 2.5, "composition": "compositions/scenes/one/index.html"},
            {"start": 2.5, "end": 5},
            {"start": 5, "end": 9, "composition": "compositions/scenes/three/index.html"},
        ]
        self.assertEqual(custom_scene_clips(scenes), [
            {"id": "custom-scene-01", "composition": "compositions/scenes/one/index.html", "timelineStart": 0.0, "durationSeconds": 2.5},
            {"id": "custom-scene-03", "composition": "compositions/scenes/three/index.html", "timelineStart": 5.0, "durationSeconds": 4.0},
        ])

    def test_render_assets_reuse_stable_ids_and_relink_changed_media(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "avatar.png"
            source.write_bytes(b"first render")
            assets = {}

            def engine_cli(_command, _cwd, args):
                asset_id = args[-1] if args[1] == "register" else args[-2]
                media_path = args[-2] if args[1] == "register" else args[-1]
                return json.dumps({"id": asset_id, "sha256": file_hash(Path(media_path))})

            with patch("explainer_studio.engine._engine_cli", side_effect=engine_cli) as cli:
                first = _register_render_asset(["node", "aivee"], project, source, "avatar-id", assets, set())
                same = _register_render_asset(["node", "aivee"], project, source, "avatar-id", assets, set())
                source.write_bytes(b"revised render")
                with self.assertRaisesRegex(ProjectError, "conflicts with existing project media"):
                    _register_render_asset(["node", "aivee"], project, source, "avatar-id", assets, set())
                revised = _register_render_asset(
                    ["node", "aivee"], project, source, "avatar-id", assets,
                    {"studio-render-avatar-id-png"},
                )

        expected_id = "studio-render-avatar-id-png"
        self.assertEqual(first["id"], expected_id)
        self.assertEqual(same["id"], expected_id)
        self.assertEqual(revised["id"], expected_id)
        self.assertEqual([call.args[2][1] for call in cli.call_args_list], ["register", "relink"])

    def test_word_timing_validation_rejects_negative_nonfinite_and_out_of_range(self):
        for word in (
            {"text": "hello", "start": -0.1, "end": 0.2},
            {"text": "hello", "start": float("nan"), "end": 0.2},
            {"text": "hello", "start": 2.8, "end": 3.1},
        ):
            with self.subTest(word=word), self.assertRaises(ProjectError):
                validate_words([word], 3)

    def test_phonetic_cues_map_to_the_sample_pack_states(self):
        cues = [
            {"start": 0.0, "end": 0.2, "value": "A"},
            {"start": 0.2, "end": 0.4, "value": "D"},
            {"start": 0.4, "end": 0.6, "value": "X"},
        ]

        self.assertEqual(map_phonetic_cues(cues, 0.6), ["closed"] * 3 + ["wide"] * 3 + ["rest"] * 3)
        with self.assertRaises(ProjectError):
            map_phonetic_cues([{"start": 0, "end": 0.1, "value": "Y"}], 0.2)
        with self.assertRaises(ProjectError):
            map_phonetic_cues(cues, 0)

    def test_closed_lip_shapes_include_puckered_f_and_follow_project_fps(self):
        cues = [
            {"start": 0.00, "end": 0.10, "value": "A"},
            {"start": 0.10, "end": 0.20, "value": "F"},
            {"start": 0.20, "end": 0.30, "value": "B"},
            {"start": 0.30, "end": 0.40, "value": "E"},
        ]
        states = map_phonetic_cues(cues, 0.4, rate=30)
        self.assertEqual(states[:3], ["closed"] * 3)
        self.assertEqual(states[3:6], ["closed"] * 3)
        self.assertEqual(states[6:9], ["small"] * 3)
        self.assertEqual(states[9:12], ["small"] * 3)
        # A 50 ms cue is one 15 Hz bucket, but it starts a frame later at 30 fps.
        late = [{"start": 0.05, "end": 0.10, "value": "D"}]
        self.assertEqual(map_phonetic_cues(late, 0.2)[0], "wide")
        self.assertEqual(map_phonetic_cues(late, 0.2, rate=30)[0], "rest")
        self.assertEqual(map_phonetic_cues(late, 0.2, rate=30)[1], "wide")

    def test_avatar_keyframes_sample_mouth_tracks_at_project_fps(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "voice.wav").write_bytes(b"voice")
            with patch("explainer_studio.engine.phonetic_mouth_track", return_value=None) as phonetic, patch(
                "explainer_studio.engine.mouth_track", return_value=["small"] * 30,
            ) as loudness:
                keys = avatar_keyframes(
                    root, {"voice": "voice.wav"}, {"scenes": [{"end": 1.0, "pose": "idle"}]}, {}, 1.0, 30, root,
                )
        phonetic.assert_called_once()
        self.assertEqual(phonetic.call_args.kwargs["rate"], 30)
        loudness.assert_called_once_with(root / "voice.wav", 30, 1.0)
        self.assertEqual(len(keys), 30)
        self.assertTrue(all(mouth == "small" for _pose, _gaze, mouth, _blink in keys))

    def test_timed_direction_cues_sample_body_and_gaze_and_return_to_base(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "voice.wav").write_bytes(b"voice")
            board = {"scenes": [{
                "start": 0, "end": 3, "pose": "idle",
                "direction_cues": [
                    {"target": "question", "start": 0.5, "end": 1, "gaze": "left"},
                    {"target": "reveal", "start": 1.5, "end": 2, "pose": "point_right", "gaze": "right"},
                ],
            }]}
            with patch("explainer_studio.engine.phonetic_mouth_track", return_value=None), patch(
                "explainer_studio.engine.mouth_track", return_value=["small"] * 30,
            ):
                keys = avatar_keyframes(
                    root, {"voice": "voice.wav"}, board, {}, 3, 10, root,
                )

        self.assertEqual(keys[4][:3], ("idle", None, "small"))
        self.assertEqual(keys[5][:3], ("idle", "left", "small"))
        self.assertEqual(keys[9][:3], ("idle", "left", "small"))
        self.assertEqual(keys[10][:3], ("idle", None, "small"))
        self.assertEqual(keys[15][:3], ("point_right", "right", "small"))
        self.assertEqual(keys[19][:3], ("point_right", "right", "small"))
        self.assertEqual(keys[20][:3], ("idle", None, "small"))
        intervals = avatar_intervals(keys, 10, 3)
        self.assertTrue(any(item.get("gaze") == "left" and item["start"] == 0.5 for item in intervals))
        self.assertTrue(any(item["pose"] == "point_right" and item.get("gaze") == "right" for item in intervals))

    def test_direction_boundaries_and_short_cues_sample_at_preview_and_export_rates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "voice.wav").write_bytes(b"voice")
            board = {"scenes": [
                {"start": 0, "end": 0.1, "pose": "idle"},
                {"start": 0.1, "end": 1, "pose": "thinking", "direction_cues": [
                    {"target": "small cue", "start": 0.2, "end": 0.26, "pose": None, "gaze": "left"},
                ]},
            ]}
            for fps in (20, 30):
                with self.subTest(fps=fps), patch("explainer_studio.engine.phonetic_mouth_track", return_value=["small"] * fps), patch(
                    "explainer_studio.engine.mouth_track", return_value=["small"] * fps,
                ):
                    keys = avatar_keyframes(root, {"voice": "voice.wav"}, board, {}, 1, fps, root)
                start_frame = round(0.3 * fps)
                end_frame = math.ceil(0.36 * fps)
                self.assertEqual(keys[start_frame][0:3], ("thinking", "left", "small"))
                self.assertEqual(keys[end_frame][0:3], ("thinking", None, "small"))

    def test_direction_cue_validation_matches_owned_emitted_frames(self):
        cases = [
            # name, fps, duration, previous scene end, current scene start/end, cue start/end
            ("regular preview frame", 20, 1.0, None, 0.0, 1.0, 0.2, 0.26, True),
            ("missed 20 fps interval", 20, 1.0, None, 0.0, 1.0, 0.205, 0.245, False),
            ("landed 30 fps interval", 30, 1.0, None, 0.0, 1.0, 0.205, 0.245, True),
            ("overlap frame belongs to previous scene", 20, 1.0, 0.51, 0.5, 1.0, 0.0, 0.04, False),
            ("overlap has a later owned frame", 20, 1.0, 0.51, 0.5, 1.0, 0.0, 0.06, True),
            ("exact prior-scene end belongs to next scene", 20, 1.0, 0.5, 0.5, 1.0, 0.0, 0.01, True),
            ("scene start between 20 fps frames", 20, 1.0, 0.5, 0.501, 1.0, 0.0, 0.04, False),
            ("scene start between 30 fps frames", 30, 1.0, 0.5, 0.501, 1.0, 0.0, 0.04, True),
            ("last narration frame", 20, 1.0, None, 0.0, 1.0, 0.9, 0.95, True),
            ("cue begins after narration tail", 20, 1.0, None, 0.0, 1.04, 1.01, 1.03, False),
            ("partial final frame uses renderer clamp", 20, 1.01, None, 0.0, 1.01, 1.0, 1.005, True),
        ]
        manifest = {"format_version": 2, "sheets": {"poses": {
            "talking": {"frames": ["idle", "present"]},
            "pointing": {"frames": []}, "emotion": {"frames": []},
        }}}
        for name, fps, output_duration, previous_end, scene_start, scene_end, cue_start, cue_end, expected in cases:
            with self.subTest(case=name, fps=fps), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "voice.wav").write_bytes(b"voice")
                scenes = []
                ends = []
                if previous_end is not None:
                    scenes.append({"start": 0.0, "end": previous_end, "pose": "idle"})
                    ends.append(previous_end)
                scene_number = len(scenes) + 1
                cue = {"target": "synthetic frame", "start": cue_start, "end": cue_end, "pose": "present"}
                scenes.append({
                    "start": scene_start, "end": scene_end, "pose": "idle", "direction_cues": [cue],
                })
                ends.append(scene_end)
                with patch("explainer_studio.engine.phonetic_mouth_track", return_value=None), patch(
                    "explainer_studio.engine.mouth_track", return_value=["rest"] * math.ceil(output_duration * fps),
                ):
                    states = avatar_keyframes(
                        root, {"voice": "voice.wav"}, {"scenes": scenes}, {}, output_duration, fps, root,
                    )
                emitted = any(state[0] == "present" for state in states)
                try:
                    validate_direction_cues(
                        scenes[-1], scene_number, scene_end - scene_start, manifest,
                        frame_rates=(fps,), scene_start=scene_start, render_duration=output_duration,
                        scene_ends=tuple(ends),
                    )
                    accepted = True
                except ProjectError:
                    accepted = False
                self.assertEqual(emitted, expected)
                self.assertEqual(accepted, emitted)

        with self.assertRaisesRegex(ProjectError, "20 fps"):
            validate_direction_cues(
                {"direction_cues": [{"target": "synthetic frame", "start": 0.205, "end": 0.245, "pose": "present"}]},
                1, 1.0, manifest, frame_rates=(20, 30), render_duration=1.0, scene_ends=(1.0,),
            )

    def test_three_scene_overlap_ownership_uses_all_scene_ends(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "voice.wav").write_bytes(b"voice")
            board = {"scenes": [
                {"start": 0.0, "end": 0.51, "pose": "idle"},
                {"start": 0.491, "end": 0.495, "pose": "thinking"},
                {"start": 0.495, "end": 1.0, "pose": "present"},
            ]}
            with patch("explainer_studio.engine.phonetic_mouth_track", return_value=None), patch(
                "explainer_studio.engine.mouth_track", return_value=["rest"] * 20,
            ):
                states = avatar_keyframes(root, {"voice": "voice.wav"}, board, {}, 1.0, 20, root)
        self.assertEqual(states[10][0], "present")

    def test_phonetic_adapter_converts_audio_and_maps_rhubarb_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)

            def generate_cues(arguments, **_):
                cue_path = Path(arguments[arguments.index("--output") + 1])
                cue_path.write_text(json.dumps({"mouthCues": [
                    {"start": 0, "end": 0.2, "value": "A"},
                    {"start": 0.2, "end": 0.4, "value": "X"},
                ]}), encoding="utf-8")

            with patch("explainer_studio.audio.TemporaryDirectory", return_value=nullcontext(str(work))), patch(
                "explainer_studio.audio.command", return_value="ffmpeg",
            ), patch(
                "explainer_studio.audio.run",
            ) as convert_audio, patch(
                "explainer_studio.audio.subprocess.run", side_effect=generate_cues,
            ) as run_rhubarb:
                states = phonetic_mouth_track(work / "voice.mp3", 0.4, work, "rhubarb")

        convert_audio.assert_called_once()
        self.assertEqual(states, ["closed"] * 3 + ["rest"] * 3)
        self.assertIn("--recognizer", run_rhubarb.call_args.args[0])

    def test_missing_rhubarb_path_is_not_replaced_by_the_bootstrap_install(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            installed = home / "rhubarb" / "1.14.0" / "rhubarb"
            installed.parent.mkdir(parents=True)
            installed.write_text("#!/bin/sh\necho installed\n", encoding="utf-8")
            installed.chmod(0o755)
            with patch.dict(os.environ, {"EXPLAINER_STUDIO_HOME": str(home), "RHUBARB_PATH": "/missing/rhubarb"}), patch(
                "explainer_studio.audio.command", return_value="ffmpeg",
            ), patch("explainer_studio.audio.run"), patch(
                "explainer_studio.audio.subprocess.run", side_effect=FileNotFoundError("missing"),
            ) as run_rhubarb:
                with self.assertRaises(ProjectError):
                    phonetic_mouth_track(home / "voice.mp3", 0.4, home, None)
        self.assertEqual(run_rhubarb.call_args.args[0][0], "/missing/rhubarb")

    def test_render_merges_caption_options_without_shadowing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / "studio-data" / "explainer"
            voice = root / "assets" / "voice.wav"
            data.mkdir(parents=True)
            voice.parent.mkdir()
            voice.write_bytes(b"voice")
            music = root / "assets" / "music.wav"
            music.write_bytes(b"music")
            (data / "project.json").write_text(json.dumps({
                "voice": "assets/voice.wav", "width": 1920, "height": 1080, "fps": 30,
                "music": "assets/music.wav", "caption": {"fontFamily": "Source Sans 3", "color": "#112233"},
            }), encoding="utf-8")
            (data / "storyboard.json").write_text(json.dumps({
                "scenes": [{
                    "start": 0, "end": 1, "headline": "Ship open-source tools", "pose": "idle",
                    "caption": {"fontSize": 40, "bubble": {"tailSide": "right"}},
                }],
            }), encoding="utf-8")
            (data / "words.json").write_text(json.dumps([
                {"text": "open-source", "start": 0.1, "end": 0.4},
            ]), encoding="utf-8")
            (root / "timeline.json").write_text(json.dumps({"project": {}, "tracks": []}), encoding="utf-8")
            (root / "package.json").write_text(json.dumps({"version": "0.3.0"}), encoding="utf-8")
            captured = {}
            registered_assets = []
            asset_list_calls = 0

            def engine_cli(_command, _cwd, args, env=None):
                nonlocal asset_list_calls
                if args[:2] == ["asset", "list"]:
                    asset_list_calls += 1
                    return json.dumps({"assets": registered_assets if asset_list_calls > 1 else []})
                if args[:2] == ["asset", "register"]:
                    asset = {"id": args[-1], "sha256": "abc", "type": "image"}
                    registered_assets.append(asset)
                    return json.dumps(asset)
                if args[:2] == ["timeline", "captions"]:
                    captured["options"] = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
                    captured["transcript"] = json.loads(Path(args[-3]).read_text(encoding="utf-8"))
                    Path(args[-2]).write_text(json.dumps({"clips": [{"id": "cap-1"}]}), encoding="utf-8")
                    return ""
                if args[:2] in (["timeline", "validate"], ["timeline", "render"]):
                    return ""
                raise AssertionError(args)

            output = root / "renders" / "draft-engine.mp4"
            profile = {
                "colors": {"ink": "#172236", "accent": "#426BEB"},
                "caption": {"fontWeight": 700},
            }
            captured_timeline = {}

            def save_timeline(_root, path, timeline):
                captured_timeline["timeline"] = timeline
                path.write_text(json.dumps(timeline), encoding="utf-8")

            with patch("explainer_studio.engine.probe_duration", return_value=1.0), patch(
                "explainer_studio.engine.validate_storyboard",
            ), patch("explainer_studio.engine.validate_words"), patch(
                "explainer_studio.engine.resolve_aivee", return_value=(["node", "aivee"], str(root)),
            ), patch(
                "explainer_studio.engine.avatar_keyframes", return_value=[("idle", None, "rest", False)],
            ), patch("explainer_studio.avatar.draw_avatar"), patch(
                "explainer_studio.engine._engine_cli", side_effect=engine_cli,
            ), patch(
                "explainer_studio.engine._write_engine_timeline",
                side_effect=save_timeline,
            ):
                result = render_with_engine(root, output, profile, preview=True)

        self.assertEqual(result, output)
        options = captured["options"]
        self.assertEqual(options["fontFamily"], "Source Sans 3, sans-serif")
        self.assertEqual(options["color"], "#112233")
        self.assertEqual(options["fontWeight"], 700)
        self.assertEqual(options["fontSize"], 40)
        self.assertEqual(options["layoutPreset"], "speechBubble")
        self.assertEqual(options["wordsPerCaption"], 6)
        self.assertEqual(options["bubble"]["tailSide"], "right")
        self.assertEqual(options["bubble"]["tailPosition"], 0.35)
        self.assertEqual(options["wordWrap"], True)
        self.assertEqual(options["emphasisWords"], ["open-source"])
        self.assertEqual(options["emphasisColor"], "#FFE45C")
        self.assertEqual(captured["transcript"]["words"][0]["text"], "open-source")
        self.assertNotIn("keywordEmphasis", options)
        timeline = captured_timeline["timeline"]
        self.assertEqual(timeline["assets"], registered_assets)
        self.assertEqual(asset_list_calls, 2)
        music_track = next(track for track in timeline["tracks"] if track["id"] == "studio-music")
        self.assertEqual(music_track["clips"][0]["volume"], 0.1)
        self.assertEqual(music_track["clips"][0]["fadeInSeconds"], 0.35)
        self.assertEqual(music_track["clips"][0]["fadeOutSeconds"], 0.5)
        self.assertEqual(timeline["audioMix"]["sidechain"][0]["sourceTrackId"], "studio-voice")
        self.assertEqual(timeline["audioMastering"]["truePeakDBTP"], -1.5)

    def test_aivee_version_gap_names_the_caption_update(self):
        self.assertIsNone(aivee_version_gap("0.3.0", feature="caption keyword emphasis"))
        self.assertIsNone(aivee_version_gap("0.3.0-dev.1", feature="caption keyword emphasis"))
        self.assertEqual(parse_aivee_version("unknown"), None)
        gap = aivee_version_gap("0.2.0", feature="caption keyword emphasis")
        self.assertIn("0.3.0", gap)
        self.assertIn("npm install --global aivee@latest", gap)
        self.assertIn("explainer doctor", gap)

    def test_render_stops_when_caption_emphasis_needs_a_newer_aivee(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / "studio-data" / "explainer"
            data.mkdir(parents=True)
            (root / "assets").mkdir()
            (root / "assets" / "voice.wav").write_bytes(b"voice")
            (data / "project.json").write_text(json.dumps({
                "voice": "assets/voice.wav", "width": 1920, "height": 1080, "fps": 30,
            }), encoding="utf-8")
            (data / "storyboard.json").write_text(json.dumps({
                "scenes": [{"start": 0, "end": 1, "headline": "Timeline tools", "pose": "idle"}],
            }), encoding="utf-8")
            (data / "words.json").write_text(json.dumps([
                {"text": "timeline", "start": 0.1, "end": 0.4},
            ]), encoding="utf-8")
            (root / "timeline.json").write_text(json.dumps({"project": {}, "tracks": []}), encoding="utf-8")
            (root / "package.json").write_text(json.dumps({"version": "0.2.0"}), encoding="utf-8")
            with patch("explainer_studio.engine.probe_duration", return_value=1.0), patch(
                "explainer_studio.engine.validate_storyboard",
            ), patch("explainer_studio.engine.validate_words"), patch(
                "explainer_studio.engine.resolve_aivee", return_value=(["node", "aivee"], str(root)),
            ), patch(
                "explainer_studio.engine.avatar_keyframes", return_value=[("idle", None, "rest", False)],
            ), patch("explainer_studio.avatar.draw_avatar"), patch(
                "explainer_studio.engine._engine_cli", return_value=json.dumps({"assets": []}),
            ):
                with self.assertRaisesRegex(ProjectError, "caption keyword emphasis"):
                    render_with_engine(root, root / "renders" / "draft-engine.mp4", {"colors": {}}, preview=True)

    def test_avatar_intervals_merge_matching_frames_and_trim_final_frame(self):
        keys = [
            ("idle", None, "rest", False),
            ("idle", None, "rest", False),
            ("idle", None, "open", False),
            ("idle", None, "open", False),
            ("point", None, "rest", True),
        ]

        self.assertEqual(
            avatar_intervals(keys, 10, 0.43),
            [
                {"pose": "idle", "gaze": None, "mouth": "rest", "blink": False, "start": 0.0, "end": 0.2},
                {"pose": "idle", "gaze": None, "mouth": "open", "blink": False, "start": 0.2, "end": 0.4},
                {"pose": "point", "gaze": None, "mouth": "rest", "blink": True, "start": 0.4, "end": 0.43},
            ],
        )


if __name__ == "__main__":
    unittest.main()
