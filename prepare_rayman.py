"""Prepare Rayman 01 realtime body, hair and 12 PNG textures from local WEST v43 archives."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from snowdrop_archive import entries, read_table
from snowdrop_extract import ExtractError, Zstd, extract_entry
from snowdrop_dds import header_records, plan, extract, png
from io_snowdrop.mmb24 import decode
from io_snowdrop.assembly import assemble
from io_snowdrop.rig import rest_frames, shared_skeleton

PREFIX = 'steambot/baked/art/characters/chr_rayman_01/'
MODELS = ('chr_rayman_01_rig_realtime.mmb', 'chr_rayman_01_rig_realtime_hair.mmb')
TEXTURES = ('rayman_01_hair_m', 'rayman_01_hair_n', 'rayman_clothes_d',
            'rayman_clothes_m', 'rayman_clothes_n', 'rayman_hair_m',
            'rayman_hair_n', 'rayman_hairao', 'raymanbody_d',
            'raymanbody_irisoffset', 'raymanbody_m', 'raymanbody_n')
TARGETS = tuple(PREFIX+'rig/'+n for n in MODELS) + tuple(PREFIX+'textures/'+n+'.dds' for n in TEXTURES)


def select(records):
    wanted=set(TARGETS); selected={}
    for e in records:
        if e.path not in wanted:
            continue
        if e.path in selected:
            raise ExtractError('duplicate target: '+e.path)
        selected[e.path]=e
    missing=wanted-selected.keys()
    if missing:
        raise ExtractError('missing targets: '+', '.join(sorted(missing)))
    return selected


def prepare(toc, archives, out):
    from PIL import Image
    import io
    out=out.resolve()
    if out.exists():
        raise ExtractError('output already exists: '+str(out))
    hdr, table=read_table(toc)
    selected=select(entries(table)); records=header_records(toc,hdr)
    zstd=Zstd(); out.parent.mkdir(parents=True,exist_ok=True)
    report={'source_toc_sha256':hashlib.sha256(toc.read_bytes()).hexdigest(), 'files':[]}
    with tempfile.TemporaryDirectory(prefix='.snowdrop-',dir=out.parent) as tmp:
        stage=Path(tmp)/'character';stage.mkdir()
        decoded=[]
        for key in TARGETS:
            e=selected[key];name=Path(key).name
            row={'source':key}
            if name.endswith('.mmb'):
                data=extract_entry(e,archives,zstd)
                decoded.append((Path(name),*decode(data,source_name=key)))
            else:
                p=plan(e,records,allow_bc1=True)
                data=png(extract(e,p,archives,zstd));name=Path(name).with_suffix('.png').name
                with Image.open(io.BytesIO(data)) as im:
                    im.load()
                    if im.size!=(p.width,p.height):
                        raise ExtractError('decoded texture size mismatch: '+name)
                row.update(width=p.width,height=p.height,dxgi=p.dxgi,provisional_format=p.provisional)
            (stage/name).write_bytes(data)
            row.update(file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest());report['files'].append(row)
        bones=shared_skeleton(decoded)
        sections=assemble(decoded)
        rest_frames(bones,[s.mesh for s in sections])
        report['geometry']={'bones':len(bones),'meshes':len(sections),
                            'vertices':sum(len(s.mesh.positions) for s in sections),
                            'triangles':sum(len(s.mesh.triangles) for s in sections),
                            'morphs':sum(len(s.mesh.morphs) for s in sections)}
        (stage/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        if out.exists():
            raise ExtractError('output appeared during extraction: '+str(out))
        stage.rename(out)
    return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('toc',type=Path);ap.add_argument('out',type=Path)
    ap.add_argument('--archives',type=Path)
    a=ap.parse_args()
    try:
        report=prepare(a.toc,a.archives or a.toc.parent,a.out)
    except (ValueError,OSError,ImportError) as exc:
        ap.exit(1,f'Preparation failed: {exc}\n')
    print(json.dumps(report['geometry'],indent=2))
    print(f"Prepared {len(report['files'])} files in {a.out}; select both MMBs in Blender.")

if __name__=='__main__':main()
