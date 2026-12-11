"""Configuração do monitor do quiosque pelo RandR do Xorg."""
import ctypes as c
import json
import os
import subprocess
import re
from pathlib import Path
from threading import RLock, Timer
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api/paje/tela")
saved = Path("/var/db/paje-resolucao")
if not Path("/etc/saci-desktop").exists() and os.environ.get("TRIBO_BOOT_DIR"):
    saved = Path(os.environ["TRIBO_BOOT_DIR"]) / "paje-resolucao"
lock = RLock()
pending = None


def fit_browser(x, d, root, width, height):
    # No quiosque sem gerenciador de janelas, RandR muda a saída mas o
    # Firefox conserva a geometria anterior. Redimensione a janela já aberta.
    parent, tree_root = c.c_ulong(), c.c_ulong()
    children = c.POINTER(c.c_ulong)()
    count = c.c_uint()
    if not x.XQueryTree(d, root, c.byref(tree_root), c.byref(parent),
                        c.byref(children), c.byref(count)):
        return
    try:
        for window in children[:count.value] if count.value else []:
            name, cls = (c.c_void_p * 2)(), None
            if x.XGetClassHint(d, c.c_ulong(window), c.byref(name)):
                try:
                    cls = c.string_at(name[1]).lower() if name[1] else b""
                    if cls == b"firefox":
                        x.XMoveResizeWindow(d, c.c_ulong(window), 0, 0, width, height)
                finally:
                    for value in name:
                        if value:
                            x.XFree(c.c_void_p(value))
    finally:
        if children:
            x.XFree(children)


ROTATIONS = ("normal", "left", "right", "inverted")


def randr(*args):
    binary = "/usr/local/bin/xrandr" if Path("/usr/local/bin/xrandr").exists() else "/usr/bin/xrandr"
    env = {**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0"), "LC_ALL": "C"}
    auth = Path('/var/run/tribo-display-auth')
    if not env.get('XAUTHORITY') and auth.is_file() and os.geteuid() == 0:
        os.environ['XAUTHORITY'] = env['XAUTHORITY'] = auth.read_text().strip()
    result = subprocess.run([binary, *args], env=env,
                            capture_output=True, text=True, timeout=6)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "RandR indisponível")
    return result.stdout


def monitor_state(report):
    active = []
    monitor = None
    for line in report.splitlines():
        if not line.startswith(" "):
            monitor = None
            head = re.match(r"^(\S+) connected (?:primary )?(\d+x\d+)[+-]\d+[+-]\d+([^()]*)(?:\(([^)]*)\))?", line)
            if head:
                name, geometry, flags, supported = head.groups()
                rotations = [value for value in ROTATIONS if value in (supported or "").split()]
                rotation = next((v for v in ROTATIONS if v in flags.split()), "normal")
                monitor = dict(saida=name, geometria=geometry, orientacao=rotation, orientacoes=rotations or [rotation],
                               frequencias={}, hz=None, atual=None)
                active.append(monitor)
            continue
        parts = line.split()
        if monitor is None or len(parts)<2 or not re.fullmatch(r"\d+x\d+",parts[0]):
            continue
        rates = monitor["frequencias"].setdefault(parts[0], [])
        for rate in parts[1:]:
            value = rate.rstrip("*+")
            if re.fullmatch(r"\d+(?:\.\d+)?", value):
                if value not in rates:
                    rates.append(value)
                if "*" in rate:
                    monitor.update(atual=parts[0], hz=value)
    if len(active)!=1 or not active[0]["atual"]:
        raise RuntimeError("O ajuste do totem requer uma única saída ativa com modo identificado.")
    result = active[0]
    result["modos"] = list(result["frequencias"])
    return result


def selection(state):
    return {k:state[k] for k in ("modo","orientacao","hz","saida") if k in state} | {"modo":state["atual"]}


def resize_kiosk(geometry):
    x = c.CDLL("libX11.so.6")
    x.XOpenDisplay.restype = c.c_void_p
    d = c.c_void_p(x.XOpenDisplay(os.fsencode(os.environ.get("DISPLAY",":0"))))
    if d:
        try:
            x.XDefaultRootWindow.restype = c.c_ulong
            fit_browser(x, d, c.c_ulong(x.XDefaultRootWindow(d)), *map(int,geometry.split("x")))
            x.XSync(d,0)
        finally:
            x.XCloseDisplay(d)


