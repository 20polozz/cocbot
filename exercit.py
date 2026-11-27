# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Llegeix la pantalla "Mi ejército" per saber què porta el jugador.

Tot es mesura respecte al botó ATACAR (que el bot ja sap trobar), així funciona a qualsevol mida.
Cada carta es compara amb la biblioteca d'icones etiquetades (plantilles/cartes). Les que no es
reconeixen es desen a analisi/cartes_noves perquè l'usuari les etiqueti un sol cop des de CocBot.
"""
import hashlib
import json
import math
import os

import cv2
import numpy as np

import coneixement
import visio
from comu import BASE

DIR_CARTES = os.path.join(BASE, "plantilles", "cartes")
DIR_NOVES = os.path.join(BASE, "analisi", "cartes_noves")
FITXER_ETIQUETES = os.path.join(DIR_CARTES, "etiquetes.json")
os.makedirs(DIR_CARTES, exist_ok=True)

# Posicions respecte al centre del botó ATACAR, a escala 1 (pantalla 1920x1080)
FILES = {"tropa": (-770, -602), "encanteri": (-770, -358), "setge": (-152, -358), "castell": (-770, -112)}
AMPLE_FILA = {"tropa": 820, "encanteri": 560, "setge": 420, "castell": 600}
CARTA = 128
HEROIS = (-1488, -612, 175, 164, 652)       # x0, y0, separació, ample, alt
_biblio = None


def _etiquetes():
    try:
        with open(FITXER_ETIQUETES, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def biblioteca():
    global _biblio
    if _biblio is None:
        _biblio = []
        for fitxer, cid in _etiquetes().items():
            img = cv2.imread(os.path.join(DIR_CARTES, fitxer))
            if img is not None:
                _biblio.append((cid, img))
    return _biblio


def recarregar():
    global _biblio
    _biblio = None


def _peu(img):
    """Part central de la carta (sense número ni nivell), igual per a totes les mides."""
    h, w = img.shape[:2]
    return cv2.resize(img[int(h * 0.22):int(h * 0.85), int(w * 0.12):int(w * 0.92)], (64, 64))


def identificar(crop, categoria=None):
    """Retorna (id, puntuació) de la carta més semblant de la biblioteca."""
    a = _peu(crop).astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6)
    millor = (None, 0.0)
    for cid, ref in biblioteca():
        info = coneixement.info(cid)
        if categoria and info:
            cat_ok = {"tropa": ("tropa",), "encanteri": ("encanteri",), "setge": ("setge",),
                      "heroi": ("heroi",), "castell": ("tropa", "encanteri", "setge")}.get(categoria, ())
            if info[1] not in cat_ok:
                continue
        b = _peu(ref).astype(np.float32)
        b = (b - b.mean()) / (b.std() + 1e-6)
        v = float((a * b).mean())
        if v > millor[1]:
            millor = (cid, v)
    return millor if millor[1] >= 0.55 else (None, millor[1])


def _inicis_cartes(img, x0, y0, ample, esc):
    """Troba on comença cada carta d'una fila pel requadre blanc 'xN' de dalt a l'esquerra."""
    h, w = img.shape[:2]
    ya, yb = int(y0 + 2 * esc), int(y0 + 34 * esc)
    xa, xb = max(0, int(x0 - 6 * esc)), min(w, int(x0 + ample * esc))
    if ya < 0 or yb > h or xb <= xa:
        return []
    franja = cv2.cvtColor(img[ya:yb, xa:xb], cv2.COLOR_BGR2HSV)
    m = ((franja[:, :, 2] > 200) & (franja[:, :, 1] < 50)).astype(np.uint8)
    cols = m.sum(axis=0) > 1
    inicis, ant = [], -999
    for x in np.nonzero(cols)[0]:
        if x - ant > 28 * esc:
            inicis.append(xa + x - 8 * esc)
        ant = x
    return inicis


def _llegir_quantitat(img, x, y, esc):
    try:
        zona = ((x + 6 * esc) / img.shape[1], (y + 7 * esc) / img.shape[0],
                (x + 50 * esc) / img.shape[1], (y + 30 * esc) / img.shape[0])
        return visio.llegir_numero(img, zona, treure_primer=True)
    except Exception:
        return None


def llegir(img, atacar_rel, esc):
    """img: captura de la pantalla Mi ejército. atacar_rel: (rx, ry) del botó ATACAR."""
    h, w = img.shape[:2]
    cx, cy = atacar_rel[0] * w, atacar_rel[1] * h
    cartes = []
    os.makedirs(DIR_NOVES, exist_ok=True)
    for cat, (dx, dy) in FILES.items():
        x0, y0 = cx + dx * esc, cy + dy * esc
        if cat == "castell":
            inicis = _inicis_cartes(img, x0, y0, AMPLE_FILA[cat], esc)   # aquí les cartes es poden encavalcar
        else:
            inicis = []
            for i in range(int(AMPLE_FILA[cat] // 138)):
                xi = x0 + i * 138 * esc
                prova = img[int(y0 + 3 * esc):int(y0 + 12 * esc), int(xi + 15 * esc):int(xi + 110 * esc)]
                if prova.size == 0:
                    break
                # la part de dalt d'una carta és clara; la d'un forat buit és marró fosc
                if cv2.cvtColor(prova, cv2.COLOR_BGR2HSV)[:, :, 2].mean() < 120:
                    break
                inicis.append(xi)
        for i, xi in enumerate(inicis):
            xf = inicis[i + 1] if i + 1 < len(inicis) else xi + CARTA * esc
            xf = min(xf, xi + CARTA * esc)
            crop = img[int(y0):int(y0 + CARTA * esc), int(max(0, xi)):int(xf)]
            if crop.size == 0 or crop.shape[1] < 30 * esc:
                continue
            cid, punts = identificar(crop, cat)
            n = _llegir_quantitat(img, xi, y0, esc)
            maxim = {"tropa": 60, "encanteri": 11, "setge": 3, "castell": 45}[cat]
            while n is not None and n > maxim and n >= 10:
                n //= 10                                    # una ratlla de la carta llegida com a xifra
            cartes.append(_registre(cat, cid, punts, crop, n))
    hx, hy, sep, aw, ah = HEROIS
    for i in range(4):
        x, y = cx + (hx + i * sep) * esc, cy + hy * esc
        crop = img[int(y):int(y + ah * 0.62 * esc), int(x):int(x + aw * esc)]
        if crop.size == 0:
            continue
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        if ((hsv[:, :, 1] > 60) & (hsv[:, :, 2] > 70)).mean() < 0.3:
            continue                                      # forat buit (sense heroi)
        cid, punts = identificar(crop, "heroi")
        cartes.append(_registre("heroi", cid, punts, crop, 1))
    return cartes


def _registre(cat, cid, punts, crop, n):
    clau = hashlib.md5(cv2.resize(crop, (16, 16)).tobytes()).hexdigest()[:10]
    fitxer = f"{cat}_{clau}.png"
    os.makedirs(DIR_NOVES, exist_ok=True)
    cv2.imwrite(os.path.join(DIR_NOVES, fitxer), crop)
    tipus = coneixement.info(cid)[1] if cid else ("heroi" if cat == "heroi" else None)
    return {"categoria": cat, "id": cid, "nom": coneixement.nom(cid) if cid else None, "tipus": tipus,
            "quantitat": n, "punts": round(punts, 2), "fitxer": fitxer, "img": f"/analisi/cartes_noves/{fitxer}"}


def etiquetar(fitxer, cid):
    """L'usuari diu què és una carta desconeguda: passa a la biblioteca."""
    if cid not in coneixement.CARTES:
        return False
    origen = os.path.join(DIR_NOVES, os.path.basename(fitxer))
    if not os.path.exists(origen):
        return False
    img = cv2.imread(origen)
    nou = f"{cid}_{os.path.basename(fitxer)}"
    cv2.imwrite(os.path.join(DIR_CARTES, nou), img)
    et = _etiquetes()
    et[nou] = cid
    with open(FITXER_ETIQUETES, "w", encoding="utf-8") as f:
        json.dump(et, f, indent=1, ensure_ascii=False)
    recarregar()
    return True


