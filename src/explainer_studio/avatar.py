"""Bundled and user-owned presenter sprite packs."""

from __future__ import annotations

import shutil
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw

from .common import ProjectError, project_file, read_json, studio_file
from .sampling import direction_cue_is_active, emitted_frame_count, emitted_frame_time, scene_index_at_time


POSES = {"idle", "present", "point", "celebrate"}
MOUTHS = {"rest", "closed", "small", "open", "wide"}
FORMAT_V2 = {
    "poses": {
        "talking": {"idle", "present", "like", "thinking", "idea", "celebrate"},
        "pointing": {"top_left", "left", "bottom_left", "top_right", "right", "bottom_right", "viewer", "up", "down"},
        "emotion": {"smile", "grin", "laugh", "sad", "worried", "surprised", "angry"},
    },
    "eyes": {
        "talking": {"open", "closed", "top_left", "left", "bottom_left", "top_right", "right", "bottom_right", "up", "down"},
        "emotion": {"smile", "grin", "laugh", "sad", "worried", "surprised", "angry"},
    },
    "mouth": {
        "talking": {"rest", "closed", "small", "open", "wide"},
        "emotion": {"smile", "grin", "laugh", "sad", "worried", "surprised", "angry"},
    },
}


PORTRAIT_AVATAR = {"x": 0.10, "y": 0.58, "width": 0.32, "height": 0.18}
_AIM = {
    "right": (1.0, 0.0),
    "left": (-1.0, 0.0),
    "up": (0.0, -1.0),
    "down": (0.0, 1.0),
    "top_right": (math.sqrt(0.5), -math.sqrt(0.5)),
    "top_left": (-math.sqrt(0.5), -math.sqrt(0.5)),
    "bottom_right": (math.sqrt(0.5), math.sqrt(0.5)),
    "bottom_left": (-math.sqrt(0.5), math.sqrt(0.5)),
}


