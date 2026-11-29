# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Aldea del constructor.

Diferències amb l'aldea principal:
  - No hi ha "Siguiente": s'ataca la base que toca.
  - La batalla té DUES FASES: si la primera arriba al 100%, les tropes que no s'han llençat
    es poden fer servir a la segona base (el % total pot arribar al 200%).
  - Es pot desplegar a qualsevol lloc fora de la línia vermella.
  - Els herois (Màquina de batalla, Helicòpter de batalla) tenen una habilitat que es
    torna a carregar: es prem la carta repetidament.
"""
import math
import os
import random
import time

import cv2
import numpy as np
import pyautogui

import bot
import visio
from comu import BASE, allunyar, clicar

# Mapa de l'aldea del constructor amb el zoom out màxim (referència 1920x1080)
_W, _H = 1920, 1080
MAPA = {"esquerra": [110 / _W, 530 / _H], "dalt": [965 / _W, 45 / _H],
        "dreta": [1850 / _W, 535 / _H], "baix": [965 / _W, 1030 / _H]}
CENTRE = [955 / _W, 560 / _H]
COSTATS_VORA = {"NE": ("dalt", "dreta"), "SE": ("dreta", "baix"), "SO": ("esquerra", "baix"), "NO": ("esquerra", "dalt")}

# Què és cada carta: (nom, tipus, rol)
CARTES_BB = {
    "maquina_batalla": ("Màquina de batalla", "heroi", "heroi_bb"),
    "helicopter": ("Helicòpter de batalla", "heroi", "heroi_bb"),
    "gegant_bb": ("Gegant", "tropa", "tanc"),
    "arquera_bb": ("Arquera", "tropa", "dps"),
}
DIR_BB = os.path.join(BASE, "plantilles", "bb")
_icones = None


def _icones_bb():
    global _icones
    if _icones is None:
        _icones = {}
        if os.path.isdir(DIR_BB):
            for f in os.listdir(DIR_BB):
                if f.endswith(".png"):
                    img = cv2.imread(os.path.join(DIR_BB, f))
                    if img is not None:
                        _icones[f[:-4].split("__")[0]] = img
    return _icones


def _identificar(crop):
    a = cv2.resize(crop, (64, 76)).astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6)
    millor = (None, 0)
    for nom, ref in _icones_bb().items():
        b = cv2.resize(ref, (64, 76)).astype(np.float32)
        b = (b - b.mean()) / (b.std() + 1e-6)
        v = float((a * b).mean())
        if v > millor[1]:
            millor = (nom, v)
    return millor[0] if millor[1] > 0.55 else None


# ------------------------------------------------------------------ barra de tropes
def llegir_barra(img):
    """Cartes de la barra: [{nom, rol, tipus, pos}]. Els herois van primer i no tenen comptador."""
    h, w = img.shape[:2]
    band = img[int(h * 0.861):int(h * 0.981)]
    v = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)[:, :, 2]
    gap = (v < 75).mean(axis=0) > 0.88
    runs, st = [], None
    for x, o in enumerate(~gap):
        if o and st is None:
            st = x
        if (not o or x == len(gap) - 1) and st is not None:
            if 0.049 * w <= x - st <= 0.071 * w:
                runs.append((st, x))
            st = None
    slots = []
    vist_tropa = False
    carpeta = os.path.join(BASE, "analisi", "exercit_bb")
    os.makedirs(carpeta, exist_ok=True)
    for i, (a, b) in enumerate(runs):
        crop = img[int(h * 0.861):int(h * 0.981), a:b]
        cv2.imwrite(os.path.join(carpeta, f"c{i + 1}.png"), crop)
        cid = _identificar(crop)
        if cid in CARTES_BB:
            nom, tipus, rol = CARTES_BB[cid]
        else:
            top = cv2.cvtColor(img[int(h * 0.859):int(h * 0.891), a + int((b - a) * 0.45):b - 4], cv2.COLOR_BGR2HSV)
            te_comptador = ((top[:, :, 2] > 215) & (top[:, :, 1] < 45)).mean() > 0.06
            if not vist_tropa and not te_comptador:
                nom, tipus, rol = f"Heroi ({i + 1})", "heroi", "heroi_bb"
            else:
                nom, tipus, rol = f"Tropa ({i + 1})", "tropa", "dps"
        if tipus == "tropa":
            vist_tropa = True
        slots.append({"nom": nom, "id": cid, "tipus": tipus, "rol": rol, "tecla": f"c{i + 1}",
                      "pos": [round((a + b) / 2 / w, 4), 0.915], "quantitat": 1 if rol == "tanc" else 4,
                      "img": f"/analisi/exercit_bb/c{i + 1}.png?t={int(time.time())}", "absent": False})
    return slots


# ------------------------------------------------------------------ costat més feble
_AIRE_BB = ("helicopter", "drac", "esbirro", "minion", "beta", "dragon")


def _es_aire(slots):
    tropes = [s for s in (slots or []) if s.get("tipus") in ("tropa", "heroi")]
    aeries = [s for s in tropes if any(k in (s.get("id") or s.get("icona") or s.get("nom", "")).lower() for k in _AIRE_BB)]
    return bool(tropes) and len(aeries) * 2 > len(tropes)


def triar_costat_ia(img, slots=None):
    """Amb la IA del constructor: el costat on les tropes trobaran menys perill pel camí cap al centre."""
    defs = visio.detectar_bb(img)
    if defs is None:
        return None
    aire = _es_aire(slots)
    perill = {}
    for c, (k1, k2) in COSTATS_VORA.items():
        a, b = MAPA[k1], MAPA[k2]
        entrada = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        total = 0.0
        for d in defs:
            w = visio.pes_bb(d["classe"], aire)
            if w <= 0:
                continue
            dv, _ = visio.dist_segment((d["x"], d["y"]), a, b)            # a prop de la vora per on entrem
            dc, t = visio.dist_segment((d["x"], d["y"]), entrada, CENTRE)  # al camí cap al centre
            f = max(math.exp(-(dv / 0.22) ** 2) * 1.3, math.exp(-(dc / 0.18) ** 2) * (1.2 - 0.5 * t))
            total += w * f
        perill[c] = round(total, 1)
    compte = {}
    for d in defs:
        compte[d["classe"]] = compte.get(d["classe"], 0) + 1
    bot.log("   IA constructor: " + (", ".join(f"{v} {k}" for k, v in sorted(compte.items())) or "no veig defenses"))
    bot.log("   Perill per costat: " + "  ".join(f"{c}:{v}" for c, v in perill.items()) +
            f"  ({'tropes aèries' if aire else 'tropes de terra'})")
    if not compte:
        return None
    m = min(perill.values())
    empats = [c for c, v in perill.items() if v <= m + max(0.3, m * 0.06)]
    return random.choice(empats)


def triar_costat(img, slots=None):
    """El costat més feble. Amb la IA del constructor mira les defenses; si no, els edificis a prop de la vora."""
    try:
        c = triar_costat_ia(img, slots)
        if c:
            return c
    except Exception as e:
        bot.log(f"   (IA del constructor: {e})")
    h, w = img.shape[:2]
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    vores = cv2.Canny(gris, 60, 160)
    millor = None
    for c, (k1, k2) in COSTATS_VORA.items():
        a, b = MAPA[k1], MAPA[k2]
        mask = np.zeros((h, w), np.uint8)
        pts = []
        for t in (0.15, 0.85):
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            pts.append((x, y))
        cx, cy = CENTRE
        poli = [pts[0], pts[1]] + [(p[0] + (cx - p[0]) * 0.55, p[1] + (cy - p[1]) * 0.55) for p in pts[::-1]]
        cv2.fillPoly(mask, [np.array([(int(x * w), int(y * h)) for x, y in poli])], 255)
        mask[int(h * 0.84):] = 0
        dens = (vores[mask > 0] > 0).mean() if mask.any() else 1
        if millor is None or dens < millor[1]:
            millor = (c, dens)
    return millor[0]


# ------------------------------------------------------------------ atac
def _amb_mapa_bb(f, *a, **k):
    """Executa f amb la geometria de l'aldea del constructor (i després la restaura)."""
    antic = {k_: bot.cfg.get(k_) for k_ in ("mapa_vora", "centre", "linies")}
    bot.cfg["mapa_vora"] = MAPA
    bot.cfg["centre"] = CENTRE
    bot.cfg["linies"] = {c: [MAPA[k1], MAPA[k2]] for c, (k1, k2) in COSTATS_VORA.items()}
    try:
        return f(*a, **k)
    finally:
        bot.cfg.update(antic)


