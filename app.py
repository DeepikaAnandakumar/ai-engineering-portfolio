"""Independent AI portfolio. Public content is server-backed; administration is private."""
import os, secrets, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from contextlib import closing
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
app = FastAPI(title="Deepika — AI Engineering Portfolio", docs_url=None, redoc_url=None, openapi_url=None)
security = HTTPBasic(auto_error=False)
app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')

class Entry(BaseModel):
    kind: Literal['project','experience','research']
    title: str = Field(min_length=1,max_length=160)
    description: str = Field(min_length=1,max_length=4000)
    status: Literal['draft','published']

class SQLiteStore:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(self.path)) as c:
            c.execute("CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL)")
            c.commit()
    def list(self, public=False):
        with closing(sqlite3.connect(self.path)) as c:
            c.row_factory = sqlite3.Row
            q="SELECT * FROM entries" + (" WHERE status='published'" if public else "") + " ORDER BY updated_at DESC"
            return [dict(r) for r in c.execute(q).fetchall()]
    def save(self, item, id=None):
        with closing(sqlite3.connect(self.path)) as c:
            if id:
                cur=c.execute("UPDATE entries SET kind=?,title=?,description=?,status=?,updated_at=? WHERE id=?", (item['kind'],item['title'],item['description'],item['status'],item['updated_at'],id))
                c.commit()
                return id if cur.rowcount else None
            id=uuid4().hex
            c.execute("INSERT INTO entries VALUES(?,?,?,?,?,?)",(id,item['kind'],item['title'],item['description'],item['status'],item['updated_at']))
            c.commit()
            return id
    def delete(self,id):
        with closing(sqlite3.connect(self.path)) as c:
            cur=c.execute("DELETE FROM entries WHERE id=?",(id,));c.commit();return bool(cur.rowcount)

class MongoStore:
    def __init__(self, uri):
        from pymongo import MongoClient
        self.collection=MongoClient(uri,serverSelectionTimeoutMS=2500)[os.getenv('MONGODB_DB','ai_portfolio')]['entries']
    def list(self,public=False):
        return list(self.collection.find({'status':'published'} if public else {},{'_id':0}).sort('updated_at',-1).limit(200))
    def save(self,item,id=None):
        if id:
            res=self.collection.update_one({'id':id},{'$set':item})
            return id if res.matched_count else None
        id=uuid4().hex
        self.collection.insert_one({'_id':id,'id':id,**item})
        return id
    def delete(self,id): return bool(self.collection.delete_one({'id':id}).deleted_count)

def make_store():
    if os.getenv('MONGODB_URI'): return MongoStore(os.environ['MONGODB_URI'])
    if os.getenv('RENDER'): return None
    return SQLiteStore(os.getenv('LOCAL_DB', str(ROOT/'local.db')))

store=make_store()

# The startup read verifies the actual Atlas connection, not merely the URI.
# The opt-in smoke check writes only to a dedicated non-public collection.
@app.on_event('startup')
def verify_content_store():
    if not isinstance(store, MongoStore):
        return
    import logging
    logger = logging.getLogger('uvicorn.error')
    try:
        store.list(public=True)
        logger.info('Portfolio MongoDB read: PASS')
    except Exception as exc:
        logger.error('Portfolio MongoDB read: FAIL (%s)', type(exc).__name__)
        return
    if os.getenv('PORTFOLIO_VERIFY_CRUD') != '1':
        return
    check = store.collection.database['_deployment_check']
    token = uuid4().hex
    try:
        check.insert_one({'_id': token, 'state': 'created'})
        if check.find_one({'_id': token, 'state': 'created'}) is None:
            raise RuntimeError('Read verification failed')
        if check.update_one({'_id': token}, {'$set': {'state': 'updated'}}).modified_count != 1:
            raise RuntimeError('Update verification failed')
        if check.find_one({'_id': token, 'state': 'updated'}) is None:
            raise RuntimeError('Updated read verification failed')
        if check.delete_one({'_id': token}).deleted_count != 1 or check.find_one({'_id': token}) is not None:
            raise RuntimeError('Delete verification failed')
        logger.info('Portfolio MongoDB CRUD smoke check: PASS')
    except Exception as exc:
        logger.error('Portfolio MongoDB CRUD smoke check: FAIL (%s)', type(exc).__name__)
    finally:
        try:
            check.delete_one({'_id': token})
        except Exception as exc:
            logger.error('Portfolio MongoDB smoke check cleanup: FAIL (%s)', type(exc).__name__)


def admin_auth(credentials: HTTPBasicCredentials|None=Depends(security)):
    password=os.getenv('ADMIN_PASSWORD')
    if not password or store is None:
        raise HTTPException(503,'Private content editing is not configured.')
    if not credentials or not secrets.compare_digest(credentials.username.encode(),os.getenv('ADMIN_USERNAME','deepika').encode()) or not secrets.compare_digest(credentials.password.encode(),password.encode()):
        raise HTTPException(401,'Owner authentication required.',headers={'WWW-Authenticate':'Basic realm="Portfolio Studio"'})
    return True

def require_same_origin(request:Request):
    origin=request.headers.get('origin')
    if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
        raise HTTPException(403,'Cross-origin mutation denied.')

@app.middleware('http')
async def headers(request:Request, call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    response.headers['X-Frame-Options']='DENY'
    if request.url.path.startswith('/admin'):response.headers['Cache-Control']='no-store'
    return response

@app.get('/')
def home(): return FileResponse(ROOT/'static'/'index.html')

@app.get('/health')
def health():return {'ok':True,'content_store_configured':store is not None}

@app.get('/api/portfolio')
def public():
    if not store: return {'items':[]}
    try:return {'items':store.list(public=True)}
    except Exception: return JSONResponse({'items':[]},status_code=503)

@app.get('/admin',dependencies=[Depends(admin_auth)])
def admin():return FileResponse(ROOT/'admin.html')

@app.get('/admin.js',dependencies=[Depends(admin_auth)])
def admin_script():return FileResponse(ROOT/'admin.js',media_type='text/javascript')

@app.get('/admin/api/items',dependencies=[Depends(admin_auth)])
def list_items():return {'items':store.list()}

def payload(entry):
    d=entry.model_dump()
    d['title']=d['title'].strip();d['description']=d['description'].strip()
    if not d['title'] or not d['description']:raise HTTPException(400,'Title and description are required.')
    d['updated_at']=datetime.now(timezone.utc).isoformat()
    return d

@app.post('/admin/api/items',dependencies=[Depends(admin_auth),Depends(require_same_origin)],status_code=201)
def create(entry:Entry):return {'id':store.save(payload(entry))}

@app.put('/admin/api/items/{entry_id}',dependencies=[Depends(admin_auth),Depends(require_same_origin)])
def update(entry_id:str,entry:Entry):
    if not store.save(payload(entry),entry_id):raise HTTPException(404,'Entry not found.')
    return {'id':entry_id}

@app.delete('/admin/api/items/{entry_id}',dependencies=[Depends(admin_auth),Depends(require_same_origin)])
def delete(entry_id:str):
    if not store.delete(entry_id):raise HTTPException(404,'Entry not found.')
    return {'deleted':True}