def avatar_box(size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    if h > w:
        box = PORTRAIT_AVATAR
        return round(box["x"] * w), round(box["y"] * h), round(box["width"] * w), round(box["height"] * h)
    return round(w * .025), round(h * .29), round(w * .31), round(h * .58)


def _is_blinking(t: float) -> bool:
    return t % 4.7 < .11


def _hex(value: str, fallback: str) -> str:
    return value if isinstance(value, str) and len(value) == 7 and value.startswith("#") else fallback


def _mouth(draw: ImageDraw.ImageDraw, x: float, y: float, size: float, state: str, ink: str) -> None:
    w = size
    if state in {"rest", "closed"}:
        draw.arc((x - w / 2, y - w / 5, x + w / 2, y + w / 4), 5, 175, fill=ink, width=max(2, round(w * 0.08)))
    elif state == "small":
        draw.ellipse((x - w * .25, y - w * .2, x + w * .25, y + w * .2), fill=ink)
    elif state == "open":
        draw.ellipse((x - w * .32, y - w * .3, x + w * .32, y + w * .45), fill=ink)
    else:
        draw.rounded_rectangle((x - w * .48, y - w * .22, x + w * .48, y + w * .3), radius=w * .15, fill=ink)


def _bundled_default_pack() -> Path:
    return Path(__file__).resolve().parents[2] / "library" / "avatars" / "emo"


def _box(value, label: str) -> dict[str, float]:
    if not isinstance(value, dict):
        raise ProjectError(f"{label} must be an object with x, y, width, and height")
    box = {}
    for key in ("x", "y", "width", "height"):
        number = value.get(key)
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ProjectError(f"{label} {key} must be a finite number")
        box[key] = float(number)
    if box["width"] <= 0 or box["height"] <= 0:
        raise ProjectError(f"{label} width and height must be positive")
    return box


def _center(box: dict[str, float]) -> tuple[float, float]:
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _overlap_span(origin: float, length: float, other: float, other_length: float) -> float:
    return min(origin + length, other + other_length) - max(origin, other)


def _center_inside(box: dict[str, float], point: tuple[float, float]) -> bool:
    x, y = point
    return box["x"] <= x <= box["x"] + box["width"] and box["y"] <= y <= box["y"] + box["height"]


def _coverage(target: dict[str, float], other: dict[str, float]) -> float:
    overlap_x = _overlap_span(target["x"], target["width"], other["x"], other["width"])
    overlap_y = _overlap_span(target["y"], target["height"], other["y"], other["height"])
    if overlap_x <= 0 or overlap_y <= 0:
        return 0.0
    return (overlap_x * overlap_y) / (target["width"] * target["height"])


def _ray_hits(origin: tuple[float, float], direction: str, box: dict[str, float]) -> bool:
    """True when the aim from the avatar center reaches the box, including an edge graze."""
    dx, dy = _AIM[direction]
    ox, oy = origin
    pad = 1e-4
    x0, y0 = box["x"] - pad, box["y"] - pad
    x1, y1 = box["x"] + box["width"] + pad, box["y"] + box["height"] + pad
    tmin, tmax = 0.0, 3.0
    for origin_c, delta, low, high in ((ox, dx, x0, x1), (oy, dy, y0, y1)):
        if abs(delta) < 1e-9:
            if origin_c < low or origin_c > high:
                return False
            continue
        first, second = (low - origin_c) / delta, (high - origin_c) / delta
        if first > second:
            first, second = second, first
        tmin, tmax = max(tmin, first), min(tmax, second)
        if tmin > tmax:
            return False
    return tmax >= 0 and tmin <= 3.0


def _closest_direction(origin: tuple[float, float], target: tuple[float, float]) -> str:
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return "viewer"
    ux, uy = dx / length, dy / length
    return max(_AIM, key=lambda name: _AIM[name][0] * ux + _AIM[name][1] * uy)


def pointing_direction(avatar: dict, target: dict, bubble: dict | None = None) -> str | None:
    """Pointing and gaze frame for explanatory content.

    `up` and `down` are used when the content sits above or below the avatar.
    The character's own speech bubble is never a target. A direction that
    would pass through that bubble is replaced by one that still reaches the
    content, with straight vertical frames preferred.
    """
    avatar_box = _box(avatar, "avatar")
    target_box = _box(target, "target")
    bubble_box = _box(bubble, "bubble") if bubble is not None else None
    if bubble_box is not None and (
        _center_inside(bubble_box, _center(target_box)) or _coverage(target_box, bubble_box) >= 0.5
    ):
        return None
    above = target_box["y"] + target_box["height"] <= avatar_box["y"] + 1e-6
    below = target_box["y"] >= avatar_box["y"] + avatar_box["height"] - 1e-6
    shares_column = _overlap_span(avatar_box["x"], avatar_box["width"], target_box["x"], target_box["width"]) > 0
    if above and shares_column:
        chosen = "up"
    elif below and shares_column:
        chosen = "down"
    else:
        chosen = _closest_direction(_center(avatar_box), _center(target_box))
    if bubble_box is None or chosen == "viewer" or not _ray_hits(_center(avatar_box), chosen, bubble_box):
        return chosen
    alternatives = [
        name for name in _AIM
        if _ray_hits(_center(avatar_box), name, target_box) and not _ray_hits(_center(avatar_box), name, bubble_box)
    ]
    if not alternatives:
        return chosen
    for name in ("up", "down"):
        if name in alternatives:
            return name
    origin, aim = _center(avatar_box), _center(target_box)
    return min(alternatives, key=lambda name: -(_AIM[name][0] * (aim[0] - origin[0]) + _AIM[name][1] * (aim[1] - origin[1])))


def _validate_v2(pack: Path, manifest: dict, *, draft: bool = False) -> dict:
    if not isinstance(manifest, dict) or type(manifest.get("format_version")) is not int or manifest["format_version"] != 2:
        raise ProjectError("unsupported avatar pack format_version; expected 2")
    for field in ("id", "name", "version", "creator", "license"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ProjectError(f"avatar manifest needs a nonempty {field}")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", manifest["id"]):
        raise ProjectError("avatar manifest id must use lowercase letters, digits, and hyphens")
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", manifest["version"]):
        raise ProjectError("avatar manifest version must use semantic version numbers")
    license_file = manifest.get("license_file")
    if license_file not in {"LICENSE", "TERMS.md"} or not (pack / license_file).is_file() or (pack / license_file).is_symlink():
        raise ProjectError("avatar pack needs its declared LICENSE or TERMS.md file")
    for filename in (("README.md",) if draft else ("README.md", "preview.png")):
        if not (pack / filename).is_file() or (pack / filename).is_symlink():
            raise ProjectError(f"avatar pack is missing {filename}")
    sheets = manifest.get("sheets")
    if not isinstance(sheets, dict):
        raise ProjectError("avatar manifest needs sheets")
    references: list[tuple[str, dict[str, list[int]]]] = []
    for group, categories in FORMAT_V2.items():
        if not isinstance(sheets.get(group), dict):
            raise ProjectError(f"avatar manifest needs sheets.{group}")
        for category, required in categories.items():
            entry = sheets[group].get(category)
            if not isinstance(entry, dict) or not isinstance(entry.get("frames"), dict):
                raise ProjectError(f"avatar manifest needs sheets.{group}.{category}.frames")
            frames = entry["frames"]
            missing = required - frames.keys()
            extra = frames.keys() - required
            if missing or extra:
                detail = f"missing {', '.join(sorted(missing))}" if missing else f"unsupported {', '.join(sorted(extra))}"
                raise ProjectError(f"invalid frames in sheets.{group}.{category}: {detail}")
            relative = entry.get("path")
            if not isinstance(relative, str) or Path(relative).is_absolute():
                raise ProjectError(f"invalid sheet path: sheets.{group}.{category}.path")
            path = pack / relative
            if not path.resolve().is_relative_to(pack.resolve()) or path.is_symlink() or not path.is_file():
                raise ProjectError(f"unsafe or missing sheet: {relative}")
            try:
                with Image.open(path) as image:
                    image.verify()
                with Image.open(path) as image:
                    width, height = image.size
                    if image.format != "PNG" or image.mode not in {"RGBA", "LA"}:
                        raise ProjectError(f"avatar sheet must be a transparent PNG: {relative}")
                    alpha = image.getchannel("A")
                    for name, rect in frames.items():
                        if (not isinstance(rect, list) or len(rect) != 4 or
                                any(type(value) is not int for value in rect) or
                                rect[0] < 0 or rect[1] < 0 or rect[2] <= 0 or rect[3] <= 0 or
                                rect[0] + rect[2] > width or rect[1] + rect[3] > height):
                            raise ProjectError(f"invalid frame bounds: sheets.{group}.{category}.{name}")
                        if alpha.crop((rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3])).getextrema()[0] != 0:
                            raise ProjectError(f"avatar frame must contain transparent pixels: sheets.{group}.{category}.{name}")
                    references.append((relative, frames))
            except OSError as exc:
                raise ProjectError(f"invalid avatar PNG: {relative}") from exc
    face = manifest.get("face")
    if not isinstance(face, dict):
        raise ProjectError("avatar manifest needs face placement")
    for part in ("eyes", "mouth"):
        rect = face.get(part)
        if (not isinstance(rect, list) or len(rect) != 4 or
                any(type(value) is not int for value in rect) or
                rect[0] < 0 or rect[1] < 0 or rect[2] <= 0 or rect[3] <= 0):
            raise ProjectError(f"avatar manifest needs face.{part} as [x, y, width, height]")
    if not (pack / "manifest.json").is_file():
        raise ProjectError("avatar pack is missing manifest.json")
    return manifest


def validate_pack(root: Path, pack_relative: str, *, allow_bundled_legacy: bool = False, draft: bool = False) -> dict:
    candidate = Path(pack_relative).expanduser()
    if candidate.is_absolute():
        expected_library = root.resolve().parent.parent / "Library" / "Avatar Packs"
        pack = candidate.resolve()
        if not pack.is_relative_to(expected_library.resolve()):
            raise ProjectError("avatar pack must be inside the AIVEE Explainer Library")
    else:
        pack = project_file(root, pack_relative)
    if not pack.is_dir():
        raise ProjectError(f"avatar pack not found: {pack}")
    if (pack / "manifest.json").is_symlink():
        raise ProjectError("avatar manifest must not be a symlink")
    manifest = read_json(pack / "manifest.json")
    if isinstance(manifest, dict) and manifest.get("format_version") is not None:
        return _validate_v2(pack, manifest, draft=draft)
    if not allow_bundled_legacy or pack.resolve() != _bundled_default_pack().resolve():
        raise ProjectError("legacy avatar pack is unsupported; expected manifest format_version 2")
    return _validate_legacy_pack(pack, manifest)


def _validate_legacy_pack(pack: Path, manifest: dict) -> dict:
    poses = manifest.get("poses")
    if not isinstance(poses, dict) or "idle" not in poses:
        raise ProjectError("avatar manifest needs poses.idle")
    for name, relative in poses.items():
        path = pack / relative if isinstance(relative, str) else pack
        if (name not in POSES or not path.resolve().is_relative_to(pack.resolve())
                or not path.is_file() or path.is_symlink() or path.suffix.lower() != ".png"):
            raise ProjectError(f"invalid avatar pose: {name}")
    anchor = manifest.get("mouth_anchor")
    if not isinstance(anchor, list) or len(anchor) != 2 or not all(isinstance(n, (int, float)) and 0 <= n <= 1 for n in anchor):
        raise ProjectError("avatar manifest needs mouth_anchor [x, y] in 0..1")
    references = list(poses.values()) + list(manifest.get("mouths", {}).values()) + list(manifest.get("blinks", {}).values())
    for relative in references:
        path = pack / relative
        if not path.resolve().is_relative_to(pack.resolve()) or not path.is_file() or path.is_symlink():
            raise ProjectError(f"invalid avatar asset: {relative}")
        try:
            with Image.open(path) as image:
                image.verify()
        except OSError as exc:
            raise ProjectError(f"invalid avatar PNG: {relative}") from exc
    return manifest


def copy_pack(source: Path, target: Path) -> None:
    source = source.resolve()
    manifest = validate_pack(source.parent, source.name, allow_bundled_legacy=source == _bundled_default_pack().resolve())
    if target.exists():
        raise ProjectError(f"avatar pack already exists: {target}")
    target.mkdir(parents=True)
    if manifest.get("format_version") == 2:
        shutil.copy2(source / "manifest.json", target / "manifest.json")
        references = {
            source / "README.md", source / manifest["license_file"],
            *(source / entry["path"] for groups in manifest["sheets"].values() for entry in groups.values()),
        }
        for item in references:
            destination = target / item.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, destination)
        preview = source / "preview.png"
        if preview.is_file():
            shutil.copy2(preview, target / "preview.png")
        return
    shutil.copy2(source / "manifest.json", target / "manifest.json")
    references = set(manifest["poses"].values()) | set(manifest.get("mouths", {}).values()) | set(manifest.get("blinks", {}).values())
    for settings in manifest.get("mouth_fit", {}).values():
        references.update(settings.get("mouths", {}).values())
    for relative in references:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / relative, destination)


