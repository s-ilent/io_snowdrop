"""Indexed BV2 source archive independent of any Blender conversion.

The raw record words retain object identity and unknown scalar tags. A snapshot
is not a byte-exact encoding of the original packed stream.
"""
import hashlib
from pathlib import Path
from .bv2 import decode
from .mmb24 import FormatError


class SourceDocuments:
    def __init__(self):
        self.entries = {}
        self.documents = {}

    def read(self, key, path):
        if key in self.entries:
            return self.documents.get(key)
        path = Path(path)
        row = self.entries[key] = {'path': str(path)}
        try:
            raw = path.read_bytes()
        except OSError as exc:
            row.update(status='missing', diagnostic=str(exc))
            return None
        row.update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        try:
            doc = decode(raw)
        except FormatError as exc:
            row.update(status='unsupported', diagnostic=str(exc))
            return None
        self.documents[key] = doc
        row.update(status='decoded', root_word=doc.root_word,
                   flagged_count=doc.flagged_count, word_count=doc.word_count,
                   word_modes=list(doc.word_modes),
                   strings=[{'text': s.text, 'flag': s.flag} for s in doc.strings],
                   records=[{'index': i, 'tag': r.tag, 'words': list(r.words)}
                            for i,r in enumerate(doc.records,3)])
        return doc

    def snapshot(self):
        return {'schema': 'snowdrop.bv2.source/1', 'documents': self.entries}
