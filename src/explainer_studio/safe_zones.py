"""Project-scoped normalized content bounds and protected screen regions."""

from __future__ import annotations

import math
import re

from .common import ProjectError


_KEY = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_BOX_KEYS = ("x", "y", "width", "height")


def preset_name(width: int, height: int) -> str:
    if width > 0 and height > 0 and abs((width / height) - (9 / 16)) / (9 / 16) <= 0.02:
        return "vertical-social"
    if height > width:
        return "title-safe"
    return "full"


def builtin_profile(name: str) -> dict:
    profiles = {
        "vertical-social": {
            "version": 1, "name": "vertical-social",
            "bounds": {"x": 0.093, "y": 0.13, "width": 0.727, "height": 0.641},
            "protected": [],
        },
        "title-safe": {
            "version": 1, "name": "title-safe",
            "bounds": {"x": 0.1, "y": 0.1, "width": 0.8, "height": 0.8},
            "protected": [],
        },
        "full": {
            "version": 1, "name": "full",
            "bounds": {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0},
            "protected": [],
        },
    }
    try:
        return profiles[name].copy()
    except KeyError as exc:
        raise ProjectError(f"unknown safe-zone profile: {name}; choose vertical-social, title-safe, or full") from exc


def project_profile(project: dict, width: int | None = None, height: int | None = None) -> dict:
    width = width if width is not None else project.get("width")
    height = height if height is not None else project.get("height")
    if type(width) is not int or type(height) is not int or width < 1 or height < 1:
        raise ProjectError("safe-zone profile needs positive project dimensions")
    explicit = project.get("safe_zone_profile")
    if explicit is None:
        return builtin_profile(preset_name(width, height))
    return validate_profile(explicit)


def validate_profile(profile: object) -> dict:
    if not isinstance(profile, dict) or profile.get("version") != 1:
        raise ProjectError("safe-zone profile must be a version 1 object")
    name = profile.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ProjectError("safe-zone profile needs a nonempty name")
    bounds = _validate_box(profile.get("bounds"), "content bounds")
    protected = profile.get("protected", [])
    if not isinstance(protected, list):
        raise ProjectError("safe-zone profile protected regions must be an array")
    regions = []
    seen = set()
    for index, region in enumerate(protected, start=1):
        if not isinstance(region, dict):
            raise ProjectError(f"protected region {index} must be an object")
        region_id = region.get("id")
        if not isinstance(region_id, str) or not _KEY.fullmatch(region_id):
            raise ProjectError(f"protected region {index} needs a lowercase kebab-case id")
        if region_id in seen:
            raise ProjectError(f"duplicate protected region id: {region_id}")
        seen.add(region_id)
        regions.append({"id": region_id, **_validate_box(region, f"protected region {region_id}")})
    return {"version": 1, "name": name.strip(), "bounds": bounds, "protected": regions}


def _validate_box(value: object, label: str) -> dict:
    if not isinstance(value, dict):
        raise ProjectError(f"{label} must contain x, y, width, and height")
    box = {}
    for key in _BOX_KEYS:
        number = value.get(key)
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ProjectError(f"{label} {key} must be a finite number from 0 to 1")
        if number < 0 or number > 1:
            raise ProjectError(f"{label} {key} must be a finite number from 0 to 1")
        box[key] = float(number)
    if box["width"] <= 0 or box["height"] <= 0 or box["x"] + box["width"] > 1 or box["y"] + box["height"] > 1:
        raise ProjectError(f"{label} must be a nonempty rectangle inside the frame")
    return box


def box_violations(box: dict, profile: dict) -> list[str]:
    bounds = profile["bounds"]
    tolerance = 1e-6
    violations = []
    if (box["x"] < bounds["x"] - tolerance or box["y"] < bounds["y"] - tolerance
            or box["x"] + box["width"] > bounds["x"] + bounds["width"] + tolerance
            or box["y"] + box["height"] > bounds["y"] + bounds["height"] + tolerance):
        violations.append("content-bounds")
    for region in profile["protected"]:
        if (box["x"] < region["x"] + region["width"]
                and region["x"] < box["x"] + box["width"]
                and box["y"] < region["y"] + region["height"]
                and region["y"] < box["y"] + box["height"]):
            violations.append(region["id"])
    return violations


def ensure_inside_profile(project: dict, box: dict, label: str, width: int, height: int) -> None:
    profile = project_profile(project, width, height)
    violations = box_violations(box, profile)
    if violations:
        regions = ", ".join(violations)
        raise ProjectError(f"{label} crosses safe-zone profile '{profile['name']}' ({regions})")