def _rapid(s, costat, n, t0, t1):
    """Aquí gairebé tot fora de la línia vermella és vàlid: tocs seguits i comprovem al final."""
    bot.triar_slot(s)
    for ronda in range(4):
        prof = bot.prof_bona.get(costat, 0.16) + (-0.04, 0.0, -0.08, 0.04)[ronda]
        for i in range(n):
            t = t0 + (t1 - t0) * (i + 0.5) / max(1, n)
            bot.clic(*bot.punt_mapa(costat, t, prof), jitter=0.004)
            bot.dormir(0.06)
        bot.dormir(0.25)
        if not disponible(s):
            return True
        bot.triar_slot(s)
    return False


def disponible(s):
    """Carta amb el fons BLAU = encara es pot llençar. Fons gris = ja llençada
    (si la imatge encara té color, les tropes són vives al camp; si és tota grisa, han mort)."""
    x, _ = s["pos"]
    reg = cv2.cvtColor(bot.fin.captura_zona(x - 0.026, 0.861, x - 0.0104, 0.878), cv2.COLOR_BGR2HSV)
    return reg[:, :, 1].mean() > 80


def viva(s):
    """Tropes llençades que encara són vives (imatge amb color sobre fons gris)."""
    return not disponible(s) and not bot.slot_buit(s)


