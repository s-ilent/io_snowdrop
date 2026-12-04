"""Observed PHYS 0b010600 envelope and Havok tag framing; no Havok object decoder."""
import base64
import hashlib
import math
import struct


class PhysicsError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise PhysicsError(message)


class Reader:
    def __init__(self, raw, start=0, end=None):
        self.raw = raw
        self.at = start
        self.end = len(raw) if end is None else end
        require(0 <= start <= self.end <= len(raw), 'invalid reader bounds')

    def take(self, size):
        require(0 <= size <= self.end-self.at, f'truncated PHYS at {self.at:#x}')
        offset = self.at
        self.at += size
        return self.raw[offset:self.at]

    def read(self, fmt):
        return struct.unpack('<'+fmt, self.take(struct.calcsize('<'+fmt)))

    def name(self):
        end = self.raw.find(b'\0', self.at, min(self.end,self.at+16384))
        require(end > self.at, 'invalid shape name')
        try:
            return self.take(end-self.at+1)[:-1].decode('utf-8')
        except UnicodeDecodeError as exc:
            raise PhysicsError('invalid shape name encoding') from exc

    def floats(self, count):
        vals = self.read(f'{count}f')
        require(all(map(math.isfinite, vals)), 'nonfinite PHYS floats')
        return vals


def havok(r):
    size, = r.read('I')
    offset = r.at
    h = Reader(r.raw,offset,offset+size)
    word = int.from_bytes(h.take(4),'big')
    require(word == size and h.take(4)==b'TAG0', 'unsupported Havok TAG0 envelope')
    chunks=[]
    for expected in (b'SDKV',b'DATA'):
        start=h.at; word=int.from_bytes(h.take(4),'big'); n=word&0x3fffffff
        require(word>>30==1 and n>=8 and h.take(4)==expected,'unsupported Havok child tag')
        payload=h.take(n-8)
        if expected==b'SDKV':
            require(payload==b'20230200','unsupported Havok SDK version')
        chunks.append({'tag':expected.decode('ascii'),'offset':start,'size':n,'payload_offset':start+8,'payload_size':n-8,'flags':word>>30})
    require(h.at==h.end,'trailing Havok bytes')
    r.take(size)
    return {'offset':offset,'size':size,'sdk_version':'20230200','chunks':chunks,'data_status':'opaque'}


def parse(raw):
    raw=bytes(raw); r=Reader(raw)
    require(r.take(8)==b'PHYS\x0b\x01\x06\x00','unsupported PHYS header')
    split,count=r.read('II')
    require(0<count<=65535 and 16+4*count<split<len(raw),'invalid PHYS primary bounds')
    offsets=r.read(f'{count}I')
    nonzero=[v for v in offsets if v]
    require(bool(nonzero) and nonzero[0]==split and nonzero==sorted(set(nonzero)) and nonzero[-1]<len(raw),'invalid PHYS secondary offsets')
    r.end=split; shapes=[]
    for i in range(count):
        start=r.at; name=r.name(); kind,=r.read('H'); extent=r.floats(3); matrix=r.floats(16); kind2,=r.read('H'); sphere=r.floats(4)
        require((kind,kind2)==(1,2),'unsupported PHYS shape prefix')
        flag,=r.read('H'); convex=None
        if flag==4:
            blob=havok(r); n,=r.read('I')
            require(n<=(r.end-r.at)//16,'invalid plane count')
            planes=[r.floats(4) for _ in range(n)]
            convex={'tag':4,'havok':blob,'planes':planes}
            flag,=r.read('H')
        require(flag==32,'expected PHYS bounds tag')
        bounds=r.floats(6)
        require(all(a<=b for a,b in zip(bounds[:3],bounds[3:])),'reversed PHYS bounds')
        require(r.read('H')==(65535,),'missing PHYS primary terminator')
        shapes.append({'index':i,'offset':start,'size':r.at-start,'name':name,'prefix_type':kind,
                       'extent_candidate':extent,'matrix_source_order':matrix,'sphere_type':kind2,
                       'sphere_candidate':sphere,'convex':convex,'bounds':{'tag':32,'min':bounds[:3],'max':bounds[3:]},
                       'secondary_offset':offsets[i] or None})
    require(r.at==split,'unconsumed primary bytes')
    groups=[]
    for start,end in zip(nonzero,nonzero[1:]+[len(raw)]):
        g=Reader(raw,start,end)
        require(g.read('H')==(8,),'unsupported PHYS secondary tag')
        blob=havok(g)
        require(g.read('H')==(65535,) and g.at==end,'invalid PHYS secondary terminator')
        groups.append({'offset':start,'size':end-start,'tag':8,'havok':blob})
    return {'header_hex':raw[:8].hex(),'secondary_start':split,'secondary_offset_table':offsets,'shapes':shapes,'secondary_groups':groups}


def capture(raw):
    raw=bytes(raw)
    row={'schema':'snowdrop.mphys.source/1','size':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode('ascii'),'status':'raw_only'}
    try:
        row['physics']=parse(raw)
    except PhysicsError as exc:
        row['diagnostic']=str(exc);return row
    row['status']='envelope_decoded';return row
