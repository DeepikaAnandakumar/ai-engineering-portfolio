import os, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tempfile import TemporaryDirectory
class TestPortfolio(unittest.TestCase):
    def setUp(self):
        import app
        self.dir=TemporaryDirectory()
        self.previous=app.store
        app.store=app.SQLiteStore(str(Path(self.dir.name)/'test.db'))
        self.client=TestClient(app.app)
        os.environ['ADMIN_PASSWORD']='test-only'
        self.auth=('deepika','test-only')
    def tearDown(self):
        import app
        app.store=self.previous
        os.environ.pop('ADMIN_PASSWORD',None)
        self.dir.cleanup()
    def test_public_and_private(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertIn('deepika-anandakumar-78a0822b1/', self.client.get('/').text)
        self.assertNotIn('CSV',self.client.get('/').text)
        self.assertEqual(self.client.get('/api/portfolio').json(),{'items':[]})
        self.assertEqual(self.client.get('/admin').status_code,401)
        self.assertEqual(self.client.get('/admin',auth=self.auth).status_code,200)
        self.assertEqual(self.client.get('/static/admin.html').status_code,404)
        item=dict(kind='project',title='Test only',description='Not a real achievement',status='draft')
        r=self.client.post('/admin/api/items',auth=self.auth,json=item)
        self.assertEqual(r.status_code,201)
        id=r.json()['id']
        self.assertEqual(self.client.get('/api/portfolio').json(),{'items':[]})
        item['status']='published'
        self.assertEqual(self.client.put('/admin/api/items/'+id,auth=self.auth,json=item).status_code,200)
        self.assertEqual(len(self.client.get('/api/portfolio').json()['items']),1)
        self.assertEqual(self.client.delete('/admin/api/items/'+id,auth=self.auth).status_code,200)
        self.assertEqual(self.client.get('/api/portfolio').json(),{'items':[]})
        self.assertEqual(self.client.post('/admin/api/items',auth=self.auth,json=item,headers={'Origin':'https://malicious.example'}).status_code,403)
if __name__=='__main__': unittest.main()
