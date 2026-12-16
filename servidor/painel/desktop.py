"""Preferências da conta e inventário local. Nenhum comando vem do cliente."""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .core import User, read, write, audit

router = APIRouter()
lock=Lock()
MUSIC='tribo-os--26ae2bf23b624141ad2f3f7a54d108c6'


class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid')
    recent: bool=True
    usage: bool=True
    motion: bool=False
    focus: bool=False
    underline: bool=False


class Access(BaseModel):
    model_config=ConfigDict(extra='forbid')
    permission: Literal['api','write','files','network','microphone','camera']
    allowed: bool


class App(BaseModel):
    id: str
    name: str
    declared: list[str]
    access: dict[str,bool]


def installed():
    import webapps
    for folder in sorted(webapps.INSTALLED.iterdir()):
        if not webapps.valid(folder.name):
            continue
        try:
            entry=json.loads((folder/'.origem-git.json').read_text())
            if entry.get('tipo')=='sistema':
                continue
            perms=entry.get('permissoes',[])
            options={}
            if entry.get('modulo'):
                options={'api':True,'write':True}
            if folder.name=='saci':
                options.update(files=True,network=True)
            if folder.name==MUSIC:
                options.update(api=True,write=True,files=True,network=True,microphone=True)
            if folder.name=='tribo-os--f52ad22f99aa4c2f8925fe9708d228cc':
                options.update(microphone=True,camera=True)
            yield App(id=folder.name,name=entry['nome'],declared=perms,access=options)
        except (OSError,ValueError,TypeError,KeyError):
            continue


@router.get('/privacy',tags=['Privacidade e histórico'],summary='Consultar preferências de privacidade e acessibilidade')
def preferences(user:User)->Preferences:
    return Preferences.model_validate(read(user,'desktop',{}))


@router.put('/privacy',tags=['Privacidade e histórico'],summary='Atualizar opções do desktop para a conta ativa')
def save_preferences(value:Preferences,user:User)->Preferences:
    write(user,'desktop',value.model_dump())
    audit(user,'Preferências do desktop','Atualizadas')
    return value


@router.get('/permissions',tags=['Permissões de aplicativos'],summary='Consultar permissões declaradas e controles do Tribo')
def permissions(user:User)->list[App]:
    policy=read(user,'permissions',{})
    result=list(installed())
    for app in result:
        app.access={k:policy.get(app.id,{}).get(k,v) for k,v in app.access.items()}
    return result


@router.put('/permissions/{ident}',tags=['Permissões de aplicativos'],summary='Restringir ou restabelecer acesso já disponível no aplicativo')
def restrict(ident:str,value:Access,user:User)->list[App]:
    with lock:
        if not any(a.id==ident and value.permission in a.access for a in installed()):
            raise HTTPException(409,'Controle indisponível para este aplicativo.')
        policy=read(user,'permissions',{})
        policy.setdefault(ident,{})[value.permission]=value.allowed
        write(user,'permissions',policy)
        audit(user,'Permissões',f'{ident} · {value.permission} · {value.allowed}')
    return permissions(user)


def required_access(ident,method,path,query='',body=b''):
    from urllib.parse import unquote_plus
    parts=path.strip('/').split('/')
    if any(piece in ('.','..') or '%' in piece for piece in parts):
        raise HTTPException(400,'Caminho inválido.')
    required={'api'}
    if method not in ('GET','HEAD','OPTIONS'):
        required.add('write')
    if ident=='saci' and parts[0]=='musica':
        ident=MUSIC
        resource=parts[1] if len(parts)>1 else ''
        if resource not in ('perfil','servidor'):
            required.add('files')
        if resource in ('servidor','criacoes'):
            required.add('network')
    elif ident=='saci':
        required.add('files')
        remote=parts[0]=='remotos' or '@remote' in unquote_plus(query)
        if body and not remote:
            try:
                remote='@remote' in json.dumps(json.loads(body),ensure_ascii=False)
            except (ValueError,RecursionError):
                remote=True
        if remote:
            required.add('network')
    return ident,required


def enforce(ident,method,path,query='',body=b''):
    from desktop_auth import account_file
    target,required=required_access(ident,method,path,query,body)
    settings=read(account_file.read_text().strip(),'permissions',{}).get(target,{})
    if any(settings.get(key) is False for key in required):
        raise HTTPException(403,'Permissão desativada para este aplicativo na conta atual.')


class Report(BaseModel):
    source:str
    lines:list[str]
    available:bool


def query(args):
    try:
        proc=subprocess.run(args,capture_output=True,text=True,errors='replace',timeout=5,
                            env={'PATH':'/bin:/usr/bin:/sbin:/usr/sbin:/usr/local/bin:/usr/local/sbin','LC_ALL':'C'})
        return proc.stdout.splitlines()[:400] if proc.returncode==0 else None
    except (OSError,subprocess.TimeoutExpired):
        return None


Device=Literal['touch','gamepad','tablet','media','bluetooth','cameras','usb','storage','printers']
@router.get('/devices/{section}', tags=['Dispositivos'],summary='Identificar dispositivos a partir do inventário do FreeBSD')
def inventory(section:Device,user:User)->Report:
    source='usbconfig'
    if section=='media':
        source='/dev/sndstat'
        try:
            lines=Path(source).read_text().splitlines()[:60]
        except OSError:
            lines=None
    elif section=='storage':
        source='df'
        lines=query(['/bin/df','-h','-l'])
    elif section=='printers':
        source='CUPS'
        lines=query(['/usr/local/bin/lpstat','-p','-d'])
    else:
        lines=query(['/usr/sbin/usbconfig','list'])
        if lines is not None:
            patterns={'touch':'touch|digitizer','gamepad':'gamepad|joystick|xbox|dualshock|dualsense','tablet':'wacom|huion|tablet|stylus|xp.pen','bluetooth':'bluetooth|btusb','cameras':'camera|webcam|uvc|android|phone'}
            lines=[x for x in lines if re.search(patterns.get(section,'.'),x,re.I)]
        if section=='cameras':
            lines=(lines or [])+[str(p) for p in Path('/dev').glob('video[0-9]*')]
    return Report(source=source,lines=lines or [],available=lines is not None)


class Versions(BaseModel):
    kernel:str
    base:str
    applications:list[str]
    installed:int


@router.get('/updates',tags=['Atualizações'],summary='Comparar a versão da base e os commits instalados com o catálogo local')
def versions(user:User)->Versions:
    import webapps
    apps=[a for a in webapps.catalog()['apps'] if a.get('git_instalado')]
    pending=[x['nome'] for x in apps if x.get('git') and x['git'].get('commit') and x['git']['commit']!=x['git_instalado'].get('commit')]
    return Versions(kernel=platform.release(),base=' '.join(query(['/bin/freebsd-version','-u']) or ['Indisponível']),applications=pending,installed=len(apps))
