from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False,strict=True,str_strip_whitespace=True)
Label=Annotated[str,StringConstraints(min_length=1,max_length=80)]
class Login(Strict):
    password: str=Field(min_length=1,max_length=256)
class Join(Strict):
    name: Label
    owner: Label
    code: str=Field(min_length=32,max_length=128)
class Consent(Strict):
    presence: bool=False
    location: bool=False
    motion: bool=False
    battery: bool=False
Status=Literal['unavailable','awaiting','denied','active','off','error']
class Cap(Strict):
    location: Status='off'
    acceleration: Status='off'
    orientation: Status='off'
    rotation: Status='off'
    battery: Status='off'
class Location(Strict):
    lat: float=Field(ge=-90,le=90)
    lon: float=Field(ge=-180,le=180)
    accuracy: float=Field(ge=0,le=100000)
    speed: float|None=Field(default=None,ge=0,le=500)
    heading: float|None=Field(default=None,ge=0,lt=360)
Axis=Annotated[float,Field(ge=-20000,le=20000)]
class XYZ(Strict):
    x: Axis
    y: Axis
    z: Axis
class Sample(Strict):
    id: UUID=Field(strict=False)
    at: float
    location: Location|None=None
    acceleration: XYZ|None=None
    orientation: XYZ|None=None
    rotation: XYZ|None=None
    battery: float|None=Field(default=None,ge=0,le=1)
class Batch(Strict):
    rev: int=Field(ge=0)
    cap: Cap
    samples: list[Sample]=Field(max_length=24)
class ZoneIn(Strict):
    name: Label
    lat: float=Field(ge=-90,le=90)
    lon: float=Field(ge=-180,le=180)
    radius: float=Field(ge=10,le=100000)
