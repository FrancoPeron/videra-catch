"""El motor de JavaScript (deno) que yt-dlp necesita para YouTube.

Con la sesión iniciada, YouTube le pone a yt-dlp un desafío que solo se resuelve con JavaScript.
Si deno falta o está dañado (p. ej. una actualización que se cortó a la mitad), YouTube no
devuelve ningún formato y el video «no se puede leer» aunque yt-dlp esté al día. Al arrancar,
la app revisa que deno funcione y, si no, baja uno nuevo a su carpeta de datos.
"""

import io
import os
import platform
import shutil
import subprocess
import urllib.request
import zipfile

from .config import BASE_DIR, CONFIG_DIR, JS_ARGS, NO_WINDOW
from .plataforma import ES_MAC, ES_WIN, EXE

NOMBRE = "deno" + EXE
INCLUIDO = os.path.join(BASE_DIR, NOMBRE)               # el que viene con el programa
REPARADO = os.path.join(CONFIG_DIR, "bin", NOMBRE)      # el que baja la app si aquel no anda
URL = "https://github.com/denoland/deno/releases/latest/download/deno-{}.zip"

# Pistas en la salida de yt-dlp de que falló el motor de JavaScript (y no yt-dlp)
PISTAS_SIN_MOTOR = ("challenge solving failed", "JS runtimes: none")


def funciona(ruta):
    """True si `ruta` es un deno que arranca."""
    if not os.path.isfile(ruta):
        return False
    try:
        r = subprocess.run([ruta, "--version"], capture_output=True, text=True, timeout=20,
                           creationflags=NO_WINDOW)
        return r.returncode == 0 and "deno" in r.stdout.lower()
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def _usar(ruta):
    """Hace que yt-dlp use este deno (JS_ARGS es la misma lista que usa ytdlp.py)."""
    JS_ARGS[:] = ["--js-runtimes", f"deno:{ruta}"]


def _plataforma():
    maquina = platform.machine().lower()
    if ES_WIN:
        return "x86_64-pc-windows-msvc"
    if ES_MAC:
        return ("aarch64" if maquina in ("arm64", "aarch64") else "x86_64") + "-apple-darwin"
    return None


def reparar():
    """Baja deno a la carpeta de datos y lo deja en uso. Devuelve la ruta o lanza OSError."""
    destino = _plataforma()
    if destino is None:
        raise OSError("No hay deno para este sistema.")
    req = urllib.request.Request(URL.format(destino), headers={"User-Agent": "VideraCatch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        datos = r.read()
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        miembro = next((n for n in z.namelist() if os.path.basename(n) == NOMBRE), None)
        if miembro is None:
            raise OSError("El paquete de deno no trae el programa.")
        os.makedirs(os.path.dirname(REPARADO), exist_ok=True)
        temporal = REPARADO + ".nuevo"
        with z.open(miembro) as src, open(temporal, "wb") as dst:
            shutil.copyfileobj(src, dst)
    if not ES_WIN:
        os.chmod(temporal, 0o755)
    if not funciona(temporal):
        os.remove(temporal)
        raise OSError("El deno bajado no arranca.")
    os.replace(temporal, REPARADO)
    _usar(REPARADO)
    return REPARADO


def revisar():
    """Al arrancar: 'ok' si el deno incluido anda; 'reparado' si ya había una copia buena o se
    bajó una; 'falta' si no hay forma (sin internet, etc.). Tarda unos segundos si hay que bajarlo."""
    if not JS_ARGS or "deno:" not in " ".join(JS_ARGS):
        return "ok"                         # usa Node o un deno del sistema: no es asunto nuestro
    if funciona(INCLUIDO):
        return "ok"
    if funciona(REPARADO):
        _usar(REPARADO)
        return "reparado"
    try:
        reparar()
        return "reparado"
    except (OSError, ValueError, zipfile.BadZipFile):
        return "falta"
