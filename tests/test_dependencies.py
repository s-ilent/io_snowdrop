import base64
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from io_snowdrop.dependencies import discover, local_resolver, resource_path, candidates
from io_snowdrop.bv2 import decode


def word(x):
    if x < 64: return bytes([x*4])
    if x < 16384: return struct.pack('<H',x*4+1)
    if x < 2**30: return struct.pack('<I',x*4+2)
    return b'\x03'+struct.pack('<I',x)


def fixture(paths, used=None):
    used = list(range(len(paths))) if used is None else used
    words = [len(used), 0] + [i*8+2 for i in used]
    return (b'\xffBV2\x10'+b''.join(map(word,[len(paths),1,0,len(words),15]))
            +b''.join(word(len(s.encode())*2) for s in paths)
            +b''.join(s.encode()+b'\0' for s in paths)
            +b''.join(map(word,words))+b'\0')


class DependencyTests(unittest.TestCase):
    def test_candidates_and_dictionary_only(self):
        rows=candidates(decode(fixture(['art/a.mmb','art/b.dds','../bad.mmb','Vector/Split3'],[0,0])))
        self.assertEqual([r['path'] for r in rows],['art/a.mmb','art/b.dds'])
        self.assertEqual(rows[0]['uses'],[{'record':3,'word_index':2,'role':'array'}, {'record':3,'word_index':3,'role':'array'}])
        self.assertEqual(rows[1]['uses'],[])

    def test_recursive_cycle_missing_sidecar_and_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'art').mkdir()
            a='art/a.mcompoundnode'; b='art/b.mcompoundnode'; c='art/c.mshader'; d='art/c.mshadergraph'; bad='art/bad.mcompoundnode'
            data={a:fixture([b,c,bad,'art/absent.dds']), b:fixture([a,d]), d:fixture([]), bad:b'unknown',c:b'shader'}
            for key,raw in data.items():(root/key).write_bytes(raw)
            snap=discover(a,root/a,local_resolver(root));rows=snap['resources']
            self.assertEqual(len(rows),6)
            self.assertEqual(snap['graph_documents_attempted'],4)
            self.assertEqual(rows[bad]['status'],'unsupported')
            self.assertEqual(rows[c]['status'],'available_manifest_only')
            self.assertNotIn('raw_base64',rows[c]);self.assertEqual(rows['art/absent.dds']['status'],'missing')
            for key in (a,b,d,bad):
                self.assertEqual(base64.b64decode(rows[key]['raw_base64']),data[key])
                self.assertEqual(rows[key]['sha256'],hashlib.sha256(data[key]).hexdigest())
            self.assertEqual(sum(e['kind']=='shadergraph_sidecar_candidate' for e in snap['edges']),1)
            self.assertEqual(json.loads(json.dumps(snap,allow_nan=False)),snap)

    def test_limits_and_no_basename_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'art').mkdir();(root/'other').mkdir()
            a='art/a.mcompoundnode';b='art/b.mcompoundnode'
            (root/a).write_bytes(fixture([b,'art/other.mcompoundnode']));(root/b).write_bytes(fixture([]))
            (root/'other/other.mcompoundnode').write_bytes(fixture([]))
            snap=discover(a,root/a,local_resolver(root),max_documents=1)
            self.assertEqual(snap['resources'][b]['status'],'budget_deferred')
            self.assertEqual(snap['resources']['art/other.mcompoundnode']['status'],'missing')
            self.assertEqual(discover(a,root/a,local_resolver(root),max_bytes=1)['resources'][a]['status'],'budget_deferred')
            self.assertEqual(discover(a,root/a,local_resolver(root),max_depth=0)['resources'][b]['status'],'budget_deferred')
            self.assertIsNone(local_resolver(root)('../outside.mmb'))
            self.assertIsNone(resource_path('/art/absolute.mmb'))
            self.assertIsNone(resource_path('C:/art/a.mmb'))

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'root'; root.mkdir(); outside=Path(tmp)/'outside';outside.mkdir()
            (outside/'file.mmb').write_bytes(b'x')
            try:
                (root/'escape').symlink_to(outside,target_is_directory=True)
            except OSError as exc:
                self.skipTest(str(exc))
            self.assertIsNone(local_resolver(root)('escape/file.mmb'))

if __name__=='__main__':unittest.main()
