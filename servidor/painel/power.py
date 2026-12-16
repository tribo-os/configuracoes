"""Only presentation metadata crosses into the lock screen, before cookie revocation."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .core import User, audit, read, write

router = APIRouter(prefix='/lock', tags=['Bloqueio de tela'])
KEY='lock.appearance'


class Appearance(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    wallpaper: Literal['tribo','desktop','dark']='tribo'
    blur: int=Field(default=0,ge=0,le=20)
    show_clock: bool=True
    show_date: bool=True
    hour12: bool=False
    show_account: bool=False


class LockView(Appearance):
    account: str | None=None


@router.get('/appearance',summary='Ler aparência da tela de bloqueio da conta')
def appearance(user:User)->LockView:
    data=Appearance.model_validate(read(user,KEY,{}))
    return LockView(**data.model_dump(),account=user if data.show_account else None)


@router.put('/appearance',summary='Salvar aparência sem alterar o tempo de bloqueio')
def save_appearance(user:User,data:Appearance)->LockView:
    write(user,KEY,data.model_dump())
    audit(user,'lock.appearance','Aparência atualizada')
    return appearance(user)


PAUSE_ID='tribo-os--41abbdce7d3d41998fb20832fb757ef0'


class PauseSettings(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    enabled: bool=False
    minutes: Literal[1, 3, 5, 10, 15, 30, 60]=5
    password: bool=False


def pause_installed():
    from webapps import INSTALLED
    return (INSTALLED/PAUSE_ID/'cena.html').is_file()


@router.get('/pause', tags=['Energia'], summary='Ler pausa de trabalho da conta')
def pause_settings(user:User):
    prefs=PauseSettings.model_validate(read(user,'energy.pause',{}))
    return dict(**prefs.model_dump(),installed=pause_installed())


@router.put('/pause', tags=['Energia'], summary='Configurar a pausa sem mudar a política de bloqueio')
def save_pause(user:User, data:PauseSettings, request:Request):
    if request.url.scheme!='http':
        raise HTTPException(403,'Configure a pausa no computador local.')
    if data.enabled and not pause_installed():
        raise HTTPException(409,'Instale Pausa pela Loja.')
    write(user,'energy.pause',data.model_dump())
    audit(user,'energy.pause','Pausa configurada')
    return pause_settings(user)


# Query the X server as the desktop account. No key values or pointer coordinates are read.
_QUERY_IDLE="""
import ctypes as c
x=c.CDLL('/usr/local/lib/libX11.so.6')
ss=c.CDLL('/usr/local/lib/libXss.so.1')
P=c.c_void_p
class Info(c.Structure):
    _fields_=[('window',c.c_ulong),('state',c.c_int),('kind',c.c_int),('til',c.c_ulong),('idle',c.c_ulong),('mask',c.c_ulong)]
x.XOpenDisplay.restype=P
d=P(x.XOpenDisplay(None))
if not d: raise SystemExit(1)
x.XDefaultRootWindow.restype=c.c_ulong
v=Info()
if not ss.XScreenSaverQueryInfo(d,c.c_ulong(x.XDefaultRootWindow(d)),c.byref(v)): raise SystemExit(1)
print(v.idle)
"""


@router.get('/pause/idle',tags=['Energia'],summary='Consultar o tempo sem atividade de entrada da sessão local')
def pause_idle(user:User, request:Request):
    import tribo_controls
    if request.url.scheme!='http':
        raise HTTPException(403)
    return {'milliseconds':int(tribo_controls.run('/usr/local/bin/python3.12','-I','-S','-c',_QUERY_IDLE,graphical=True))}
