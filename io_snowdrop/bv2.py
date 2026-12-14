"""Bounded BV2 document reader; preserves the original tagged word records.

Observed marker 0x10 only. Unidentified fixed-width record types and reserved
references remain explicit, rather than being guessed or executed.
"""
from dataclasses import dataclass
import struct
from .mmb24 import require, FormatError

WIDTHS = {8:1,12:1,16:2,24:1,32:1,40:4,48:4,56:3,64:3,72:2,
          80:2,88:4,92:4,96:4,104:4}


@dataclass(frozen=True)
class StringEntry:
    text: str
    flag: int


@dataclass(frozen=True)
class Special:
    index: int


@dataclass(frozen=True)
class Record:
    tag: int
    words: tuple


@dataclass(frozen=True)
class Table:
    array: tuple
    pairs: tuple

    def get(self, key, default=None):
        values=[v for k,v in self.pairs if k==key]
        require(len(values)<=1,'duplicate BV2 map key')
        return values[0] if values else default


@dataclass(frozen=True)
class Document:
    strings: tuple
    records: tuple
    objects: tuple
    root_word: int
    flagged_count: int
    word_count: int
    word_modes: tuple = ()

    @property
    def root(self):
        return self.objects[self.root_word>>2]


class TaggedFloat(float):
    """Legacy scalar view with its original 32-bit atom attached."""
    def __new__(cls, word):
        value = super().__new__(cls, struct.unpack('<f', struct.pack('<I',word & ~3))[0])
        value.word = word
        return value

    def __reduce__(self):
        return type(self),(self.word,)


def compact_float_candidate(word):
    """Observed compact scalar hypothesis, separate from the legacy BV2 view.

    In the material corpus the sign is bit 31, the payload is bits 2..30,
    biased by 0x30000000 in IEEE magnitude space. Zero is the explicit
    zero payload. Do not reinterpret integer/object atoms with this rule.
    This is corpus-supported, not yet independently verified against runtime.
    """
    import math
    require(isinstance(word,int) and 0<=word<=0xffffffff and word&3==1,
            'not a tagged float atom')
    magnitude=(word&0x7fffffff)>>2
    bits=(magnitude+0x30000000 if magnitude else 0)|(word&0x80000000)
    value=struct.unpack('<f',struct.pack('<I',bits))[0]
    require(math.isfinite(value),'nonfinite compact scalar candidate')
    return value


def signed_word(word, mode):
    """Sign extend the payload of the observed 6/14/30/32-bit word encoding."""
    require(mode in range(4),'invalid BV2 word storage mode')
    bits=(6,14,30,32)[mode]
    require(0<=word<1<<bits,'BV2 word outside storage width')
    return word-(1<<bits) if word&(1<<(bits-1)) else word


