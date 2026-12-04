"""Conservative, Blender-independent character assembly."""
from dataclasses import dataclass
from .mmb24 import Mesh

FIELDS=('positions','triangles','normals','tangents','uv_layers','colors','weights','palette','morphs')


def material_roles(mesh, model, mapping):
    for key in (model+':'+mesh.name, mesh.name):
        if key in mapping:
            return mapping[key]
    if 'rayman_01' in model:
        if mesh.name in ('msh_clothes', 'msh_head', 'msh_teeth_up', 'msh_teeth_dn', 'msh_tongue', 'msh_eyeball'):
            base='rayman_clothes' if mesh.name=='msh_clothes' else 'raymanbody'
            roles={'base_color':base+'_d.dds','packed_normal':base+'_n.dds','packed_material':base+'_m.dds'}
            if mesh.name=='msh_eyeball': roles['iris_offset']='raymanbody_irisoffset.dds'
            return roles
        if mesh.name in ('msh_hair','msh_hair_helico','msh_eyebrows'):
            # Approximate preview, not the original Snowdrop hair shader.
            return {'base_tint':[0.52,0.25,0.035,1.0] if mesh.name!='msh_eyebrows' else [0.12,0.045,0.015,1.0],
                    'hair_alpha':'rayman_01_hair_m.dds','packed_normal':'rayman_01_hair_n.dds'}
    return {}


@dataclass
class Section:
    path: object
    mesh: Mesh
    sources: list
    roles: dict


def assemble(decoded, mapping=None, deduplicate=True):
    """Suppress identical same-name sections across different files only.

    Material assignments and physical LOD must match as well as every decoded
    mesh attribute. Preserve all contributing file paths; never merge vertices.
    """
    mapping={} if mapping is None else mapping
    result=[]
    for path,_,_,meshes in decoded:
        for mesh in meshes:
            roles=material_roles(mesh,path.stem,mapping)
            found=None
            if deduplicate:
                for section in result:
                    other=section.mesh
                    if (path not in section.sources and mesh.name==other.name
                            and mesh.metadata['lod']==other.metadata['lod']
                            and roles==section.roles
                            and all(getattr(mesh,k)==getattr(other,k) for k in FIELDS)):
                        found=section
                        break
            if found is None:
                result.append(Section(path,mesh,[path],roles))
            else:
                found.sources.append(path)
    return result