def identificar_barra(crop_barra, cartes_exercit, categoria):
    """Identifica una carta de la barra de batalla comparant-la només amb les cartes de l'exèrcit."""
    candidats = {c["id"] for c in cartes_exercit if c.get("id")}
    a = _peu(crop_barra).astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6)
    millor = (None, 0.0)
    for cid, ref in biblioteca():
        if candidats and cid not in candidats:
            continue
        info = coneixement.info(cid)
        if info and categoria and info[1] != categoria:
            continue
        b = _peu(ref).astype(np.float32)
        b = (b - b.mean()) / (b.std() + 1e-6)
        v = float((a * b).mean())
        if v > millor[1]:
            millor = (cid, v)
    return millor[0] if millor[1] >= 0.35 else None


def assignar_barra(cartes_barra, cartes_exercit):
    """cartes_barra: [(tecla, categoria, x0, x1, crop)] de la barra de batalla.
    Les cartes de la barra van en el MATEIX ORDRE que a la pantalla de l'exèrcit (tropes, herois, encanteris),
    així que les aparellem per ordre. La màquina de setge, per semblança."""
    ex = {"tropa": [c for c in cartes_exercit if c["categoria"] == "tropa"],
          "heroi": [c for c in cartes_exercit if c["categoria"] == "heroi"],
          "encanteri": [c for c in cartes_exercit if c["categoria"] == "encanteri"] +
                       [c for c in cartes_exercit if c["categoria"] == "castell" and c.get("tipus") == "encanteri"],
          "setge": [c for c in cartes_exercit if c["categoria"] == "setge" or
                    (c["categoria"] == "castell" and c.get("tipus") == "setge")]}
    usats = {k: 0 for k in ex}
    n_barra = {}
    for _, cat, _, _, _ in cartes_barra:
        n_barra[cat] = n_barra.get(cat, 0) + 1
    out = []
    for tecla, cat, x0, x1, crop in cartes_barra:
        cid = None
        if cat == "setge":
            cid = identificar_barra(crop, ex["setge"], "setge") or (ex["setge"][0]["id"] if ex["setge"] else None)
        elif n_barra.get(cat, 0) == len(ex.get(cat, [])):
            cid = ex[cat][usats[cat]]["id"]                # mateix nombre: aparellem per ordre
            usats[cat] += 1
        else:
            cid = identificar_barra(crop, [], cat)         # no quadra: per semblança (o desconeguda)
        out.append(cid)
    return out