def _desplegada(s):
    """A l'aldea del constructor, una carta llençada es veu amb '0x' (o gris si han mort)."""
    import visio as v
    x, _ = s["pos"]
    img = bot.fin.captura()
    h, w = img.shape[:2]
    zona = (x - 0.012, 0.853, x + 0.032, 0.888)
    n = v.llegir_numero(img, zona, treure_ultim=True)
    return n == 0


def _llencar_grup(slots, costat):
    bot.prof_bona.setdefault(costat, 0.16)     # a prop de la línia vermella, perquè no caminin tant
    for s in [s for s in slots if s["rol"] == "tanc"]:
        _rapid(s, costat, s["quantitat"], 0.45, 0.55)
    if any(s["rol"] == "tanc" for s in slots):
        bot.dormir(2.0)                         # que el tanc vagi davant
    herois = [s for s in slots if s["tipus"] == "heroi"]
    for s in herois:
        bot.llencar_un(s, costat, 0.5)
    for s in [s for s in slots if s["tipus"] == "tropa" and s["rol"] != "tanc"]:
        _rapid(s, costat, s["quantitat"], 0.3, 0.7)
    return herois


HABILITAT_UN_COP = {"tanc": 5.0}           # Gegant boxejador: escut ~5 s després d'entrar en combat


def _usar_habilitats(herois, ara, ultima, un_cop=None):
    for s in herois:
        if ara - ultima.get(s["tecla"], 0) > 4.5:
            bot.triar_slot(s)                   # tocar la carta = activar l'habilitat si està carregada
            ultima[s["tecla"]] = ara
    for item in list(un_cop or []):
        s, quan = item
        if ara >= quan:
            if viva(s):
                bot.triar_slot(s)
                bot.log(f"   Habilitat: {s['nom']}")
            un_cop.remove(item)


def atacar():
    """Una batalla sencera de l'aldea del constructor (les dues fases)."""
    bot.dormir(0.5)
    allunyar(bot.fin, bot.cfg.get("zoom", {}))
    img = bot.fin.captura()
    slots = llegir_barra(img)
    if not slots:
        bot.log("   No veig les cartes de la barra.")
        return
    bot.estat_ui["exercit"] = [{"nom": s["nom"], "img": s["img"], "rol": s["rol"]} for s in slots]
    bot.log("   Barra: " + ", ".join(f"{s['nom']} [{s['rol']}]" for s in slots))
    visio.desar_crua(img, "constructor")
    costat = triar_costat(img, slots)
    bot.estat_ui["dany"] = 0
    bot.estat_ui["estrelles"] = 0
    bot.fase(f"Constructor: atacant pel costat {costat}")
    bot.log(f"ATACANT (aldea del constructor) pel costat {costat}!")

    tropes = [s for s in slots if s["tipus"] == "tropa"]
    reserva = [tropes[-1]] if len(tropes) >= 4 else []          # una carta per a la 2a fase
    primera = [s for s in slots if s not in reserva]
    bot.dolents.clear()
    t_desp = time.time()
    herois = _amb_mapa_bb(_llencar_grup, primera, costat)
    un_cop = [(s, t_desp + HABILITAT_UN_COP[s["rol"]]) for s in primera if s["rol"] in HABILITAT_UN_COP]
    bot.log(f"   Fase 1: llençat tot{' menys 1 carta per a la 2a fase' if reserva else ''}.")

    fase2 = False
    ultima_hab = {}
    ult_dany, ult_canvi = 0, time.time()
    inici_atac = time.time()
    fi = time.time() + 200
    while time.time() < fi:
        bot.dormir(1.0)
        ara = time.time()
        if bot.veure("bb_tornar"):
            break
        img = bot.fin.captura()
        d = visio.llegir_dany(img, maxim=200)
        if d is not None:
            bot.estat_ui["dany"] = d
            if d != ult_dany:
                ult_dany, ult_canvi = d, ara
        e = visio.llegir_estrelles_bb(img)
        if e is not None:
            bot.estat_ui["estrelles"] = max(bot.estat_ui.get("estrelles") or 0, e)
        _usar_habilitats(herois, ara, ultima_hab, un_cop)
        # Fase 1: llençar la reserva si s'encalla, si han mort totes les tropes o si s'acaba el temps
        if not fase2 and reserva and (d or 0) < 100:
            mortes = all(bot.slot_buit(s) for s in primera if s["tipus"] == "tropa")   # totes grises
            if reserva and not disponible(reserva[0]):
                reserva = []                     # ja s'ha llençat
            elif ara - ult_canvi > 8 or mortes or ara - inici_atac > 70:
                motiu = "han caigut les tropes" if mortes else ("s'acaba el temps" if ara - inici_atac > 70 else "no avança")
                bot.log(f"   Fase 1: {motiu}, llenço la carta de reserva.")
                _amb_mapa_bb(_llencar_grup, reserva, costat)
                reserva = []
        # Fase 2: la primera base al 100%
        if not fase2 and (d or 0) >= 100:
            fase2 = True
            bot.log("   100% a la primera base! Passo a la fase 2...")
            bot.dormir(5.0)
            allunyar(bot.fin, bot.cfg.get("zoom", {}))
            img2 = bot.fin.captura()
            # Les tropes i l'heroi que han sobreviscut tornen a la barra, i hi ha reforços: tot el que no és gris
            restants = [s for s in llegir_barra(img2) if disponible(s)]
            visio.desar_crua(img2, "constructor")
            if restants:
                costat2 = triar_costat(img2, restants)
                bot.dolents.clear()
                t2 = time.time()
                herois = herois + _amb_mapa_bb(_llencar_grup, restants, costat2)
                un_cop += [(s, t2 + HABILITAT_UN_COP[s["rol"]]) for s in restants if s["rol"] in HABILITAT_UN_COP]
                bot.log(f"   Fase 2: {len(restants)} cartes llençades pel costat {costat2}.")
            else:
                bot.log("   No em queden tropes per a la fase 2.")
    bot.fase("Esperant el final de la batalla")


