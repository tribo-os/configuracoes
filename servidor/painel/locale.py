"""Preferências por conta e verificações ortográficas locais."""
from datetime import datetime
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import threading
import time
from urllib.request import urlopen
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Request
from .core import User, audit, read, write
from .locale_schema import (Check, Code, ManualClock, Preferences, RegionalState,
                            SpellPreferences, SpellState, SystemInfo, Verdict)
from .locale_packs import PACKS, REVISION

router = APIRouter(prefix="/locale")
REGION = ["Região, idioma e hora"]
SPELL = ["Ortografia"]
ENGINE = Path("/usr/local/bin/hunspell")
CACHE = Path("/var/db/tribo-spelling")
download_lock = threading.Lock()


def zone_name():
    zonefile = Path("/var/db/zoneinfo")
    return zonefile.read_text().strip() if zonefile.exists() else "UTC"


@router.get("/preferences", tags=REGION, summary="Consultar formatos da conta e horário do servidor")
def preferences(user: User) -> RegionalState:
    zone = zone_name()
    return RegionalState(**read(user, "region", {}), zone=zone, now=datetime.now(ZoneInfo(zone)))


@router.put("/preferences", tags=REGION, summary="Salvar idioma, formato regional e exibição do relógio")
def save_preferences(value: Preferences, user: User) -> RegionalState:
    write(user, "region", value.model_dump())
    audit(user, "locale.save", value.language or "default")
    return preferences(user)


@router.post("/manual-clock", tags=REGION, summary="Ajustar relógio local com NTP desligado (administrador)")
def manual(value: ManualClock, request: Request, user: User) -> RegionalState:
    import tribo_controls
    tribo_controls.authorize(request)
    with tribo_controls.lock:
        state = tribo_controls.clock()
        if state["zone"] != value.zone or state["ntp"] or state["running"]:
            raise HTTPException(409, "Confira o fuso atual e desative a sincronização NTP.")
        zone = ZoneInfo(state["zone"])
        local = value.local_time
        stamp = local.replace(tzinfo=zone).timestamp()
        if (datetime.fromtimestamp(stamp, zone).replace(tzinfo=None) != local
                or local.replace(tzinfo=zone, fold=1).timestamp() != stamp):
            raise HTTPException(422, "Horário ambíguo ou inexistente no fuso selecionado.")
        try:
            time.clock_settime(time.CLOCK_REALTIME, stamp)
        except OSError as exc:
            raise HTTPException(409, "O sistema recusou o ajuste do relógio.") from exc
        audit(user, "clock.set", value.zone)
    return preferences(user)


@router.get("/system", tags=["Sobre este sistema"], summary="Consultar hardware e volume raiz")
def system_info(user: User) -> SystemInfo:
    storage = shutil.disk_usage("/")
    try:
        memory = int(subprocess.check_output(["/sbin/sysctl", "-n", "hw.physmem"], timeout=3, stderr=subprocess.DEVNULL))
    except (ValueError, OSError, subprocess.SubprocessError):
        memory = None
    return SystemInfo(host=platform.node(), release=platform.system()+" "+platform.release(),
                      arch=platform.machine(), cpus=os.cpu_count(), memory=memory,
                      total=storage.total, free=storage.free)


def pack(code):
    if code not in PACKS:
        raise HTTPException(404)
    return CACHE / REVISION / code / "tribo"


def available(code):
    return all(pack(code).with_suffix(ext).is_file() for ext in (".aff", ".dic"))


def ensure_pack(code):
    target = pack(code)
    with download_lock:
        if available(code):
            return
        src, aff, dic = PACKS[code]
        folder = target.parent.parent
        try:
            folder.mkdir(mode=0o755, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                for ext, digest in ((".aff", aff), (".dic", dic)):
                    url = f"https://raw.githubusercontent.com/LibreOffice/dictionaries/{REVISION}/{src}{ext}"
                    with urlopen(url, timeout=20) as response:
                        data = response.read(8*1024*1024)
                    if hashlib.sha256(data).hexdigest() != digest:
                        raise HTTPException(502, "Conteúdo do dicionário divergente.")
                    file = Path(tmp) / ("tribo"+ext)
                    file.write_bytes(data)
                    file.chmod(0o644)
                Path(tmp).chmod(0o755)
                os.rename(tmp, target.parent)
        except OSError as exc:
            raise HTTPException(503, "Não foi possível obter o dicionário.") from exc


@router.get("/spell", tags=SPELL, summary="Listar dicionários e preferências desta conta")
def spelling(user: User) -> SpellState:
    enabled = read(user, "spell.packs", {}).get("codes", [])
    return SpellState(**read(user, "spell", {}), installed=[x for x in enabled if available(x)],
                      engine=os.access(ENGINE, os.X_OK))


@router.put("/spell", tags=SPELL, summary="Salvar dicionário pessoal e integração com editores")
def configure(value: SpellPreferences, user: User) -> SpellState:
    write(user, "spell", value.model_dump())
    return spelling(user)


@router.put("/spell/{code}", tags=SPELL, summary="Instalar dicionário verificado ou desativá-lo nesta conta")
def install(code: Code, enabled: bool, user: User) -> SpellState:
    if enabled:
        ensure_pack(code)
    codes = set(spelling(user).installed)
    if enabled:
        codes.add(code)
    else:
        codes.discard(code)
    write(user, "spell.packs", {"codes": sorted(codes)})
    audit(user, "spell.install" if enabled else "spell.disable", code)
    return spelling(user)


@router.post("/check", tags=SPELL, summary="Consultar uma palavra localmente com Hunspell")
def check(value: Check, user: User) -> Verdict:
    state = spelling(user)
    if not state.enabled or value.language not in state.installed:
        raise HTTPException(409, "Ative a ortografia e instale o idioma escolhido.")
    if value.word.casefold() in {w.casefold() for w in state.words}:
        return Verdict(valid=True, suggestions=[])
    try:
        output = subprocess.check_output(
            [str(ENGINE), "-a", "-i", "UTF-8", "-d", str(pack(value.language))],
            input="^"+value.word+"\n", encoding="utf-8", stderr=subprocess.DEVNULL,
            timeout=4, env={"HOME": "/var/empty", "LANG": "C.UTF-8"},
            **({"user":"nobody", "group":"nobody", "extra_groups":[]} if os.getuid()==0 else {}))
    except (OSError, KeyError, subprocess.SubprocessError) as exc:
        raise HTTPException(503, "Hunspell indisponível.") from exc
    for line in output.splitlines()[1:]:
        if line.startswith(("&", "#", "?")):
            return Verdict(valid=False, suggestions=line.partition(": ")[2].split(", ")[:10] if ": " in line else [])
    return Verdict(valid=True, suggestions=[])