class TaggedInt(int):
    """Legacy integer view plus storage-aware signed interpretation.

    Graph IDs and other untyped fields keep the original numeric view.
    Only consumers with a numeric type declaration use signed_value.
    """
    def __new__(cls, word, mode):
        require(word&3==0,'not a BV2 integer atom')
        value=super().__new__(cls,signed_word(word,3)//4)
        value.signed_value=signed_word(word,mode)//4
        value.word=word
        value.mode=mode
        return value

    def __reduce__(self):
        return type(self),(self.word,self.mode)


def scalar_literal(value):
    """Contextual float declaration: integral atom or compact-float candidate."""
    if isinstance(value,TaggedInt):return float(value.signed_value)
    if isinstance(value,TaggedFloat):return compact_float_candidate(value.word)
    if type(value) is int and value==0:return 0.
    return None


def decode(data, *, max_items=4_000_000):
    data=memoryview(data);pos=0
    def take(n):
        nonlocal pos
        require(0<=n<=len(data)-pos,f'truncated BV2 at 0x{pos:x}')
        value=data[pos:pos+n];pos+=n;return value
    def word(with_mode=False):
        first=take(1)[0];mode=first&3
        if mode==3:
            require(first==3,'unsupported BV2 literal marker')
            v=int.from_bytes(take(4),'little')
        else:v=(first|(int.from_bytes(take((0,1,3)[mode]),'little')<<8))>>2
        return (v,mode) if with_mode else v
    require(bytes(take(5))==b'\xffBV2\x10','unsupported BV2 header')
    ns,nr,flagged,nw,root=(word() for _ in range(5))
    require(ns+nr+nw<=max_items and ns+nr+nw<=len(data)-pos,'BV2 count exceeds budget')
    lengths=[word() for _ in range(ns)];strings=[]
    for length in lengths:
        raw=bytes(take((length>>1)+1))
        require(raw[-1]==0 and b'\0' not in raw[:-1],'invalid BV2 string terminator')
        try:text=raw[:-1].decode('utf-8')
        except UnicodeDecodeError as exc:raise FormatError('invalid BV2 UTF-8') from exc
        strings.append(StringEntry(text,length&1))
    encoded=tuple(word(True) for _ in range(nw));words=tuple(v for v,_ in encoded);modes=tuple(m for _,m in encoded);tags=tuple(take(nr))
    require(pos==len(data),'trailing BV2 bytes')
    require(flagged==sum(bool(t&4) for t in tags),'BV2 flagged record count mismatch')
    objects=[Special(i) for i in range(3)];records=[];at=0
    def atom(index, *, key=False):
        v=words[index]
        tag=v&3
        if tag==0:
            integer=TaggedInt(v,modes[index])
            return int(integer) if key else integer
        if tag==1:return TaggedFloat(v)
        if tag==2:
            i=v>>3;require(i<len(strings),'BV2 string index out of range');return strings[i].text
        i=v>>2;require(i<len(objects),'BV2 forward or invalid record reference');return objects[i]
    for t in tags:
        if t==0:
            require(at+2<=nw,'truncated BV2 table counts');a,b=words[at:at+2];size=2+a+2*b
        else:
            require(t in WIDTHS,f'unsupported BV2 record tag 0x{t:02x}');size=WIDTHS[t]
        require(size<=nw-at,'truncated BV2 record words')
        row=words[at:at+size];record=Record(t,row);records.append(record)
        if t==0:
            arr=tuple(atom(i) for i in range(at+2,at+2+a));keys=range(at+2+a,at+2+a+b);values=range(at+2+a+b,at+size)
            objects.append(Table(arr,tuple((atom(k,key=True),atom(v)) for k,v in zip(keys,values))))
        else:objects.append(record)
        at+=size
    require(at==nw,'unconsumed BV2 record words')
    require(root&3==3 and 3<=root>>2<len(objects),'invalid BV2 root reference')
    return Document(tuple(strings),tuple(records),tuple(objects),root,flagged,nw,modes)


# Interpret only records with an explicit vector/quaternion value declaration.
# Tag 48 also represents graph connections, so its global meaning is not float4.
VECTOR_TYPES={'float2':(2,72,None),'float3':(3,56,64),
              'float4':(4,40,None),'quaternion':(4,40,48)}


def typed_vector(value_type, value):
    import math
    require(value_type in VECTOR_TYPES,'unsupported BV2 vector type')
    width,full,compact=VECTOR_TYPES[value_type]
    require(isinstance(value,Record) and len(value.words)==width and value.tag in (full,compact),
            'invalid '+value_type+' constant')
    if value.tag==full:
        row=struct.unpack(f'<{width}f',struct.pack(f'<{width}I',*value.words))
    else:
        # Only nonnegative integral compact values have been verified in assets.
        require(all(0<=x<=0x7fffffff for x in value.words),'unverified signed compact BV2 vector')
        row=tuple(float(x) for x in value.words)
    require(all(map(math.isfinite,row)),'nonfinite BV2 vector')
    return row


def typed_constants(document):
    """Annotate explicit native constants without replacing source records."""
    rows=[]
    for i,obj in enumerate(document.objects):
        if not isinstance(obj,Table):continue
        try:
            if obj.get('type')!='native:Constant':continue
            kind=obj.get('valueType')
            if not isinstance(kind,str) or kind not in VECTOR_TYPES:continue
            value=obj.get('value')
            row={'object_index':i,'value_type':kind}
            if isinstance(value,Record):row.update(tag=value.tag,words=list(value.words))
            try:row['value']=typed_vector(kind,value)
            except FormatError as exc:row['diagnostic']=str(exc)
            rows.append(row)
        except FormatError:
            # Ambiguous table keys remain available in the raw record view.
            continue
    return rows
