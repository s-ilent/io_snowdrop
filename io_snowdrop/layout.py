"""MMB source layout report: account for bytes without inventing field meanings."""
import struct
from .mmb24 import require


def bounds_fields(b):
    return dict(minimum=b[:3],maximum=b[3:6],origin_radius=b[6],center=b[7:10],center_radius=b[10],horizontal_radius=b[11])


def layout_report(data, header_ranges, meshes, properties, extent, opaque):
    ranges=list(header_ranges)
    def add(start,end,label,status):
        require(0<=start<=end<=len(data),'layout range outside file')
        if start!=end:ranges.append(dict(start=start,end=end,label=label,status=status))
    def padding(start,end,label):
        raw=data[start:end]
        add(start,end,label,'padding' if len(raw)%2==0 and raw==b'\xfa\x7f'*(len(raw)//2) else 'unresolved')
    add(properties.get('offset',0),properties.get('offset',0)+properties.get('size',0),'property directory','framed')
    records=[]
    for h in meshes:
        for j,(p,q) in enumerate(h['lods']):
            n,ni,index_base,s0,s1,si,start,size,metric=p
            label=f'{h["name"]} LOD {j}'; index_width=h.get('index_width',2)
            s0_bytes=0 if h['gpu'] else n*h['strides'][0]
            s1_bytes=n*h['strides'][1]
            add(start,start+s0_bytes,label+' primary vertex stream 0','decoded')
            padding(start+s0_bytes,start+s1-s0,label+' stream 0 padding')
            add(start+s1-s0,start+s1-s0+s1_bytes,label+' primary vertex stream 1','decoded')
            padding(start+s1-s0+s1_bytes,start+si-s0,label+' stream 1 padding')
            add(start+si-s0,start+si-s0+ni*index_width,label+' primary triangles','decoded')
            padding(start+si-s0+ni*index_width,start+size,label+' index padding')
            if h['gpu']:
                add(q[1],q[1]+q[2],label+' GPU UV/triangle adjacency','decoded')
                add(q[4],q[4]+q[5],label+' GPU deformation input','decoded')
            elif q and h.get('float_geometry'):
                add(q[-2],q[-2]+q[-1],label+' unverified float-primary meshlets','unresolved')
            elif q:
                offset=q[-2];count=q[1]
                add(offset,offset+count*16,label+' meshlet descriptors','decoded')
                add(offset+count*16,offset+count*32,label+' meshlet additional descriptors','unresolved')
                add(offset+count*32,offset+q[-1],label+' meshlet vertex/index streams','decoded')
            records.append(dict(mesh=h['name'],lod=j,aggregate_index_base=index_base,index_base_matches=index_base*index_width==si,lod_metric=struct.unpack('<f',struct.pack('<I',metric))[0]))
    ranges.sort(key=lambda x:x['start']);complete=[];pos=0
    for r in ranges:
        require(r['start']>=pos,'overlapping layout ranges')
        if r['start']>pos:complete.append(dict(start=pos,end=r['start'],label='unclassified gap',status='unresolved'))
        complete.append(r);pos=r['end']
    if pos<len(data):complete.append(dict(start=pos,end=len(data),label='trailing data',status='unresolved'))
    totals={}
    for r in complete:totals[r['status']]=totals.get(r['status'],0)+r['end']-r['start']
    return dict(first_chunk_extent=extent,opaque_header_word=opaque,bytes=len(data),totals=totals,ranges=complete,lods=records)
