"""Compact JSON laid out in short lines so Blender Text writes and stores it linearly."""
import json


def json_text(obj, width=1000):
    """Serialise to valid JSON with newlines between tokens every ~width characters.

    Blender's Text.write is quadratic in line length and its line storage has a
    per-line cost, so neither one huge line nor one line per token is acceptable.
    """
    encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    parts = []
    size = 0
    for chunk in encoder.iterencode(obj):
        parts.append(chunk)
        size += len(chunk)
        if size >= width:
            parts.append('\n')
            size = 0
    return ''.join(parts)
