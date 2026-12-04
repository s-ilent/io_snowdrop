import unittest
from snowdrop_extract import ExtractError, Zstd
from sdf_browser_core import Decoder

FRAME=bytes.fromhex('28b52ffd20a8e50000a8536e6f7764726f702074657374207061796c6f6164010021484d26')
RAW=b'Snowdrop test payload'*8


class DecoderTests(unittest.TestCase):
    def exercise(self,decoder):
        self.assertEqual(decoder.decode(FRAME,len(RAW)),RAW)
        for data,size in ((FRAME[:-1],len(RAW)),(FRAME+b'x',len(RAW)),(FRAME+FRAME,len(RAW)),(FRAME,len(RAW)-1),(FRAME,len(RAW)+1),(FRAME,-1),(FRAME,512*1024**2+1)):
            with self.subTest(size=size,length=len(data)),self.assertRaises(ExtractError):
                decoder.decode(data,size)
        self.assertEqual(decoder.decode(FRAME,len(RAW)),RAW)

    def test_available_backend(self):
        self.exercise(Decoder())

    def test_stdlib_backend(self):
        try:from compression import zstd
        except ImportError:self.skipTest('Python stdlib Zstandard unavailable')
        d=Decoder();d.stdlib=zstd;self.exercise(d)

    def test_wheel_backend(self):
        try:import zstandard
        except ImportError:self.skipTest('zstandard wheel unavailable')
        d=Decoder();d.impl=zstandard.ZstdDecompressor();self.exercise(d)
