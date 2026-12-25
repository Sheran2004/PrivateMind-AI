"""Isolated multi-account cloud edition. Does not import the desktop vault."""
import os
import json
import base64
import sqlite3
import secrets
import hashlib
import hmac
import time
import re
import asyncio
import threading
from pathlib import Path
from collections import defaultdict, deque
from contextlib import closing
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from pydantic import BaseModel, Field

APP_ORIGIN = os.environ.get("PRIVATEMIND_CLOUD_ORIGIN", "")
DB = Path(os.environ.get("PRIVATEMIND_CLOUD_DB", "cloud-data/cloud.sqlite3"))
KEY_TEXT = os.environ.get("PRIVATEMIND_CLOUD_KEY", "")
OLLAMA = os.environ.get("PRIVATEMIND_OLLAMA_URL", "http://ollama:11434").rstrip("/")
MODEL = os.environ.get("PRIVATEMIND_CLOUD_MODEL", "qwen2.5:1.5b")
DIST = Path(os.environ.get("PRIVATEMIND_FRONTEND_DIST", "frontend/dist"))
SESSION_TTL = 3600
MAX_STATE = 512 * 1024
MAX_USERS = int(os.environ.get("PRIVATEMIND_MAX_USERS", "100"))
COOKIE = "__Host-privatemind"
if not re.fullmatch(r"[0-9a-fA-F]{64}", KEY_TEXT):
    raise RuntimeError("Set PRIVATEMIND_CLOUD_KEY to a persistent 32-byte hex key.")
KEY = bytes.fromhex(KEY_TEXT)
u = urlsplit(APP_ORIGIN)
if u.scheme != "https" or not u.hostname or u.username or u.password or u.path or u.query or u.fragment:
    raise RuntimeError("Set PRIVATEMIND_CLOUD_ORIGIN to the exact HTTPS production origin.")

DB.parent.mkdir(parents=True, exist_ok=True)
def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

