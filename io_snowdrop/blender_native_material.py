"""Blender conversion of verified source channels; not full Snowdrop shading."""


def native_nodes(mat,shader,tex,role,roles, *, correct_tangents=False):
    tree=mat.node_tree;nodes=tree.nodes;links=tree.links
    def connect(value,socket):
        if isinstance(value,(int,float)):socket.default_value=value
        else:links.new(value,socket)
    def math(operation,a,b=0.):
        node=nodes.new('ShaderNodeMath');node.operation=operation
        connect(a,node.inputs[0]);connect(b,node.inputs[1]);return node.outputs[0]
    def separate():
        node=nodes.new('ShaderNodeSeparateColor');links.new(tex.outputs['Color'],node.inputs['Color']);return node.outputs
    if role in ('native_normal','packed_normal','hair_direction'):
        rgb=separate();x=math('MULTIPLY',math('SUBTRACT',tex.outputs['Alpha'],128/255),2.)
        y=math('MULTIPLY',math('SUBTRACT',rgb['Green'],128/255),2.)
        z=0. if role=='hair_direction' else math('SQRT',math('MAXIMUM',math('SUBTRACT',1.,math('ADD',math('MULTIPLY',x,x),math('MULTIPLY',y,y))),0.))
        # Blender UV V inversion reverses the bitangent direction.
        y=math('MULTIPLY',y,-1.)
        if correct_tangents:
            # At a rest corner: express the source vector in the generated
            # frame instead of feeding its coefficients directly to MikkTSpace.
            # The stored scalar rotation/parity is safe to interpolate; the
            # actual tangent directions are still generated on the deformed mesh.
            attr=nodes.new('ShaderNodeAttribute');attr.attribute_name='snowdrop_tangent_correction'
            attr.label='Source to Blender tangent frame'
            split=nodes.new('ShaderNodeSeparateXYZ');links.new(attr.outputs['Vector'],split.inputs['Vector'])
            c,s,p=split.outputs['X'],split.outputs['Y'],split.outputs['Z']
            length=math('SQRT',math('MAXIMUM',math('ADD',math('MULTIPLY',c,c),math('MULTIPLY',s,s)),1e-12))
            c,s=math('DIVIDE',c,length),math('DIVIDE',s,length)
            py=math('MULTIPLY',math('SIGN',p),y)
            x,y=math('SUBTRACT',math('MULTIPLY',c,x),math('MULTIPLY',s,py)),math('ADD',math('MULTIPLY',s,x),math('MULTIPLY',c,py))
            mat['snowdrop_direction_basis' if role=='hair_direction' else 'snowdrop_normal_basis']='AG decode; rest-corner source-to-generated frame correction'
        else:
            mat['snowdrop_direction_basis' if role=='hair_direction' else 'snowdrop_normal_basis']='AG decode; Blender generated tangent frame'
        c=nodes.new('ShaderNodeCombineColor')
        for v,k in zip((x,y,z),('Red','Green','Blue')):connect(math('ADD',math('MULTIPLY',v,.5),.5),c.inputs[k])
        normal=nodes.new('ShaderNodeNormalMap');normal.uv_map='UV0';links.new(c.outputs['Color'],normal.inputs['Color']);links.new(normal.outputs['Normal'],shader.inputs['Tangent' if role=='hair_direction' else 'Normal'])
    elif role=='packed_material':
        rgb=separate();channels=roles['native_material'].get('dry_pbr_channels',{})
        for prop,name in (('roughness','Roughness'),('metallic','Metallic')):
            value=channels.get(prop)
            if value in ('R','G','B'):connect(rgb[{'R':'Red','G':'Green','B':'Blue'}[value]],shader.inputs[name])
            elif isinstance(value,(int,float)):connect(value,shader.inputs[name])
    elif role=='native_hair':
        links.new(tex.outputs['Alpha'],shader.inputs['Alpha']);mat.surface_render_method='DITHERED'
        if 'hair_root' in roles and 'hair_tip' in roles:
            rgb=separate();mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MIX';links.new(rgb['Red'],mix.inputs[0]);mix.inputs[1].default_value=roles['hair_root'];mix.inputs[2].default_value=roles['hair_tip'];links.new(mix.outputs[0],shader.inputs['Base Color'])
        mat['snowdrop_hair_preview']='Source root/tip colors and alpha; direct blend preview, BC/offset/ruffle/depth and directional hair lighting not reconstructed'
