"""Optional, rights-tracked background music for Studio projects."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from .common import ProjectError, project_file, read_json, studio_data, write_json

_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}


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
