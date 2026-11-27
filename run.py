import argparse, getpass, os
import uvicorn
from app.config import Settings

def main():
    p=argparse.ArgumentParser(); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=int(os.environ.get('PORT',8000))); p.add_argument('--cert'); p.add_argument('--key'); p.add_argument('--init-only',action='store_true'); a=p.parse_args()
    cfg=Settings.env()
    if bool(a.cert)!=bool(a.key): p.error('Provide both --cert and --key')
    if a.host not in ('localhost','127.0.0.1','::1') and not (a.cert or cfg.cloud): p.error('LAN requires trusted TLS (--cert and --key)')
    if not cfg.password and not cfg.cloud:
        os.environ['SV_ADMIN_PASSWORD']=getpass.getpass('Administrator password (14+ characters): ')
    if a.init_only:
        import asyncio
        from app.main import create_app
        async def init():
            app=create_app()
            async with app.router.lifespan_context(app): pass
        asyncio.run(init()); return
    uvicorn.run('app.main:create_app',factory=True,host=a.host,port=a.port,ssl_certfile=a.cert,ssl_keyfile=a.key,access_log=False,proxy_headers=cfg.cloud)
if __name__=='__main__': main()
