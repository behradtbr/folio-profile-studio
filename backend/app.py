"""Owner-scoped profile tools and same-origin website."""
import base64
import binascii
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
import warnings
from collections import defaultdict, deque
from contextlib import contextmanager

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHash
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError, ImageOps
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

ROOT = Path(__file__).resolve().parents[1]
PASSWORDS = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY_HASH = PASSWORDS.hash('timing-defense-not-an-account')
MAX_BODY = 7_100_000
Image.MAX_IMAGE_PIXELS = 20_000_000

class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Credentials(Contract):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: str = Field(max_length=254)
    password: str = Field(min_length=12, max_length=128)
    @field_validator('email')
    @classmethod
    def email_valid(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('Enter a valid email address')
        return value

class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80)
    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if not value.strip():
            raise ValueError("Enter your name")
        return value.strip()

class Profile(Contract):
    name: str = Field(min_length=1, max_length=80)
    headline: str = Field(default='', max_length=160)
    location: str = Field(default='', max_length=120)
    about: str = Field(default='', max_length=5000)
    interests: str = Field(default='', max_length=500)
    version: StrictInt = Field(ge=0)

class Automation(Contract):
    interval: StrictInt = Field(ge=3, le=30)
    speak_captions: StrictBool
    rate: float = Field(ge=0.5, le=2)
    voice: str = Field(default='', max_length=300)

class Upload(Contract):
    data: str = Field(max_length=7_000_000)
    caption: str = Field(default='', max_length=300)

class PhotoId(Contract):
    photo_id: str = Field(pattern=r'^[a-f0-9]{32}$')

TOOLS = {'update_profile': Profile, 'save_automation': Automation, 'upload_photo': Upload, 'delete_photo': PhotoId}


