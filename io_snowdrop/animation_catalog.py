"""Bounded target-aware animation discovery, independent of Blender.

A successful scan validates the envelope, decoder construction and binding;
it does not promise that every sample can be baked.
"""
import hashlib
import json
from .mmb24 import Bone,FormatError
from .anim_container import parse,animation_binding
from .acl5 import open_clip
from .action_plan import costume_projection
from .animation_hierarchy import animation_hierarchy

MAX_CLIPS=2048
MAX_BYTES=256*1024**2
MAX_CLIP_BYTES=16*1024**2
READY={'direct','reference'}
STATUS_LABELS={
    'direct':'Compatible','reference':'Reference-compatible',
    'alternate':'Alternate hierarchy','reference_needed':'Reference needed',
    'incompatible':'Incompatible','unsupported':'Unsupported codec/data',
    'unavailable':'Unavailable','deferred':'Scan limit',
}

def target_key(bones):
    return hashlib.sha256(json.dumps([(b.name,b.parent,list(b.matrix)) for b in bones],
                                    allow_nan=False,separators=(',',':')).encode()).hexdigest()

def classify(raw,bones,reference_bones=None):
    try:clip=parse(raw)
    except FormatError as exc:return dict(status='unsupported',reason=str(exc))
    info=dict(frames=clip.frames,rate=clip.rate,duration=clip.duration,bones=len(clip.names))
    def result(status,reason):
        return dict(info,status=status,reason=reason)
    try:acl=open_clip(clip)
    except FormatError as exc:return result('unsupported',str(exc))
    try:
        binding=animation_binding(clip,bones,acl)
        if binding.compatible:
            return result('direct',f'{len(binding.missing_target)} defaulted controls; {len(binding.identity_wrappers)} identity wrappers')
        if binding.parent_conflicts:
            try:
                animation_hierarchy([Bone(b.name,tuple(b.matrix),b.parent,65535) for b in bones],clip)
            except (FormatError,ValueError):return result('incompatible',f'{len(binding.parent_conflicts)} parent conflicts')
            return result('alternate','Requires an explicit animation hierarchy override on a separate rig')
        if reference_bones is None:
            return result('reference_needed',f'{len(binding.extra_source)} extra controls; reference not available')
        try:costume_projection(clip,bones,reference_bones)
        except FormatError as exc:return result('incompatible',str(exc))
        return result('reference','Reference-checked costume projection')
    except FormatError as exc:return result('unsupported',str(exc))

def scan(catalog,query,bones,reference_bones=None,*,progress=lambda *a:None,
         max_clips=MAX_CLIPS,max_bytes=MAX_BYTES):
    entries,more=catalog.search(query,'.anim',max_clips)
    catalog.parts.clear()
    rows=[];used=0
    for i,e in enumerate(entries):
        progress(i,len(entries))
        size=sum(c.raw_size for c in e.chunks)
        if size>MAX_CLIP_BYTES or used+size>max_bytes:
            info=dict(status='deferred',reason='Animation scan byte budget')
        else:
            detail=catalog.inspect(e)
            if detail['status']!='ready':
                info=dict(status='unavailable',reason=detail.get('diagnostic',detail['status']))
            else:
                used+=size
                try:info=classify(catalog.read(e),bones,reference_bones)
                except (ValueError,OSError) as exc:info=dict(status='unsupported',reason=str(exc))
        rows.append(dict(kind='resource',path=e.path,name=e.path.rsplit('/',1)[-1],**info))
    progress(len(entries),len(entries))
    return dict(rows=rows,truncated=more or any(r['status']=='deferred' for r in rows),bytes=used)

def filtered(result,mode):
    rows=result['rows']
    if mode=='ready':return [r for r in rows if r['status'] in READY]
    if mode=='issues':return [r for r in rows if r['status'] not in READY]
    return rows
