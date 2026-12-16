"""Supervisor independente. Só persiste a política depois da confirmação."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import time

RUN = Path('/var/run/tribo-pf')
RULES = Path('/etc/tribo-pf.conf')
RC = Path('/etc/rc.conf.d/pf')
START = 'pf_enable="YES"\npf_rules="/etc/tribo-pf.conf"\n'
MARK = '# Tribo PF v1\n'


def atomic(path, text):
    tmp = path.with_suffix('.tmp-'+str(os.getpid()))
    with tmp.open('w') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def command(*args, data=None):
    return subprocess.run(args, input=data, text=True, capture_output=True,
                          timeout=5, check=True, env={'LC_ALL':'C','PATH':'/sbin:/bin:/usr/sbin:/usr/bin'}).stdout


def pf(*args, data=None):
    return command('/sbin/pfctl', *args, data=data)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def snapshot():
    if not Path('/dev/pf').exists():
        command('/sbin/kldload','pf')
    managed = RULES.is_file() and RC.is_file() and RC.read_text()==START
    old = RULES.read_text() if managed else ''
    active = 'Status: Enabled' in pf('-si')
    if (Path('/etc/pf.conf').exists() or pf('-sn') or pf('-s','Anchors')
        or pf('-s','Tables') or (managed and not old.startswith(MARK))
        or (not managed and (RC.exists() or RULES.exists() or active or pf('-sr')
            or command('/usr/sbin/sysrc','-n','pf_enable').strip()!='NO'
            or command('/usr/sbin/sysrc','-n','pf_rules').strip()!='/etc/pf.conf'))):
        raise ValueError('external')
    if managed:
        pf('-nf','-',data=old)
        if not active or digest(pf('-sr')) != HASH.read_text():
            raise ValueError('external')
    return old


def healthy():
    try:
        # Do not trigger sshd PerSourcePenalties with repeated unauthenticated sessions.
        listeners=command('/usr/bin/sockstat','-4l','-p','22').splitlines()
        if not any(len(f)>5 and f[1]=='sshd' and f[5].endswith(':22')
                   and not f[5].startswith('127.') for f in map(str.split,listeners)):
            return False
        cert='/var/db/tribo-lan/cert.pem'
        ctx=ssl.create_default_context(cafile=cert)
        from cryptography import x509
        leaf=x509.load_pem_x509_certificate(Path(cert).read_bytes())
        name=leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)[0]
        with socket.create_connection(('127.0.0.1',8445),1) as raw:
            with ctx.wrap_socket(raw,server_hostname=name) as web:
                web.sendall(b'GET /api/health HTTP/1.0\r\nHost: localhost\r\n\r\n')
                return web.recv(256).split()[1] in (b'200',b'401',b'403')
    except (OSError,IndexError,KeyError,ValueError,subprocess.SubprocessError):
        return False


def state():
    try:
        return json.loads((RUN/'state').read_text())
    except FileNotFoundError:
        return {'phase':'idle'}


def publish(**values):
    atomic(RUN/'state',json.dumps(values))


def rollback(old):
    if old:
        pf('-f','-',data=old)
        atomic(RULES,old)
        atomic(HASH,digest(pf('-sr')))
    else:
        if 'Status: Enabled' in pf('-si'):
            pf('-d')
        pf('-f','-',data='')
        if RC.exists() and RC.read_text()==START:
            RC.unlink()
        RULES.unlink(missing_ok=True)
        HASH.unlink(missing_ok=True)


HASH=Path('/etc/tribo-pf.sha256')


def supervise(job):
    token=job['token']
    def status(phase, **extra):
        publish(phase=phase,token=token,owner=job['owner'],version=job['version'],**extra)
    status('checking')
    rules=job['rules']
    changed=False
    try:
        old=snapshot()
        pf('-nf','-',data=rules)
        if not healthy():
            return status('offline')
        changed=True
        pf('-f','-',data=rules)
        if not old:
            pf('-e')
        checksum=digest(pf('-sr'))
        end=time.monotonic()+60
        status('pending',expires=int(time.time()+60))
        while time.monotonic()<end:
            if not healthy():
                break
            signal=RUN/token
            if signal.exists():
                if (signal.read_text()=='confirm' and time.monotonic()<end
                        and checksum==digest(pf('-sr')) and 'Status: Enabled' in pf('-si')):
                    atomic(RULES,rules)
                    atomic(HASH,checksum)
                    atomic(RC,START)
                    changed=False
                    return status('confirmed')
                break
            time.sleep(1)
    except ValueError:
        if not changed:
            return status('external')
    except Exception:
        if not changed:
            return status('failed')
    finally:
        (RUN/token).unlink(missing_ok=True)
        if changed:
            for _ in range(3):
                try:
                    rollback(old)
                except Exception:
                    time.sleep(1)
                else:
                    status('reverted')
                    break
            else:
                status('recovery_error')


if __name__=='__main__':
    os.umask(0o077)
    RUN.mkdir(mode=0o700,exist_ok=True)
    with (RUN/'lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        supervise(json.load(sys.stdin))
