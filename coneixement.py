# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Què és cada carta del Clash of Clans i com s'ha de fer servir.

tipus: tropa | heroi | encanteri | setge
Per a tropes:  aire (True/False) i rol: drac (força principal), globus (va a defenses), tanc, suport, neteja
Per a herois:  rol: embut (terra, obre camí a les cantonades), centinela, heroi_aire, heroi
Per a encanteris: rol: furia (sobre les tropes), congelacio (defensa perillosa quan hi arriben),
                  dany (sobre una defensa: llamp, terratrèmol), veri (sobre el castell/herois enemics)
"""

CARTES = {
    # ---------------- tropes
    "barbar": ("Bàrbar", "tropa", {"aire": False, "rol": "neteja"}),
    "arquera": ("Arquera", "tropa", {"aire": False, "rol": "neteja"}),
    "gegant": ("Gegant", "tropa", {"aire": False, "rol": "tanc"}),
    "follet": ("Follet", "tropa", {"aire": False, "rol": "suport"}),
    "rompemuros": ("Rompemurs", "tropa", {"aire": False, "rol": "suport"}),
    "globus": ("Globus", "tropa", {"aire": True, "rol": "globus"}),
    "mag": ("Mag", "tropa", {"aire": False, "rol": "suport"}),
    "curandera": ("Curandera", "tropa", {"aire": True, "rol": "suport"}),
    "drac": ("Drac", "tropa", {"aire": True, "rol": "drac"}),
    "pekka": ("P.E.K.K.A", "tropa", {"aire": False, "rol": "tanc"}),
    "bebe_drac": ("Bebè drac", "tropa", {"aire": True, "rol": "suport"}),
    "minero": ("Miner", "tropa", {"aire": False, "rol": "drac"}),
    "electrodrac": ("Electrodrac", "tropa", {"aire": True, "rol": "drac"}),
    "yeti": ("Yeti", "tropa", {"aire": False, "rol": "tanc"}),
    "jinete_dragon": ("Genet de drac", "tropa", {"aire": True, "rol": "drac"}),
    "electrotitan": ("Electrotitana", "tropa", {"aire": False, "rol": "tanc"}),
    "esbirro": ("Esbirro", "tropa", {"aire": True, "rol": "suport"}),
    "montapuercos": ("Montapuercos", "tropa", {"aire": False, "rol": "drac"}),
    "valquiria": ("Valquíria", "tropa", {"aire": False, "rol": "drac"}),
    "golem": ("Gòlem", "tropa", {"aire": False, "rol": "tanc"}),
    "bruja": ("Bruixa", "tropa", {"aire": False, "rol": "suport"}),
    "sabueso": ("Gos de lava", "tropa", {"aire": True, "rol": "tanc"}),
    "lanzador": ("Llançador de bowling", "tropa", {"aire": False, "rol": "drac"}),
    "golem_hielo": ("Gòlem de gel", "tropa", {"aire": False, "rol": "tanc"}),
    "cazadora": ("Caçadora de caps", "tropa", {"aire": False, "rol": "suport"}),
    "globus_esquelet": ("Globus esquelet", "tropa", {"aire": True, "rol": "globus"}),
    "druida": ("Druida", "tropa", {"aire": False, "rol": "suport"}),
    # ---------------- màquines de setge
    "dirigible": ("Màquina de setge", "setge", {}),
    "dirigible_batalla": ("Dirigible de batalla", "setge", {}),
    "arrojapiedras": ("Arrojapiedras", "setge", {}),
    "demoledor": ("Demoledor de muralles", "setge", {}),
    "cuartel_asedio": ("Caserna de setge", "setge", {}),
    "lanzatroncos": ("Llançatroncs", "setge", {}),
    "catapulta_llamas": ("Catapulta de flames", "setge", {}),
    # ---------------- herois
    "rei": ("Rei bàrbar", "heroi", {"rol": "embut"}),
    "reina": ("Reina arquera", "heroi", {"rol": "embut"}),
    "campiona": ("Campiona reial", "heroi", {"rol": "embut"}),
    "centinela": ("Gran Centinela", "heroi", {"rol": "centinela"}),
    "duc_drac": ("Duc drac", "heroi", {"rol": "heroi_aire"}),
    "principe_esbirros": ("Príncep dels esbirros", "heroi", {"rol": "heroi_aire"}),
    # ---------------- encanteris
    "furia": ("Fúria", "encanteri", {"rol": "furia"}),
    "curacio": ("Curació", "encanteri", {"rol": "furia"}),
    "rapidesa": ("Rapidesa", "encanteri", {"rol": "furia"}),
    "invisibilitat": ("Invisibilitat", "encanteri", {"rol": "congelacio"}),
    "congelacio": ("Congelació", "encanteri", {"rol": "congelacio"}),
    "llamp": ("Llamp", "encanteri", {"rol": "dany"}),
    "terratremol": ("Terratrèmol", "encanteri", {"rol": "dany"}),
    "salt": ("Salt", "encanteri", {"rol": "furia"}),
    "clon": ("Clon", "encanteri", {"rol": "furia"}),
    "veri": ("Verí", "encanteri", {"rol": "dany"}),
    "esquelets": ("Esquelets", "encanteri", {"rol": "dany"}),
    "murcielagos": ("Ratpenats", "encanteri", {"rol": "dany"}),
    "recarga": ("Recàrrega", "encanteri", {"rol": "furia"}),
    "renaixement": ("Renaixement", "encanteri", {"rol": "furia"}),
    "creixement": ("Creixement", "encanteri", {"rol": "congelacio"}),
    "supercomandant": ("Supercomandant", "encanteri", {"rol": "furia"}),
}

HABILITAT = {"embut": 7, "heroi_aire": 10, "centinela": 14, "heroi": 10}


def info(cid):
    return CARTES.get(cid)


def nom(cid):
    c = CARTES.get(cid)
    return c[0] if c else cid


def rol(cid, categoria, primera_tropa=False):
    """Rol per a l'estratègia. 'categoria' és la de la tecla (tropa/setge/heroi/encanteri)."""
    c = CARTES.get(cid)
    if c:
        if c[1] == "setge":
            return "setge"
        return c[2].get("rol", "heroi" if c[1] == "heroi" else "furia")
    if categoria == "tropa":
        return "drac" if primera_tropa else "suport"
    if categoria == "setge":
        return "setge"
    if categoria == "heroi":
        return "heroi"
    return "furia"


def llista_per_ui():
    tipus_nom = {"tropa": "Tropes", "setge": "Màquines de setge", "heroi": "Herois", "encanteri": "Encanteris"}
    out = {}
    for cid, (n, t, _) in CARTES.items():
        out.setdefault(tipus_nom[t], []).append({"id": cid, "nom": n})
    return out
