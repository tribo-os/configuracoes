"""Settings for the installed Tribo workstation."""
from pathlib import Path
import grp
import os
import pwd
import re
import shutil
import subprocess
import tempfile
import threading

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr
from partition_admin import authenticate

router = APIRouter(prefix='/api/settings')
user_lock = threading.Lock()
ACCESS_GROUPS = ('wheel', 'video', 'audio', 'operator', 'www', 'docker', 'dialer', 'network', 'vboxusers')
LIBRARIES = ('Desktop', 'Documents', 'Downloads', 'Music', 'Pictures', 'Videos', 'Projects', 'Books', 'Models3D')


def installed():
    if not Path('/etc/saci-desktop').is_file():
        raise HTTPException(409, 'installed_system_required')


def available_groups():
    return set(ACCESS_GROUPS).intersection(group.gr_name for group in grp.getgrall())


@router.get('/accounts')
def accounts():
    installed()
    wheel = grp.getgrnam('wheel')
    users = []
    for user in pwd.getpwall():
        if not (1000 <= user.pw_uid < 65534 and re.fullmatch(r'/home/[a-zA-Z0-9_-]+/system', user.pw_dir)):
            continue
        admin = user.pw_gid == wheel.gr_gid or user.pw_name in wheel.gr_mem
        users.append(dict(name=user.pw_gecos.split(',')[0], user=user.pw_name, admin=admin))
    return dict(users=users, groups=sorted(available_groups()))


class NewUser(BaseModel):
    user: str = Field(pattern=r'^[a-z][a-z0-9_-]{0,30}$')
    name: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=8, max_length=128)
    admin_user: str = Field(pattern=r'^[a-z_][a-z0-9_-]{0,31}$')
    administrator: SecretStr = Field(min_length=1, max_length=128)
    groups: list[str] = Field(default_factory=list, max_length=len(ACCESS_GROUPS))


@router.post('/accounts', status_code=201)
def create_account(value: NewUser, request: Request):
    installed()
    if request.headers.get('origin') != 'http://127.0.0.1:8000' or request.client.host != '127.0.0.1':
        raise HTTPException(403, 'local_session_required')
    name = value.name.strip()
    password = value.password.get_secret_value()
    if not name or any(c in name for c in ':,\n\r\0') or any(c in password for c in '\n\r\0'):
        raise HTTPException(422, 'invalid_account')
    guest = value.user == "visitante"
    selected = set(value.groups)
    if guest and selected:
        raise HTTPException(422, "guest_groups_not_allowed")
    if not selected <= available_groups():
        raise HTTPException(422, 'invalid_groups')
    with user_lock:
        try:
            allowed = authenticate(value.administrator.get_secret_value(), value.admin_user)
        except ValueError:
            raise HTTPException(429, 'retry')
        if not allowed:
            raise HTTPException(403, 'authentication_failed')
        base = Path('/home') / value.user
        try:
            pwd.getpwnam(value.user)
        except KeyError:
            pass
        else:
            raise HTTPException(409, 'account_exists')
        try:
            base.mkdir(mode=0o700)
        except FileExistsError:
            raise HTTPException(409, 'account_exists')
        created = False
        try:
            home = base/'system'
            workspace = base/'Workspace'
            home.mkdir(mode=0o700)
            workspace.mkdir(mode=0o700)
            for folder in (('Downloads',) if guest else LIBRARIES):
                (workspace/folder).mkdir(mode=0o700)
            cmd = ['/usr/sbin/pw','useradd','-n',value.user,'-c',name,'-d',str(home),'-s','/usr/sbin/nologin' if guest else '/bin/sh','-h','0']
            if selected:
                cmd.extend(['-G', ','.join(sorted(selected))])
            subprocess.run(cmd, input=password+'\n', text=True, capture_output=True, check=True)
            created = True
            record = pwd.getpwnam(value.user)
            for folder in [*workspace.iterdir(), workspace, home]:
                os.chown(folder, record.pw_uid, record.pw_gid)
            os.chown(base, 0, record.pw_gid)
            base.chmod(0o750)
        except Exception:
            if created:
                subprocess.run(['/usr/sbin/pw','userdel','-n',value.user], check=True)
            shutil.rmtree(base)
            raise HTTPException(500, 'creation_failed')
    return {'user':value.user}