def create_app(data_dir=None):
    directory = Path(data_dir or os.getenv('PROFILE_DATA_DIR', ROOT / 'data')).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    db_path = directory / 'profile.sqlite3'
    @contextmanager
    def db():
        conn = sqlite3.connect(db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        try:
            with conn:
                yield conn
        finally:
            conn.close()
    with db() as c:
        c.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS profiles(user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,data TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,csrf TEXT NOT NULL,expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS photos(id TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,caption TEXT NOT NULL,image BLOB NOT NULL,created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS photos_owner ON photos(user_id);
        CREATE TABLE IF NOT EXISTS settings(user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,tool TEXT NOT NULL,created REAL NOT NULL);
        PRAGMA user_version=1;
        ''')
    app = FastAPI(title='Folio Profile Studio', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db_path = db_path
    attempts = defaultdict(deque)
    rate_lock = threading.Lock()

    @app.middleware('http')
    async def security(request, call_next):
        # Bound the stream itself, not only the caller-controlled Content-Length.
        if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
            origin = request.headers.get('origin')
            if request.headers.get('x-requested-with') != 'profile-studio' or (origin and origin != str(request.base_url).rstrip('/')):
                return JSONResponse({'detail': 'Same-origin request required'}, status_code=403)
            if request.headers.get('content-type', '').split(';')[0] != 'application/json':
                return JSONResponse({'detail': 'JSON required'}, status_code=415)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > MAX_BODY:
                    return JSONResponse({'detail': 'Upload exceeds request limit'}, status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        response.headers.update({
            'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
            'X-Frame-Options': 'DENY', 'Cache-Control': 'no-store',
            'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            'Permissions-Policy': 'camera=(), microphone=(), geolocation=()'
        })
        return response

    def rate_limit(request, bucket, count=10):
        key = (request.client.host if request.client else 'unknown', bucket)
        now = time.monotonic()
        with rate_lock:
            # Clean inactive keys and bound memory for the single-process prototype.
            for old in list(attempts):
                if not attempts[old] or attempts[old][-1] < now - 60:
                    del attempts[old]
            if key not in attempts and len(attempts) >= 5000:
                raise HTTPException(429, 'Server busy; try again in one minute')
            q = attempts[key]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= count:
                raise HTTPException(429, 'Too many requests; try again in one minute')
            q.append(now)

    def session(request, mutation=False):
        raw = request.cookies.get('folio_session', '')
        with db() as c:
            row = c.execute('SELECT * FROM sessions WHERE token=? AND expires>?', (hashlib.sha256(raw.encode()).hexdigest(), time.time())).fetchone()
        if not row:
            raise HTTPException(401, 'Please log in to continue')
        if mutation and not secrets.compare_digest(request.headers.get('x-csrf-token', ''), row['csrf']):
            raise HTTPException(403, 'Session verification failed; reload and try again')
        return dict(row)

    def set_session(user_id, response):
        raw, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with db() as c:
            c.execute('DELETE FROM sessions WHERE expires<?', (time.time(),))
            c.execute('INSERT INTO sessions VALUES(?,?,?,?)', (hashlib.sha256(raw.encode()).hexdigest(), user_id, csrf, time.time()+604800))
        response.set_cookie('folio_session', raw, httponly=True, secure=os.getenv('PROFILE_SECURE_COOKIE') == '1', samesite='strict', max_age=604800, path='/')

    @app.get('/api/health')
    def health():
        with db() as c:
            c.execute('SELECT 1').fetchone()
        return {'status': 'ok', 'schema': 1}

    @app.post('/api/register', status_code=201)
    def register(body: Registration, request: Request):
        rate_limit(request, 'auth')
        uid = secrets.token_hex(16)
        hashed = PASSWORDS.hash(body.password)
        profile = {'name': body.name, 'headline': '', 'location': '', 'about': '', 'interests': ''}
        try:
            with db() as c:
                c.execute('INSERT INTO users VALUES(?,?,?)', (uid, body.email, hashed))
                c.execute('INSERT INTO profiles(user_id,data) VALUES(?,?)', (uid, json.dumps(profile)))
                c.execute('INSERT INTO settings VALUES(?,?)', (uid, json.dumps({'interval': 5, 'speak_captions': False, 'rate': 1, 'voice': ''})))
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'An account already uses this email. Log in instead.')
        response = JSONResponse({'ok': True}, status_code=201)
        set_session(uid, response)
        return response

    @app.post('/api/login')
    def login(body: Credentials, request: Request):
        rate_limit(request, 'auth')
        with db() as c:
            user = c.execute('SELECT * FROM users WHERE email=?', (body.email,)).fetchone()
        try:
            PASSWORDS.verify(user['password'] if user else DUMMY_HASH, body.password)
            if not user:
                raise HTTPException(401, 'Email or password is incorrect')
        except (VerificationError, InvalidHash):
            raise HTTPException(401, 'Email or password is incorrect')
        response = JSONResponse({'ok': True})
        set_session(user['id'], response)
        return response

    @app.get('/api/session')
    def current(request: Request):
        try:
            s = session(request)
        except HTTPException:
            return {'authenticated': False}
        return {'authenticated': True, 'csrf': s['csrf']}

    @app.post('/api/logout')
    def logout(request: Request):
        s = session(request, True)
        with db() as c:
            c.execute('DELETE FROM sessions WHERE token=?', (s['token'],))
        response = JSONResponse({'ok': True})
        response.delete_cookie('folio_session', path='/')
        return response

    @app.get('/api/dashboard')
    def dashboard(request: Request):
        uid = session(request)['user_id']
        with db() as c:
            profile = c.execute('SELECT * FROM profiles WHERE user_id=?', (uid,)).fetchone()
            email = c.execute('SELECT email FROM users WHERE id=?', (uid,)).fetchone()['email']
            photos = [dict(r) for r in c.execute('SELECT id,caption,created FROM photos WHERE user_id=? ORDER BY created,id', (uid,))]
            settings = json.loads(c.execute('SELECT data FROM settings WHERE user_id=?', (uid,)).fetchone()['data'])
            events = [dict(r) for r in c.execute('SELECT id,tool,created FROM events WHERE user_id=? ORDER BY created DESC LIMIT 10', (uid,))]
        return {'profile': {**json.loads(profile['data']), 'version': profile['version']}, 'email': email, 'photos': photos, 'settings': settings, 'events': events}

    @app.get('/api/photos/{photo_id}')
    def photo(photo_id: str, request: Request):
        uid = session(request)['user_id']
        with db() as c:
            row = c.execute('SELECT image FROM photos WHERE id=? AND user_id=?', (photo_id, uid)).fetchone()
        if not row:
            raise HTTPException(404, 'Photo not found')
        return Response(row['image'], media_type='image/jpeg')

    @app.get('/api/tools')
    def contracts(request: Request):
        session(request)
        return {name: model.model_json_schema() for name, model in TOOLS.items()}

    @app.post('/api/tools/{name}')
    async def execute(name: str, request: Request):
        s = session(request, True)
        rate_limit(request, 'tools', 120)
        if name not in TOOLS:
            raise HTTPException(404, 'Unknown tool')
        try:
            raw = await request.json()
            args = TOOLS[name].model_validate(raw)
        except (ValueError, TypeError):
            raise HTTPException(422, 'Invalid fields; check lengths, values and required fields')
        uid, trace = s['user_id'], secrets.token_hex(16)
        image_data = None
        if name == 'upload_photo':
            try:
                image_data = base64.b64decode(args.data, validate=True)
                if len(image_data) > 5_000_000:
                    raise HTTPException(413, 'Choose an image smaller than 5 MB')
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    im = Image.open(io.BytesIO(image_data))
                with im:
                    if im.format not in ('JPEG', 'PNG', 'WEBP'):
                        raise HTTPException(422, 'Use a JPEG, PNG or WebP image')
                    if im.width * im.height > 20_000_000:
                        raise HTTPException(422, 'Image dimensions are too large')
                    im.load()
                    im = ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail((2400, 2400))
                    out = io.BytesIO()
                    im.save(out, format='JPEG', quality=88)
                    image_data = out.getvalue()
            except (binascii.Error, ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
                raise HTTPException(422, 'Cannot read this image; use a valid JPEG, PNG or WebP')
        result = {'ok': True, 'trace_id': trace}
        with db() as c:
            if name == 'update_profile':
                data = args.model_dump(exclude={'version'})
                updated = c.execute('UPDATE profiles SET data=?,version=version+1 WHERE user_id=? AND version=?', (json.dumps(data), uid, args.version))
                if updated.rowcount != 1:
                    raise HTTPException(409, 'Profile changed in another tab. Reload before saving.')
                result['version'] = args.version + 1
            elif name == 'save_automation':
                c.execute('UPDATE settings SET data=? WHERE user_id=?', (args.model_dump_json(), uid))
            elif name == 'upload_photo':
                if c.execute('SELECT count(*) FROM photos WHERE user_id=?', (uid,)).fetchone()[0] >= 50:
                    raise HTTPException(409, 'Gallery limit reached (50 photos). Delete a photo first.')
                photo_id = secrets.token_hex(16)
                c.execute('INSERT INTO photos VALUES(?,?,?,?,?)', (photo_id, uid, args.caption, image_data, time.time()))
                result['photo_id'] = photo_id
            elif name == 'delete_photo':
                deleted = c.execute('DELETE FROM photos WHERE id=? AND user_id=?', (args.photo_id, uid))
                if not deleted.rowcount:
                    raise HTTPException(404, 'Photo not found')
            c.execute('INSERT INTO events VALUES(?,?,?,?)', (trace, uid, name, time.time()))
            # Keep bounded per-owner history; no profile text or image content in events.
            c.execute('DELETE FROM events WHERE user_id=? AND id NOT IN (SELECT id FROM events WHERE user_id=? ORDER BY created DESC LIMIT 100)', (uid, uid))
        return result

    app.mount('/assets', StaticFiles(directory=ROOT / 'frontend'), name='assets')
    @app.get('/')
    def index():
        return FileResponse(ROOT / 'frontend/index.html')
    return app

app = create_app()
