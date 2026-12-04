"""Lossless source data and explicit Blender presentation conventions."""
from pathlib import Path
from .mmb24 import require


def blender_uv(uv):
    """Convert source top-down texture coordinates to Blender UV space."""
    return [(u, 1.0-v) for u,v in uv]


def blender_tangent(tangent, raw_axes=False):
    """Source tangent direction in Blender axes; V flip reverses bitangent sign."""
    x,y,z,w=tangent
    return (x,y,z,-w) if raw_axes else (x,-z,y,-w)


def bone_categories(bones):
    """Group Rayman-style bones by explicit source names and ancestry.

    Unknown rigs stay in Body; no hierarchy or rest transform is changed.
    """
    result=[]
    for b in bones:
        n=b.name.lower()
        parent=result[b.parent] if b.parent>=0 else ''
        if n.endswith('_corrective'):
            group='Correctives'
        elif n in ('marker','def_msh_visibility','def_vfx_0') or n.startswith(('ref_attachment','def_facepanel','def_carry')):
            group='Technical'
        elif 'hair' in n or 'helico' in n or '_wing_' in n or parent=='Hair':
            group='Hair'
        elif any(k in n for k in ('_thumb_','_index','_middle','_pinky','_ring')) or parent=='Fingers':
            group='Fingers'
        elif n=='def_head' or n.startswith('def_head_squash'):
            group='Body'
        elif n.startswith('def_headsquash') or 'brow' in n or parent=='Face':
            group='Face'
        else:
            group='Body'
        result.append(group)
    return result


def alternate_sections(sections):
    """Hide only known Rayman helicopter alternatives when regular hair exists."""
    rayman=[s for s in sections if 'chr_rayman_01_' in s.path.stem.lower()]
    if not any(s.mesh.name=='msh_hair' for s in rayman):
        return set()
    return {id(s) for s in rayman if s.mesh.name in ('msh_helico','msh_hair_helico')}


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
