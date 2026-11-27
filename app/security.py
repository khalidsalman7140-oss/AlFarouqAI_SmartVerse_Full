import time, hashlib, secrets
from collections import OrderedDict
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException
from sqlalchemy import select
from .db import Session, Device

hasher=PasswordHasher(time_cost=3,memory_cost=32768,parallelism=2)
def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def token(): return secrets.token_urlsafe(32)
def bearer(req):
    v=req.headers.get('authorization',''); x=v[7:] if v.startswith('Bearer ') else ''
    if not 32<=len(x)<=128: raise HTTPException(401,'Auth required')
    return digest(x)
def admin(req,db):
    row=db.get(Session,bearer(req))
    if not row or row.expires<=time.time(): raise HTTPException(401,'Session expired')
    return row
def device(req,db):
    row=db.scalar(select(Device).where(Device.digest==bearer(req)))
    if not row: raise HTTPException(401,'Device credential invalid')
    return row
def verify(hash_,value):
    try: return bool(hash_) and hasher.verify(hash_,value)
    except VerificationError: return False
class Guard:
    def __init__(self): self.ips=OrderedDict()
    def hit(self,key,limit):
        minute=int(time.monotonic()//60)
        m,n=self.ips.get(key,(-1,0)); n=n+1 if m==minute else 1
        self.ips[key]=minute,n; self.ips.move_to_end(key)
        if len(self.ips)>4096: self.ips.popitem(last=False)
        if n>limit: raise HTTPException(429,'Retry next minute')
