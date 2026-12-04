"""Source-oriented top-level animation graph indices; never execute graph code."""
import base64
import hashlib
from .bv2 import decode, Table, Record
from .dependencies import candidates
from .mmb24 import FormatError, require


def index(doc):
    root = doc.root
    require(isinstance(root,Table),'animation graph root is not a table')
    fields = {}
    for key,value in root.pairs:
        require(isinstance(key,str) and key not in fields,'unsupported animation graph root key')
        fields[key] = value
    nodes = fields.get('nodesById'); edges = fields.get('connectionsById')
    require(isinstance(nodes,Table) and isinstance(edges,Table) and not edges.pairs,'missing animation graph tables')
    # Object identity, not equality: equal records may have distinct source indices.
    ids = {id(obj): i for i,obj in enumerate(doc.objects)}
    node_rows = []
    for origin, pairs in (('array',enumerate(nodes.array)),('map',nodes.pairs)):
        for key,obj in pairs:
            require(type(key) is int,'unsupported animation node key')
            require(id(obj) in ids,'animation node is not an indexed object')
            node_rows.append({'storage':origin,'node_id':key,'record_index':ids[id(obj)]})
    connections=[]
    for ordinal,edge in enumerate(edges.array):
        require(isinstance(edge,Record) and edge.tag==48 and len(edge.words)==4,'unsupported animation connection')
        connections.append({'ordinal':ordinal,'record_index':ids[id(edge)],'words':list(edge.words)})
    return {'root_fields':[{'name':k,'record_index':ids.get(id(v)) if isinstance(v,(Table,Record)) else None} for k,v in fields.items()], 'nodes':node_rows,'connections':connections,'references':candidates(doc)}


def capture(raw):
    raw=bytes(raw)
    row={'schema':'snowdrop.animation_system.source/1','size':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode('ascii'),'status':'raw_only'}
    try:
        doc=decode(raw)
    except FormatError as exc:
        row['diagnostic']=str(exc);return row
    row.update(status='bv2_decoded',root_word=doc.root_word,flagged_count=doc.flagged_count,word_count=doc.word_count,
               strings=[{'text':s.text,'flag':s.flag} for s in doc.strings],records=[{'index':i,'tag':r.tag,'words':list(r.words)} for i,r in enumerate(doc.records,3)])
    try:
        row['graph']=index(doc)
    except FormatError as exc:
        row['diagnostic']=str(exc);return row
    row['status']='graph_indexed'
    return row
