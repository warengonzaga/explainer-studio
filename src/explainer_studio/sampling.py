"""Shared frame sampling and scene ownership for avatar states."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence


def emitted_frame_count(duration: float, fps: int) -> int:
    return math.ceil(duration * fps)


def emitted_frame_time(frame: int, duration: float, fps: int) -> float:
    return min(duration - 1e-6, frame / fps)


def scene_index_at_time(scene_ends: Sequence[float], sample_time: float) -> int:
    return min(len(scene_ends) - 1, bisect_right(scene_ends, sample_time))


def direction_cue_is_active(cue: dict, relative_time: float) -> bool:
    return relative_time + 1e-9 >= cue["start"] and relative_time < cue["end"] - 1e-9
