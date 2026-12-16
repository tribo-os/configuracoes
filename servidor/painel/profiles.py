"""Contas FreeBSD e aplicativos iniciados por sessão local do Tribo."""
from pathlib import Path
from threading import Lock
import grp
import pwd
import subprocess

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

from .core import User, audit, read, write


router = APIRouter(prefix='/profiles', tags=['Contas e inicialização'])
_active = Path('/var/run/tribo-session-active')
_guard = Lock()


class Application(BaseModel):
    id: str = Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_+.\-]{0,127}$')
    delay: int = Field(default=0, ge=0, le=600, strict=True)
    active: bool = True


class Startup(BaseModel):
    items: list[Application] = Field(max_length=64)


class Installed(Startup):
    apps: dict[str, str]


class Role(BaseModel):
    target: str = Field(pattern=r'^[a-z_][a-z0-9_-]{0,31}$')
    admin: bool
    admin_user: str = Field(pattern=r'^[a-z_][a-z0-9_-]{0,31}$')
    administrator: SecretStr = Field(min_length=1, max_length=128)


class Account(BaseModel):
    user: str
    name: str
    admin: bool


class Accounts(BaseModel):
    current: str
    users: list[Account]


@router.get('/accounts', summary='Consultar perfis locais do FreeBSD')
def accounts(user: User) -> Accounts:
    import system_settings
    return Accounts(current=user, users=system_settings.accounts()['users'])


def local(request):
    if request.url.scheme != 'http' or request.client.host != '127.0.0.1':
        raise HTTPException(403, 'Use a sessão local do Tribo.')


@router.put('/role', summary='Alterar grupo administrativo mediante confirmação local')
def change_role(user: User, request: Request, value: Role) -> Accounts:
    import system_settings
    local(request)
    with system_settings.user_lock:
        if value.target in ('visitante', user, value.admin_user):
            raise HTTPException(403, 'Não é possível alterar esta conta.')
        current = accounts(user)
        target = next((u for u in current.users if u.user == value.target), None)
        if not target:
            raise HTTPException(404, 'Conta não encontrada.')
        try:
            allowed = system_settings.authenticate(value.administrator.get_secret_value(), value.admin_user)
        except ValueError:
            raise HTTPException(429, 'Aguarde antes de tentar novamente.')
        if not allowed:
            raise HTTPException(403, 'Autenticação recusada.')
        if target.admin == value.admin:
            return current
        if pwd.getpwnam(value.target).pw_gid == grp.getgrnam('wheel').gr_gid:
            raise HTTPException(409, 'O grupo principal desta conta é wheel.')
        cmd = ['/usr/sbin/pw', 'groupmod', 'wheel', '-m' if value.admin else '-d', value.target]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=8)
        except (OSError, subprocess.TimeoutExpired):
            raise HTTPException(503, 'Não foi possível acessar o serviço de contas.')
        result = accounts(user)
        if proc.returncode or not any(u.user == value.target and u.admin == value.admin for u in result.users):
            raise HTTPException(409, 'O FreeBSD não confirmou a mudança de grupo.')
        audit(user, 'accounts.role', f'{value.admin_user} {value.target} wheel={value.admin}')
        return result


def catalog(request):
    import store
    import webapps
    apps = {'terminal': 'Terminal', 'loja': 'Loja'}
    apps.update({'web-'+a['id']: a['nome'] for a in webapps.catalog()['apps'] if a.get('modo')})
    apps.update({'externo-'+a['id']: a['nome'] for a in store.graphical_apps(request) if a['instalado']})
    return apps


@router.get('/startup', summary='Listar aplicativos instalados e início automático desta conta')
def startup(user: User, request: Request) -> Installed:
    return Installed(apps=catalog(request), **read(user, 'startup', {'items': []}))


@router.put('/startup', summary='Escolher aplicativos e atrasos de zero a 600 segundos')
def configure(user: User, request: Request, value: Startup) -> Installed:
    apps = catalog(request)
    ids = {item.id for item in value.items}
    if len(ids) != len(value.items):
        raise HTTPException(422, 'Este aplicativo já está na lista.')
    if ids - apps.keys():
        raise HTTPException(409, 'Remova os aplicativos que já foram desinstalados.')
    write(user, 'startup', value.model_dump())
    audit(user, 'startup.edit', f'{len(ids)} itens')
    return Installed(apps=apps, items=value.items)


@router.post('/startup/claim', summary='Obter uma única vez os aplicativos desta sessão gráfica')
def claim(user: User, request: Request) -> Startup:
    local(request)
    try:
        active = _active.stat()
    except FileNotFoundError:
        raise HTTPException(409, 'Sessão gráfica inativa.')
    marker = {'session': f'{active.st_ino}:{active.st_mtime_ns}'}
    with _guard:
        if read(user, 'startup.last') == marker:
            return Startup(items=[])
        config = Startup.model_validate(read(user, 'startup', {'items': []}))
        apps = catalog(request) if config.items else {}
        items = [a for a in config.items if a.active and a.id in apps]
        write(user, 'startup.last', marker)
        return Startup(items=items)