def bucle():
    """Bucle de l'aldea del constructor: Batalla -> Buscar -> atacar -> Volver."""
    lim = bot.cfg.get("limits", {})
    inici = time.time()
    atacs = 0
    ult_conegut = time.time()
    ult_esc = 0
    bot.estat_ui.update({"en_marxa": True, "inici": time.time(), "atacs": 0, "saltades": 0, "or": 0, "elixir": 0, "danys": []})
    bot.log("Mode ALDEA DEL CONSTRUCTOR.")
    bot._amagar()
    bot.fin.activar()
    while True:
        bot.dormir(0.4)
        if lim.get("max_atacs") and atacs >= lim["max_atacs"]:
            bot.log(f"Ja he fet els {atacs} atacs que volies. Paro.")
            return
        if lim.get("max_minuts") and time.time() - inici > lim["max_minuts"] * 60:
            bot.log(f"Ja han passat {lim['max_minuts']} minuts. Paro.")
            return
        if not bot.fin.actualitzar():
            bot.fase("No trobo el joc")
            bot.dormir(3)
            continue
        r = bot.mirar(["bb_tornar", "bb_base", "bb_buscar", "bb_batalla"])
        ok = {k: v for k, v in r.items() if v and v[0] >= bot.LL}
        if "bb_tornar" in ok:
            d = bot.estat_ui.get("dany")
            atacs += 1
            bot.estat_ui["atacs"] += 1
            if d is not None:
                bot.estat_ui["danys"].append(d)
            bot.log(f"ATAC #{atacs} ACABAT: {bot.estat_ui.get('estrelles', '?')} estrelles, {d if d is not None else '?'}%\n")
            bot.fase("Tornant a l'aldea")
            bot.clic(ok["bb_tornar"][1], ok["bb_tornar"][2])
            bot.dormir(random.uniform(*lim.get("pausa_entre_atacs", [3, 7])))
        elif "bb_base" in ok:
            bot.fase("Constructor: base trobada")
            try:
                atacar()
            except (bot.Aturat, pyautogui.FailSafeException):
                raise
            except Exception:
                import traceback
                for l in traceback.format_exc().splitlines():
                    bot.log("   " + l)
        elif "bb_buscar" in ok:
            bot.fase("Constructor: buscant rival")
            bot.log("Clico BUSCAR")
            bot.clic(ok["bb_buscar"][1], ok["bb_buscar"][2])
            bot.dormir(3)
        elif "bb_batalla" in ok:
            bot.fase("Constructor: a l'aldea")
            bot.log("Sóc a l'aldea del constructor -> clico BATALLA")
            bot.clic(ok["bb_batalla"][1], ok["bb_batalla"][2])
            bot.dormir(1.5)
        else:
            if bot.aldea_actual() == "principal" and bot.aldea_confirmada() == "principal":
                raise bot.CanviAldea("principal")
            perdut = time.time() - ult_conegut
            if perdut > 25 and time.time() - ult_esc > 15:
                bot.log("No reconec aquesta pantalla. Premo ESC.")
                bot.fin.activar()
                bot.fin.tecla("esc")
                ult_esc = time.time()
            continue
        ult_conegut = time.time()
