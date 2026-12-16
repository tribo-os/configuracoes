"""Agenda em hora local do servidor. Uma execução por vencimento, sem apagar versões."""
from datetime import datetime, timedelta
import json
import logging
import os
import stat
import threading
import time

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select, update

from . import core
from .backup_schema import Password, Plan

logger = logging.getLogger(__name__)
_stop = threading.Event()
_thread = None


def next_run(plan, after):
    if plan.frequency=='manual':
        return None
    hour, minute = map(int,plan.hour.split(':'))
    # Use o fuso da máquina no instante candidato, inclusive em viradas de horário.
    day = datetime.fromtimestamp(after).replace(hour=hour,minute=minute,second=0,microsecond=0)
    for _ in range(33):
        if (day.timestamp()>after and
            (plan.frequency!='weekly' or day.weekday()==0) and
            (plan.frequency!='monthly' or day.day==1)):
            return day.timestamp()
        day+=timedelta(days=1)
    raise ValueError('Agenda inválida.')


def key(create):
    path = core.DB.parent/'backup.key'
    if create:
        try:
            with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
                f.write(os.urandom(32))
                f.flush()
                os.fsync(f.fileno())
        except FileExistsError:
            pass
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:
            raise PermissionError()
        return AESGCM(f.read(33))


def context(user,plan):
    return json.dumps([user,plan.model_dump()],sort_keys=True).encode()


def seal(user,payload,plan):
    if plan.frequency=='manual' or not plan.encrypted:
        return None
    secret = {k:getattr(payload,k).get_secret_value() for k in ('password','ssh_password') if getattr(payload,k)}
    nonce=os.urandom(12)
    return (nonce+key(True).encrypt(nonce,json.dumps(secret).encode(),context(user,plan))).hex()


def unlock(user,record):
    plan=Plan.model_validate(record['plan'])
    if not plan.encrypted:
        return Password()
    data=bytes.fromhex(record['sealed'])
    return Password.model_validate_json(key(False).decrypt(data[:12],data[12:],context(user,plan)))


def due(now):
    with core.db() as session:
        rows=session.scalars(select(core.Setting).where(core.Setting.name=='backup.schedule')).all()
        return [(row.owner,row.value) for row in rows if row.value.get('next') and row.value['next']<=now]


def swap(user,expected,**changes):
    model=core.Setting
    with core.db() as session:
        result=session.execute(update(model).where(model.owner==user,model.name=='backup.schedule',
            model.value==expected).values(value={**expected,**changes}))
        return result.rowcount==1


def tick(now,execute,lock):
    for user,record in due(now):
        if _stop.is_set():
            break
        with lock:
            claimed={**record,'next':next_run(Plan.model_validate(record['plan']),now),'status':'Em execução'}
            if not swap(user,record,**claimed):
                continue
            try:
                snapshot=execute(unlock(user,claimed),user)
                status='Concluída' if not snapshot.remote or snapshot.replicated else 'Cópia local concluída. Falha na réplica SFTP.'
            except Exception:
                status='Falha na cópia agendada. Confira o plano e o destino.'
            swap(user,claimed,status=status)
            core.audit(user,'backup.schedule',status)


def loop(execute,lock):
    while not _stop.is_set():
        try:
            tick(time.time(),execute,lock)
        except Exception:
            logger.error('Não foi possível consultar a agenda de backups.')
        _stop.wait(30)


def start(execute,lock):
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread=threading.Thread(target=loop,args=(execute,lock),daemon=True,name='tribo-backup')
    _thread.start()


def stop():
    _stop.set()
    if _thread:
        _thread.join(timeout=2)
