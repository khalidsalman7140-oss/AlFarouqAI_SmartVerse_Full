import time
from sqlalchemy import String, Text, Float, Boolean, JSON, ForeignKey, Index, event, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    label: Mapped[str]=mapped_column(String(80))
    password: Mapped[str|None]=mapped_column(Text)
class Session(Base):
    __tablename__='sessions'
    digest: Mapped[str]=mapped_column(String(64),primary_key=True)
    expires: Mapped[float]
class Invite(Base):
    __tablename__='invites'
    digest: Mapped[str]=mapped_column(String(64),primary_key=True)
    ref: Mapped[str]=mapped_column(String(36),unique=True)
    expires: Mapped[float]
    used: Mapped[bool]=mapped_column(default=False)
class Device(Base):
    __tablename__='devices'
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    owner: Mapped[str]=mapped_column(ForeignKey('users.id'))
    name: Mapped[str]=mapped_column(String(80))
    digest: Mapped[str]=mapped_column(String(64),unique=True)
    state: Mapped[str]=mapped_column(String(16),default='pending')
    created: Mapped[float]=mapped_column(default=time.time)
    seen: Mapped[float|None]
    cap: Mapped[dict]=mapped_column(JSON,default=dict)
    latest: Mapped[dict]=mapped_column(JSON,default=dict)
    consent: Mapped[dict]=mapped_column(JSON,default=dict)
    rev: Mapped[int]=mapped_column(default=0)
    consent_at: Mapped[float]=mapped_column(default=0)
    health: Mapped[str]=mapped_column(String(16),default='waiting')
class Reading(Base):
    __tablename__='readings'
    device: Mapped[str]=mapped_column(ForeignKey('devices.id',ondelete='CASCADE'),primary_key=True)
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    at: Mapped[float]
    received: Mapped[float]=mapped_column(index=True)
    payload: Mapped[dict]=mapped_column(JSON)
    __table_args__=(Index('ix_read_device_time','device','at'),)
class Zone(Base):
    __tablename__='zones'
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    name: Mapped[str]=mapped_column(String(80))
    lat: Mapped[float]
    lon: Mapped[float]
    radius: Mapped[float]
class ZoneState(Base):
    __tablename__='zone_state'
    zone: Mapped[str]=mapped_column(ForeignKey('zones.id',ondelete='CASCADE'),primary_key=True)
    device: Mapped[str]=mapped_column(ForeignKey('devices.id',ondelete='CASCADE'),primary_key=True)
    inside: Mapped[bool]
    at: Mapped[float]
class Event(Base):
    __tablename__='events'
    id: Mapped[int]=mapped_column(primary_key=True)
    device: Mapped[str|None]=mapped_column(ForeignKey('devices.id',ondelete='CASCADE'),index=True)
    kind: Mapped[str]=mapped_column(String(32))
    detail: Mapped[str]=mapped_column(String(150),default='')
    at: Mapped[float]=mapped_column(default=time.time,index=True)

def connect(url):
    kwargs={}
    if url.startswith(('postgres:', 'postgresql:')): url='postgresql+psycopg:'+url.split(':',1)[1]
    if url.startswith('sqlite:'): kwargs['connect_args']={'check_same_thread':False,'timeout':15}
    e=create_engine(url,pool_pre_ping=True,**kwargs)
    if e.dialect.name=='sqlite':
        @event.listens_for(e,'connect')
        def pragmas(conn, _):
            conn.execute('PRAGMA foreign_keys=ON'); conn.execute('PRAGMA journal_mode=WAL')
    return e, sessionmaker(e,expire_on_commit=False)
