import asyncio, logging, time
from contextlib import contextmanager,asynccontextmanager,suppress
from pathlib import Path
from threading import RLock
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, delete
from .config import Settings
from .db import Base, User, Device, Invite, Session, Reading, Event, connect
from .routes import create_router
from .security import Guard, hasher, verify
from .rules import update_health

WEB=Path(__file__).resolve().parents[1]/'web'

def create_app(settings=None):
    cfg=settings or Settings.env(); lock=RLock(); guard=Guard(); boot=time.monotonic()
    engine,factory=connect(cfg.url)
    @contextmanager
    def tx():
        with lock, factory.begin() as db: yield db
    def sweep(clean):
        now=time.time()
        with tx() as db:
            for d in db.scalars(select(Device).where(Device.state=='approved')): update_health(db,d,now,cfg)
            if clean:
                cutoff=now-86400*cfg.retention
                for d in db.scalars(select(Device)):
                    remaining={k:v for k,v in d.latest.items() if v["received"]>=cutoff}
                    if remaining!=d.latest: d.latest=remaining
                for model,col,limit in ((Reading,Reading.received,cutoff),(Event,Event.at,cutoff),(Invite,Invite.expires,now),(Session,Session.expires,now)):
                    db.execute(delete(model).where(col<limit))
    async def worker():
        last=0
        while True:
            try:
                now=time.monotonic(); clean=not last or now-last>300
                await asyncio.to_thread(sweep,clean)
                if clean: last=now
            except Exception as exc: logging.error('Housekeeping: %s',type(exc).__name__)
            await asyncio.sleep(3)
    @asynccontextmanager
    async def life(_):
        if len(cfg.password)<14 or len(cfg.password)>256: raise RuntimeError('Set SV_ADMIN_PASSWORD (14–256 characters)')
        Base.metadata.create_all(engine)
        with tx() as db:
            u=db.get(User,'admin')
            if not u: db.add(User(id='admin',label='Administrator',password=hasher.hash(cfg.password)))
            elif not verify(u.password,cfg.password):
                u.password=hasher.hash(cfg.password); db.execute(delete(Session))
        job=asyncio.create_task(worker())
        try: yield
        finally:
            job.cancel()
            with suppress(asyncio.CancelledError): await job
            engine.dispose()
    app=FastAPI(title='AlFarouqAI SmartVerse',version='1.0.0',lifespan=life,docs_url=None,redoc_url=None,openapi_url='/api/openapi.json')
    @app.exception_handler(RequestValidationError)
    async def invalid(req,exc):
        return JSONResponse({'detail':[{'field':list(x['loc']),'type':x['type']} for x in exc.errors()]},422)
    @app.middleware('http')
    async def headers(req:Request,call):
        early=None
        if req.method in ('POST','PUT','PATCH'):
            b=bytearray()
            async for chunk in req.stream():
                if len(b)+len(chunk)>32768:
                    early=JSONResponse({'detail':'Payload too large'},413); break
                b.extend(chunk)
            if early is None: req._body=bytes(b)
        resp=early if early is not None else await call(req)
        resp.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Permissions-Policy':'geolocation=(self), accelerometer=(self), gyroscope=(self), magnetometer=(self)','Content-Security-Policy':"default-src 'self'; img-src 'self' blob:; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"})
        return resp
    app.include_router(create_router(tx,cfg,guard,boot))
    @app.get('/',include_in_schema=False)
    def home(): return FileResponse(WEB/'index.html')
    app.mount('/static',StaticFiles(directory=WEB),name='static')
    return app
