"""Optional, rights-tracked background music for Studio projects."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from .common import ProjectError, project_file, read_json, studio_data, write_json

_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
_CATALOG_FIELDS = {
    "file", "purpose_tags", "title", "source", "source_url", "license_or_plan",
    "usage_limits", "attribution",
}


def search_catalog(catalog_path: Path, purpose: str | None = None) -> list[dict]:
    """Find local music catalog entries by purpose and report whether their file is available."""
    catalog_path = catalog_path.expanduser()
    if catalog_path.is_symlink():
        raise ProjectError("music catalog must not be a symlink")
    catalog_path = catalog_path.resolve()
    if not catalog_path.is_file():
        raise ProjectError(f"music catalog not found: {catalog_path}")
    document = read_json(catalog_path)
    if not isinstance(document, dict) or document.get("format_version") != 1:
        raise ProjectError("music catalog needs format_version 1")
    tracks = document.get("tracks")
    if not isinstance(tracks, dict):
        raise ProjectError("music catalog needs a tracks object keyed by track ID")
    query = purpose.strip().casefold() if isinstance(purpose, str) else ""
    results = []
    for track_id, entry in sorted(tracks.items()):
        if not isinstance(track_id, str) or not track_id.strip() or not isinstance(entry, dict):
            raise ProjectError("music catalog track IDs must map to objects")
        unknown = sorted(set(entry) - _CATALOG_FIELDS)
        if unknown:
            raise ProjectError(f"music catalog track {track_id} has unknown fields: {', '.join(unknown)}")
        tags = entry.get("purpose_tags")
        if not isinstance(tags, list) or not tags or any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            raise ProjectError(f"music catalog track {track_id} needs nonempty purpose_tags")
        if query and not any(query in tag.casefold() for tag in tags):
            continue
        for field in ("file", "source", "license_or_plan", "usage_limits"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ProjectError(f"music catalog track {track_id} needs {field}")
        for field in ("title", "attribution", "source_url"):
            value = entry.get(field)
            if value is not None and not isinstance(value, str):
                raise ProjectError(f"music catalog track {track_id} {field} must be a string")
        title = (entry.get("title") or "").strip()
        attribution = (entry.get("attribution") or "").strip()
        source_url = (entry.get("source_url") or "").strip()
        if source_url and not source_url.startswith("https://"):
            raise ProjectError(f"music catalog track {track_id} source_url must use https")
        audio_path = Path(entry["file"]).expanduser()
        if not audio_path.is_absolute():
            audio_path = catalog_path.parent / audio_path
        audio_path = audio_path.resolve()
        if audio_path.suffix.lower() not in _AUDIO_EXTENSIONS:
            raise ProjectError(f"music catalog track {track_id} file must be MP3, WAV, M4A, FLAC, or OGG")
        results.append({
            "id": track_id,
            "purpose_tags": tags,
            "file": str(audio_path),
            "available": audio_path.is_file(),
            "title": title or audio_path.stem,
            "source": entry["source"],
            "source_url": source_url or None,
            "license_or_plan": entry["license_or_plan"],
            "usage_limits": entry["usage_limits"],
            "attribution": attribution or None,
        })
    return results


def attach_music(
    project_root: Path,
    source: Path,
    *,
    source_name: str,
    license_or_plan: str,
    usage_limits: str,
    intended_use: str,
    source_url: str | None = None,
    attribution: str | None = None,
    title: str | None = None,
    rights_reviewed: bool = False,
) -> tuple[str, dict]:
    """Copy one music bed into a project and record its provenance and rights."""
    root = project_root.resolve()
    data = studio_data(root)
    project_path = data / "project.json"
    if project_path.is_symlink():
        raise ProjectError("project metadata must not be a symlink")
    project = read_json(project_path)
    if not isinstance(project, dict):
        raise ProjectError("project metadata must be an object")
    if project.get("music"):
        raise ProjectError("project already has background music; remove it from project.json before replacing it")

    source = source.expanduser().resolve()
    if not source.is_file():
        raise ProjectError(f"music file not found: {source}")
    if source.suffix.lower() not in _AUDIO_EXTENSIONS:
        raise ProjectError("music file must be MP3, WAV, M4A, FLAC, or OGG")
    for label, value in (("source", source_name), ("license or plan", license_or_plan), ("usage limits", usage_limits), ("intended use", intended_use)):
        if not isinstance(value, str) or not value.strip():
            raise ProjectError(f"music {label} is required")
    if source_url and not source_url.startswith("https://"):
        raise ProjectError("music source URL must use https")

    relative = Path("assets") / "music" / source.name
    assets_dir = root / "assets"
    music_dir = assets_dir / "music"
    for directory in (assets_dir, music_dir):
        if directory.is_symlink():
            raise ProjectError("music asset directories must not be symlinks")
        directory.mkdir(exist_ok=True)
        if directory.is_symlink() or not directory.is_dir():
            raise ProjectError("music asset directories must be real directories")
    target = project_file(root, relative.as_posix())
    if source == target or source.is_relative_to(music_dir.resolve()):
        raise ProjectError("music source must be outside the project's music directory")
    if target.exists() or target.is_symlink():
        raise ProjectError(f"music file already exists in project: {target}")
    fd, staged_name = tempfile.mkstemp(prefix=".project-music-", dir=project_path.parent)
    os.close(fd)
    staged_project = Path(staged_name)
    created = False
    try:
        with source.open("rb") as input_file, target.open("xb") as output_file:
            created = True
            shutil.copyfileobj(input_file, output_file)
        metadata = {
            "title": (title or source.stem).strip(),
            "source": source_name.strip(),
            "source_url": source_url,
            "license_or_plan": license_or_plan.strip(),
            "usage_limits": usage_limits.strip(),
            "intended_use": intended_use.strip(),
            "attribution": attribution.strip() if attribution and attribution.strip() else None,
            "rights_review": "user_confirmed" if rights_reviewed else "pending",
        }
        project["music"] = relative.as_posix()
        project["music_metadata"] = metadata
        write_json(staged_project, project)
        os.replace(staged_project, project_path)
    except Exception:
        if created:
            target.unlink(missing_ok=True)
        staged_project.unlink(missing_ok=True)
        raise
    return relative.as_posix(), metadata
