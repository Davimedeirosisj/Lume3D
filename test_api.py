from pathlib import Path
import tempfile, time, unittest
import trimesh as tm
from fastapi.testclient import TestClient
from unittest.mock import patch
import server
from PIL import Image
from cutout import cutout

class TestApp(unittest.TestCase):
    def test_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            png=Path(tmp)/'input.png'
            im=Image.new('RGBA',(120,90))
            im.paste('blue',(20,30,70,70))
            im.save(png)
            out=Path(tmp)/'out.png'
            self.assertEqual(cutout(png,out),'transparência')
            with Image.open(out) as res:
                self.assertEqual(res.size,(1024,1024))
                self.assertEqual(res.getchannel('A').getextrema(),(0,255))
    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,'JOBS',Path(tmp)):
            with TestClient(server.app) as c:
                self.assertEqual(c.get('/api/health').json()['app'],'Lume 3D')
                self.assertEqual(c.post('/api/jobs',files={'file':('a.exe',b'no')}).status_code,422)
                self.assertEqual(c.post('/api/jobs',headers={'origin':'https://example.com'}).status_code,403)
                files={'file':('bloco.stl',tm.creation.box([3,2,1]).export(file_type='stl'))}
                self.assertEqual(c.post('/api/jobs',files=files,data={'height':'nan'}).status_code,422)
                task=c.post('/api/jobs',files=files,data={'height':20,'estimate':True}).json()
                key=task['id']
                extra=c.post('/api/jobs',files=files).json()['id']
                self.assertEqual(c.post('/api/jobs/'+extra+'/cancel').json()['status'],'cancelled')
                for _ in range(240):
                    task=c.get('/api/jobs/'+key).json()
                    if task['status'] in ['error','done']: break
                    time.sleep(.5)
                self.assertEqual(task['status'],'done',task)
                self.assertEqual(task['report']['dimensions'],[60,40,20])
                self.assertGreater(task['report']['estimate']['grams'],0)
                for n in ('model.glb','model.stl','model.3mf','model.blend','report.json'):
                    self.assertGreater(len(c.get(f'/files/{key}/{n}').raise_for_status().content),40)
                self.assertEqual(c.get(f'/files/{key}/input.stl').status_code,404)
                self.assertEqual(c.get('/api/jobs/'+extra).json()['status'],'cancelled')
            with TestClient(server.app) as c:
                self.assertEqual(c.get('/api/jobs/'+key).json()['status'],'done')

