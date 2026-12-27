import contextlib, hashlib, hmac, json, os, secrets, sqlite3
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from . import core, db, agent
from .mcp_server import mcp

db.init()
mcp_app = mcp.streamable_http_app()

@contextlib.asynccontextmanager
async def life(app):
    async with mcp.session_manager.run(): yield

app = FastAPI(lifespan=life)
CHATS = {}

def hashpw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.scrypt(pw.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()

def new_user(email, pw, profile):
    token = secrets.token_urlsafe(24)
    with db.conn() as c:
        c.execute("INSERT INTO users(email,pw,token,profile) VALUES(?,?,?,?)", (email, hashpw(pw), token, json.dumps(profile)))
    return {"token": token}

def me(authorization):
    r = core.rows("SELECT * FROM users WHERE token=?", (authorization or "").removeprefix("Bearer "))
    if not r: raise HTTPException(401, "Please log in")
    return r[0]["id"], json.loads(r[0]["profile"]), r[0]["token"]

def clean(p):
    if p.get("diet") not in ("veg","jain","eggetarian","nonveg"): raise HTTPException(422, "Invalid diet")
    return {k: p.get(k) for k in ("diet","allergens","city","budget","address","lat","lng")} | {"allergens": p.get("allergens") or []}

@app.post("/api/eval/token")
async def eval_token(req: Request):
    return new_user(f"eval-{secrets.token_hex(6)}@test", secrets.token_hex(8), clean(await req.json()))

@app.post("/api/signup")
async def signup(req: Request):
    b = await req.json()
    if len(b.get("password","")) < 8 or "@" not in b.get("email",""): raise HTTPException(422, "Enter an email and a password of 8+ characters")
    try: return new_user(b["email"], b["password"], clean(b.get("profile",{})))
    except sqlite3.IntegrityError: raise HTTPException(409, "Email already registered")

@app.post("/api/login")
async def login(req: Request):
    b = await req.json()
    r = core.rows("SELECT * FROM users WHERE email=?", b.get("email",""))
    if not r or not hmac.compare_digest(hashpw(b.get("password",""), r[0]["pw"].split(":")[0]), r[0]["pw"]):
        raise HTTPException(401, "Wrong email or password")
    return {"token": r[0]["token"]}

@app.get("/api/search")
def search(query: str = "", cuisine: str = "", max_price: float | None = None, min_rating: float = 0,
           max_eta: int | None = None, authorization: str = Header(None)):
    return core.search(me(authorization)[1], query, cuisine, max_price, min_rating, max_eta)

@app.get("/api/cart")
def cart(authorization: str = Header(None)):
    uid, p, _ = me(authorization); return core.cart(uid, p)

@app.post("/api/chat")
async def chat(req: Request, authorization: str = Header(None)):
    _, _, token = me(authorization)
    msg = str((await req.json()).get("message",""))[:1000]
    history = CHATS.setdefault(token, [])
    history.append({"role": "user", "content": msg})
    async def stream():
        start = len(history)
        try:
            async for e in agent.run(token, history): yield json.dumps(e) + "\n"
        except Exception as ex:
            del history[start-1:]
            print("chat error:", repr(ex))
            yield json.dumps({"type": "reply", "text": "Server error, please try again."}) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")

@app.get("/")
def home(): return FileResponse("static/index.html")

app.mount("/", mcp_app)

with contextlib.suppress(sqlite3.IntegrityError):
    new_user("demo@twiggy.test", "demo12345", {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500, "address": "Indiranagar"})