def display(modo=None, orientacao=None, hz=None, saida=None):
    state = monitor_state(randr("--query"))
    if state["saida"] == "default":
        log = Path("/tmp/saci-xorg.log")
        physical = set(re.findall(r'VESA\(0\):\s+\*?Built-in mode "(\d+x\d+)"',
                                  log.read_text(errors="replace") if log.exists() else ""))
        if physical:
            state["modos"] = [m for m in state["modos"] if m in physical or m == state["atual"]]
    if state["saida"] == "default":
        log = Path("/tmp/saci-xorg.log")
        if log.is_file() and os.access(log, os.R_OK):
            match = re.search(r'\(II\) (scfb|VESA)\(0\)', log.read_text(errors="replace"), re.I)
            if match:
                state["driver"] = match.group(1)
    if modo is None:
        return state
    if saida and saida != state["saida"]:
        raise ValueError("O monitor conectado mudou")
    if modo not in state["modos"] or orientacao not in state["orientacoes"]:
        raise ValueError("Configuração indisponível neste monitor")
    args = ["--output",state["saida"],"--mode",modo,"--rotate",orientacao]
    if hz:
        if hz not in state["frequencias"][modo]:
            raise ValueError("Frequência indisponível nesta resolução")
        if float(hz)>0:
            args += ["--rate",hz]
    randr(*args)
    current = monitor_state(randr("--query"))
    if current["atual"]!=modo or current["orientacao"]!=orientacao or (hz and current["hz"]!=hz):
        raise RuntimeError("O driver não aplicou o modo solicitado")
    resize_kiosk(current["geometria"])
    return current


def startup():
    current = display()
    if saved.is_file():
        try:
            raw = saved.read_text().strip()
            settings = json.loads(raw) if raw.startswith("{") else {"modo":raw,"orientacao":current["orientacao"]}
            return display(**settings)
        except (TypeError, ValueError, RuntimeError, OSError, subprocess.SubprocessError):
            return display()
    return current


def restore(token):
    global pending
    with lock:
        if pending and pending[0] == token:
            try:
                display(**pending[1])
            finally:
                pending = None


def local(request):
    admin = getattr(request.state, 'tribo_admin', '')
    if admin and request.url.scheme == 'https' and request.headers.get('origin') == 'https://' + request.url.netloc:
        if admin == Path('/etc/saci-session-user').read_text().strip():
            return
        raise HTTPException(403, 'Use a conta ativa no monitor')
    if request.client.host != "127.0.0.1" or request.headers.get("origin") != "http://127.0.0.1:8000":
        raise HTTPException(403, "Abra a configuração no desktop local")


@router.get("")
def read():
    with lock:
        try:
            return {**display(), "teste": pending[0] if pending else None}
        except (OSError, RuntimeError, subprocess.SubprocessError) as err:
            raise HTTPException(503, str(err))


@router.post("/testar")
def test(request: Request, modo: str, orientacao: str | None = None, hz: str | None = None):
    global pending
    local(request)
    with lock:
        if pending:
            raise HTTPException(409, "Já existe um teste em andamento")
        previous = selection(display())
        try:
            display(modo, orientacao or previous["orientacao"], hz, previous["saida"])
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as err:
            if not isinstance(err, ValueError):
                display(**previous)
            raise HTTPException(422, str(err))
        token = uuid4().hex
        timer = Timer(15, restore, (token,))
        timer.daemon = True
        pending = (token, previous, timer)
        timer.start()
        return {"teste": token}


@router.post("/confirmar")
def confirm(request: Request, teste: str):
    global pending
    local(request)
    with lock:
        if not pending or pending[0] != teste:
            raise HTTPException(409, "O teste já terminou")
        tmp = saved.with_suffix(".tmp")
        tmp.write_text(json.dumps(selection(display())) + "\n")
        os.replace(tmp, saved)
        pending[2].cancel()
        pending = None
        return {"ok": True}


if __name__ == "__main__":
    print(startup()["geometria"].replace("x", " "))
