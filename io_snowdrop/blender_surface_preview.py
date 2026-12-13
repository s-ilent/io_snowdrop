"""Source-routed Blender surface preview, not Snowdrop BRDF parity."""
import math
import struct
from .surface_routes import parameter


def apply_surface_preview(mat,shader,roles,warnings, *, unit_scale=1.):
    record=roles.get('native_material')
    if not record:return
    tree=mat.node_tree;nodes=tree.nodes;links=tree.links
    images={n.label:n for n in nodes if n.type=='TEX_IMAGE' and n.image is not None}
    routes=record.get('surface_routes',{})
    if any('scalar_candidate' in p for p in record['inputs']):
        mat['snowdrop_scalar_interpretation']='Corpus-supported compact-float candidate; original words retained'
    notes=[]
    def warn(message):warnings.append(f'{mat.name}: {message}')
    def connect(v,s):
        if isinstance(v,(float,int)):s.default_value=v
        else:links.new(v,s)
    def mathnode(op,a,b=0.,label=''):
        n=nodes.new('ShaderNodeMath');n.operation=op;n.label=label
        connect(a,n.inputs[0]);connect(b,n.inputs[1]);return n.outputs[0]
    def rgb(tex):
        n=nodes.new('ShaderNodeSeparateColor');links.new(tex.outputs['Color'],n.inputs[0]);return n.outputs
    def value(name):return parameter(record,name)
    def unlink(socket):
        for link in list(socket.links):links.remove(link)
    alpha=routes.get('opacity')
    if alpha:
        factor=value('Alpha')
        if factor is None or not 0<=factor<=1:
            factor=1.;warn('dynamic/unresolved Alpha; preview uses 1')
        role={'Color':'base_color','Hair Maps UV1':'native_hair'}.get(alpha['texture'])
        if role is not None:
            tex=images.get(role)
            if tex is not None:
                links.new(mathnode('MULTIPLY',tex.outputs['Alpha'],factor,'Source texture alpha × material Alpha'),shader.inputs['Alpha'])
                mat.surface_render_method='DITHERED'
                notes.append('texture opacity; Blender dither/coverage approximation')
            else:warn('opacity texture unavailable')
        else:
            unlink(shader.inputs['Alpha']);shader.inputs['Alpha'].default_value=factor
            notes.append('material Alpha only; no diffuse-alpha inference')
    elif 'Alpha' in {r.get('name') for r in record['inputs']}:
        warn('native opacity route not reconstructed')
    sss=routes.get('sss')
    if sss:
        distance=value(sss['distance'])
        if distance is None or distance<0:
            warn('unresolved SSS path distance')
        elif distance>0:
            tex=images.get('packed_material')
            if tex is None:warn('SSS thickness texture unavailable')
            else:
                channels=rgb(tex);thickness=tex.outputs['Alpha']
                gate=mathnode('SUBTRACT',1.,mathnode('GREATER_THAN',channels['Red'],sss['threshold']),'Nonmetal SSS gate')
                enabled=mathnode('MULTIPLY',gate,mathnode('GREATER_THAN',thickness,0.))
                links.new(enabled,shader.inputs['Subsurface Weight'])
                scale=distance*.001/max(unit_scale,1e-12)
                links.new(mathnode('MULTIPLY',thickness,scale,'Source path distance (Blender units)'),shader.inputs['Subsurface Scale'])
                colors=[p.get('value') for p in record['inputs'] if p.get('name')=='SSS_Color' and p.get('value_type')=='float3']
                if len(colors)==1 and isinstance(colors[0],dict):
                    c=colors[0]
                    if c.get('tag')==56 and len(c.get('words',()))==3:
                        v=struct.unpack('<3f',struct.pack('<3I',*c['words']))
                        if all(math.isfinite(x) and x>=0 for x in v):
                            shader.inputs['Subsurface Radius'].default_value=tuple(max(.001,x) for x in v)
                notes.append('SSS thickness/metal gate and authored mm distance; Principled radius/color approximation')
    elif (value('SSS_PathDistance') or 0)>0 and not record.get('eye_surface'):
        warn('native SSS route not reconstructed')
    if record.get('hair_surface'):
        rough=value('Roughness');spec=value('Specular')
        if rough is not None and 0<=rough<=1:
            shader.inputs['Roughness'].default_value=rough
        if spec is not None:mat['snowdrop_hair_source_specular']=spec
        # The strand direction is not a surface normal. Use the existing
        # decoded tangent-space frame path to drive Principled anisotropy.
        if images.get('hair_direction') is not None and shader.inputs['Tangent'].is_linked:
            shader.inputs['Anisotropic'].default_value=.5
            notes.append('hair strand tangent and dry roughness; preview anisotropy 0.5 (not a source BRDF parameter)')
        notes.append('root-to-tip direct blend; histogram and Marschner lighting remain unresolved')
    eye=record.get('eye_surface')
    if eye:
        height=images.get('native_height')
        normal=shader.inputs['Normal']
        src=normal.links[0].from_node if normal.is_linked else None
        iris=value('Iris_Normal_Intensity');coat=value('Clearcoat_Normal_Intensity')
        if height is not None and src is not None and src.type=='NORMAL_MAP' and src.inputs['Color'].is_linked and iris is not None and coat is not None and min(iris,coat)>=0:
            mask=mathnode('LESS_THAN',rgb(height)['Red'],1.,'Iris mask: undisplaced Height.R < 1')
            def strength(v):return mathnode('ADD',1.,mathnode('MULTIPLY',mask,v-1.))
            links.new(strength(iris),src.inputs['Strength'])
            clear=nodes.new('ShaderNodeNormalMap');clear.uv_map=src.uv_map;clear.label='Clearcoat normal preview'
            links.new(src.inputs['Color'].links[0].from_socket,clear.inputs['Color'])
            links.new(strength(coat),clear.inputs['Strength'])
            links.new(clear.outputs['Normal'],shader.inputs['Coat Normal'])
            shader.inputs['Coat Weight'].default_value=1.
            notes.append('eye iris/coat normal strengths; undisplaced height mask and unit coat weight approximation')
        else:warn('eye mask or normal parameters unavailable')
        parallax=value('Parallax')
        if parallax is not None:mat['snowdrop_eye_source_parallax']=parallax
        warn('eye parallax displacement not reconstructed; UV0 preview')
    if notes:mat['snowdrop_surface_preview']='; '.join(notes)
