"""Observed UTF-8 CSV localization packages; preserve identifiers and raw fields."""
import base64
import csv
import hashlib
import io
import re

WIDTHS = {4: 10, 6: 4, 7: 5}
GUID = re.compile(r'[0-9A-Fa-f]{32}\Z')
INTEGER = re.compile(r'-?[0-9]+\Z')


def parse(raw):
    if len(raw) > 16 * 1024**2:
        raise ValueError('localization package exceeds size limit')
    rows = [row for row in csv.reader(io.StringIO(raw.decode('utf-8'), newline=''), strict=True) if row]
    if len(rows) < 2:
        raise ValueError('missing localization headers')
    try:
        kind, count = int(rows[0][0]), int(rows[1][0])
    except (ValueError, IndexError) as exc:
        raise ValueError('invalid localization headers') from exc
    width = WIDTHS.get(kind)
    if width is None or any(len(row) != width for row in rows) or any(rows[0][1:]) or any(rows[1][1:]):
        raise ValueError('unsupported localization layout')
    if count != len(rows)-2:
        raise ValueError('localization record count mismatch')
    records = []
    seen = set()
    for index, row in enumerate(rows[2:]):
        guid_index = 1 if kind == 4 else 0
        guid = row[guid_index]
        numbers = row[:1]+row[2:8] if kind == 4 else row[1:-1]
        if not GUID.fullmatch(guid) or any(not INTEGER.fullmatch(v) for v in numbers):
            raise ValueError(f'invalid localization record {index}')
        if guid.casefold() in seen:
            raise ValueError(f'duplicate localization GUID at record {index}')
        seen.add(guid.casefold())
        # Numeric fields stay as exact strings: some IDs exceed JS integer precision.
        record = {'index': index, 'guid': guid, 'fields': row}
        if kind == 4:
            record.update(character_id=row[0], name=row[8], short_name=row[9])
        else:
            record['text'] = row[-1]
        records.append(record)
    return {'kind': kind, 'count': count, 'header_rows': rows[:2], 'records': records}


def capture(raw):
    raw = bytes(raw)
    doc = {'schema': 'snowdrop.locpack.source/1', 'size': len(raw),
           'sha256': hashlib.sha256(raw).hexdigest(), 'raw_base64': base64.b64encode(raw).decode('ascii')}
    try:
        doc.update(parse(raw), status='decoded')
    except (ValueError, csv.Error) as exc:
        doc.update(status='raw_only', diagnostic=str(exc))
    return doc
