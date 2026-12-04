"""Observed SANI v2 channel storage. No axis, root-motion or rig conversion."""
import base64
import hashlib
import math
import struct
from .mmb24 import FormatError, require


def parse(raw):
    raw = bytes(raw)
    require(len(raw) >= 21 and raw[:4] == b'SANI', 'expected SANI header')
    version, rate, duration, frames = struct.unpack_from('<IffI', raw, 4)
    require(version == 2 and 0 < frames <= 1000000 and math.isfinite(rate)
            and rate > 0 and math.isfinite(duration) and duration >= 0,
            'unsupported SANI dimensions/version')
    end = raw.find(b'\0', 20, min(len(raw), 20+16384))
    require(end > 20, 'invalid SANI source path')
    try:
        source = raw[20:end].decode('utf-8')
    except UnicodeDecodeError as exc:
        raise FormatError('invalid SANI path encoding') from exc
    at = end+1
    require(raw[at:at+4] == b'MARK' and at+8 <= len(raw), 'missing SANI MARK')
    mask = struct.unpack_from('<I', raw, at+4)[0]
    require(mask in (0, 1, 2, 3), 'unsupported SANI channel mask')
    at += 8
    channels = []
    for tag, width, bit in ((b'TRAN',3,1),(b'ROTA',4,2),(b'SCAL',3,4)):
        require(raw[at:at+4] == tag, 'missing SANI '+tag.decode('ascii'))
        at += 4
        count = frames if mask & bit else 1
        size = 4*width*count
        require(size <= len(raw)-at, 'truncated SANI channel')
        values = list(struct.iter_unpack('<'+'f'*width,raw[at:at+size]))
        require(all(math.isfinite(v) for row in values for v in row), 'nonfinite SANI channel')
        channels.append({'tag':tag.decode('ascii'),'offset':at,'size':size,'storage':'sampled' if mask&bit else 'constant','values':values})
        at += size
    require(at == len(raw), 'trailing SANI bytes')
    return {'version':version,'rate':rate,'duration':duration,'frames':frames,'source_fbx_path':source,'channel_mask':mask,'channels':channels}


def capture(raw):
    raw = bytes(raw)
    row = {'schema':'snowdrop.sani.source/1','size':len(raw),'sha256':hashlib.sha256(raw).hexdigest(), 'raw_base64':base64.b64encode(raw).decode('ascii'),'status':'raw_only'}
    try:
        row['sani'] = parse(raw)
    except FormatError as exc:
        row['diagnostic'] = str(exc)
        return row
    row['status'] = 'decoded'
    return row
