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
    def __init__(self, root, *, strict_resource_paths=False):
        self.root=Path(root).resolve()
        self.index=None
        self.strict_resource_paths=strict_resource_paths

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

    def _casefold_path(self, candidate):
        # Resolve original resource spelling across case-sensitive hosts.
        current=self.root
        for part in candidate.relative_to(self.root).parts:
            if not current.is_dir():return None
            matches=[p for p in current.iterdir() if p.name.casefold()==part.casefold()]
            if len(matches)!=1:return None
            current=matches[0]
            if not current.resolve().is_relative_to(self.root):return None
        return current.resolve() if current.is_file() else None

    def resolve(self, filename):
        require(isinstance(filename,str) and bool(filename),'invalid texture filename')
        candidate=(self.root/filename).resolve()
        require(candidate.is_relative_to(self.root),'material path outside texture root')
        if candidate.is_file():return candidate
        converted=candidate.with_suffix('.png').resolve() if candidate.suffix.lower()=='.dds' else None
        if converted is not None:
            require(converted.is_relative_to(self.root),'material path outside texture root')
            if converted.is_file():return converted
        for path in (candidate,converted):
            if path is not None:
                folded=self._casefold_path(path)
                if folded is not None:return folded
        if self.strict_resource_paths and '/' in filename:return None
        matches=self._matches(candidate)
        if not matches and converted is not None:matches=self._matches(converted)
        return matches[0] if len(matches)==1 else None
