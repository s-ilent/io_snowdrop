"""Lossless source data and explicit Blender presentation conventions."""
from pathlib import Path
from .mmb24 import require
from .coordinates import axis_matrix, axis_determinant


def blender_uv(uv):
    """Convert source top-down texture coordinates to Blender UV space."""
    return [(u, 1.0-v) for u,v in uv]


def blender_tangent(tangent, raw_axes=False):
    """Transform direction; V flip and spatial reflection each invert handedness."""
    x,y,z,w=tangent
    xyz=tuple(sum(a*b for a,b in zip(row,(x,y,z))) for row in axis_matrix(raw_axes))
    return (*xyz,-axis_determinant(raw_axes)*w)


def blender_triangles(triangles, raw_axes=False):
    """Reverse winding under reflection to preserve transformed face normals."""
    return triangles if raw_axes else [(a,c,b) for a,b,c in triangles]


def bone_categories(bones, profile=None):
    """Presentation categories only; never modify source skeleton data."""
    from .preview_profile import load_profile, categories
    return categories(bones,load_profile() if profile is None else profile)


def alternate_sections(sections, profile=None):
    """Compatibility wrapper for declarative preview visibility rules."""
    from .preview_profile import load_profile, alternate_labels
    return set(alternate_labels(sections,load_profile() if profile is None else profile))


class TextureLookup:
    """Resolve exact relative names first, then unique basename; never escape root."""
    def __init__(self, root):
        self.root=Path(root).resolve()
        self.index=None

    def _matches(self, candidate):
        if candidate.is_file():
            return [candidate]
        if self.index is None:
            self.index={}
            for p in self.root.rglob('*'):
                if p.is_file() and p.resolve().is_relative_to(self.root):
                    self.index.setdefault(p.name,[]).append(p.resolve())
        exact=self.index.get(candidate.name,[])
        if exact:return exact
        return [p for name,paths in self.index.items() if name.casefold()==candidate.name.casefold() for p in paths]

    def resolve(self, filename):
        require(isinstance(filename,str) and bool(filename),'invalid texture filename')
        candidate=(self.root/filename).resolve()
        require(candidate.is_relative_to(self.root),'material path outside texture root')
        matches=self._matches(candidate)
        if not matches and candidate.suffix.lower()=='.dds':
            converted=candidate.with_suffix('.png').resolve()
            require(converted.is_relative_to(self.root),'material path outside texture root')
            matches=self._matches(converted)
        return matches[0] if len(matches)==1 else None