def _fit_sprite(image: Image.Image, width: int, height: int, fit_scale: float = 1.0) -> Image.Image:
    """Fit sprite art in the box. Export scales grow the scale-1 fit so the avatar does not shrink."""
    if fit_scale == 1:
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        return image
    contain = min(width / fit_scale / image.width, height / fit_scale / image.height)
    factor = min(contain, 1.0) * fit_scale
    size = (max(1, round(image.width * factor)), max(1, round(image.height * factor)))
    if size == image.size:
        return image
    return image.resize(size, Image.Resampling.LANCZOS)


def draw_avatar(
    canvas: Image.Image, root: Path, project: dict, pose: str, mouth: str, t: float,
    box: tuple[int, int, int, int], *, fit_scale: float = 1.0, gaze: str | None = None,
) -> None:
    pack_relative = project.get("avatar_pack")
    if pack_relative:
        manifest = validate_pack(root, pack_relative, draft=bool(project.get("avatar_preview_draft")))
        pack_value = Path(pack_relative).expanduser()
        pack = pack_value.resolve() if pack_value.is_absolute() else project_file(root, pack_relative)
    else:
        pack = _bundled_default_pack()
        manifest = validate_pack(pack.parent, pack.name, allow_bundled_legacy=True)
    if manifest.get("format_version") == 2:
        _draw_v2_avatar(canvas, pack, manifest, pose, mouth, t, box, fit_scale, gaze)
        return
    if gaze is not None:
        raise ProjectError("gaze direction cues require a version 2 avatar pack")
    _draw_legacy_avatar(canvas, pack, manifest, pose, mouth, t, box, fit_scale)


