import base64
import io
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from PIL import Image
import pytest
from tests.conftest import register


def image_data():
    out=io.BytesIO()
    Image.new('RGB',(40,30),'#254fd1').save(out,'PNG')
    return base64.b64encode(out.getvalue()).decode()

def upload(client,caption='A quiet afternoon'):
    r=client.post('/api/tools/upload_photo',json={'data':image_data(),'caption':caption})
    assert r.status_code==200,r.text
    return r.json()['photo_id']

def profile(client,**overrides):
    return {**client.get('/api/dashboard').json()['profile'],**overrides}

def test_account_lifecycle_and_password_hash(client,app):
    register(client)
    assert client.get('/api/dashboard').json()['profile']['name']=='Alex Morgan'
    assert 'HttpOnly' in client.cookies.get('folio_session','') or client.cookies.get('folio_session')
    token=client.cookies.get('folio_session')
    with sqlite3.connect(app.state.db_path) as c:
        hashed=c.execute('SELECT password FROM users').fetchone()[0]
        assert hashed.startswith('$argon2') and 'passphrase' not in hashed
        assert c.execute('SELECT token FROM sessions').fetchone()[0]!=token
    assert client.post('/api/logout',json={}).status_code==200
    client.cookies.set('folio_session',token)
    assert client.get('/api/dashboard').status_code==401
    client.cookies.clear()
    assert client.post('/api/login',json={'email':'ONE@example.test','password':'a-long-test-passphrase'}).status_code==200
    assert client.get('/api/dashboard').json()['email']=='one@example.test'

def test_auth_failures(client):
    register(client)
    assert client.post('/api/register',json={'name':'X','email':'one@example.test','password':'a-long-test-passphrase'}).status_code==409
    assert client.post('/api/login',json={'email':'one@example.test','password':'wrong-password-value'}).status_code==401
    assert client.post('/api/register',json={'name':'X','email':'bad','password':'short'}).status_code==422
    assert client.post('/api/register',json={'name':' ','email':'new@example.test','password':'a-long-test-passphrase'}).status_code==422

def test_profile_persistence_and_stale_update(client):
    register(client)
    data=profile(client,headline='Photographer',about='<script>alert(1)</script>',location='London',interests='Art, walks')
    r=client.post('/api/tools/update_profile',json=data)
    assert r.status_code==200 and r.json()['version']==1
    assert client.post('/api/tools/update_profile',json=data).status_code==409
    actual=client.get('/api/dashboard').json()
    assert actual['profile']['headline']=='Photographer'
    assert actual['profile']['about']=='<script>alert(1)</script>'
    assert actual['events'][0]['id']==r.json()['trace_id']
    assert 'about' not in actual['events'][0]
    assert client.post('/api/tools/update_profile',json=profile(client,name='x'*81)).status_code==422
    assert client.post('/api/tools/update_profile',json=profile(client,user_id='someone')).status_code==422

def test_owner_isolation(client,app):
    register(client)
    pid=upload(client)
    a=client.get('/api/dashboard').json()
    with TestClient(app,headers={'X-Requested-With':'profile-studio'}) as other:
        register(other,'two@example.test','Sam')
        b=other.get('/api/dashboard').json()
        assert b['photos']==[] and b['profile']['name']=='Sam'
        assert other.get('/api/photos/'+pid).status_code==404
        assert other.post('/api/tools/delete_photo',json={'photo_id':pid}).status_code==404
        assert other.post('/api/tools/update_profile',json=profile(other,name='Changed')).status_code==200
    assert client.get('/api/dashboard').json()['profile']==a['profile']
    assert client.get('/api/photos/'+pid).status_code==200

def test_csrf_origin_and_missing_login(client):
    assert client.get('/api/dashboard').status_code==401
    assert client.post('/api/tools/delete_photo',json={'photo_id':'a'*32}).status_code==401
    register(client)
    args=profile(client)
    assert client.post('/api/tools/update_profile',json=args,headers={'X-CSRF-Token':''}).status_code==403
    assert client.post('/api/tools/update_profile',json=args,headers={'Origin':'https://evil.example'}).status_code==403
    assert client.post('/api/tools/update_profile',json=args,headers={'X-Requested-With':''}).status_code==403
    assert client.post('/api/tools/update_profile',json=args,headers={'Origin':'http://testserver'}).status_code==200

def test_upload_validation_reencoding_delete(client):
    register(client)
    pid=upload(client,'<img onerror=alert(1)>')
    response=client.get('/api/photos/'+pid)
    assert response.headers['content-type']=='image/jpeg'
    with Image.open(io.BytesIO(response.content)) as im:
        assert im.format=='JPEG' and im.size==(40,30) and not im.getexif()
    for invalid in ['!',base64.b64encode(b'<svg></svg>').decode(),'']:
        assert client.post('/api/tools/upload_photo',json={'data':invalid,'caption':''}).status_code==422
    assert client.post('/api/tools/delete_photo',json={'photo_id':pid}).status_code==200
    assert client.get('/api/photos/'+pid).status_code==404
    assert client.post('/api/tools/delete_photo',json={'photo_id':pid}).status_code==404

