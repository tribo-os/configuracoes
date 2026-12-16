"""Banco privado da API. Autenticação permanece no FastAPI principal."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Annotated
import os
import pwd

from fastapi import Depends, HTTPException, Request
from sqlalchemy import JSON, create_engine, select, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from sqlalchemy.dialects.sqlite import insert


class Base(DeclarativeBase):
    pass


class Setting(Base):
    __tablename__ = 'settings'
    owner: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class Event(Base):
    __tablename__ = 'events'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(index=True)
    at: Mapped[str]
    event: Mapped[str]
    detail: Mapped[str]


DB = Path(os.environ.get('TRIBO_PANEL_DB', '/var/db/tribo-panel/settings.sqlite3'))
engine = create_engine('sqlite:///'+str(DB), connect_args={'timeout': 10})
_ready = False
_lock = Lock()


def initialize():
    global _ready
    with _lock:
        if _ready:
            return
        DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        DB.touch(mode=0o600, exist_ok=True)
        DB.chmod(0o600)
        Base.metadata.create_all(engine)
        _ready = True


@contextmanager
def db():
    initialize()
    with Session(engine, expire_on_commit=False) as session, session.begin():
        yield session


def read(user, key, default=None):
    with db() as session:
        item = session.get(Setting, (user,key))
        return item.value if item else default


def write(user, key, value):
    with db() as session:
        stmt = insert(Setting).values(owner=user,name=key,value=value)
        session.execute(stmt.on_conflict_do_update(index_elements=['owner','name'],set_={'value':stmt.excluded.value}))
    return value


def audit(user, event, detail=''):
    with db() as session:
        session.add(Event(owner=user,event=event[:96],detail=str(detail)[:300],at=datetime.now(timezone.utc).isoformat(timespec='seconds')))
        session.flush()
        cut = session.scalar(select(Event.id).filter_by(owner=user).order_by(Event.id.desc()).offset(1999).limit(1))
        if cut:
            session.execute(delete(Event).where(Event.owner==user,Event.id<cut))


def audit_rows(user,limit=100):
    with db() as session:
        return [dict(event=e.event,detail=e.detail,at=e.at) for e in session.scalars(
            select(Event).filter_by(owner=user).order_by(Event.id.desc()).limit(min(500,limit)))]


def account(request:Request) -> str:
    import desktop_auth
    from tribo_cursor import generation
    try:
        user = desktop_auth.account_file.read_text().strip()
        pw = pwd.getpwnam(user)
    except (OSError, KeyError):
        raise HTTPException(401,'Sessão indisponível.')
    if not pw.pw_uid or user=='visitante' or pw.pw_shell.endswith('nologin'):
        raise HTTPException(403,'Conta restrita.')
    if request.url.scheme=='https':
        if (request.scope['server'][1]!=8445 or getattr(request.state,'tribo_admin',None)!=user
            or not generation(user) or generation(user)!=getattr(request.state,'tribo_generation',None)):
            raise HTTPException(403,'Entre de novo na sessão do computador.')
        origin='https://'+request.url.netloc
    else:
        origin='http://127.0.0.1:8000'
        if not (request.client and request.client.host=='127.0.0.1' and request.url.netloc=='127.0.0.1:8000' and desktop_auth.authorized(request)):
            raise HTTPException(401,'Entre no desktop.')
    if request.method not in ('GET','HEAD') and request.headers.get('origin')!=origin:
        raise HTTPException(403,'Origem inválida.')
    return user


User=Annotated[str,Depends(account)]