def _draw_legacy_avatar(
    canvas: Image.Image, pack: Path, manifest: dict, pose: str, mouth: str, t: float,
    box: tuple[int, int, int, int], fit_scale: float,
) -> None:
    if pose in {"point_right", "point_viewer"}:
        pose = "point"
    if pose not in POSES:
        raise ProjectError(f"unsupported pose: {pose}")
    if mouth not in MOUTHS:
        mouth = "rest"
    blink_file = manifest.get("blinks", {}).get(pose)
    if blink_file and _is_blinking(t):
        pose_path = pack / blink_file
    else:
        pose_path = pack / manifest["poses"].get(pose, manifest["poses"]["idle"])
    x, y, w, h = box
    with Image.open(pose_path) as source:
        sprite = _fit_sprite(source.convert("RGBA"), w, h, fit_scale)
    sx = x + (w - sprite.width) // 2
    sy = y + h - sprite.height
    canvas.paste(sprite, (sx, sy), sprite)
    fit = manifest.get("mouth_fit", {}).get(pose, {})
    ax, ay = fit.get("anchor", manifest["mouth_anchor"])
    mx, my = sx + sprite.width * ax, sy + sprite.height * ay
    mouth_file = fit.get("mouths", {}).get(mouth, manifest.get("mouths", {}).get(mouth))
    if mouth_file:
        with Image.open(pack / mouth_file) as source:
            patch = source.convert("RGBA")
            target_w = max(2, round(sprite.width * float(fit.get("width", manifest.get("mouth_width", .13))) * float(fit.get("scale", 1))))
            patch = _fit_sprite(patch, target_w, target_w * 2, fit_scale)
        canvas.paste(patch, (round(mx - patch.width / 2), round(my - patch.height / 2)), patch)
    else:
        _mouth(ImageDraw.Draw(canvas), mx, my, sprite.width * float(fit.get("width", manifest.get("mouth_width", .13))) * float(fit.get("scale", 1)), mouth, _hex(project.get("colors", {}).get("ink"), "#12223B"))


