"""Read-only FreeBSD probes. Never toggle services, apply PF rules or modify files."""
import os
import re
import subprocess
import sys
from pathlib import Path
from pydantic import BaseModel
from fastapi import HTTPException

PFCTL = '/sbin/pfctl'
CLAM = '/usr/local/bin/clamscan'
PKG = '/usr/local/sbin/pkg'


class HostStatus(BaseModel):
    pf: bool | None
    ssh: bool | None
    web: bool | None
    files: bool | None
    mdns: bool | None
    clam: bool
    pf_tools: bool


class Result(BaseModel):
    state: str
    detail: str


def run(*args, seconds=5, user=None):
    try:
        return subprocess.run(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, errors='replace',
            env={'PATH': '/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin',
                 'LC_ALL': 'C', 'HOME': '/nonexistent'}, timeout=seconds, user=None if user is None else user.pw_uid,
            group=None if user is None else user.pw_gid,
            extra_groups=None if user is None else [], check=False
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(504, 'Tempo de verificação excedido. Nenhum resultado confirmado.')
    except OSError:
        return None


def status():
    freebsd = sys.platform.startswith('freebsd')
    pf = run(PFCTL, '-si') if freebsd else None
    sockets = run('/usr/bin/sockstat','-46l') if freebsd else None
    def listening(port, proto='tcp'):
        if not sockets or sockets.returncode:
            return None
        for line in sockets.stdout.splitlines():
            fields = line.split()
            if len(fields) < 7 or not fields[4].startswith(proto):
                continue
            host, _, value = fields[5].rpartition(':')
            if value == str(port) and host not in ('127.0.0.1','[::1]','::1'):
                return True
        return False

    match = re.search(r'^Status:\s+(Enabled|Disabled)',pf.stdout,re.M) if pf and not pf.returncode else None
    return HostStatus(pf=match[1]=='Enabled' if match else None,
                      pf_tools=freebsd and os.access(PFCTL,os.X_OK),
                      ssh=listening(22),web=listening(8445),files=listening(445),
                      mdns=listening(5353,'udp'),clam=os.access(CLAM,os.X_OK))


def verify(kind):
    if not sys.platform.startswith('freebsd'):
        raise HTTPException(503,'Requer FreeBSD.')
    if kind=='memory':
        res = run('/sbin/sysctl','-n','hw.physmem')
        if res and res.stdout.strip().isdigit():
            return Result(state='Inventário',detail=f'{int(res.stdout)/2**30:.2f} GiB físicos. Sem teste de células.')
    elif kind=='disk':
        res = run('/sbin/sysctl','-n','kern.disks')
        drives = re.findall(r'\b(?:ada|da|nda|nvd)\d+\b',res.stdout) if res else []
        rows=[]
        for disk in drives[:4]:
            value=run('/usr/local/sbin/smartctl','-H','/dev/'+disk)
            if not value or value.returncode & 7:
                rows.append(disk+' · SMART indisponível')
            elif value.returncode & 8:
                rows.append(disk+' · falha SMART')
            elif re.search(r':\s*(PASSED|OK)\b',value.stdout):
                rows.append(disk+' · passou no SMART')
            else:
                rows.append(disk+' · verificar SMART')
        if rows:
            return Result(state='Discos', detail=' | '.join(rows))
    else:
        audit=kind=='audit'
        cmd=['audit'] if audit else ['check','-s','-a']
        res=run(PKG,*cmd,seconds=55)
        if res:
            label = 'Avisos locais do pkg audit' if audit else 'Somas dos arquivos de pacotes FreeBSD'
            return Result(state='Concluído' if not res.returncode else 'Revisar',
                          detail=label+' · '+(res.stdout.strip()[:1200] or ('sem divergências' if not res.returncode else 'verificação inconclusiva')))
    raise HTTPException(503,'Recurso indisponível ou sem permissão de leitura.')


def scan(account, folder):
    import pwd
    if not sys.platform.startswith('freebsd') or not os.access(CLAM,os.X_OK):
        raise HTTPException(503,'ClamAV indisponível.')
    user=pwd.getpwnam(account)
    workspace=Path('/home')/account/'Workspace'
    target=workspace/folder
    if not user.pw_uid or target.resolve()!=target or not target.is_relative_to(workspace) or not target.is_dir():
        raise HTTPException(404,'Pasta do Workspace indisponível.')
    res=run(CLAM,'--infected','--recursive','--follow-dir-symlinks=0','--follow-file-symlinks=0',
            '--cross-fs=no',str(target),seconds=55,user=user)
    if not res or res.returncode not in (0,1) or 'Scanned files:' not in res.stdout:
        raise HTTPException(503,'Verifique as assinaturas e permissões do ClamAV.')
    return Result(state='Detecção' if res.returncode else 'Concluído',
                  detail=res.stdout.replace(str(workspace),'Workspace')[:1600])