@router.get('/energy')
def energy():
    installed()
    def sysctl(key):
        result = subprocess.run(['/sbin/sysctl','-n',key], capture_output=True, text=True, timeout=3)
        return result.stdout.strip() if result.returncode == 0 else None
    return dict(ac=sysctl('hw.acpi.acline'), battery=sysctl('hw.acpi.battery.life'),
                sleep=sysctl('hw.acpi.supported_sleep_state'))


class SessionPolicy(BaseModel):
    autologin_user: str | None = Field(default=None, pattern=r"^[a-z_][a-z0-9_-]{0,31}$")
    autologin: bool = True
    numlock: bool = True
    idle_minutes: int = Field(default=10, ge=0, le=60)
    display_minutes: int = Field(default=15, ge=0, le=240)


class PolicyChange(SessionPolicy):
    admin_user: str = Field(pattern=r'^[a-z_][a-z0-9_-]{0,31}$')
    administrator: SecretStr = Field(min_length=1, max_length=128)


POLICY = Path('/var/db/tribo-session.json')


@router.get('/policy')
def read_policy():
    installed()
    policy = SessionPolicy.model_validate_json(POLICY.read_bytes()) if POLICY.exists() else SessionPolicy()

    if not policy.autologin_user:
        default = Path('/var/db/tribo-default-user')
        policy.autologin_user = (default if default.exists() else Path('/etc/saci-session-user')).read_text().strip()
    return policy


@router.put('/policy')
def write_policy(value: PolicyChange, request: Request):
    installed()
    if request.headers.get('origin') != 'http://127.0.0.1:8000' or request.client.host != '127.0.0.1':
        raise HTTPException(403, 'local_session_required')
    with user_lock:
        try:
            allowed = authenticate(value.administrator.get_secret_value(), value.admin_user)
        except ValueError:
            raise HTTPException(429, 'retry')
        if not allowed:
            raise HTTPException(403, 'authentication_failed')
        policy = SessionPolicy.model_validate(value.model_dump(exclude={'administrator'}))
        if policy.autologin_user is None:
            policy.autologin_user = read_policy().autologin_user
        if policy.autologin and policy.autologin_user not in {a["user"] for a in accounts()["users"]}:
            raise HTTPException(422, "invalid_account")
        with tempfile.NamedTemporaryFile(dir=POLICY.parent, mode='w', delete=False) as f:
            f.write(policy.model_dump_json())
            os.fchmod(f.fileno(), 0o644)
        os.replace(f.name, POLICY)
    return policy


@router.post('/switch', status_code=202)
def switch_session(request: Request):
    installed()
    if request.headers.get('origin') != 'http://127.0.0.1:8000' or request.client.host != '127.0.0.1':
        raise HTTPException(403, 'local_session_required')
    Path('/var/run/tribo-switch-request').touch(mode=0o644)
    return {'requested': True}


class Login(BaseModel):
    user: str = Field(pattern=r'^[a-z_][a-z0-9_-]{0,31}$')
    password: SecretStr = Field(min_length=1, max_length=128)


GREETER = Path('/var/run/tribo-greeter')
last_login_attempt = 0.0


@router.post('/login')
def login(value: Login, request: Request):
    import secrets
    import time
    from partition_admin import verify_password
    global last_login_attempt
    installed()
    if request.client.host != '127.0.0.1' or request.headers.get('origin') != 'http://127.0.0.1:8000':
        raise HTTPException(403)
    with user_lock:
        ticket=GREETER/'challenge'
        if not ticket.is_file() or not secrets.compare_digest(ticket.read_bytes(),request.headers.get('x-tribo-greeter','').encode()):
            raise HTTPException(403)
        if time.monotonic()-last_login_attempt < 2:
            raise HTTPException(429)
        last_login_attempt=time.monotonic()
        candidates={a['user'] for a in accounts()['users']}
        if value.user not in candidates or not verify_password(value.user,value.password.get_secret_value()):
            raise HTTPException(403)
        ticket.unlink()
        tmp = GREETER/'account.new'
        tmp.write_text(value.user)
        tmp.replace(GREETER/'account')
    return {'accepted': True}
