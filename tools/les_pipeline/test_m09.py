import copy,hashlib,json,struct,unittest,zlib
from pathlib import Path
from concept_profiles import validate
from m09_profiles import compile_profiles
from retro_style import audit_glb
ROOT=Path(__file__).resolve().parent
P=ROOT/'m09_pilot'
def read(path):return json.loads(path.read_text())
class M09Tests(unittest.TestCase):
    def setUp(self):
        self.concept=read(P/'concept_profiles.json')
        self.survey=read(ROOT/'contract_pilot/manifest.json')
    def test_extraction_schema(self):
        rows=validate({'profiles':self.concept['profiles']})
        for key,value in [('stories',True),('wall','unknown'),('index',2),('path','evil')]:
            broken=copy.deepcopy(rows);broken[0][key]=value
            with self.assertRaises(ValueError):validate({'profiles':broken})
    def test_compile(self):
        self.assertEqual(compile_profiles(self.concept,self.survey),read(P/'compiled_profiles.json'))
        for key,value in [('fire_escape_status','verified'),('storefront_slots',[{}]),('building_id','unknown')]:
            broken=copy.deepcopy(self.survey);broken['buildings'][0][key]=value
            with self.assertRaises(ValueError):compile_profiles(self.concept,broken)
    def test_delivery(self):
        doc=read(P/'manifest.json')
        self.assertFalse(doc['x_upstream']['production_approved'])
        total=0
        for old,new in zip(self.survey['buildings'],doc['buildings'],strict=True):
            for key in ('building_id','geo','placement','edges','dimensions','footprint_en_m','fire_escape_status','fire_escapes','storefront_slots'):
                self.assertEqual(old[key],new[key])
            model=P/new['asset']['model'];a=audit_glb(model)
            self.assertEqual(a['errors'],[])
            self.assertEqual(a['textures'],[[256,256]])
            self.assertEqual(a['triangles'],new['asset']['triangle_count'])
            self.assertEqual(hashlib.sha256(model.read_bytes()).hexdigest(),new['asset']['sha256'])
            total+=a['triangles']
        self.assertEqual(total,6472)
    def test_ironwork(self):
        path=P/'ironwork';raw=(path/'ironwork_concept.glb').read_bytes();n=struct.unpack_from('<I',raw,12)[0];d=json.loads(raw[20:20+n])
        audit=read(path/'ironwork_audit.json')
        self.assertFalse(audit['production_approved'])
        self.assertEqual(hashlib.sha256(raw).hexdigest(),audit['sha256'])
        self.assertEqual(sum(m.get('alphaMode')=='MASK' for m in d['materials']),1)
        self.assertFalse(any(m.get('alphaMode')=='BLEND' for m in d['materials']))
        png=(path/'rail_mask.png').read_bytes();o=8;idat=b''
        while o<len(png):
            size=struct.unpack_from('>I',png,o)[0]
            if png[o+4:o+8]==b'IDAT':idat+=png[o+8:o+8+size]
            o+=size+12
        data=zlib.decompress(idat);rows=[data[i:i+513] for i in range(0,len(data),513)]
        self.assertEqual(len(rows),128)
        self.assertTrue(all(r[0]==0 for r in rows))
        self.assertEqual({v for r in rows for v in r[4::4]},{0,255})
if __name__=='__main__':unittest.main()