def _draw_v2_avatar(
    canvas: Image.Image, pack: Path, manifest: dict, pose: str, mouth: str, t: float,
    box: tuple[int, int, int, int], fit_scale: float, gaze_override: str | None = None,
) -> None:
    if pose.startswith("point_"):
        category, frame = "pointing", pose.removeprefix("point_")
        if frame not in FORMAT_V2["poses"]["pointing"]:
            raise ProjectError(f"unsupported pose: {pose}")
        # Vertical frames stay vertical. Do not fall back to a diagonal gaze.
        gaze = "open" if frame == "viewer" else frame
        expression = None
    elif pose.startswith("emotion_"):
        category, frame = "emotion", pose.removeprefix("emotion_")
        gaze, expression = frame, frame
    else:
        category, frame, gaze, expression = "talking", pose, "open", None
    if gaze_override is not None:
        gaze = "open" if gaze_override == "viewer" else gaze_override
    sheet_set = manifest["sheets"]
    blinking = _is_blinking(t)
    eye_category = "talking" if blinking or not expression or gaze_override is not None else "emotion"
    eye_frame = "closed" if blinking else (expression if expression and gaze_override is None else gaze)
    if eye_frame not in sheet_set["eyes"][eye_category]["frames"]:
        raise ProjectError(f"avatar pack is missing gaze frame: {eye_frame}")
    entries = [
        (sheet_set["poses"][category], frame, None),
        (sheet_set["eyes"][eye_category], eye_frame, manifest["face"]["eyes"]),
    ]
    mouth_category = "emotion" if expression and mouth == "rest" else "talking"
    mouth_frame = expression if mouth_category == "emotion" else (mouth if mouth in FORMAT_V2["mouth"]["talking"] else "rest")
    entries.append((sheet_set["mouth"][mouth_category], mouth_frame, manifest["face"]["mouth"]))
    pose_sheet, pose_rect = entries[0][0], entries[0][0]["frames"][frame]
    x, y, w, h = box
    base = _fit_sprite(_crop_sheet(pack, pose_sheet, pose_rect), w, h, fit_scale)
    sx, sy = x + (w - base.width) // 2, y + h - base.height
    canvas.paste(base, (sx, sy), base)
    pose_width, pose_height = pose_rect[2], pose_rect[3]
    for entry, _, destination_rect in entries[1:]:
        rect = entry["frames"][_]
        layer = _crop_sheet(pack, entry, rect)
        dx, dy, dw, dh = destination_rect
        layer = layer.resize((max(1, round(base.width * dw / pose_width)), max(1, round(base.height * dh / pose_height))), Image.Resampling.LANCZOS)
        px = sx + round(base.width * dx / pose_width)
        py = sy + round(base.height * dy / pose_height)
        canvas.paste(layer, (px, py), layer)


