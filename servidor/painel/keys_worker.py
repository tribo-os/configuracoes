"""Manipula somente artefatos da própria conta, depois da redução de privilégios."""
import fcntl
import json
import os
from pathlib import Path
import pwd
import sqlite3
import ssl
import stat
import subprocess
import sys
import tempfile

CERTUTIL = '/usr/local/bin/certutil'


def owned(path, directory=False):
    s = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o022
            or (not directory and s.st_nlink != 1)):
        raise PermissionError()
    return s


def authorized(home, record, remove):
    folder = home / '.ssh'
    if not remove:
        folder.mkdir(mode=0o700, exist_ok=True)
    owned(folder, True)
    target = folder / 'authorized_keys'
    original = None
    before = b''
    if os.path.lexists(target):
        original = owned(target)
        if original.st_size > 2**20:
            raise ValueError()
        before = target.read_bytes()
    public = record['public'].encode('ascii')
    marker = b'restrict,pty ' + public + b' tribo-' + record['token'].encode('ascii') + b'\n'
    if remove:
        lines = before.splitlines(keepends=True)
        if lines.count(marker) != 1:
            raise ValueError()
        lines.remove(marker)
        after = b''.join(lines)
    else:
        if public.split()[1] in before:
            raise ValueError()
        after = before + (b'\n' if before and not before.endswith(b'\n') else b'') + marker
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        staging = Path(tmp.name)
        try:
            tmp.write(after)
            tmp.flush()
            os.fsync(tmp.fileno())
            if original is None:
                os.link(staging, target)
            else:
                current = owned(target)
                if (current.st_ino != original.st_ino or current.st_ctime_ns != original.st_ctime_ns
                        or target.read_bytes() != before):
                    raise ValueError()
                os.replace(staging, target)
        finally:
            staging.unlink(missing_ok=True)


def trust(home, record, remove):
    profile = home / '.local/share/paje' / record['profile'] / 'firefox'
    if profile.resolve() != profile:
        raise PermissionError()
    owned(profile, True)
    db = profile / 'cert9.db'
    owned(db)
    nickname = 'tribo-' + record['token']
    der = ssl.PEM_cert_to_DER_cert(record['public'])

    def nss(*args, data=b''):
        return subprocess.run([CERTUTIL, '-d', 'sql:' + str(profile), *args],
                              input=data, capture_output=True, check=True, timeout=5).stdout

    def present():
        con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
        try:
            return bool(con.execute('SELECT 1 FROM nssPublic WHERE a11=? LIMIT 1', (der,)).fetchone())
        finally:
            con.close()

    def matches():
        lines = nss('-L').splitlines()
        return (sum(line.split() == [nickname.encode(), b'P,,'] for line in lines) == 1
                and nss('-L', '-n', nickname, '-r') == der)

    if remove:
        if not matches():
            raise ValueError()
        nss('-D', '-n', nickname)
        if present():
            raise ValueError()
    else:
        if present() or nickname.encode() in nss('-L'):
            raise ValueError()
        nss('-A', '-n', nickname, '-t', 'P,,', data=der)
        if not matches():
            raise RuntimeError()


def run():
    os.umask(0o077)
    uid = os.getuid()
    if uid < 1000 or uid != os.geteuid() or uid == 65534:
        raise PermissionError()
    home = Path(pwd.getpwuid(uid).pw_dir)
    owned(home, True)
    data = json.load(sys.stdin)
    lock = os.open(home, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        fn = {'ssh_access': authorized, 'firefox': trust}[data['kind']]
        fn(home, data['metadata'], data['remove'])
    finally:
        os.close(lock)


if __name__ == '__main__':
    try:
        run()
    except FileNotFoundError:
        sys.exit(3)
    except (PermissionError, ValueError):
        sys.exit(4)
