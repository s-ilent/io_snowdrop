"""Read observed Rayman MMB24 layouts. No Blender dependency."""
from dataclasses import dataclass, field
import math
import struct

class FormatError(ValueError): pass

def require(ok, message):
    if not ok: raise FormatError(message)

class Reader:
    def __init__(self, data): self.data=memoryview(data); self.pos=0
    def span(self, offset, size):
        require(0<=offset<=len(self.data) and 0<=size<=len(self.data)-offset, 'range outside file')
        return self.data[offset:offset+size]
    def take(self,n):
        x=self.span(self.pos,n); self.pos+=n; return x
    def read(self,fmt): return struct.unpack('<'+fmt,self.take(struct.calcsize('<'+fmt)))
    def one(self,fmt): return self.read(fmt)[0]
    def name(self): return bytes(self.take(self.one('H'))).decode('utf-8')

@dataclass
class Bone:
    name: str
    matrix: tuple
    parent: int
    auxiliary_index: int

@dataclass
class Mesh:
    name: str
    positions: list
    triangles: list
    normals: list
    tangents: list
    uv_layers: list
    colors: list
    weights: list
    palette: tuple
    morphs: dict
    metadata: dict
    extra_colors: list = field(default_factory=list)  # Channels 1 onward; colors retains channel 0.

FORMATS={5:'4f',6:'3f',7:'4e',8:'2f',11:'4h',14:'4B',15:'4B',19:'2h',61:'4b'}

def attributes(descriptors, label="descriptor", offset=0):
    attrs={}; widths=[0,0]
    for i,(fmt,semantic,flags) in enumerate(descriptors):
        stream=flags>>7; key=semantic,flags&127
        if fmt not in FORMATS or key in attrs:
            raise FormatError(f'{label} at 0x{offset+4*i:x}: unknown or duplicate descriptor: format {fmt}, semantic {semantic}, channel {key[1]}, stream {stream}')
        st=struct.Struct('<'+FORMATS[fmt]); attrs[key]=(fmt,stream,widths[stream],st); widths[stream]+=st.size
    return attrs,tuple(widths)

def validate_schema(attrs, required, optional, label, offset):
    """Validate formats and stream assignment, including unused GPU declarations."""
    for i,(key,(fmt,stream,_,_)) in enumerate(attrs.items()):
        expected=required.get(key,optional.get(key))
        if expected!=(fmt,stream):
            raise FormatError(f'{label} at 0x{offset+4*i:x}: unsupported descriptor: format {fmt}, semantic {key[0]}, channel {key[1]}, stream {stream}; expected {expected}')
    for key in required:
        if key not in attrs:
            raise FormatError(f'{label} at 0x{offset:x}: missing descriptor: semantic {key[0]}, channel {key[1]}')


def logical_lod_map(packed, count):
    """Eight low-to-high nibbles; 15 means no physical record is mapped."""
    require(1<=count<=8 and 0<=packed<=0xffffffff,'invalid LOD map header')
    values=tuple((packed>>(4*i))&15 for i in range(8))
    require(all(v<count or v==15 for v in values),'LOD map references nonexistent physical record')
    return tuple(None if v==15 else v for v in values)


def lod_plan(hs, lod, mode='physical'):
    """Return one physical record index (or None) per section in header order."""
    require(mode in ('physical','logical'),'invalid LOD mode')
    require(isinstance(lod,int),'invalid LOD index')
    if mode=='logical':
        require(0<=lod<8,'logical LOD unavailable')
        return [logical_lod_map(h['lodmap'],len(h['lods']))[lod] for h in hs]
    require(0<=lod<max(len(h['lods']) for h in hs),'LOD unavailable')
    return [min(lod,len(h['lods'])-1) for h in hs]


