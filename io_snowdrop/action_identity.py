"""Exact versioned bake identity for reusable Snowdrop Actions."""
import hashlib
import json


def bake_identity(controls, axes, inheritance):
    """Include actual channel names, source hierarchy, local and rest matrices.

    A source-skeleton catalogue match alone is insufficient: two imports can
    have different rest frames, Blender bone names or scale inheritance.
    """
    payload=['snowdrop.action-bake/1',axes,inheritance,
             [[name,source,parent,list(local),list(rest)]
              for name,source,parent,local,rest in controls]]
    return 'v1:'+hashlib.sha256(json.dumps(payload,ensure_ascii=True,
        separators=(',',':'),allow_nan=False).encode('ascii')).hexdigest()
