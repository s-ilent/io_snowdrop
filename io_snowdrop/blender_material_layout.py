"""Presentation-only layout of generated Blender material graphs.

Never create/remove shader nodes or links, change socket defaults, or rename
texture roles. Frames are organizational; all equations remain editable.
"""
from collections import defaultdict, deque

# Friendly frame labels and subdued Blender frame colors.
STAGES={
    'uv':('01 | UV coordinates',(.20,.29,.39)),
    'textures':('02 | Source textures',(.27,.33,.25)),
    'normal':('03 | Packed normal / tangent correction',(.30,.25,.39)),
    'pbr':('04 | Packed material channels',(.30,.34,.24)),
    'hair_color':('05 | Hair root and tip colors',(.39,.30,.22)),
    'hair_histogram':('06 | Hair root-to-tip histogram',(.39,.30,.22)),
    'hair_direction':('07 | Hair strand tangent',(.39,.30,.22)),
    'hair_detail':('08 | Hair roughness, reflection and AO',(.39,.30,.22)),
    'opacity':('09 | Opacity',(.30,.28,.34)),
    'sss':('10 | Subsurface scattering',(.38,.25,.26)),
    'sheen':('11 | View-angle sheen',(.31,.27,.38)),
    'eye':('12 | Iris and clearcoat normals',(.22,.33,.39)),
    'parallax':('13 | Eye parallax preview',(.22,.33,.39)),
    'other':('14 | Other source operations',(.28,.28,.28)),
}
ROLE_STAGES={'native_normal':'normal','packed_normal':'normal',
             'normal':'normal','packed_material':'pbr',
             'native_hair':'hair_color','hair_direction':'hair_direction'}

def snapshot(tree):
    return {n.as_pointer() for n in tree.nodes}

def mark(tree,before,stage):
    """Tag nodes created by one feature, without changing their semantics."""
    for n in tree.nodes:
        if n.as_pointer() not in before and not n.get('snowdrop_layout_stage'):
            n['snowdrop_layout_stage']=stage

def _layers(nodes,links):
    """Stable longest-path columns for a local directed graph.

    Socket links outside the block are deliberately ignored. Preserve a
    useful deterministic layout even for a malformed cyclic display graph.
    """
    names={n.name for n in nodes}
    parents={n:set() for n in names};children={n:set() for n in names}
    for a,b in links:
        if a in names and b in names and a!=b:
            parents[b].add(a);children[a].add(b)
    depth={n:0 for n in names}
    pending=deque(sorted(n for n in names if not parents[n]))
    while pending:
        a=pending.popleft()
        for b in sorted(children[a]):
            depth[b]=max(depth[b],depth[a]+1)
            parents[b].remove(a)
            if not parents[b]:pending.append(b)
    return depth

def _size(n):
    # Blender evaluates dimensions only in a drawn editor. Conservative
    # nominal sizes avoid dependence on UI availability or zoom.
    if n.type=='TEX_IMAGE':return 240,390
    if n.type=='BSDF_PRINCIPLED':return 270,1050
    if n.type=='OUTPUT_MATERIAL':return 200,180
    if n.type=='GROUP':return 270,300
    if n.type=='MIX_RGB':return 200,260
    if n.type in ('MATH','VECTOR_MATH'):return 180,230
    if n.type in ('SEPRGB','SEPXYZ','COMBXYZ','SEPARATE_COLOR','COMBINE_COLOR'):return 180,220
    if n.type=='NEW_GEOMETRY':return 200,320
    return 200,260

def _label(n):
    if n.label:return # existing labels are also used as source role keys
    if n.type in ('MATH','VECTOR_MATH'):
        n.label=n.operation.replace('_',' ').title()
    elif n.type=='UVMAP':n.label='UV channel: '+n.uv_map
    elif n.type=='NORMAL_MAP':n.label='Tangent-space normal'
    elif n.type=='ATTRIBUTE':n.label=n.attribute_name
    elif n.type=='BSDF_PRINCIPLED':n.label='Blender surface preview'
    elif n.type=='OUTPUT_MATERIAL':n.label='Material output'

def _place(nodes,edges):
    levels=_layers(nodes,edges);columns=defaultdict(list)
    for n in nodes:columns[levels[n.name]].append(n)
    x=0;height=0
    for level in sorted(columns):
        y=0;width=0
        for n in sorted(columns[level],key=lambda n:(n.type,n.name)):
            w,h=_size(n);n.width=w;n.location=(x,-y);_label(n)
            y+=h+52;width=max(width,w)
        height=max(height,y);x+=width+100
    return x,height

def layout_material(tree):
    """Frame semantic blocks, stack nonoverlapping lanes, keep output right.

    Existing POM frame is reused, with its existing children. Calling twice
    does not duplicate frames. Only positions, labels, widths and frame
    parenting/custom colors are edited.
    """
    nodes=list(tree.nodes);edges=[(l.from_node.name,l.to_node.name) for l in tree.links]
    stages=defaultdict(list);frames={};outputs=[]
    for n in nodes:
        if n.type=='FRAME':
            stage=n.get('snowdrop_layout_stage','parallax')
            frames[stage]=n;continue
        if n.type in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):
            outputs.append(n);continue
        stage=n.get('snowdrop_layout_stage')
        if n.parent is not None:stage=n.parent.get('snowdrop_layout_stage','parallax')
        elif n.type=='TEX_IMAGE':stage='textures'
        elif n.type=='UVMAP':stage='uv'
        stage=stage if stage in STAGES else 'other'
        stages[stage].append(n)
    # Width of each lane is determined before placing the next. Processing
    # blocks form a vertical stack, while all textures remain easy to locate.
    x=0
    for lane in (('uv',),('textures',),tuple(k for k in STAGES if k not in ('uv','textures'))):
        y=0;maxwidth=0
        for stage in lane:
            members=stages.get(stage,[])
            if not members:continue
            frame=frames.get(stage)
            if frame is None:frame=tree.nodes.new('NodeFrame')
            frame['snowdrop_layout_stage']=stage
            frame.label,frame.color=STAGES[stage];frame.use_custom_color=True
            frame.label_size=24
            frame.location=(x,-y)
            for n in members:n.parent=frame
            w,h=_place(members,edges)
            # Blender frames auto-shrink around their children; generously
            # space the nominal rectangles regardless of measured dimensions.
            y+=h+180;maxwidth=max(maxwidth,w)
        x+=maxwidth+280
    for n in sorted(outputs,key=lambda n:n.type!='BSDF_PRINCIPLED'):
        n.parent=None;n.location=(x,0);n.width=_size(n)[0];_label(n)
        x+=n.width+240
