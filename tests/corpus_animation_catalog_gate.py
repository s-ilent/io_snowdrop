"""Corpus scan for standard and Classic Rayman; exact source hierarchy and decoder admission."""
import sys,json
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from io_snowdrop.browser_session import BrowserSession
from io_snowdrop.mmb24 import headers
ar=Path(sys.argv[1])
s=BrowserSession(ar/'sdf.sdftoc',ar)
try:
    rows,_=s.catalog.characters('rayman',0,100)
    for folder in ('chr_rayman_01','chr_rayman_11'):
        row=next(r for r in rows if r['root'].endswith('/'+folder))
        from io_snowdrop.sdf_asset_browser import preferred_models
        path=preferred_models(row['root'],row['paths'])[0]
        entry,_=s.catalog.resolve(path)
        if folder=='chr_rayman_11' and len(sys.argv)>2:
            import zipfile
            with zipfile.ZipFile(sys.argv[2]) as z:
                raw=z.read(next(p for p in z.namelist() if p.endswith('/chr_her_rayman_11_rig.mmb')))
        else:raw=s.catalog.read(entry)
        bs=headers(raw)[0]
        result=s.scan_animations('rayman',bs,'rayman')
        counts=dict(Counter(r['status'] for r in result['rows']))
        print(folder,len(bs),len(result['rows']),counts,'bytes',result['bytes'],'truncated',result['truncated'],flush=True)
        assert counts.get('direct',0)+counts.get('reference',0)>0
        assert not result['truncated']
        page,more,_=s.analyzed_animations('rayman',bs,'ready')
        assert all(r['status'] in ('direct','reference') for r in page)
        assert s.analyzed_animations('rayman changed',bs) is None
        for r in result['rows']:
            if 'hub' in r['name'] and 'coop' in r['name']:print(r['name'],r['status'],r['reason'],flush=True)
finally:s.close()
