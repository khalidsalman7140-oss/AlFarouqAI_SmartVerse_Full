import json, os, secrets, socket, subprocess, sys, tempfile, time, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx

with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
root=f'http://127.0.0.1:{port}/api'; password=secrets.token_urlsafe(28)
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,'SV_ADMIN_PASSWORD':password,'DATABASE_URL':f'sqlite:///{tmp}/load.db'}
    server=subprocess.Popen([sys.executable,'run.py','--port',str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=root,timeout=15) as c:
            for _ in range(100):
                try:
                    if c.get('/health').is_success: break
                except httpx.ConnectError: pass
                time.sleep(.08)
            def auth(t): return {'Authorization':'Bearer '+t}
            a=auth(c.post('/login',json={'password':password}).raise_for_status().json()['token']); clients=[]
            for i in range(20):
                inv=c.post('/invites',headers=a).raise_for_status().json(); d=c.post('/join',json={'name':f'SIM {i}','owner':'SIM','code':inv['code']}).raise_for_status().json()
                c.put('/devices/'+d['id']+'/approve',headers=a).raise_for_status(); h=auth(d['token']); rev=c.put('/device/consent',headers=h,json={'presence':True,'battery':True}).raise_for_status().json()['rev']; clients.append((h,rev))
            def simulated(arg):
                h,rev=arg; result=[]
                for i in range(15):
                    t=time.perf_counter(); res=c.post('/telemetry',headers=h,json={'rev':rev,'cap':{'battery':'active'},'samples':[{'id':str(uuid.uuid4()),'at':time.time(),'battery':i/15}]}); result.append(((time.perf_counter()-t)*1000,res.raise_for_status().json()['accepted']))
                return result
            t=time.perf_counter()
            with ThreadPoolExecutor(20) as pool: entries=[x for group in pool.map(simulated,clients) for x in group]
            duration=time.perf_counter()-t
            lat=sorted(r[0] for r in entries); accepted=sum(r[1] for r in entries)
            rss=None
            proc=Path(f'/proc/{server.pid}/status')
            if proc.exists(): rss=int(next(x for x in proc.read_text().splitlines() if x.startswith('VmHWM:')).split()[1])
            counts=c.get('/dashboard',headers=a).raise_for_status().json()['counts']; assert accepted==len(entries) and counts['online']==20
            print(json.dumps(dict(type='software_simulation_loopback',parallel_clients=20,requests=len(entries),accepted=accepted,unaccepted=len(entries)-accepted,duration_s=round(duration,3),samples_per_s=round(accepted/duration,1),rtt_p50_ms=round(lat[len(lat)//2],1),rtt_p95_ms=round(lat[int(len(lat)*.95)-1],1),peak_rss_kib=rss,at_end_online=counts['online']),indent=2))
    finally:
        server.terminate();server.wait(timeout=10)
