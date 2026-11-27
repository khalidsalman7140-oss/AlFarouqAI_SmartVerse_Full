import math
from sqlalchemy import select
from .db import Zone, ZoneState, Event, Reading
from .analytics import score, magnitude


def distance(lat,lon,y,x):
    a,b=map(math.radians,(lat,y))
    h=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(x-lon)/2)**2
    return 12742000*math.asin(math.sqrt(min(1,max(0,h))))

def event(db,kind,device=None,detail=''):
    db.add(Event(kind=kind,device=device,detail=detail))

def health(d,now,stale,offline):
    if d.state!='approved': return d.state
    if not d.consent.get('presence'): return 'paused'
    age=now-(d.seen or d.consent_at)
    if age>=offline: return 'offline'
    if age>=stale: return 'stale'
    return 'online' if d.seen else 'waiting'

def update_health(db,d,now,cfg):
    h=health(d,now,cfg.stale,cfg.offline)
    if h!=d.health:
        if h in ('online','stale','offline'): event(db,h,d.id)
        d.health=h


def rules(db,d,p,at,now,cfg):
    if now-at>30: return
    loc=p.get('location')
    if loc and loc['accuracy']<=cfg.accuracy:
        for z in db.scalars(select(Zone)):
            delta=distance(loc['lat'],loc['lon'],z.lat,z.lon)-z.radius
            s=db.get(ZoneState,(z.id,d.id))
            if s and at<=s.at: continue
            if abs(delta)<=loc['accuracy']+3:
                if s: s.at=at
                continue
            inside=delta<0
            if s:
                if s.inside!=inside: event(db,'zone_enter' if inside else 'zone_exit',d.id,z.name)
                s.inside=inside; s.at=at
            else: db.add(ZoneState(zone=z.id,device=d.id,inside=inside,at=at))
        if loc.get('speed') is not None and loc['speed']>cfg.speed:
            throttled(db,d.id,'speed',now,f"{loc['speed']:.1f} m/s; ±{loc['accuracy']:.0f} m")
    if p.get('acceleration'):
        rr=db.scalars(select(Reading).where(Reading.device==d.id,Reading.at<at).order_by(Reading.at.desc()).limit(80)).all()
        values=[magnitude(r.payload['acceleration']) for r in reversed(rr) if r.payload.get('acceleration')]
        if len(values)>=12:
            result=score(values+[magnitude(p['acceleration'])])
            if result['rows'][-1]['anomaly']: throttled(db,d.id,'motion_anomaly',now,'AlFarouqAI | |z| > 3')

def throttled(db,device,kind,now,detail):
    if not db.scalar(select(Event.id).where(Event.device==device,Event.kind==kind,Event.at>now-60).limit(1)):
        event(db,kind,device,detail)
