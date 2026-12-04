"""Conservative, Blender-independent character assembly."""
from dataclasses import dataclass
from .mmb24 import Mesh

FIELDS=('positions','triangles','normals','tangents','uv_layers','colors','extra_colors','weights','palette','morphs')


from .preview_profile import load_profile, preview_material


def material_roles(mesh, model, mapping, profile=None):
    for key in (model+':'+mesh.name, mesh.name):
        if key in mapping:
            return mapping[key]
    return preview_material(load_profile() if profile is None else profile,model,mesh.name)


@dataclass
class Section:
    path: object
    mesh: Mesh
    sources: list
    roles: dict


def assemble(decoded, mapping=None, deduplicate=True, profile=None):
    """Suppress identical same-name sections across different files only.

    Material assignments and physical LOD must match as well as every decoded
    mesh attribute. Preserve all contributing file paths; never merge vertices.
    """
    mapping={} if mapping is None else mapping
    profile=load_profile() if profile is None else profile
    result=[]
    for path,_,_,meshes in decoded:
        for mesh in meshes:
            roles=material_roles(mesh,path.stem,mapping,profile)
            found=None
            if deduplicate:
                for section in result:
                    other=section.mesh
                    if (path not in section.sources and mesh.name==other.name
                            and mesh.metadata['lod']==other.metadata['lod']
                            and mesh.metadata.get('mesh_flag',0)==other.metadata.get('mesh_flag',0)
                            and roles==section.roles
                            and all(getattr(mesh,k)==getattr(other,k) for k in FIELDS)):
                        found=section
                        break
            if found is None:
                result.append(Section(path,mesh,[path],roles))
            else:
                found.sources.append(path)
    return result
