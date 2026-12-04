"""Additional observed MMB primary encodings; independent of Blender."""
import math
import struct
from .mmb24 import require


def layout_word(reader, *, skinned, gpu):
    # Static primary layouts store a u16 here, not the skinned u32.
    require(skinned or not gpu, 'unskinned GPU layout not established')
    return reader.one('I' if skinned else 'H')


def has_meshlets(flag, word, *, skinned):
    # Barbara realtime hair has flag 0, but the same skinned layout kind 2.
    return (flag in (0,4) and word >> 16 == 2) if skinned else (flag in (0,4) and word == 2)


def index_width(mode, gpu):
    require(mode in (0, 1), f'unsupported index format {mode}')
    require(not gpu or mode == 0, '32-bit GPU adjacency layout not established')
    return 2 if mode == 0 else 4


def read_indices(data, offset, count, vertices, width):
    require(width in (2, 4) and vertices > 0 and count > 0 and count % 3 == 0,
            'invalid index dimensions')
    require(0 <= offset <= len(data) and count <= (len(data)-offset)//width,
            'index range outside file')
    indices = struct.unpack_from(f'<{count}{"H" if width == 2 else "I"}', data, offset)
    require(max(indices) < vertices, 'triangle index out of range')
    return indices


def uv_value(fmt, raw, scale):
    if fmt == 19:
        require(math.isfinite(scale) and scale > 0, 'invalid quantized UV scale')
        return tuple(v/scale for v in raw)
    require(fmt == 8 and math.isfinite(scale) and scale == 0 and all(map(math.isfinite, raw)),
            'unsupported float UV encoding')
    return tuple(raw)


def color_words(reader):
    """Counted u32 words; interpretation as default colors is unproven."""
    count=reader.one('B')
    require(count<=4,'unsupported vertex color word count')
    return reader.read(f'{count}I')


def float_geometry(position, normal, tangent):
    """Observed static float3 position/normal and float4 tangent."""
    require(len(position)==3 and len(normal)==3 and len(tangent)==4 and
            all(map(math.isfinite,position+normal+tangent)) and abs(tangent[3])==1,
            'invalid float geometry')
    return position,normal,tangent
