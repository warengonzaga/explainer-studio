"""Speech timing and storyboard generation."""

from __future__ import annotations

import math
import hashlib
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from .captions import emphasis_words_for_scene, pick_emphasis_keywords
from .common import ProjectError, file_hash, probe_duration, project_file, read_json, studio_file, write_json


def tokens(text: str) -> list[str]:
    return [x.casefold() for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", text, re.UNICODE)]


def storyboard_hash(board: dict) -> str:
    data = json.dumps(
        {"scenes": board["scenes"], "words_sha256": board.get("source", {}).get("words_sha256")},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def scene_composition_hash(path: Path) -> str:
    folder = path.parent
    files = sorted(folder.rglob("*"))
    if any(item.is_symlink() for item in files):
        raise ProjectError(f"scene composition must not contain symlinks: {folder}")
    digest = hashlib.sha256()
    for item in files:
        if item.is_file():
            digest.update(item.relative_to(folder).as_posix().encode("utf-8") + b"\0")
            digest.update(file_hash(item).encode("ascii"))
            digest.update(b"\0")
    return digest.hexdigest()


def _invalidate_storyboard(root: Path) -> None:
    path = studio_file(root, "storyboard.json")
    if not path.is_file():
        return
    board = read_json(path)
    if not isinstance(board, dict) or not isinstance(board.get("scenes"), list):
        return
    if not isinstance(board.get("source"), dict):
        board["source"] = {}
    board["source"]["words_sha256"] = file_hash(studio_file(root, "words.json"))
    board["approved"] = False
    board.pop("approval_hash", None)
    write_json(path, board)


def validate_words(words: list[dict], duration: float) -> None:
    if not math.isfinite(duration) or duration <= 0 or not isinstance(words, list) or not words:
        raise ProjectError("word timings must be a nonempty JSON array")
    previous = 0.0
    for index, word in enumerate(words):
        try:
            raw_start, raw_end = word["start"], word["end"]
            value = word["text"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ProjectError(f"invalid word at index {index}") from exc
        if (isinstance(raw_start, bool) or not isinstance(raw_start, (int, float))
                or isinstance(raw_end, bool) or not isinstance(raw_end, (int, float))):
            raise ProjectError(f"invalid timing or text at word {index}")
        start, end = float(raw_start), float(raw_end)
        if (not isinstance(value, str) or not tokens(value) or not math.isfinite(start) or not math.isfinite(end)
                or start < previous or end <= start or start < 0 or end > duration):
            raise ProjectError(f"invalid timing or text at word {index}")
        previous = start


def transcribe(
    root: Path, model_name: str = "small", language: str | None = None, script: Path | None = None,
) -> int:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ProjectError("transcription needs the optional package: pip install -e '.[transcribe]'") from exc
    project = read_json(studio_file(root, "project.json"))
    voice = project_file(root, project["voice"])
    if not voice.is_file():
        raise ProjectError(f"missing voice recording: {voice}")
    script_path = script or studio_file(root, "script.txt")
    if script is not None and not script_path.is_file():
        raise ProjectError(f"missing transcription script: {script_path}")
    prompt = " ".join(script_path.read_text(encoding="utf-8").split()) if script_path.is_file() else ""
    duration = probe_duration(voice)
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    options = {"language": language, "word_timestamps": True, "vad_filter": True}
    if prompt:
        options["initial_prompt"] = prompt
    segments, _ = model.transcribe(str(voice), **options)
    words = []
    for segment in segments:
        for word in segment.words or []:
            if tokens(word.word):
                start = max(0, min(round(word.start, 3), duration - 0.02))
                end = min(duration, max(round(word.end, 3), start + 0.02))
                words.append({"text": word.word.strip(), "start": start, "end": end})
    validate_words(words, duration)
    write_json(studio_file(root, "words.json"), words)
    _invalidate_storyboard(root)
    return len(words)


def import_words(root: Path, source: Path) -> int:
    project = read_json(studio_file(root, "project.json"))
    voice = project_file(root, project["voice"])
    words = read_json(source)
    validate_words(words, probe_duration(voice))
    write_json(studio_file(root, "words.json"), words)
    _invalidate_storyboard(root)
    return len(words)


_HEADLINE_WORDS = 7
_CLOSER = "\"'”’)]"
_DANGLING = ",;:—-"


def _ends_phrase(word: str) -> bool:
    core = word.rstrip(_CLOSER)
    if core.endswith(("?", "!", "…", "...")):
        return True
    return core.endswith(".") and "." not in core[:-1] and len(core) > 1


def scene_headline(paragraph: str, limit: int = _HEADLINE_WORDS) -> str:
    """Shorten a scene paragraph on a phrase or word boundary."""
    words = paragraph.split()
    if not words:
        return ""
    window = words[:limit]
    ends = [index for index, word in enumerate(window) if _ends_phrase(word)]
    chosen = window[: ends[-1] + 1] if ends else window
    headline = " ".join(chosen)
    if ends:
        return headline
    return headline.rstrip(_DANGLING)


def content_pointing_pose(project: dict) -> str:
    """Point at the default explanatory area, never at the speech bubble."""
    width = project.get("width", 1920) if isinstance(project, dict) else 1920
    height = project.get("height", 1080) if isinstance(project, dict) else 1080
    if type(width) is not int or type(height) is not int or width < 1 or height < 1:
        width, height = 1920, 1080
    from .avatar import avatar_box, pointing_direction

    x, y, box_width, box_height = avatar_box((width, height))
    avatar = {"x": x / width, "y": y / height, "width": box_width / width, "height": box_height / height}
    try:
        from .templates import caption_region, scene_stage

        bubble = caption_region(project if isinstance(project, dict) else {}, width, height)
        if height > width:
            from .engine import portrait_regions

            target = portrait_regions()["visual"]
        else:
            target = scene_stage(width, height, bubble)
        direction = pointing_direction(avatar, target, bubble=bubble)
    except ProjectError:
        return "present"
    return f"point_{direction}" if direction else "present"


def build_storyboard(root: Path) -> dict:
    project = read_json(studio_file(root, "project.json"))
    voice = project_file(root, project["voice"])
    duration = probe_duration(voice)
    words = read_json(studio_file(root, "words.json"))
    validate_words(words, duration)
    paragraphs = [p.strip().replace("\n", " ") for p in re.split(r"\n\s*\n", studio_file(root, "script.txt").read_text(encoding="utf-8")) if p.strip()]
    if not paragraphs:
        raise ProjectError("script.txt needs at least one paragraph")
    script_words = [w for p in paragraphs for w in tokens(p)]
    spoken = [tokens(w["text"])[0] for w in words]
    mapping = {}
    matcher = SequenceMatcher(None, script_words, spoken, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            mapping[block.a + offset] = block.b + offset
    coverage = len(mapping) / len(script_words)
    if coverage < 0.75:
        raise ProjectError(f"script and recording differ too much ({coverage:.0%} word match); correct either before planning")
    scenes = []
    cursor = 0
    positions = []
    for paragraph in paragraphs:
        count = len(tokens(paragraph))
        matched = [mapping[i] for i in range(cursor, cursor + count) if i in mapping]
        if not matched:
            raise ProjectError(f"no spoken words matched paragraph {len(scenes) + 1}")
        positions.append((matched[0], matched[-1]))
        cursor += count
    boundaries = [0.0]
    for (_, left_last), (right_first, _) in zip(positions, positions[1:]):
        left = words[left_last]["end"]
        right = words[right_first]["start"]
        boundaries.append(round((left + right) / 2, 3))
    boundaries.append(round(duration, 3))
    pointing = content_pointing_pose(project)
    for index, paragraph in enumerate(paragraphs):
        headline = scene_headline(paragraph)
        scenes.append({
            "start": boundaries[index], "end": boundaries[index + 1],
            "headline": headline, "body": paragraph,
            "pose": ["idle", "present", pointing, "celebrate"][index % 4],
            "emphasis": pick_emphasis_keywords(headline, paragraph),
            "emphasis_at": round(float(words[positions[index][0]]["start"]), 3),
            "asset": None,
        })
    board = {
        "version": 1, "approved": False, "scenes": scenes,
        "source": {
            "script_sha256": file_hash(studio_file(root, "script.txt")), "voice_sha256": file_hash(voice),
            "words_sha256": file_hash(studio_file(root, "words.json")),
        },
    }
    validate_storyboard(root, board, duration)
    write_json(studio_file(root, "storyboard.json"), board)
    return board


def validate_storyboard(root: Path, board: dict, duration: float | None = None) -> None:
    if not isinstance(board, dict) or board.get("version") != 1 or not isinstance(board.get("scenes"), list) or not board["scenes"]:
        raise ProjectError("storyboard.json needs version 1 and a nonempty scenes array")
    project = read_json(studio_file(root, "project.json"))
    from .avatar import _bundled_default_pack, pose_supported, validate_direction_cues, validate_pack

    if project.get("avatar_pack"):
        avatar_manifest = validate_pack(root, project["avatar_pack"])
    else:
        default_pack = _bundled_default_pack()
        avatar_manifest = validate_pack(default_pack.parent, default_pack.name, allow_bundled_legacy=True)
    voice = project_file(root, project["voice"])
    if duration is None:
        duration = probe_duration(voice)
    validate_words(read_json(studio_file(root, "words.json")), duration)
    source = board.get("source")
    words_path = studio_file(root, "words.json")
    if not isinstance(source, dict) or source.get("script_sha256") != file_hash(studio_file(root, "script.txt")) or source.get("voice_sha256") != file_hash(voice):
        raise ProjectError("script or narration changed after storyboarding; run storyboard again")
    if source.get("words_sha256") != file_hash(words_path):
        raise ProjectError("word timings changed; review and approve this storyboard again")
    scene_bounds = []
    previous = 0.0
    for index, scene in enumerate(board["scenes"]):
        try:
            start, end = float(scene["start"]), float(scene["end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProjectError(f"scene {index + 1} needs numeric start and end") from exc
        if (not math.isfinite(start) or not math.isfinite(end) or start < 0 or abs(start - previous) > 0.02
                or end <= start or end > duration + 0.05 or end <= previous):
            raise ProjectError(f"scene {index + 1} has a gap, overlap, or invalid duration")
        scene_bounds.append((start, end))
        previous = end
    scene_ends = tuple(end for _start, end in scene_bounds)
    for index, scene in enumerate(board["scenes"]):
        pose = scene.get("pose", "idle")
        if not isinstance(pose, str) or (avatar_manifest and not pose_supported(avatar_manifest, pose)):
            raise ProjectError(f"scene {index + 1} has an unsupported avatar pose: {pose}")
        composition = scene.get("composition")
        if composition is not None:
            if not isinstance(composition, str) or Path(composition).is_absolute():
                raise ProjectError(f"scene {index + 1} composition must be a project-relative HTML path")
            path = project_file(root, composition)
            relative_parts = path.relative_to(root.resolve()).parts
            if (relative_parts[:2] != ("compositions", "scenes") or path.name != "index.html"
                    or not path.is_file()
                    or scene.get("composition_sha256") != scene_composition_hash(path)):
                raise ProjectError(f"scene {index + 1} composition is missing or changed; attach it again and review the storyboard")
        start, end = scene_bounds[index]
        try:
            project_fps = int(project.get("fps", 60))
        except (TypeError, ValueError) as exc:
            raise ProjectError("project fps must be an integer") from exc
        if project_fps < 1:
            raise ProjectError("project fps must be positive")
        preview_fps = min(project_fps, 20)
        validate_direction_cues(
            scene, index + 1, end - start, avatar_manifest,
            frame_rates=tuple(sorted({preview_fps, project_fps})), scene_start=start,
            render_duration=duration, scene_ends=scene_ends,
        )
        if not isinstance(scene.get("headline"), str) or not scene["headline"].strip():
            raise ProjectError(f"scene {index + 1} needs a headline")
        if scene.get("asset") is not None:
            asset = project_file(root, scene["asset"])
            if not asset.is_file():
                raise ProjectError(f"scene {index + 1} asset not found: {asset}")
        cues = scene.get("visual_cues", [])
        if not isinstance(cues, list):
            raise ProjectError(f"scene {index + 1} visual_cues must be an array")
        for cue_index, cue in enumerate(cues):
            if not isinstance(cue, dict):
                raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} must be an object")
            asset_name = cue.get("asset")
            if not isinstance(asset_name, str) or not project_file(root, asset_name).is_file():
                raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} asset not found")
            try:
                cue_start, cue_duration = float(cue["start"]), float(cue["duration"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} needs start and duration") from exc
            if (not math.isfinite(cue_start) or not math.isfinite(cue_duration)
                    or cue_start < start or cue_duration < 0.8 or cue_start + cue_duration > end + 1e-6):
                raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} is outside its scene or too short")
            for field in ("x", "y", "width", "height"):
                value = cue.get(field)
                if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
                    raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} {field} must be numeric")
            x, y = float(cue.get("x", 0.5)), float(cue.get("y", 0.55))
            width, height = float(cue.get("width", 0.38)), float(cue.get("height", 0.2))
            if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > 1 or y + height > 1:
                raise ProjectError(f"scene {index + 1} visual cue {cue_index + 1} must fit inside the frame")
        emphasis_words_for_scene(scene)
        if scene.get("emphasis_at") is not None:
            cue = float(scene["emphasis_at"])
            if not math.isfinite(cue) or cue < start or cue >= end:
                raise ProjectError(f"scene {index + 1} emphasis cue is outside its time window")
    if abs(previous - duration) > 0.1:
        raise ProjectError(f"storyboard ends at {previous:.2f}s, voice ends at {duration:.2f}s")