def test_upload_dimensions_size_and_quota(client,app):
    register(client)
    huge=base64.b64encode(b'a'*5_000_001).decode()
    assert client.post('/api/tools/upload_photo',json={'data':huge}).status_code==413
    out=io.BytesIO();Image.new('1',(5000,4100)).save(out,'PNG')
    assert client.post('/api/tools/upload_photo',json={'data':base64.b64encode(out.getvalue()).decode()}).status_code==422
    with sqlite3.connect(app.state.db_path) as c:
        uid=c.execute('SELECT id FROM users').fetchone()[0]
        c.executemany('INSERT INTO photos VALUES(?,?,?,?,?)',[(str(i).zfill(32),uid,'',b'x',time.time()) for i in range(50)])
    assert client.post('/api/tools/upload_photo',json={'data':image_data()}).status_code==409

def test_body_limit_and_content_type(client):
    assert client.post('/api/register',content='x'*7_100_001,headers={'Content-Type':'application/json'}).status_code==413
    assert client.post('/api/register',content='hello',headers={'Content-Type':'text/plain'}).status_code==415

def test_settings_contract_and_unknown_tool(client):
    register(client)
    args={'interval':3,'speak_captions':True,'rate':1.5,'voice':'test-voice'}
    assert client.post('/api/tools/save_automation',json=args).status_code==200
    assert client.get('/api/dashboard').json()['settings']==args
    for field,value in [('interval',0),('interval',True),('interval','5'),('rate',3),('speak_captions','yes')]:
        assert client.post('/api/tools/save_automation',json={**args,field:value}).status_code==422
    assert client.post('/api/tools/run_shell',json={'command':'anything'}).status_code==404
    contracts=client.get('/api/tools').json()
    assert set(contracts)=={'update_profile','save_automation','upload_photo','delete_photo'}
    assert all(s['additionalProperties'] is False for s in contracts.values())

def test_session_expiration_and_cookies(client,app):
    result=client.post('/api/register',json={'name':'A','email':'a@example.test','password':'a-long-test-passphrase'})
    cookie=result.headers['set-cookie']
    assert 'HttpOnly' in cookie and 'SameSite=strict' in cookie and 'Max-Age=604800' in cookie
    with sqlite3.connect(app.state.db_path) as c:c.execute('UPDATE sessions SET expires=?',(time.time()-1,))
    assert client.get('/api/dashboard').status_code==401
    assert client.get('/api/session').json()=={'authenticated':False}

def test_concurrent_version_guard(client,app):
    register(client)
    data=profile(client,headline='One writer wins')
    token=client.cookies.get('folio_session');csrf=client.headers['X-CSRF-Token']
    def update(_):
        with TestClient(app,headers={'X-Requested-With':'profile-studio','X-CSRF-Token':csrf},cookies={'folio_session':token}) as peer:
            return peer.post('/api/tools/update_profile',json=data).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:assert sorted(pool.map(update,range(2)))==[200,409]
    assert client.get('/api/dashboard').json()['profile']['version']==1

def test_auth_rate_limit(client):
    for _ in range(10):
        assert client.post('/api/login',json={'email':'missing@example.test','password':'a-long-test-passphrase'}).status_code==401
    assert client.post('/api/login',json={'email':'missing@example.test','password':'a-long-test-passphrase'}).status_code==429

def test_headers_static_and_no_path_traversal(client):
    r=client.get('/')
    assert r.status_code==200
    assert "script-src 'self'" in r.headers['content-security-policy']
    assert r.headers['cache-control']=='no-store'
    assert client.get('/assets/app.js').status_code==200
    assert client.get('/assets/%2e%2e/backend/app.py').status_code==404

def test_password_whitespace_is_preserved(client):
    password='  a-long-passphrase  '
    assert client.post('/api/register',json={'name':'  Alex  ','email':' alex@example.test ','password':password}).status_code==201
    assert client.post('/api/login',json={'email':'alex@example.test','password':password.strip()}).status_code==401
    assert client.post('/api/login',json={'email':'alex@example.test','password':password}).status_code==200
    assert client.get('/api/dashboard').json()['profile']['name']=='Alex'

def test_secure_cookie_mode(client,monkeypatch):
    monkeypatch.setenv('PROFILE_SECURE_COOKIE','1')
    r=client.post('/api/register',json={'name':'A','email':'secure@example.test','password':'a-long-test-passphrase'})
    assert 'Secure' in r.headers['set-cookie']

def test_schema_restart_and_backup(client,app,tmp_path):
    import subprocess,sys
    from backend.app import create_app
    register(client)
    pid=upload(client)
    destination=tmp_path/'backup.sqlite3'
    result=subprocess.run([sys.executable,'scripts/backup.py',str(app.state.db_path),str(destination)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    with sqlite3.connect(destination) as c:
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('SELECT id FROM photos').fetchone()[0]==pid
    restarted=create_app(app.state.db_path.parent)
    with TestClient(restarted,headers={'X-Requested-With':'profile-studio'},cookies=dict(client.cookies)) as peer:
        assert peer.get('/api/dashboard').json()['photos'][0]['id']==pid
