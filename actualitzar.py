# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Actualitzacions de CocBot.

Des de la versió 1.4 CocBot es distribueix com a CocBot.exe (GitHub Releases).
  - Si ja ets a l'.exe: es baixa el CocBot.exe nou i un petit .bat el substitueix en tancar.
  - Si encara fas servir la versió amb Python: es baixa CocBot.exe a la mateixa carpeta
    (es mantenen config.json, analisi/ i plantilles/), es crea la icona i es treu el codi antic.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

CONGELAT = getattr(sys, "frozen", False)
BASE = os.path.dirname(sys.executable) if CONGELAT else os.path.dirname(os.path.abspath(__file__))
REPO_DEFECTE = "20polozz/cocbot"
URL_EXE = "https://github.com/{repo}/releases/latest/download/CocBot.exe"
VERSIO_INTEGRADA = "1.4.0"          # la posa el procés de compilació


def _repo():
    try:
        with open(os.path.join(BASE, "config.json"), encoding="utf-8") as f:
            return json.load(f).get("actualitzacions", {}).get("repo", REPO_DEFECTE)
    except Exception:
        return REPO_DEFECTE


def versio_local():
    for ruta in (os.path.join(getattr(sys, "_MEIPASS", BASE), "versio.txt"), os.path.join(BASE, "versio.txt")):
        try:
            with open(ruta, encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            pass
    return VERSIO_INTEGRADA


def _num(v):
    try:
        return tuple(int(x) for x in v.lstrip("v").split("."))
    except Exception:
        return (0,)


def _get(url, timeout=20, json_=False):
    req = urllib.request.Request(url, headers={"User-Agent": "CocBot", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = r.read()
    return json.loads(d) if json_ else d


def comprovar():
    if not CONGELAT:
        return z_comprovar()
    return _comprovar_exe()


def _comprovar_exe():
    try:
        rel = _get(f"https://api.github.com/repos/{_repo()}/releases/latest", 10, True)
    except Exception as e:
        if "404" in str(e):
            return {"ok": True, "local": versio_local(), "remota": versio_local(), "nova": False, "novetats": ""}
        return {"ok": False, "local": versio_local(), "error": f"No puc connectar amb GitHub ({e})"}
    remota = (rel.get("tag_name") or "0").lstrip("v")
    te_exe = any(a.get("name") == "CocBot.exe" for a in rel.get("assets", []))
    nova = te_exe and (_num(remota) > _num(versio_local()) or not CONGELAT)
    return {"ok": True, "local": versio_local(), "remota": remota, "nova": nova,
            "novetats": (rel.get("body") or "")[:3000], "repo": _repo()}


def programa_actual():
    exe = os.path.join(BASE, "CocBot.exe")
    return exe if os.path.exists(exe) else sys.executable


def _baixar_exe(desti):
    url = URL_EXE.format(repo=_repo())
    req = urllib.request.Request(url, headers={"User-Agent": "CocBot"})
    tmp = desti + ".part"
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            f.write(b)
    if os.path.getsize(tmp) < 5_000_000:
        os.remove(tmp)
        raise RuntimeError("la descàrrega ha fallat")
    os.replace(tmp, desti)


def _crear_acces(exe):
    try:
        ps = ("$ws=New-Object -ComObject WScript.Shell;"
              "$l=$ws.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\CocBot.lnk');"
              f"$l.TargetPath='{exe}';$l.WorkingDirectory='{BASE}';$l.IconLocation='{exe},0';$l.Save()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, timeout=20)
        os.makedirs(os.path.join(BASE, "analisi"), exist_ok=True)
        open(os.path.join(BASE, "analisi", ".acces_directe"), "w").close()
    except Exception:
        pass


def _treure_codi_antic():
    """Després de passar a l'.exe, treu el codi font (no a la carpeta del desenvolupador)."""
    if os.path.exists(os.path.join(BASE, ".desenvolupador")):
        return
    antic = os.path.join(BASE, "_antic")
    os.makedirs(antic, exist_ok=True)
    for f in os.listdir(BASE):
        if f.endswith((".py", ".bat", ".ps1")) or f in ("requirements.txt", "requirements-ia.txt", "__pycache__", "ui", "ia"):
            try:
                os.replace(os.path.join(BASE, f), os.path.join(antic, f))
            except OSError:
                pass
    import shutil
    shutil.rmtree(antic, ignore_errors=True)


def actualitzar():
    if not CONGELAT:
        return z_actualitzar()
    if CONGELAT:
        nou = os.path.join(BASE, "CocBot_nou.exe")
        _baixar_exe(nou)
        bat = os.path.join(BASE, "_actualitzar.bat")
        with open(bat, "w", encoding="utf-8") as f:
            f.write("@echo off\r\n"
                    "timeout /t 2 /nobreak >nul\r\n"
                    ":espera\r\n"
                    'move /y "CocBot_nou.exe" "CocBot.exe" >nul 2>nul || (timeout /t 1 /nobreak >nul & goto espera)\r\n'
                    'start "" "CocBot.exe"\r\n'
                    'del "%~f0"\r\n')
        return {"ok": True, "versio": comprovar().get("remota"), "bat": bat}
    # Pas de la versió Python a l'.exe
    exe = os.path.join(BASE, "CocBot.exe")
    _baixar_exe(exe)
    _crear_acces(exe)
    _treure_codi_antic()
    return {"ok": True, "versio": comprovar().get("remota"), "canviats": ["CocBot.exe"]}


# ---------------------------------------------------------------- mode codi (Python): descarrega el codi de GitHub

import io
import json
import os
import shutil
import time
import urllib.request
import zipfile

REPO_DEFECTE = "20polozz/cocbot"
BRANCA_DEFECTE = "main"
PROTEGITS = ("analisi/", "ia/dataset/", "ia/entrenament/", "__pycache__/", ".git/")
BOTONS = {"plantilles/batalla.png", "plantilles/buscar.png", "plantilles/atacar.png",
          "plantilles/seguent.png", "plantilles/tornar.png"}


def _cfg():
    try:
        with open(os.path.join(BASE, "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def z_repo():
    a = _cfg().get("actualitzacions", {})
    return a.get("repo", REPO_DEFECTE), a.get("branca", BRANCA_DEFECTE)


def z_versio_local():
    try:
        with open(os.path.join(BASE, "versio.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "0"


def _baixar(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "CocBot", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _num(v):
    try:
        return tuple(int(x) for x in v.split("."))
    except Exception:
        return (0,)


def _fitxer_remot(nom):
    """Llegeix un fitxer del repositori. Primer per l'API de GitHub (sempre al dia);
    si falla, pel servidor 'raw' (que pot tenir uns minuts de memòria cau)."""
    repo, branca = z_repo()
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/contents/{nom}?ref={branca}",
                                     headers={"User-Agent": "CocBot", "Accept": "application/vnd.github.raw"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return _baixar(f"https://raw.githubusercontent.com/{repo}/{branca}/{nom}?t={int(time.time())}", 10).decode("utf-8", "replace")


def z_comprovar():
    repo, _ = z_repo()
    try:
        remota = _fitxer_remot("versio.txt").strip()
    except Exception as e:
        return {"ok": False, "local": z_versio_local(), "error": f"No puc connectar amb GitHub ({e})"}
    try:
        notes = _fitxer_remot("NOVETATS.txt")
    except Exception:
        notes = ""
    return {"ok": True, "local": z_versio_local(), "remota": remota,
            "nova": _num(remota) > _num(z_versio_local()), "novetats": notes[:3000], "repo": repo}


def _fusionar(local, remot):
    """Afegeix al config local les opcions noves del remot, sense canviar les que ja tens."""
    for k, v in remot.items():
        if k not in local:
            local[k] = v
        elif isinstance(v, dict) and isinstance(local[k], dict):
            _fusionar(local[k], v)
    return local


def z_actualitzar():
    repo, branca = z_repo()
    dades = _baixar(f"https://codeload.github.com/{repo}/zip/refs/heads/{branca}", 120)
    z = zipfile.ZipFile(io.BytesIO(dades))
    arrel = z.namelist()[0].split("/")[0] + "/"
    canviats = []
    for nom in z.namelist():
        if nom.endswith("/"):
            continue
        rel = nom[len(arrel):]
        if not rel or rel.startswith(PROTEGITS):
            continue
        desti = os.path.join(BASE, *rel.split("/"))
        cont = z.read(nom)
        if rel == "config.json":
            try:
                local = _cfg()
                nou = _fusionar(local, json.loads(cont.decode("utf-8")))
                with open(desti, "w", encoding="utf-8") as f:
                    json.dump(nou, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
            continue
        if rel in BOTONS and os.path.exists(desti):
            continue
        # la IA que has entrenat tu al teu ordinador no la trepitgem
        if rel.startswith("ia/") and os.path.exists(desti) and \
                os.path.exists(os.path.join(BASE, *rel.split("/")[:-1], ".entrenat_local")):
            continue
        if rel == "plantilles/cartes/etiquetes.json" and os.path.exists(desti):
            # ajuntar: les cartes que has etiquetat tu + les noves del repositori
            try:
                with open(desti, encoding="utf-8") as f:
                    local = json.load(f)
                remot = json.loads(cont.decode("utf-8"))
                remot.update(local)
                with open(desti, "w", encoding="utf-8") as f:
                    json.dump(remot, f, indent=1, ensure_ascii=False)
                continue
            except Exception:
                pass
        if os.path.exists(desti):
            with open(desti, "rb") as f:
                if f.read() == cont:
                    continue
        os.makedirs(os.path.dirname(desti), exist_ok=True)
        tmp = desti + ".nou"
        with open(tmp, "wb") as f:
            f.write(cont)
        os.replace(tmp, desti)
        canviats.append(rel)
    shutil.rmtree(os.path.join(BASE, "__pycache__"), ignore_errors=True)
    return {"ok": True, "canviats": canviats, "versio": z_versio_local()}


if False:
    c = comprovar()
    print(c)
    if c.get("nova"):
        print(actualitzar())


if __name__ == "__main__":
    print(comprovar())
