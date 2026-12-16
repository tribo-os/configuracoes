"""Backup local com réplica opcional SFTP do Workspace. Nunca substitui os originais."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import threading
import time
import uuid
from . import backup_schedule as schedule
from fastapi import APIRouter,HTTPException
from .core import User,read,write,audit,db,initialize
from .backup_schema import Plan,Password,Restore,Snapshot,Summary,Destination,SavePlan

router=APIRouter(prefix='/backup',tags=['Backups e restauração'])
lock=threading.RLock()

def start_scheduler():
    schedule.start(create,lock)

def stop_scheduler():
    schedule.stop()

def connection(user,remote,password):
    from .keys import find
    if not remote or not password:
        raise HTTPException(422,'Informe o destino e a frase secreta da chave SSH.')
    with db() as session:
        profile=find(session,user,remote.profile,'profile')
        key=find(session,user,profile.info['key_id'],'ssh')
        return dict(host=profile.name,port=int(profile.info['port']),user=profile.info['user'],
                    fingerprint=remote.fingerprint,directory=remote.directory,
                    algorithm=key.info['algorithm'],private=key.secret.decode(),
                    passphrase=password.get_secret_value())


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def worker(user,operation,name,folders,password=None,digest=None,remote=None):
    account=pwd.getpwnam(user)
    workspace=Path('/home')/user/'Workspace'
    if not account.pw_uid or workspace.resolve()!=workspace or not workspace.is_dir():
        raise HTTPException(409,'Workspace indisponível.')
    if password:
        password=password.get_secret_value()
    payload=dict(operation=operation,name=name,folders=folders,password=password,sha256=digest,connection=remote)
    try:
        result=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve().with_name('backup_worker.py'))],
            cwd=workspace,user=account.pw_uid,group=account.pw_gid,extra_groups=[],
            env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':account.pw_dir,'LANG':'C.UTF-8'},
            input=json.dumps(payload).encode(),capture_output=True,timeout=1800,check=True)
        data=json.loads(result.stdout)
    except (ValueError,subprocess.SubprocessError,OSError) as exc:
        raise HTTPException(503,'Serviço de cópia indisponível. Confira a instalação e o espaço livre.') from exc
    if 'error' in data:
        raise HTTPException(422,data['error'])
    return data

@router.get('',summary='Consultar plano e histórico de cópias desta conta')
def summary(user:User)->Summary:
    record=read(user,'backup.schedule',{})
    return Summary(plan=record.get('plan') or read(user,'backup.plan',dict(folders=['Documents'])),
                   next_run=datetime.fromtimestamp(record['next'],timezone.utc).isoformat() if record.get('next') else None,
                   status=record.get('status'),
                   snapshots=read(user,'backup.snapshots',{}).get('items',[]))

@router.put('/plan',summary='Validar o perfil SFTP e salvar pastas, proteção e periodicidade')
def plan(payload:SavePlan,user:User)->Plan:
    with lock:
        initialize()
        cfg=Plan.model_validate(payload.model_dump(exclude={'password','ssh_password'}))
        if cfg.remote:
            worker(user,'probe','probe',[],remote=connection(user,cfg.remote,payload.ssh_password))
        try:
            sealed=schedule.seal(user,payload,cfg)
        except (OSError,ValueError):
            raise HTTPException(503,'Chave de agendamento indisponível.')
        write(user,'backup.schedule',{'plan':cfg.model_dump(),'sealed':sealed,'next':schedule.next_run(cfg,time.time())})
        audit(user,'backup.plan',cfg.frequency)
        return cfg

def persist(user,items):
    write(user,'backup.snapshots',{'items':[x.model_dump() for x in items]})

def check_password(encrypted,password):
    if bool(password)!=encrypted:
        raise HTTPException(422,'Revise a senha e a opção de criptografia.')

@router.post('',summary='Criar cópia local e replicar por SFTP quando configurado')
def create(payload:Password,user:User)->Snapshot:
    with lock:
        state=summary(user)
        check_password(state.plan.encrypted,payload.password)
        name=uuid.uuid4().hex+('.tribo' if state.plan.encrypted else '.zip')
        stats=worker(user,'create',name,state.plan.folders,payload.password)
        item=Snapshot(**state.plan.model_dump(),name=name,created=now(),**stats)
        persist(user,[item,*state.snapshots])
        audit(user,'backup.create',name)
        if state.plan.remote:
            try:
                remote=connection(user,state.plan.remote,payload.ssh_password)
                worker(user,'upload',name,item.folders,digest=item.sha256,remote=remote)
                item.replicated=True
                item.remote_checked=now()
                persist(user,[item,*state.snapshots])
                audit(user,'backup.sftp',name)
            except HTTPException:
                audit(user,'backup.sftp.failed',name)
        return item

def find(items,name):
    for item in items:
        if item.name==name:
            return item
    raise HTTPException(404,'Cópia não encontrada.')

@router.post('/{name}/verify',summary='Validar SHA-256 da cópia local')
def verify(name:str,user:User)->Snapshot:
    with lock:
        items=summary(user).snapshots
        item=find(items,name)
        worker(user,'verify',name,item.folders,digest=item.sha256)
        item.checked=now()
        persist(user,items)
        audit(user,'backup.verify',name)
        return item

@router.post('/{name}/remote-verify',summary='Validar SHA-256 da réplica SFTP')
def remote_verify(name:str,payload:Password,user:User)->Snapshot:
    with lock:
        items=summary(user).snapshots
        item=find(items,name)
        remote=connection(user,item.remote,payload.ssh_password)
        worker(user,'remote-verify',name,item.folders,digest=item.sha256,remote=remote)
        item.remote_checked=now()
        item.replicated=True
        persist(user,items)
        audit(user,'backup.remote.verify',name)
        return item

@router.post('/{name}/restore',summary='Restaurar pastas selecionadas em nova pasta do Workspace')
def restore(name:str,payload:Restore,user:User)->Destination:
    with lock:
        item=find(summary(user).snapshots,name)
        check_password(item.encrypted,payload.password)
        if not set(payload.folders).issubset(item.folders):
            raise HTTPException(422,'Pasta ausente nesta cópia.')
        remote=connection(user,item.remote,payload.ssh_password) if payload.remote else None
        result=worker(user,'remote-restore' if remote else 'restore',name,payload.folders,
                      payload.password,item.sha256,remote)
        audit(user,'backup.restore',name)
        return Destination(**result)
