# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Actualitzacions de CocBot des de GitHub.

Es descarrega l'última versió del codi i substitueix els fitxers, però MAI toca:
  - config.json (només hi afegeix opcions noves)
  - analisi/  (historial, registre, imatges)
  - ia/dataset, ia/entrenament
  - els botons capturats a mà (plantilles/*.png de la carpeta principal)
"""
import io
import json
import os
import shutil
import time
import urllib.request
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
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


def _repo():
    a = _cfg().get("actualitzacions", {})
    return a.get("repo", REPO_DEFECTE), a.get("branca", BRANCA_DEFECTE)


def versio_local():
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
    repo, branca = _repo()
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/contents/{nom}?ref={branca}",
                                     headers={"User-Agent": "CocBot", "Accept": "application/vnd.github.raw"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return _baixar(f"https://raw.githubusercontent.com/{repo}/{branca}/{nom}?t={int(time.time())}", 10).decode("utf-8", "replace")


def comprovar():
    repo, _ = _repo()
    try:
        remota = _fitxer_remot("versio.txt").strip()
    except Exception as e:
        return {"ok": False, "local": versio_local(), "error": f"No puc connectar amb GitHub ({e})"}
    try:
        notes = _fitxer_remot("NOVETATS.txt")
    except Exception:
        notes = ""
    return {"ok": True, "local": versio_local(), "remota": remota,
            "nova": _num(remota) > _num(versio_local()), "novetats": notes[:3000], "repo": repo}


def _fusionar(local, remot):
    """Afegeix al config local les opcions noves del remot, sense canviar les que ja tens."""
    for k, v in remot.items():
        if k not in local:
            local[k] = v
        elif isinstance(v, dict) and isinstance(local[k], dict):
            _fusionar(local[k], v)
    return local


def actualitzar():
    repo, branca = _repo()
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
    return {"ok": True, "canviats": canviats, "versio": versio_local()}


if __name__ == "__main__":
    c = comprovar()
    print(c)
    if c.get("nova"):
        print(actualitzar())