def property_blocks(data, start, end, meshes):
    """Decode the bounded pre-geometry MMBP property directory.

    BNDS is per-UV min/max; BNDV is center and three scaled box axes.
    RTLO words and the empty HRCC marker have unresolved runtime meaning.
    """
    if start==end:
        return {'blocks':[], 'sections':[{} for _ in meshes]}
    r=Reader(memoryview(data)[start:end])
    size,count=r.read('2I')
    require(size==end-start and count<=(size-12)//16,'invalid MMBP directory size/count')
    report={'offset':start,'size':size,'blocks':[], 'sections':[{} for _ in meshes]}
    seen=set()
    for _ in range(count):
        offset=start+r.pos
        marker,tag,version,length=r.read('4s4sII')
        require(marker==b'MMBP' and version in (0,1) and length>=16,
                f'invalid MMBP block at 0x{offset:x}')
        require(tag not in seen,f'duplicate MMBP tag {tag!r}');seen.add(tag)
        body=Reader(r.take(length-16))
        if tag==b'BNDS':
            for mesh,section in zip(meshes,report['sections']):
                n=body.one('B')
                require(n==len(mesh['scales']),'BNDS UV count mismatch')
                bounds=[body.read('4f') for _ in range(n)]
                require(all(all(map(math.isfinite,b)) and b[0]<=b[2] and b[1]<=b[3] for b in bounds),'invalid BNDS UV bounds')
                section['uv_bounds']=bounds
        elif tag==b'BNDV':
            for section in report['sections']:
                values=body.read('12f')
                require(all(map(math.isfinite,values)),'nonfinite BNDV box')
                section['oriented_bounds']={'center':values[:3],'half_axes':(values[3:6],values[6:9],values[9:12])}
        elif tag==b'RTLO':
            for section in report['sections']:
                section['rtlo_word']=body.one('I')
        elif tag==b'HRCC':
            pass  # Only an empty marker has been observed.
        else:
            raise FormatError(f'unsupported MMBP tag {tag!r} at 0x{offset:x}')
        require(body.pos==len(body.data),f'unconsumed MMBP {tag!r} payload')
        report['blocks'].append({'tag':tag.decode('ascii'),'version':version,'offset':offset,'size':length})
    require(bytes(r.take(4))==b'EoPD' and r.pos==len(r.data),'invalid MMBP directory terminator')
    return report


def headers(data, *, properties=None, layout=None, source_fields=False, declared_size=None):
    """Read the header and validate ranges. Explicit declared_size permits prefix audits only.

    All header/property bytes must actually be present. The full decode path never
    supplies declared_size and continues to require every geometry range.
    """
    from .mesh_encoding import layout_word, has_meshlets, index_width, color_words
    total_size=len(data) if declared_size is None else declared_size
    require(total_size>=len(data) and (layout is None or total_size==len(data)), 'invalid declared MMB size or incomplete layout audit')
    def geometry_range(start,size):
        require(0<=start<=total_size and 0<=size<=total_size-start,'range outside file')
    r=Reader(data); magic=bytes(r.take(4)); require(magic in (b'MMB\x14',b'MMB\x16',b'MMB\x17',b'MMB\x18'),'expected MMB20, MMB22, MMB23 or MMB24'); version=magic[3]
    extent,opaque,n=r.read('3I'); require(16<=extent<=len(data) and n<=65535,'invalid header')
    ranges=[]
    def mark(start,end,label,status):
        if layout is not None and start!=end:ranges.append(dict(start=start,end=end,label=label,status=status))
    mark(0,8,'magic and first archive chunk extent','decoded')
    mark(8,12,'opaque header word','unresolved')
    mark(12,16,'bone count','decoded')
    bones=[]
    for i in range(n):
        bone_start=r.pos
        name=r.name(); matrix=r.read('16f'); parent=r.one('h'); aux=65535 if version<24 else r.one('H')
        require(-1<=parent<i and all(map(math.isfinite,matrix)),'invalid skeleton')
        bones.append(Bone(name,matrix,parent,aux))
        mark(bone_start,r.pos,'bone name, transform, parent and auxiliary index','decoded')
    aux_start=r.pos
    count=0 if version<24 else r.one('I'); auxiliary=bytes(r.take(count*48))
    if version==24:
        mark(aux_start,aux_start+4,'auxiliary count','decoded')
        mark(aux_start+4,r.pos,'auxiliary bone records','unresolved')
    require(sorted(b.auxiliary_index for b in bones if b.auxiliary_index!=65535)==list(range(count)),'invalid auxiliary mapping')
    hs=[]; spans=[]; count=r.one('I'); require(0<count<=4096,'invalid mesh count')
    mark(r.pos-4,r.pos,'mesh count','decoded')
    for _ in range(count):
        mesh_start=r.pos
        name=r.name(); bounds=r.read('12f'); flag=r.one('B'); require(flag in (0,1,2,4,6),f'unsupported mesh flag {flag}')
        mark(mesh_start,r.pos-1,name+' name and bounds','decoded')
        mark(r.pos-1,r.pos,name+' mesh flag','framed')
        desc_start=r.pos
        ndesc=r.one('H'); desc_offset=r.pos; desc=tuple(r.read('HBB') for _ in range(ndesc))
        ndesc2=r.one('H'); source_offset=r.pos; desc2=tuple(r.read('HBB') for _ in range(ndesc2))
        palette=tuple((r.read('16f'),r.one('H')) for _ in range(r.one('H')))
        require(all(i<n and all(map(math.isfinite,m)) for m,i in palette),'invalid palette')
        mark(desc_start,r.pos,name+' vertex declarations and bone palette','decoded')
        gpu=bool(desc2); skinned=bool(palette); word_start=r.pos
        require(flag in (0,4) or (gpu and skinned),'unsupported non-GPU cloth flag')
        word=layout_word(r,skinned=skinned,gpu=gpu)
        if not skinned:require(word in (0,2),'unsupported static layout word')
        mark(word_start,r.pos,name+' layout word','framed')
        adjacency_stride=16
        if gpu:
            extra=r.read('IB'); mark(r.pos-5,r.pos,name+' GPU header words','framed'); lod_count=r.one('B'); lodmap=r.one('I')
            # Bubble Dreamer hair: seven u32 triangle references instead of six u16.
            wide=(flag,word,extra)==(4,0x01000008,(0x07000000,1))
            require(word>>24==1 and ((extra[1]==0 and extra[0]>>24==6) or wide),'unsupported GPU header')
            if wide:adjacency_stride=32
        else:
            # Physical LOD count (u8) and eight packed logical LOD nibbles (u32).
            # This holds for both non-GPU flags, even when the map begins with zeros.
            lod_count,lodmap=r.read('BI')
        require(1<=lod_count<=8,'invalid LOD count')
        logical_lod_map(lodmap,lod_count)
        mark(r.pos-5,r.pos,name+' logical LOD map/count','decoded')
        lods=[]
        for j in range(lod_count):
            lod_start=r.pos
            p=r.read('9I'); q=r.read('6I') if gpu else (r.read('7I') if has_meshlets(flag,word,skinned=skinned) else None)
            mark(lod_start,lod_start+32,name+f' LOD {j} primary offsets/counts','decoded')
            mark(lod_start+32,lod_start+36,name+f' LOD {j} metric float','framed')
            mark(lod_start+36,r.pos,name+f' LOD {j} secondary offsets/counts','decoded')
            lods.append((p,q))
        meta_start=r.pos
        k=r.one('B'); require(1<=k<=8,'invalid float count'); af=r.read(f'{k}f'); color_defaults=color_words(r); optval=color_defaults[0] if color_defaults else None
        post=r.one('I'); mark(meta_start,r.pos,name+' unknown floats/optional/post words','unresolved'); uv_start=r.pos
        k=r.one('B'); require((1 if gpu else 0)<=k<=8,'invalid UV count'); scales=r.read(f'{k}f')
        strides=r.read('HH'); mode=r.one('I'); index_bytes=index_width(mode,gpu)
        totals=r.read('4I'); require(totals[:3]==tuple(sum(p[i] for p,q in lods) for i in (0,1,7)),'LOD totals disagree')
        require(totals[3]<=128,'invalid morph count'); names=tuple(r.name() for _ in range(totals[3])); mark(uv_start,r.pos,name+' UV scales/strides/totals/morph names','decoded'); tail_start=r.pos; tail=r.read('6f') if version>=22 else (); mark(tail_start,r.pos,name+' unknown final six floats','unresolved')
        require(len(set(names))==len(names) and all(map(math.isfinite,bounds+af+scales+tail)) and all(s>=0 for s in scales),'invalid mesh metadata')
        label=f'mesh {name!r}'
        attrs,widths=attributes(desc,label+' primary',desc_offset)
        source,sw=attributes(desc2,label+' deformation',source_offset) if gpu else (attrs,widths)
        require(widths==strides,'primary descriptor stride mismatch')
        if gpu:
            require({c for sem,c in source if sem==9}==set(range(len(names))),label+': morph names/attributes disagree')
        else: require(not names,label+': unexpected inline morph table')
        # Observed primary/deformation layouts: position and skin in stream 0;
        # normals/tangents in stream 1 for non-GPU, stream 0 for GPU source.
        shading_stream=0 if gpu else 1
        float_frame=not skinned and not gpu and source.get((0,0),(None,))[0]==6
        required={(0,0):(6 if float_frame else 11,0),(4,0):(6 if float_frame else 61,shading_stream),
                  (5,0):(5 if float_frame else 61,shading_stream)}
        optional={}
        if skinned:
            required[(3,0)]=(15,0)
            if (2,0) in source:
                required[(2,0)]=(14,0)
                optional.update({(2,1):(14,0),(3,1):(15,0)})
            else:
                require((2,1) not in source and (3,1) not in source,
                        label+': unsupported rigid skin descriptors')
        optional.update({(9,i):(7,0) for i in range(len(names))})
        uv_required={}
        for i,scale in enumerate(scales):
            key=(7,i)
            fmt=attrs[key][0] if key in attrs else None
            require(fmt==19 or (not gpu and fmt==8),label+f': unsupported UV {i} encoding {fmt}')
            require((fmt==19 and scale>0) or (fmt==8 and scale==0),label+f': invalid UV {i} scale')
            uv_required[key]=(fmt,1)
        color_required={(8,i):(14,1) for i in range(len(color_defaults))}
        require({key for key in attrs if key[0]==8}==set(color_required),label+': color word/descriptor count mismatch')
        if not gpu:
            required.update(uv_required); required.update(color_required)
        validate_schema(source,required,optional,label+(' deformation' if gpu else ' primary'),source_offset if gpu else desc_offset)
        require(((2,1) in source)==((3,1) in source),label+': unpaired weights')
        if gpu:
            # Primary stream 0 is a runtime output declaration, not stored vertices.
            primary={(0,0):(11,0),(1,0):(11,0),(4,0):(61,0),(5,0):(61,0)}
            primary.update(uv_required); primary.update(color_required)
            validate_schema(attrs,primary,{},label+' GPU primary',desc_offset)
        for p,q in lods:
            nv,ni,_,s0,s1,si,start,size,_=p; require(0<nv<=(65536 if index_bytes==2 else 0xffffffff) and ni>0 and ni%3==0,'invalid counts')
            geometry_range(start,size); spans.append((start,start+size))
            if gpu:
                require(0<=s1-s0<=16 and si-s1==nv*strides[1] and size>=si-s0+ni*index_bytes,'GPU primary layout mismatch')
                require(q[2]==nv*adjacency_stride and q[5]==nv*sw[0],'GPU secondary layout mismatch')
                for a,z in ((q[1],q[2]),(q[4],q[5])): geometry_range(a,z); spans.append((a,a+z))
            else:
                require(s1-s0>=nv*strides[0] and si-s1>=nv*strides[1] and size>=si-s0+ni*index_bytes,'primary layout mismatch')
                if q: geometry_range(q[-2],q[-1]); spans.append((q[-2],q[-2]+q[-1]))
        hs.append(dict(name=name,bounds=bounds,palette=palette,attrs=attrs,source=source,strides=strides,source_stride=sw[0],scales=scales,lods=lods,names=names,gpu=gpu,lodmap=lodmap,word=word,optional=optval,color_words=color_defaults,float_geometry=float_frame,post=post,index_width=index_bytes,mesh_flag=flag,adjacency_stride=adjacency_stride))
        if layout is not None or source_fields: hs[-1]['header_fields']=dict(flag=flag,gpu_extra=extra if gpu else None,unknown_floats=af,tail=tail)
    end=r.pos; spans.sort(); require(all(a>=end and (i==0 or a>=spans[i-1][1]) for i,(a,b) in enumerate(spans)),'overlapping geometry ranges')
    require(spans[0][0]<=len(data),'incomplete header/property directory')
    report=property_blocks(data,end,spans[0][0],hs)
    for h,section in zip(hs,report['sections']):
        if section: h['properties']=section
    if properties is not None: properties.update(report)
    if layout is not None:
        from .layout import layout_report
        layout.update(layout_report(data,ranges,hs,report,extent,opaque))
    return bones,auxiliary,hs

def decode(data,lod=0, *, source_name=None, lod_mode='physical', selection=None, source=None):
    """Decode a selected level; optionally collect section/record mapping, including omissions."""
    try:
        return _decode(data,lod,lod_mode,selection,source)
    except FormatError as exc:
        if source_name is None: raise
        raise FormatError(f'{source_name}: {lod_mode} LOD {lod}: {exc}') from exc

def _decode(data,lod,lod_mode,selection,source_snapshot=None):
    from .mesh_encoding import read_indices, uv_value, float_geometry
    bones,aux,hs=headers(data,source_fields=source_snapshot is not None); plan=lod_plan(hs,lod,lod_mode); out=[]
    for h,j in zip(hs,plan):
        if j is None: continue  # Unmapped logical level, never clamp to another record.
        p,q=h['lods'][j]
        n,ni,_,s0,s1,si,start,size,_=p; attrs=h['attrs']; source=h['source']; gpu=h['gpu']; strides=h['strides']; palette=h['palette']
        def get(key,i,secondary=False):
            _,s,o,st=(source if secondary else attrs)[key]
            if gpu and secondary: return st.unpack_from(data,q[4]+i*h['source_stride']+o)
            base=start+(s1-s0 if s else 0); return st.unpack_from(data,base+i*strides[s]+o)
        normal_w=set()
        pos=[]; norms=[]; tang=[]; weights=[]; colors=[]; extra_colors=[[] for _ in h['color_words'][1:]]; uv=[[] for _ in h['scales']]; morph={name:[] for name in h['names']}
        for i in range(n):
            if h['float_geometry']:
                p0,n0,t0=float_geometry(get((0,0),i,True),get((4,0),i,True),get((5,0),i,True))
                pos.append(p0); norms.append(n0); tang.append(t0)
            else:
                x,y,z,w=get((0,0),i,True); pos.append((x*w/32768,y*w/32768,z*w/32768))
                normal=get((4,0),i,True); normal_w.add(normal[3])
                norms.append(tuple(max(-1,v/127) for v in normal[:3])); tang.append(tuple(max(-1,v/127) for v in get((5,0),i,True)))
            for c,scale in enumerate(h['scales']):
                raw=get((7,c),i); uv[c].append(uv_value(attrs[(7,c)][0],raw,scale))
                if gpu and c==0 and raw!=struct.unpack_from('<2h',data,q[1]+h['adjacency_stride']*i):
                    raise FormatError(f'{h["name"]}: LOD {j} vertex {i} at 0x{q[1]+h["adjacency_stride"]*i:x}: GPU UV correspondence mismatch')
            if (8,0) in attrs: colors.append(tuple(v/255 for v in get((8,0),i)))
            for c,layer in enumerate(extra_colors,1):layer.append(tuple(v/255 for v in get((8,c),i)))
            if not palette:
                weights.append(())  # No synthetic root-bone skinning.
            else:
                ids=get((3,0),i,True)
                if (2,0) not in source:
                    # Observed rigid skin: one palette index, three zero bytes.
                    require(ids[1:]==(0,0,0),
                            'unsupported rigid skin indices')
                    ws=(255,0,0,0)
                else:
                    ws=get((2,0),i,True)
                    if (2,1) in source: ws+=get((2,1),i,True); ids+=get((3,1),i,True)
                if sum(ws)!=255 or not all(k<len(palette) for v,k in zip(ws,ids) if v):
                    raise FormatError(f'{h["name"]}: LOD {j} vertex {i}: invalid skin weights: {ws}, indices {ids}, palette {len(palette)}')
                merged={}
                for v,k in zip(ws,ids):
                    if v: b=palette[k][1]; merged[b]=merged.get(b,0)+v
                weights.append(tuple((b,v/255) for b,v in sorted(merged.items())))
            for c,name in enumerate(h['names']):
                delta=get((9,c),i,True); require(all(map(math.isfinite,delta)) and delta[3]==0,'unsupported morph data')
                morph[name].append(delta[:3])
        idx=read_indices(data,start+si-s0,ni,n,h['index_width'])
        out.append(Mesh(h['name'],pos,list(zip(idx[::3],idx[1::3],idx[2::3])),norms,tang,uv,colors,weights,palette,morph,dict(lod=j,gpu=gpu,primary=p,secondary=q,bounds=h['bounds'],morph_interpretation='experimental direct half4 xyz delta')))
        out[-1].extra_colors=extra_colors
        out[-1].metadata['color_words']=h['color_words']
        out[-1].metadata['float_geometry']=h['float_geometry']
        from .layout import bounds_fields
        out[-1].metadata['bounds_fields']=bounds_fields(h['bounds'])
        out[-1].metadata['normal_w_values']=tuple(sorted(normal_w))
        out[-1].metadata['mesh_flag']=h['mesh_flag']
        if gpu:
            from .gpu_records import triangle_adjacency
            refs=triangle_adjacency(data,h,j,pos,out[-1].triangles)
            out[-1].metadata['gpu_adjacency']={'vertices':len(refs),'triangle_references':sum(map(len,refs))}
        if 'properties' in h: out[-1].metadata['properties']=h['properties']
        if q is not None and not gpu:
            if h['float_geometry']:
                # Full secondary span was range-checked and is retained in source snapshots.
                out[-1].metadata['meshlets']={'status':'opaque','diagnostic':'float-primary meshlet encoding unverified','offset':q[-2],'size':q[-1]}
            else:
                from .meshlets import decode_meshlets
                clusters=decode_meshlets(data,h,j)
                out[-1].metadata['meshlets']={'count':len(clusters),
                    'vertices':sum(len(c['positions']) for c in clusters),
                    'triangles':sum(len(c['triangles']) for c in clusters)}
    if selection is not None:
        selection.extend({'mesh':h['name'],'physical_lod':j,'packed_map':h['lodmap']}
                         for h,j in zip(hs,plan))
    if source_snapshot is not None:
        from .model_source import snapshot
        source_snapshot.update(snapshot(data,bones,aux,hs,plan,out,lod=lod,lod_mode=lod_mode))
    return bones,aux,out
