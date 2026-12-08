"""Lossless ANIM source archive with optional typed interpretation, no bpy."""
import base64
import hashlib
from .mmb24 import FormatError
from .anim_container import parse
from .acl5 import open_clip


def _b64(raw):
    return base64.b64encode(bytes(raw)).decode('ascii')


def capture(raw):
    """Archive even unsupported files. No skeleton binding or sample baking.

    The raw file is authoritative; decoded ACL records retain compressed tracks,
    not every expanded sample. Unsupported and malformed are not distinguished
    by the existing strict readers, so report their exact diagnostic.
    """
    raw = bytes(raw)
    row = {'schema': 'snowdrop.anim.source/1', 'size': len(raw),
           'sha256': hashlib.sha256(raw).hexdigest(), 'raw_base64': _b64(raw),
           'status': 'raw_only'}
    try:
        clip = parse(raw)
    except FormatError as exc:
        row['diagnostic'] = str(exc)
        return row
    row['status'] = 'envelope_decoded'
    row['envelope'] = {'version': clip.version, 'rate': clip.rate,
                       'duration': clip.duration, 'frames': clip.frames,
                       'allocation_hint': clip.allocation_hint, 'opaque': clip.opaque,
                       'channel_codecs': list(clip.codecs),
                       'bones': [{'index': i, 'name': name, 'parent': clip.parents[i],
                                  'type': clip.types[i], 'translation_selector': clip.indices[0][i],
                                  'rotation_selector': clip.indices[1][i],
                                  'scale_selector': clip.indices[2][i]}
                                 for i, name in enumerate(clip.names)],
                       'acl_size': len(clip.acl), 'part_suffix_base64': _b64(clip.suffix)}
    if clip.raw_banks:
        row['raw_banks'] = {'header_counts': list(clip.raw_counts),
                            'channels': ['translation','rotation','scale'],
                            'animated_order': 'frame_major',
                            'constant_base64': [_b64(b) for b in clip.raw_banks[0]],
                            'animated_base64': [_b64(b) for b in clip.raw_banks[1]]}
        row['status'] = 'raw_banks_decoded'
        return row
    if clip.codecs==(3,6,3):
        row['compressed_tracks']={'version':10,'payload_base64':_b64(clip.acl)}
    try:
        acl = open_clip(clip)
    except FormatError as exc:
        row['diagnostic'] = str(exc)
        return row
    if clip.codecs==(3,6,3):
        row['acl'] = {'version':10,'bones':acl.bones,'frames':acl.frames,'rate':acl.rate,
                      'flags':acl.flags,
                      'tracks':[{'index':i,'bone_index':i//3,
                                 'channel':('rotation','translation','scale')[i%3],
                                 'state':('default','constant','varying')[state],
                                 **({'clip_range':acl.clip_ranges[i]} if state==2 else {'stored_vector':acl.values[i]})}
                                for i,state in enumerate(acl.states)],
                      'segments':[{'start':a,'end_exclusive':b,'pose_bits':bits,
                                   'tracks':[{'index':i,'bits_per_component':k,'segment_range_or_constant':r} for i,k,r in tracks],
                                   'payload_base64':_b64(payload)} for a,b,bits,payload,tracks in acl.segments]}
        row['status']='acl_decoded'
        return row
    ranges = iter(acl.ranges)
    tracks = []
    for i, (state, value) in enumerate(zip(acl.states, acl.values)):
        track = {'index': i, 'bone_index': i//3, 'channel': ('rotation', 'translation', 'scale')[i%3],
                 'state': ('default', 'constant', 'varying')[state]}
        if state == 2:
            track['clip_range'] = next(ranges)
        else:
            track['stored_vector'] = value
        tracks.append(track)
    row['acl'] = {'version': 5, 'bones': acl.bones, 'frames': acl.frames,
                  'rate': acl.rate, 'segment_range_mode': acl.segment_range,
                  'tracks': tracks,
                  'segments': [{'start': a, 'end_exclusive': b, 'pose_bits': bits,
                                'bit_rate_codes': list(rates), 'range_bytes_base64': _b64(seg),
                                'payload_base64': _b64(payload)}
                               for a, b, bits, payload, rates, seg in acl.segments]}
    row['status'] = 'acl_decoded'
    return row
