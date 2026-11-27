import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()

@dataclass
class Settings:
    url: str='sqlite:///smartverse.db'
    password: str=''
    stale: int=20
    offline: int=45
    accuracy: float=40
    speed: float=12
    retention: int=7
    cloud: bool=False

    @classmethod
    def env(cls):
        cloud=os.getenv('RENDER')=='true' or os.getenv('SV_CLOUD')=='1'
        url=os.getenv('DATABASE_URL') or (' ' if cloud else 'sqlite:///smartverse.db')
        if cloud and not url.startswith(('postgres:', 'postgresql:', 'postgresql+psycopg:')): raise RuntimeError('Cloud requires persistent PostgreSQL DATABASE_URL')
        cfg=cls(url,os.getenv('SV_ADMIN_PASSWORD',''),int(os.getenv('SV_STALE_SECONDS',20)),int(os.getenv('SV_OFFLINE_SECONDS',45)),float(os.getenv('SV_MAX_ACCURACY_M',40)),float(os.getenv('SV_SPEED_LIMIT_MPS',12)),int(os.getenv('SV_RETENTION_DAYS',7)),cloud)
        if not 5<=cfg.stale<cfg.offline or not 0<cfg.accuracy<=1000 or not 0<cfg.speed<=500 or not 1<=cfg.retention<=365: raise RuntimeError('Invalid alert or retention settings')
        return cfg
