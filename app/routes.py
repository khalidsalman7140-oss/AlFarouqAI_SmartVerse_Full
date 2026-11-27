import io, time
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select, update, delete, func
import qrcode
from qrcode.image.svg import SvgPathImage
from .db import User, Session, Invite, Device, Reading, Event, Zone, ZoneState
from .schema import Login, Join, Consent, Batch, ZoneIn
from .security import token, digest, verify, admin, device
from .analytics import score, magnitude, summary
from .rules import event, update_health, health, rules


def create_router(tx,cfg,guard,boot):
    r=APIRouter(prefix='/api')
    def packed(d,db):
        return dict(id=d.id,name=d.name,owner=db.get(User,d.owner).label,state=d.state,status=health(d,time.time(),cfg.stale,cfg.offline),seen=d.seen,cap=d.cap,consent=d.consent,rev=d.rev)
    def wipe(d,db):
        d.latest={}
        for model in (Reading,ZoneState,Event): db.execute(delete(model).where(model.device==d.id))
    def one(db,id):
        d=db.get(Device,id)
        if not d: raise HTTPException(404,'Device not found')
        return d
    @r.get('/health')
    def ready():
        with tx() as db: db.execute(select(1))
        return {'status':'ready','version':'1.0.0','uptime_s':round(time.monotonic()-boot)}
    @r.post('/login')
    def login(body:Login,req:Request):
        with tx() as db:
            guard.hit(('login',req.client.host),10)
            if not verify(db.get(User,'admin').password,body.password): raise HTTPException(401,'Invalid credentials')
            t=token(); db.add(Session(digest=digest(t),expires=time.time()+28800)); event(db,'login')
            return {'token':t}
    @r.post('/logout')
    def logout(req:Request):
        with tx() as db: db.delete(admin(req,db))
        return {'ok':True}
    @r.post('/invites')
    def invitation(req:Request):
        with tx() as db:
            admin(req,db); t=token(); ref=str(uuid4()); expiry=time.time()+600
            db.add(Invite(digest=digest(t),ref=ref,expires=expiry)); event(db,'invite_created',detail=ref)
            return {'code':t,'ref':ref,'expires':expiry}
    @r.delete('/invites/{ref}')
    def revoke(ref:str,req:Request):
        with tx() as db:
            admin(req,db); db.execute(delete(Invite).where(Invite.ref==ref)); event(db,'invite_revoked')
            return {'ok':True}
    @r.post('/qr')
    def qr(body:dict[str,str],req:Request):
        with tx() as db:
            admin(req,db); link=body.get('link',''); code=link.rpartition('#join=')[2]; inv=db.get(Invite,digest(code))
            if len(link)>512 or not link.startswith(('http://','https://')) or not inv or inv.used or inv.expires<time.time(): raise HTTPException(422,'Valid invite required')
        out=io.BytesIO(); qrcode.make(link,image_factory=SvgPathImage).save(out)
        return Response(out.getvalue(),media_type='image/svg+xml')
    @r.post('/join',status_code=201)
    def enroll(body:Join,req:Request):
        with tx() as db:
            guard.hit(('join',req.client.host),30)
            x=db.execute(update(Invite).where(Invite.digest==digest(body.code),Invite.used.is_(False),Invite.expires>time.time()).values(used=True))
            if not x.rowcount: raise HTTPException(403,'Invite invalid, expired or already used')
            u=str(uuid4()); d=str(uuid4()); t=token(); db.add(User(id=u,label=body.owner)); db.flush()
            db.add(Device(id=d,owner=u,name=body.name,digest=digest(t))); db.flush(); event(db,'enrolled',d)
            return {'token':t,'id':d}
    @r.get('/device')
    def self_info(req:Request):
        with tx() as db: return packed(device(req,db),db)
    @r.delete('/device')
    def self_delete(req:Request):
        with tx() as db:
            d=device(req,db); u=db.get(User,d.owner); db.delete(d); db.flush(); db.delete(u); event(db,'device_deleted')
        return {'ok':True}
    @r.put('/device/consent')
    def consent(body:Consent,req:Request):
        with tx() as db:
            d=device(req,db)
            if d.state!='approved': raise HTTPException(403,'Device not approved')
            p=body.model_dump(); old=d.consent
            if not p['presence'] and any(p[k] for k in ('location','motion','battery')): raise HTTPException(422,'Presence required to share sensors')
            if p!=old:
                if any(old.get(k) and not p[k] for k in p): wipe(d,db); d.seen=None
                d.consent=p; d.cap={}; d.rev+=1; d.consent_at=time.time(); update_health(db,d,d.consent_at,cfg); event(db,'consent_updated',d.id)
            return packed(d,db)
    @r.post('/telemetry')
    def ingest(body:Batch,req:Request):
        with tx() as db:
            d=device(req,db); guard.hit(('sample',d.id),36)
            if d.state!='approved' or not d.consent.get('presence'): raise HTTPException(403,'Sharing not permitted')
            if body.rev!=d.rev: raise HTTPException(409,'Consent changed')
            now=time.time(); added=dupes=expired=0
            latest=dict(d.latest)
            cap=body.cap.model_dump(); groups={'location':'location','acceleration':'motion','rotation':'motion','orientation':'motion','battery':'battery'}
            d.cap={k:v if d.consent.get(groups[k]) else 'off' for k,v in cap.items()}
            for s in sorted(body.samples,key=lambda q:q.at):
                key=(d.id,str(s.id)); p=s.model_dump(exclude={'id','at'},exclude_none=True)
                if any(not d.consent.get(groups[k]) for k in p): raise HTTPException(403,'Payload exceeds consent')
                if s.at<max(now-86400,d.consent_at-5) or s.at>now+120 or not p: expired+=1; continue
                if db.get(Reading,key): dupes+=1; continue
                rules(db,d,p,s.at,now,cfg); db.add(Reading(device=d.id,id=key[1],at=s.at,received=now,payload=p)); db.flush(); added+=1
                for k,v in p.items():
                    if k not in latest or s.at>latest[k]["at"]: latest[k]={"value":v,"at":s.at,"received":now}
            d.latest=latest
            d.seen=now; update_health(db,d,now,cfg)
            return {'accepted':added,'duplicates':dupes,'discarded':expired,'received':now}
    @r.get('/dashboard')
    def dashboard(req:Request):
        with tx() as db:
            admin(req,db); now=time.time(); ds=[]
            for d in db.scalars(select(Device).order_by(Device.created.desc())):
                item=packed(d,db); item["latest"]=d.latest; ds.append(item)
            es=db.scalars(select(Event).order_by(Event.id.desc()).limit(80)).all()
            zs=db.scalars(select(Zone).order_by(Zone.name)).all()
            return {'devices':ds,'counts':{s:sum(d['status']==s for d in ds) for s in ('online','offline','stale','pending','disabled','rejected','paused','waiting')},'total':len(ds),'events':[dict(at=e.at,device=e.device,kind=e.kind,detail=e.detail) for e in es],'zones':[dict(id=z.id,name=z.name,lat=z.lat,lon=z.lon,radius=z.radius) for z in zs],'rate_60s':db.scalar(select(func.count()).select_from(Reading).where(Reading.received>=now-60)), 'uptime_s':round(time.monotonic()-boot),'retention_days':cfg.retention}
    @r.put('/devices/{id}/{action}')
    def manage(id:str,action:str,req:Request):
        with tx() as db:
            admin(req,db); d=one(db,id)
            allowed={'approve':('pending','disabled'),'reject':('pending',),'disable':('approved',)}
            if action not in allowed or d.state not in allowed[action]: raise HTTPException(409,'Invalid device transition')
            d.state={'approve':'approved','reject':'rejected','disable':'disabled'}[action]; d.consent={}; d.cap={}; d.rev+=1; d.seen=None; d.health='waiting'
            if action!='approve': wipe(d,db)
            event(db,d.state,d.id); return packed(d,db)
    @r.delete('/devices/{id}')
    def removal(id:str,req:Request):
        with tx() as db:
            admin(req,db); d=one(db,id); u=db.get(User,d.owner); db.delete(d); db.flush(); db.delete(u); event(db,'device_deleted')
        return {'ok':True}
    @r.get('/history/{id}')
    def history(id:str,req:Request):
        with tx() as db:
            admin(req,db); one(db,id)
            rr=db.scalars(select(Reading).where(Reading.device==id).order_by(Reading.at.desc()).limit(300)).all()
            return [dict(at=x.at,received=x.received,**x.payload) for x in reversed(rr)]
    @r.get('/reports/{id}')
    def report(id:str,req:Request):
        with tx() as db:
            admin(req,db); one(db,id); guard.hit(('report',req.client.host),30)
            rows=db.scalars(select(Reading).where(Reading.device==id).order_by(Reading.at.desc()).limit(300)).all()
            es=db.scalars(select(Event).where(Event.device==id).order_by(Event.id.desc()).limit(80)).all()
        seq=[magnitude(x.payload['acceleration']) for x in reversed(rows) if x.payload.get('acceleration')]
        gaps=[b-a for a,b in zip(sorted(set(x.received for x in rows)),sorted(set(x.received for x in rows))[1:])]
        phrases={'online':'عاد الهاتف إلى الاتصال.','stale':'تأخر وصول إشارة الهاتف.','offline':'انقطع وصول الإشارات إلى الخادم.','zone_enter':'سجل الهاتف دخول منطقة جغرافية.','zone_exit':'سجل الهاتف خروجًا من منطقة جغرافية.','speed':'تجاوزت السرعة الحد المضبوط.','motion_anomaly':'رصد التحليل الإحصائي حركة غير معتادة.'}
        return {'readings_window':len(rows),'events_window':len(es),'disconnect_events_window':sum(e.kind=='offline' for e in es),'max_ingest_gap_s':round(max(gaps),2) if gaps else None,'motion':score(seq),'summary':summary([phrases[e.kind] for e in reversed(es) if e.kind in phrases])}
    @r.post('/zones',status_code=201)
    def zone(body:ZoneIn,req:Request):
        with tx() as db:
            admin(req,db)
            if db.scalar(select(func.count()).select_from(Zone))>=50: raise HTTPException(409,'Zone limit')
            z=Zone(id=str(uuid4()),**body.model_dump()); db.add(z); event(db,'zone_created',detail=z.name); return {'id':z.id}
    @r.delete('/zones/{id}')
    def unzone(id:str,req:Request):
        with tx() as db:
            admin(req,db); db.execute(delete(Zone).where(Zone.id==id)); event(db,'zone_deleted'); return {'ok':True}
    return r