def _crop_sheet(pack: Path, entry: dict, rect: list[int]) -> Image.Image:
    with Image.open(pack / entry["path"]) as image:
        x, y, width, height = rect
        return image.convert("RGBA").crop((x, y, x + width, y + height))


def pose_supported(manifest: dict, pose: str) -> bool:
    if manifest.get("format_version") != 2:
        return pose in POSES | {"point_right", "point_viewer"}
    if pose.startswith("point_"):
        group, name = "pointing", pose.removeprefix("point_")
    elif pose.startswith("emotion_"):
        group, name = "emotion", pose.removeprefix("emotion_")
    else:
        group, name = "talking", pose
    return name in manifest["sheets"]["poses"][group]["frames"]


def validate_direction_cues(
    scene: dict,
    scene_number: int,
    duration: float,
    manifest: dict,
    *,
    frame_rates: tuple[int, ...] = (20,),
    scene_start: float = 0.0,
    render_duration: float | None = None,
    scene_ends: tuple[float, ...] | None = None,
) -> None:
    """Validate scene-relative direction cues against time bounds and the selected pack."""
    cues = scene.get("direction_cues", [])
    if not isinstance(cues, list):
        raise ProjectError(f"scene {scene_number} direction_cues must be an array")
    previous_end = -1.0
    allowed_fields = {"target", "start", "end", "pose", "gaze"}
    gaze_names = FORMAT_V2["eyes"]["talking"] - {"closed"}
    for cue_index, cue in enumerate(cues, start=1):
        prefix = f"scene {scene_number} direction cue {cue_index}"
        if not isinstance(cue, dict):
            raise ProjectError(f"{prefix} must be an object")
        extra = sorted(set(cue) - allowed_fields)
        if extra:
            raise ProjectError(f"{prefix} has unknown fields: {', '.join(extra)}")
        target = cue.get("target")
        if not isinstance(target, str) or not target.strip():
            raise ProjectError(f"{prefix} needs a target")
        try:
            start, end = cue["start"], cue["end"]
        except KeyError as exc:
            raise ProjectError(f"{prefix} needs start and end") from exc
        if (isinstance(start, bool) or not isinstance(start, (int, float)) or not math.isfinite(start)
                or isinstance(end, bool) or not isinstance(end, (int, float)) or not math.isfinite(end)
                or start < 0 or end <= start or end > duration + 1e-6):
            raise ProjectError(f"{prefix} start and end must be ordered scene-relative times within the scene")
        if start < previous_end - 1e-9:
            raise ProjectError(f"{prefix} overlaps or is out of order")
        output_duration = render_duration if render_duration is not None else scene_start + duration
        ownership_ends = scene_ends or (scene_start + duration,)
        cue_start, cue_end = scene_start + float(start), scene_start + float(end)
        for fps in frame_rates:
            first_frame = max(0, math.ceil((cue_start - 1e-9) * fps))
            has_owned_sample = False
            for frame in range(first_frame, emitted_frame_count(output_duration, fps)):
                sample_time = emitted_frame_time(frame, output_duration, fps)
                if sample_time >= cue_end - 1e-9:
                    break
                if (scene_index_at_time(ownership_ends, sample_time) == scene_number - 1
                        and direction_cue_is_active(cue, sample_time - scene_start)):
                    has_owned_sample = True
                    break
            if not has_owned_sample:
                raise ProjectError(f"{prefix} has no frame in the emitted output at {fps} fps")
        previous_end = float(end)
        pose = cue.get("pose")
        gaze = cue.get("gaze")
        if pose is None and gaze is None:
            raise ProjectError(f"{prefix} needs a body pose or gaze override")
        if pose is not None and (not isinstance(pose, str) or not pose_supported(manifest, pose)):
            raise ProjectError(f"{prefix} has an unsupported body pose: {pose}")
        if gaze is not None:
            if manifest.get("format_version") != 2:
                raise ProjectError(f"{prefix} gaze overrides require a version 2 avatar pack")
            if not isinstance(gaze, str) or gaze not in gaze_names | {"viewer"}:
                raise ProjectError(f"{prefix} has an unsupported gaze direction: {gaze}")


