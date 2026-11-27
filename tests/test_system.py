import os,time,uuid,secrets
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
from app.analytics import score
from app.rules import distance

def auth(token): return {'Authorization':'Bearer '+token}
@pytest.fixture
def system(tmp_path):
    password=secrets.token_urlsafe(24)
    cfg=Settings(os.getenv('SV_TEST_DATABASE_URL',f'sqlite:///{tmp_path}/test.db'),password,5,8)
    with TestClient(create_app(cfg)) as c:
        a=auth(c.post('/api/login',json={'password':password}).json()['token']); yield c,a

def join(c,a):
    inv=c.post('/api/invites',headers=a).json(); res=c.post('/api/join',json={'code':inv['code'],'name':'اختبار','owner':'مشارك اختباري'}); assert res.status_code==201,res.text
    d=res.json(); return d['id'],auth(d['token'])

def prepare(c,a,**opts):
    id,h=join(c,a); assert c.put(f'/api/devices/{id}/approve',headers=a).status_code==200
    return id,h,c.put('/api/device/consent',headers=h,json={'presence':True,**opts}).json()['rev']

def send(c,h,rev,rows=()): return c.post('/api/telemetry',headers=h,json={'rev':rev,'cap':{},'samples':list(rows)})
def row(**p): return {'id':str(uuid.uuid4()),'at':time.time(),**p}
def loc(lat,accuracy=5,speed=None): return dict(lat=lat,lon=15.,accuracy=accuracy,speed=speed)

def test_security_and_invites(system):
    c,a=system; assert c.get('/api/dashboard').status_code==401
    inv=c.post('/api/invites',headers=a).json()
    assert b'<svg' in c.post('/api/qr',headers=a,json={'link':'https://example.invalid/#join='+inv['code']}).content
    c.delete('/api/invites/'+inv['ref'],headers=a)
    b={'code':inv['code'],'name':'x','owner':'x'}; assert c.post('/api/join',json=b).status_code==403
    b['code']=c.post('/api/invites',headers=a).json()['code']
    with ThreadPoolExecutor(2) as ex: assert sorted(ex.map(lambda _:c.post('/api/join',json=b).status_code,range(2)))==[201,403]
    id,h=join(c,a); assert c.get('/api/dashboard',headers=h).status_code==401
    assert c.get('/api/device',headers=a).status_code==401
    assert c.put(f'/api/devices/{id}/approve',headers=h).status_code==401
    assert send(c,h,0).status_code==403
    assert c.put('/api/device/consent',headers=h,json={'presence':True}).status_code==403
    assert c.post('/api/login',json={'password':'x'*33000}).status_code==413
    assert c.post('/api/logout',headers=a).status_code==200
    assert c.get('/api/dashboard',headers=a).status_code==401

def test_validation_dedup_privacy(system):
    c,a=system; id,h,rev=prepare(c,a,location=True)
    assert send(c,h,rev,[row(location=loc(100))]).status_code==422
    assert send(c,h,rev,[row(battery=.5)]).status_code==403
    sample=row(location=loc(10)); assert send(c,h,rev,[sample]).json()['accepted']==1
    assert send(c,h,rev,[sample]).json()['duplicates']==1
    assert len(c.get('/api/history/'+id,headers=a).json())==1
    assert c.put('/api/device/consent',headers=h,json={'presence':True}).status_code==200
    assert send(c,h,rev,[sample]).status_code==409
    assert not c.get('/api/history/'+id,headers=a).json()
    assert c.delete('/api/device',headers=h).status_code==200
    assert c.get('/api/device',headers=h).status_code==401
    assert c.get('/api/history/'+id,headers=a).status_code==404

def test_disable_and_reject(system):
    c,a=system; x,h=join(c,a);assert c.put(f'/api/devices/{x}/reject',headers=a).status_code==200
    assert c.put(f'/api/devices/{x}/approve',headers=a).status_code==409
    id,h,rev=prepare(c,a,battery=True);assert send(c,h,rev,[row(battery=0)]).json()['accepted']==1
    assert c.put(f'/api/devices/{id}/disable',headers=a).status_code==200
    assert send(c,h,rev).status_code==403
    assert not c.get('/api/history/'+id,headers=a).json()

def test_events_zones_and_integration(system):
    c,a=system;id,h,rev=prepare(c,a,location=True,motion=True)
    assert c.post('/api/zones',headers=a,json={'name':'منطقة محاكاة','lat':10.,'lon':15.,'radius':100.}).status_code==201
    for at in (10.002,10.0009,10.,10.002): assert send(c,h,rev,[row(location=loc(at,5,20.))]).status_code==200
    rows=[row(acceleration={'x':float(x),'y':0.,'z':0.}) for x in [1]*14+[40]]
    assert send(c,h,rev,rows).json()['accepted']==15
    dashboard=c.get('/api/dashboard',headers=a).json(); kinds=[e['kind'] for e in dashboard['events']]
    for k in ('zone_enter','zone_exit','motion_anomaly','speed','online'): assert k in kinds, kinds
    report=c.get('/api/reports/'+id,headers=a).json(); assert report['motion']['engine']=='stdlib.zscore';assert report['motion']['rows'][-1]['anomaly'];assert report['summary']

def test_presence_transitions(system):
    c,a=system;id,h,rev=prepare(c,a); assert send(c,h,rev).status_code==200
    time.sleep(5.1);assert c.get('/api/dashboard',headers=a).json()['counts']['stale']==1
    time.sleep(4);assert c.get('/api/dashboard',headers=a).json()['counts']['offline']==1
    assert send(c,h,rev).status_code==200
    d=c.get('/api/dashboard',headers=a).json();assert d['counts']['online']==1
    assert 'offline' in [e['kind'] for e in d['events']]

def test_stock_library_and_geodesic():
    assert score([1,2])['status']=='insufficient'
    assert not any(x['anomaly'] for x in score([3]*15)['rows'])
    assert score([1]*14+[40])['rows'][-1]['anomaly']
    assert 110<distance(0,0,0,.001)<112
