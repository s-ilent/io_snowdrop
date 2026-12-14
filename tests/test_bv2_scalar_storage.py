"""Regression for signed scalar atom widths; no game assets."""
import struct
import unittest
from io_snowdrop.bv2 import decode, TaggedInt, Table, scalar_literal
from io_snowdrop.surface_routes import constant_fields, parameter
from test_bv2 import word

def w(v,mode):
    if mode==3:return b'\x03'+struct.pack('<I',v)
    return ((v<<2)|mode).to_bytes((1,2,4)[mode],'little')

def scalars(encoded):
    # root array only; raw words for integer atoms stored exactly as requested.
    return decode(b'\xffBV2\x10'+b''.join(map(word,(0,1,0,len(encoded)+2,15)))+
                  word(len(encoded))+word(0)+b''.join(w(v,m) for v,m in encoded)+b'\0')

class ScalarStorage(unittest.TestCase):
    def test_equal_raw_words_distinct_signed_values(self):
        doc=scalars([(60,0),(60,1),(44,0),(44,1),(16344,1),(16344,2),
                     ((1<<30)-20000,2),(0xfffffffc,3)])
        self.assertEqual(tuple(doc.root.array),(15,15,11,11,4086,4086,268430456,-1))
        self.assertEqual([scalar_literal(v) for v in doc.root.array],[-1.,15.,-5.,11.,-10.,4086.,-5000.,-1.])
        self.assertEqual(doc.word_modes,(0,0,0,1,0,1,1,2,2,3))
        self.assertEqual(doc.records[0].words[2:4],(60,60))
    def test_typed_field_preserves_legacy_and_storage(self):
        v=scalars([(60,0)]).root.array[0]
        self.assertIsInstance(v,TaggedInt)
        row=constant_fields(Table((),(('valueType','float'),('value',v))))
        self.assertEqual(row['value'],15)
        self.assertEqual(row['scalar_word'],60)
        self.assertEqual(row['scalar_storage_mode'],0)
        self.assertEqual(parameter({'inputs':[dict(row,name='bias')]},'bias'),-1.)
    def test_boundary_cases(self):
        doc=scalars([(28,0),(32,0),(8192,1),(8188,1),(536870912,2),(536870908,2)])
        self.assertEqual([scalar_literal(v) for v in doc.root.array],[7.,-8.,-2048.,2047.,-134217728.,134217727.])
    def test_untyped_integer_remains_unresolved(self):
        self.assertIsNone(parameter({'inputs':[{'name':'bias','value_type':'float','value':15}]},'bias'))

    def test_histogram_compounds_and_wrong_bias_route(self):
        from io_snowdrop.hair_surface import histogram_expression
        from test_native_bindings import t,g
        def node(label):return t(type='internal:TypeSelectByLabel',label=label)
        bc=g({1:t(type='internal:CompoundInputs'),2:t(type='internal:CompoundOutputs'),
              3:node('Vector/Split2'),4:node('Arithmetic/Saturate'),5:node('Comparison/Max'),
              6:node('Conversion/Implicit'),7:t(reference='float:0')},
             [(5,0,2,16282),(4,0,2,16283),(3,0,4,1),(7,0,6,1),(3,1,5,1),
              (6,0,5,2),(1,101,3,2)])
        ns={1:t(type='internal:CompoundInputs'),2:t(type='internal:CompoundOutputs'),
            3:node('Arithmetic/Saturate'),4:node('Arithmetic/Add'),5:node('Arithmetic/Add'),
            6:node('Conversion/Implicit'),7:node('Arithmetic/Multiply'),8:node('Arithmetic/Add'),
            9:node('Arithmetic/Saturate'),10:t(type='native:Constant',valueType='float',value=TaggedInt(60,0))}
        edges=[(9,0,2,16283),(3,0,4,1),(4,0,5,1),(5,0,7,1),(7,0,8,1),(8,0,9,1),
               (10,0,6,1),(1,103,3,1),(6,0,5,2),(1,101,4,2),(1,101,8,2),(1,102,7,2)]
        self.assertEqual(histogram_expression(bc,g(ns,edges)),{'bias':-1.,'word':60,'storage_mode':0})
        ns[5]=node('Arithmetic/Subtract')
        self.assertIsNone(histogram_expression(bc,g(ns,edges)))
