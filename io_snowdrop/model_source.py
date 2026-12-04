"""Selected-LOD source snapshot, independent of Blender presentation."""
import base64
import hashlib
from dataclasses import asdict


def _span(data, offset, size):
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError('source span outside file')
    return {'offset': offset, 'size': size,
            'base64': base64.b64encode(data[offset:offset+size]).decode('ascii')}


def _descriptors(attrs):
    return [{'semantic': sem, 'channel': channel, 'format': fmt,
             'stream': stream, 'offset': offset, 'encoding': st.format}
            for (sem, channel), (fmt, stream, offset, st) in attrs.items()]


def _ranges(header, lod):
    p, q = header['lods'][lod]
    result = [('primary', p[6], p[7])]
    if header['gpu']:
        result.extend((('gpu_uv_adjacency', q[1], q[2]),
                       ('gpu_deformation', q[4], q[5])))
    elif q is not None:
        result.append(('meshlets', q[-2], q[-1]))
    return result


def snapshot(data, bones, auxiliary, headers, plan, meshes, *, lod, lod_mode):
    """Retain file-local records before assembly, coordinate changes or rig conversion.

    Unselected LOD payloads are deliberately not copied or decoded. Their header
    offsets/counts remain present, as do exact pregeometry and selected spans.
    """
    if len(headers) != len(plan) or len(meshes) != sum(j is not None for j in plan):
        raise ValueError('source section selection mismatch')
    header_end = min(offset for h in headers for j in range(len(h['lods']))
                     for _, offset, _ in _ranges(h, j))
    sections = []
    selected = iter(meshes)
    for index, (h, j) in enumerate(zip(headers, plan)):
        fields = {k: v for k, v in h.items() if k not in ('attrs', 'source')}
        row = {'section_index': index, 'header': fields,
               'primary_descriptors': _descriptors(h['attrs']),
               'deformation_descriptors': _descriptors(h['source']),
               'physical_lod': j, 'status': 'unmapped' if j is None else 'decoded'}
        if j is not None:
            mesh = next(selected)
            if mesh.name != h['name'] or mesh.metadata['lod'] != j:
                raise ValueError('source mesh identity mismatch')
            row['mesh'] = asdict(mesh)
            row['stored_spans'] = [dict(role=role, **_span(data, offset, size))
                                   for role, offset, size in _ranges(h, j)]
        sections.append(row)
    return {'schema': 'snowdrop.mmb.source/1', 'version': data[3],
            'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'requested_lod': lod, 'lod_mode': lod_mode,
            'payload_scope': 'selected_lod_only',
            'pregeometry': _span(data, 0, header_end),
            'bones': [asdict(b) for b in bones],
            'auxiliary_base64': base64.b64encode(auxiliary).decode('ascii'),
            'sections': sections}
