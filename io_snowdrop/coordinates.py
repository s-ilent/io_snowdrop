"""Source-to-Blender basis; source data and names are never changed."""


def axis_matrix(raw_axes=False, legacy_axes=False):
    """Y-up/Z-forward left-handed source -> Z-up/-Y-forward Blender."""
    if raw_axes:
        return ((1,0,0),(0,1,0),(0,0,1))
    return ((1 if legacy_axes else -1,0,0),(0,0,-1),(0,1,0))


def axis_determinant(raw_axes=False, legacy_axes=False):
    return 1 if raw_axes or legacy_axes else -1


def axis_convention(raw_axes=False, legacy_axes=False):
    return 'raw' if raw_axes else 'legacy_rotation' if legacy_axes else 'reflected_x_v1'


def rig_uses_legacy_axes(rig):
    """Old saved rigs have only source_raw_axes; keep their Action compatibility."""
    raw = bool(rig['source_raw_axes'])
    marker = rig.get('source_axis_convention')
    if marker is None:
        return not raw
    if marker == axis_convention(raw):
        return False
    if not raw and marker == 'legacy_rotation':
        return True
    raise ValueError('Unknown or inconsistent Snowdrop axis convention; reimport the rig')