with closing(db()) as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt BLOB NOT NULL,password_hash BLOB NOT NULL,state BLOB NOT NULL,revision INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires INTEGER NOT NULL);
    """)
    c.commit()

app = FastAPI(title="PrivateMind Cloud", docs_url=None, redoc_url=None, openapi_url=None)
limits = defaultdict(deque)
rate_lock = threading.Lock()

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({'detail': 'Invalid request data.'}, status_code=422)
gate = asyncio.Semaphore(1)

def default_state():
    return {"conversations": [], "documents": [], "memories": [], "settings": {"memory": False, "privacy": True}}

def account_key(uid):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=uid.encode(),info=b"privatemind-cloud-state-v1").derive(KEY)

def encode(uid, data):
    raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
    if len(raw)>MAX_STATE:
        raise HTTPException(413,"Workspace storage limit reached.")
    nonce=os.urandom(12)
    return nonce+AESGCM(account_key(uid)).encrypt(nonce,raw,uid.encode())

def decode(uid, blob):
    return json.loads(AESGCM(account_key(uid)).decrypt(blob[:12],blob[12:],uid.encode()))

def password_digest(password, salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,dklen=32,maxmem=64*1024*1024)

def identifier(token):
    return hashlib.sha256(token.encode()).hexdigest()

def rate(request, bucket, cap, period):
    with rate_lock:
        _rate(request, bucket, cap, period)

def _rate(request, bucket, cap, period):
    # Single-instance beta. Reverse proxy must add its own distributed abuse controls.
    ip=request.client.host if request.client else "unknown"
    now=time.monotonic()
    k=(bucket,ip)
    if len(limits)>5000 and k not in limits:
        for old in list(limits):
            if not limits[old] or now-limits[old][-1]>3600:
                limits.pop(old,None)
        if len(limits)>5000:
            raise HTTPException(429,"Too many requests.")
    q=limits[k]
    while q and now-q[0]>period:q.popleft()
    if len(q)>=cap:raise HTTPException(429,"Try again later.")
    q.append(now)

@app.middleware("http")
async def protect(request, call_next):
    if request.url.path.startswith("/api/"):
        if request.method not in {"GET","HEAD","OPTIONS"} and request.headers.get("origin")!=APP_ORIGIN:
            return JSONResponse({"detail":"Origin not allowed."},403,headers={"Cache-Control":"no-store"})
        length=request.headers.get("content-length")
        if request.method in {"POST","PUT","PATCH"} and (length is None or not length.isdecimal() or int(length)>MAX_STATE*2):
            return JSONResponse({"detail":"Request too large or missing length."},413)
    try:
        response=await call_next(request)
    except Exception:
        response=JSONResponse({"detail":"Request failed."},500)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    return response

class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=12,max_length=128)

def new_session(c, uid, response):
    token=secrets.token_urlsafe(32)
    now=int(time.time())
    c.execute("DELETE FROM sessions WHERE expires<=?",(now,))
    c.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
    c.execute("INSERT INTO sessions VALUES(?,?,?)",(identifier(token),uid,now+SESSION_TTL))
    response.set_cookie(COOKIE,token,httponly=True,secure=True,samesite="strict",path="/",max_age=SESSION_TTL)

def user(request):
    token=request.cookies.get(COOKIE,"")
    if not token or len(token)>128:raise HTTPException(401,"Sign in required.")
    with closing(db()) as c:
        row=c.execute("SELECT user_id FROM sessions WHERE token_hash=? AND expires>?",(identifier(token),int(time.time()))).fetchone()
    if not row:raise HTTPException(401,"Session expired.")
    return row["user_id"]

@app.post("/api/register")
def register(credentials:Credentials, request:Request, response:Response):
    rate(request,"register",6,3600)
    email=credentials.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):raise HTTPException(400,"Enter a valid email.")
    uid=secrets.token_hex(16);salt=os.urandom(16);digest=password_digest(credentials.password,salt)
    with closing(db()) as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]>=MAX_USERS:
            raise HTTPException(503,"Beta registration capacity reached.")
        try:c.execute("INSERT INTO users VALUES(?,?,?,?,?,0)",(uid,email,salt,digest,encode(uid,default_state())))
        except sqlite3.IntegrityError:raise HTTPException(409,"Unable to register with these details.")
        new_session(c,uid,response);c.commit()
    return {"ok":True}

@app.post("/api/login")
def login(credentials:Credentials,request:Request,response:Response):
    rate(request,"login",12,300)
    with closing(db()) as c:
        row=c.execute("SELECT id,salt,password_hash FROM users WHERE email=?",(credentials.email.strip().lower(),)).fetchone()
        actual=password_digest(credentials.password,row["salt"] if row else b"\0"*16)
        if row is None or not hmac.compare_digest(actual,row["password_hash"]):
            raise HTTPException(401,"Invalid credentials.")
        new_session(c,row["id"],response);c.commit()
    return {"ok":True}

@app.post("/api/logout")
def logout(request:Request,response:Response):
    token=request.cookies.get(COOKIE,"")
    if token:
        with closing(db()) as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?",(identifier(token),));c.commit()
    response.delete_cookie(COOKIE,path="/",secure=True,httponly=True,samesite="strict")
    return {"ok":True}

@app.get("/api/workspace")
def get_workspace(request:Request):
    uid=user(request)
    with closing(db()) as c:
        row=c.execute("SELECT state,revision FROM users WHERE id=?",(uid,)).fetchone()
    return {"state":decode(uid,row["state"]),"revision":row["revision"]}

class Save(BaseModel):
    state:dict
    revision:int=Field(ge=0)

def check_state(state):
    if set(state)!={"conversations","documents","memories","settings"} or not isinstance(state["settings"],dict):
        raise HTTPException(400,"Invalid workspace format.")
    if any(not isinstance(state[k],list) or len(state[k])>500 for k in ("conversations","documents","memories")):
        raise HTTPException(400,"Invalid workspace collections.")

@app.put("/api/workspace")
def save_workspace(payload:Save,request:Request):
    uid=user(request);check_state(payload.state)
    encrypted=encode(uid,payload.state)
    with closing(db()) as c:
        updated=c.execute("UPDATE users SET state=?,revision=revision+1 WHERE id=? AND revision=?",(encrypted,uid,payload.revision))
        if updated.rowcount!=1:raise HTTPException(409,"Workspace changed in another tab. Reload before saving.")
        c.commit()
    return {"revision":payload.revision+1}

class Message(BaseModel):
    role:str
    content:str=Field(min_length=1,max_length=6000)
class Chat(BaseModel):
    messages:list[Message]=Field(min_length=1,max_length=14)

@app.post("/api/chat")
async def chat(payload:Chat,request:Request):
    user(request);rate(request,"chat",30,3600)
    if any(m.role not in ("system","user","assistant") for m in payload.messages) or payload.messages[-1].role!="user" or sum(len(m.content) for m in payload.messages)>12000:
        raise HTTPException(400,"Invalid or oversized chat context.")
    if gate.locked():raise HTTPException(503,"AI server busy. Retry shortly.")
    async with gate:
        try:
            async with httpx.AsyncClient(timeout=120,trust_env=False) as client:
                result=await client.post(OLLAMA+"/api/chat",json={"model":MODEL,"messages":[m.model_dump() for m in payload.messages],"stream":False,"options":{"num_ctx":4096,"num_predict":384}})
                result.raise_for_status()
                answer=result.json()["message"]["content"]
        except (httpx.HTTPError,KeyError,ValueError):
            raise HTTPException(503,"Hosted AI unavailable. Check server model installation.") from None
    if not isinstance(answer,str) or not answer.strip():raise HTTPException(502,"Invalid AI response.")
    return {"answer":answer[:16000],"model":MODEL}

@app.get("/api/health")
def health():return {"status":"healthy","edition":"cloud"}

if (DIST/"assets").is_dir():app.mount("/assets",StaticFiles(directory=DIST/"assets"),name="assets")
@app.get("/")
def index():
    if not (DIST/"index.html").is_file():raise HTTPException(503,"Build the cloud frontend first.")
    return FileResponse(DIST/"index.html",headers={"Cache-Control":"no-store"})