def preview_avatar(root: Path, output: Path) -> Path:
    project = read_json(studio_file(root, "project.json"))
    return _preview_sheet(root, project, output)


def preview_pack(pack: Path, output: Path) -> Path:
    pack = pack.resolve()
    validate_pack(pack.parent, pack.name, draft=True)
    return _preview_sheet(pack.parent, {"avatar_pack": pack.name, "avatar_preview_draft": True, "colors": {}}, output)


def _preview_sheet(root: Path, project: dict, output: Path) -> Path:
    if output.exists():
        raise ProjectError(f"preview already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = validate_pack(root, project["avatar_pack"], draft=bool(project.get("avatar_preview_draft"))) if project.get("avatar_pack") else {}
    if manifest.get("format_version") == 2:
        rows = [(name, state, 1.0) for name in sorted(FORMAT_V2["poses"]["talking"]) for state in sorted(FORMAT_V2["mouth"]["talking"])]
        rows += [(f"point_{name}", "rest", 1.0) for name in sorted(FORMAT_V2["poses"]["pointing"])]
        rows += [(f"emotion_{name}", "rest", 1.0) for name in sorted(FORMAT_V2["poses"]["emotion"])]
        rows.append(("idle", "rest", .05))
        cell_w, cell_h, columns = 260, 340, 5
        sheet = Image.new("RGB", (cell_w * columns, cell_h * math.ceil(len(rows) / columns)), "#F6F8FC")
        draw = ImageDraw.Draw(sheet)
        for index, (pose, mouth, time) in enumerate(rows):
            x, y = index % columns * cell_w, index // columns * cell_h
            draw.rounded_rectangle((x + 8, y + 8, x + cell_w - 8, y + cell_h - 8), radius=16, fill="white")
            draw_avatar(sheet, root, project, pose, mouth, time, (x + 32, y + 18, cell_w - 64, cell_h - 68))
            draw.text((x + 18, y + cell_h - 36), f"{pose} / {mouth}", fill="#172236")
        sheet.save(output)
        return output
    poses = ["idle", "present", "point", "celebrate"]
    mouths = ["rest", "closed", "small", "open", "wide"]
    blink_column = any(manifest.get("blinks", {}).get(pose) for pose in poses)
    columns = ([ ("blink", "rest", .05) ] if blink_column else []) + [(mouth, mouth, 1.0) for mouth in mouths]
    cell_w, cell_h = 260, 340
    sheet = Image.new("RGB", (cell_w * len(columns), cell_h * len(poses)), "#F6F8FC")
    draw = ImageDraw.Draw(sheet)
    for row, pose in enumerate(poses):
        for col, (label, mouth, time) in enumerate(columns):
            x, y = col * cell_w, row * cell_h
            draw.rounded_rectangle((x + 8, y + 8, x + cell_w - 8, y + cell_h - 8), radius=16, fill="white")
            draw_avatar(sheet, root, project, pose, mouth, time, (x + 32, y + 18, cell_w - 64, cell_h - 68))
            draw.text((x + 18, y + cell_h - 36), f"{pose} / {label}", fill="#172236")
    sheet.save(output)
    return output
