# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""CocBot - interfície gràfica.

Obre una finestra pròpia (Microsoft Edge en mode aplicació) amb el tauler de control del bot.
"""
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CONGELAT = getattr(sys, "frozen", False)
BASE = os.path.dirname(sys.executable) if CONGELAT else os.path.dirname(os.path.abspath(__file__))
RECURSOS = getattr(sys, "_MEIPASS", BASE)
os.makedirs(os.path.join(BASE, "analisi"), exist_ok=True)

# Amb pythonw no hi ha consola: els print() no poden fallar
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None or not hasattr(sys.stderr, "write"):
    sys.stderr = open(os.path.join(BASE, "analisi", "errors_app.txt"), "a", encoding="utf-8")

import actualitzar as upd  # noqa: E402
import bot      # noqa: E402  (carrega config i finestra del joc)
import visio    # noqa: E402
from comu import desar_config  # noqa: E402

TITOL = "CocBot"
INICI_SESSIO = time.time()      # l'historial només mostra els atacs des que s'ha obert CocBot
registre = deque(maxlen=800)
comptador = [0]
fil_bot = [None]
ultim_contacte = [time.time()]
proces_finestra = [None]


# ------------------------------------------------------------------ registre
def nivell(msg):
    m = msg.upper()
    if "ERROR" in m:
        return "error"
    if m.startswith("ATACANT") or "ATACO" in m:
        return "atac"
    if "PASSO" in m:
        return "salt"
    if m.startswith("ATAC #") or "RESULTAT" in m:
        return "ok"
    if msg.startswith("   "):
        return "detall"
    return "info"


def oient(msg):
    if not msg.strip():
        return
    comptador[0] += 1
    registre.append({"id": comptador[0], "hora": time.strftime("%H:%M:%S"), "text": msg.strip(), "nivell": nivell(msg)})


bot.oients_log.append(oient)


# ------------------------------------------------------------------ finestra de CocBot
u32 = ctypes.windll.user32 if os.name == "nt" else None


def trobar_finestra_app():
    if not u32:
        return 0
    trobada = []
    PROTO = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        n = u32.GetWindowTextLengthW(hwnd)
        if n and u32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith(TITOL):
                trobada.append(hwnd)
                return False
        return True
    u32.EnumWindows(PROTO(cb), 0)
    return trobada[0] if trobada else 0


def amagar_app():
    if bot.cfg.get("ui", {}).get("sempre_visible"):
        return
    h = trobar_finestra_app()
    if h:
        u32.ShowWindow(h, 6)
        time.sleep(0.3)


def mostrar_app():
    h = trobar_finestra_app()
    if h:
        u32.ShowWindow(h, 9)
        u32.keybd_event(0x12, 0, 0, 0)
        u32.SetForegroundWindow(h)
        u32.keybd_event(0x12, 0, 2, 0)


bot.hooks["amagar"] = amagar_app
bot.hooks["mostrar"] = mostrar_app


# ------------------------------------------------------------------ control del bot
def executar_bot():
    bot.estat["aturar"] = False
    bot.estat["pausa"] = False
    try:
        import constructor
        bot.fin.fixat = True
        if bot.fin.adb:
            bot.log(f"Joc trobat a {bot.fin.adb.nom}: ataco per dins de l'emulador. Pots fer servir el ratolí i el teclat per a altres coses.")
        bot.fin.activar()
        time.sleep(0.5)
        mode = None
        bot.fase("Mirant a quina aldea ets...")
        for intent in range(60):                     # fins a ~1 minut esperant una pantalla clara
            mode = bot.aldea_confirmada()
            if mode:
                break
            if intent == 0:
                bot.log("Esperant veure el poble (Batalla) per saber a quina aldea ets...")
            bot.dormir(1)
        if not mode:
            bot.log("No he pogut saber a quina aldea ets: torna al poble i prem INICIAR.")
            raise bot.Aturat
        bot.log(f"Aldea detectada: {'DEL CONSTRUCTOR' if mode == 'constructor' else 'PRINCIPAL'}")
        if bot.fin.adb and not bot.fin.adb.calibrat:
            bot.fase("Preparant els tocs de l'emulador")
            if bot.fin.adb.calibrar():
                bot.log("Tocs ràpids de l'emulador a punt (i zoom amb dos dits).")
            else:
                bot.log("AVÍS: faré servir tocs normals d'Android (una mica més lents) i no puc fer zoom amb dos dits.")
                bot.log("      Abans de prémer INICIAR, allunya la vista al màxim a mà dins l'emulador.")
        while True:
            try:
                if mode == "constructor":
                    constructor.bucle()
                else:
                    bot.bucle()
                break
            except bot.CanviAldea as c:
                mode = str(c)
                bot.log(f"Has canviat d'aldea: ara {'la del constructor' if mode == 'constructor' else 'la principal'}.")
    except bot.Aturat:
        bot.log("Bot aturat.")
    except bot.pyautogui.FailSafeException:
        bot.log("Aturada d'emergència (ratolí a la cantonada).")
    except Exception:
        bot.log("ERROR: el bot s'ha aturat:")
        for l in traceback.format_exc().splitlines():
            bot.log("   " + l)
    finally:
        bot.fin.fixat = False
        bot.estat_ui["en_marxa"] = False
        bot.fase("Aturat")
        if not bot.fin.adb:
            mostrar_app()


def en_marxa():
    return fil_bot[0] is not None and fil_bot[0].is_alive()


def iniciar():
    if en_marxa():
        return {"ok": False, "missatge": "El bot ja està en marxa."}
    if not bot.fin.actualitzar():
        return {"ok": False, "missatge": "No trobo el Clash of Clans. Obre'l (Google Play Games a pantalla completa, o BlueStacks/LDPlayer amb ADB activat) i torna-ho a provar."}
    bot.fase("Començant...")
    bot.estat_ui["en_marxa"] = True
    fil_bot[0] = threading.Thread(target=executar_bot, daemon=True)
    fil_bot[0].start()
    return {"ok": True}


def pausa():
    if not en_marxa():
        return {"ok": False, "missatge": "El bot no està en marxa."}
    bot.estat["pausa"] = not bot.estat["pausa"]
    if bot.estat["pausa"]:
        bot.fase("En pausa")
        bot.log("|| PAUSA")
    else:
        bot.log(">> Continuo")
        if not bot.fin.adb:
            threading.Thread(target=lambda: (time.sleep(0.4), amagar_app(), bot.fin.activar()), daemon=True).start()
    return {"ok": True, "pausa": bot.estat["pausa"]}


def aturar():
    bot.estat["aturar"] = True
    bot.estat["pausa"] = False
    return {"ok": True}


def estat(des_de):
    e = bot.estat_ui
    danys = e.get("danys") or []
    joc = False
    try:
        joc = bool(bot.fin.actualitzar())
    except Exception:
        pass
    try:
        import emulador
        while emulador.avisos:
            bot.log(emulador.avisos.pop(0))
    except Exception:
        pass
    return {
        "en_marxa": en_marxa(), "pausa": bot.estat["pausa"], "fase": e["fase"],
        "atacs": e["atacs"], "saltades": e["saltades"], "or": e["or"], "elixir": e["elixir"],
        "dany_mitja": round(sum(danys) / len(danys)) if danys else None,
        "millor": max(danys) if danys else None,
        "dany": e.get("dany"), "estrelles": e.get("estrelles"), "inici": e.get("inici"), "ara": time.time(),
        "base": e.get("base"), "exercit": e.get("exercit") or [],
        "objectiu": bot.cfg.get("objectiu", {"mode": "estrelles"}).get("mode", "estrelles"),
        "aldea": bot.cfg.get("aldea", "auto"),
        "joc": joc, "ia": os.path.exists(visio.FITXER_MODEL),
        "joc_mode": bot.fin.mode if joc else None, "emulador": bool(bot.fin.adb),
        "registre": [l for l in registre if l["id"] > des_de],
    }


CLAUS_CONFIG = {
    ("decisio", "boti_minim"): int, ("decisio", "percentil_maxim"): int, ("decisio", "max_saltades"): int,
    ("decisio", "amenaca_maxima"): float, ("decisio", "bases_aprenentatge"): int,
    ("limits", "max_atacs"): int, ("limits", "max_minuts"): int,
    ("costat_aleatori",): bool, ("costat_atac",): str, ("interval_furia",): float, ("espera_embut",): float,
    ("zoom", "passos"): int, ("ui", "sempre_visible"): bool, ("llindar",): float,
}


def config_publica():
    c = bot.cfg
    return {
        "decisio": c.get("decisio", {}), "limits": c.get("limits", {}), "costat_aleatori": c.get("costat_aleatori", False),
        "costat_atac": c.get("costat_atac", "SE"), "interval_furia": c.get("interval_furia", 8),
        "espera_embut": c.get("espera_embut", 1.5), "zoom": c.get("zoom", {}), "ui": c.get("ui", {}),
        "llindar": c.get("llindar", 0.8), "finestra": c.get("finestra"),
        "objectiu": c.get("objectiu", {"mode": "estrelles", "logros": [], "logros_minim": 2}),
        "aldea": c.get("aldea", "auto"),
        "opcions_logros": bot.OBJECTIUS_LOGROS,
    }


def desar_config_ui(dades):
    if dades.get("aldea") in ("auto", "principal", "constructor"):
        bot.cfg["aldea"] = dades["aldea"]
    o = dades.get("objectiu")
    if isinstance(o, dict):
        mode = o.get("mode") if o.get("mode") in ("estrelles", "boti", "logros") else "estrelles"
        logros = [x for x in o.get("logros", []) if x in bot.OBJECTIUS_LOGROS]
        try:
            minim = max(1, min(10, int(o.get("logros_minim", 2))))
        except (TypeError, ValueError):
            minim = 2
        bot.cfg["objectiu"] = {"mode": mode, "logros": logros, "logros_minim": minim}
    for claus, tipus in CLAUS_CONFIG.items():
        v = dades
        try:
            for k in claus:
                v = v[k]
        except (KeyError, TypeError):
            continue
        try:
            v = tipus(v)
        except (TypeError, ValueError):
            continue
        dest = bot.cfg
        for k in claus[:-1]:
            dest = dest.setdefault(k, {})
        dest[claus[-1]] = v
    desar_config(bot.cfg)
    bot.LL = bot.cfg.get("llindar", 0.8)
    return {"ok": True}


def historial():
    try:
        with open(bot.FITXER_ATACS, encoding="utf-8") as f:
            return [a for a in json.load(f) if a.get("ts", 0) >= INICI_SESSIO][-200:]
    except Exception:
        return []


def accio_segura(f):
    if en_marxa():
        return {"error": "Atura el bot abans de fer servir les eines."}
    try:
        return f()
    except Exception as e:
        return {"error": f"{e}"}


# ------------------------------------------------------------------ servidor web
TIPUS = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
         ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
CARPETES = {"/ui/": "ui", "/slots/": os.path.join("plantilles", "slots"), "/analisi/": "analisi",
            "/cartes/": os.path.join("plantilles", "cartes")}


class Gestor(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, codi=200):
        cos = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codi)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(cos)))
        self.end_headers()
        self.wfile.write(cos)

    def _fitxer(self, ruta):
        ruta = os.path.normpath(ruta)
        if not (ruta.startswith(os.path.normpath(BASE)) or ruta.startswith(os.path.normpath(RECURSOS))) or not os.path.isfile(ruta):
            self.send_error(404)
            return
        with open(ruta, "rb") as f:
            cos = f.read()
        self.send_response(200)
        self.send_header("Content-Type", TIPUS.get(os.path.splitext(ruta)[1].lower(), "application/octet-stream"))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(cos)))
        self.end_headers()
        self.wfile.write(cos)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        ultim_contacte[0] = time.time()
        if url.path in ("/", "/index.html"):
            return self._fitxer(os.path.join(RECURSOS, "ui", "index.html"))
        if url.path == "/api/estat":
            return self._json(estat(int(q.get("des_de", ["0"])[0])))
        if url.path == "/api/config":
            return self._json(config_publica())
        if url.path == "/api/historial":
            return self._json(historial())
        if url.path == "/api/exercit":
            import coneixement
            return self._json({"cartes": bot.estat_ui.get("exercit_pantalla") or [],
                               "barra": bot.estat_ui.get("exercit") or [], "opcions": coneixement.llista_per_ui()})
        if url.path == "/api/versio":
            return self._json(upd.comprovar())
        for pref, carpeta in CARPETES.items():
            if url.path.startswith(pref):
                arrel = RECURSOS if pref == "/ui/" else BASE
                return self._fitxer(os.path.join(arrel, carpeta, url.path[len(pref):]))
        self.send_error(404)

    def do_POST(self):
        url = urlparse(self.path)
        ultim_contacte[0] = time.time()
        llarg = int(self.headers.get("Content-Length") or 0)
        try:
            dades = json.loads(self.rfile.read(llarg) or b"{}")
        except Exception:
            dades = {}
        rutes = {
            "/api/iniciar": iniciar, "/api/pausa": pausa, "/api/aturar": aturar,
            "/api/analitzar": lambda: accio_segura(bot.analitzar_ara),
            "/api/prova": lambda: accio_segura(bot.prova_ara),
            "/api/punts": lambda: accio_segura(bot.punts_ara),
            "/api/carpeta": lambda: (os.startfile(os.path.join(BASE, "analisi")), {"ok": True})[1],
            "/api/sortir": sortir,
            "/api/actualitzar": fer_actualitzacio,
        }
        if url.path == "/api/config":
            return self._json(desar_config_ui(dades))
        if url.path == "/api/etiquetar":
            import coneixement
            import exercit
            ok = exercit.etiquetar(dades.get("fitxer", ""), dades.get("id", ""))
            if ok:
                for c in bot.estat_ui.get("exercit_pantalla") or []:
                    if c.get("fitxer") == dades.get("fitxer"):
                        c["id"] = dades["id"]
                        c["nom"] = coneixement.nom(dades["id"])
                        c["tipus"] = coneixement.info(dades["id"])[1]
                bot.exercit_cache.update(slots=None, firma=None, firma_pantalla=None)
            return self._json({"ok": ok})
        if url.path in rutes:
            return self._json(rutes[url.path]())
        self.send_error(404)


def fer_actualitzacio():
    if en_marxa():
        return {"ok": False, "error": "Atura el bot abans d'actualitzar."}
    try:
        r = upd.actualitzar()
    except Exception as e:
        return {"ok": False, "error": f"No s'ha pogut actualitzar: {e}"}
    bot.log(f"Actualitzat a la versió {r.get('versio')}. Reiniciant CocBot...")
    if r.get("bat"):                       # mode .exe: un .bat substitueix l'.exe quan es tanqui
        p = proces_finestra[0]
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass
        subprocess.Popen(["cmd", "/c", r["bat"]], cwd=BASE, creationflags=0x08000000)
        threading.Thread(target=lambda: (time.sleep(1), os._exit(0)), daemon=True).start()
    else:
        threading.Thread(target=reiniciar, daemon=True).start()
    return r


def reiniciar():
    time.sleep(1.5)
    p = proces_finestra[0]
    if p is not None:
        try:
            p.terminate()
        except Exception:
            pass
    nou = upd.programa_actual()
    if nou.lower().endswith(".exe") and not nou.lower().endswith(("python.exe", "pythonw.exe")):
        subprocess.Popen([nou], cwd=BASE)
    else:
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        subprocess.Popen([exe, os.path.join(BASE, "app.py")], cwd=BASE)
    os._exit(0)


def _antic_reiniciar():
    p = proces_finestra[0]
    if p is not None:
        try:
            p.terminate()
        except Exception:
            pass
    os._exit(0)


def sortir():
    bot.estat["aturar"] = True
    threading.Thread(target=lambda: (time.sleep(0.5), os._exit(0)), daemon=True).start()
    return {"ok": True}


def port_lliure():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def obrir_finestra(url):
    camins = [os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
              os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
              os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
              os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
              os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe")]
    perfil = os.path.join(BASE, "analisi", "perfil_finestra")
    desactivar_traductor(perfil)
    for c in camins:
        if os.path.exists(c):
            return subprocess.Popen([c, f"--app={url}", f"--user-data-dir={perfil}", "--window-size=1380,880",
                                     "--lang=ca", "--no-first-run", "--no-default-browser-check",
                                     "--disable-translate", "--disable-sync", "--disable-extensions",
                                     "--disable-features=Translate,TranslateUI,msEdgeTranslate,msUndersideButton,msEdgeSidebarV2"])
    import webbrowser
    webbrowser.open(url)
    return None


def desactivar_traductor(perfil):
    """Desa a les preferències de la finestra que no ofereixi traduir la pàgina."""
    try:
        carpeta = os.path.join(perfil, "Default")
        os.makedirs(carpeta, exist_ok=True)
        fitxer = os.path.join(carpeta, "Preferences")
        try:
            with open(fitxer, encoding="utf-8") as f:
                pref = json.load(f)
        except Exception:
            pref = {}
        pref.setdefault("translate", {})["enabled"] = False
        pref.setdefault("translate_blocked_languages", [])
        for l in ("ca", "es", "en"):
            if l not in pref["translate_blocked_languages"]:
                pref["translate_blocked_languages"].append(l)
        pref.setdefault("intl", {})["accept_languages"] = "ca,es,en"
        pref.setdefault("browser", {})["has_seen_welcome_page"] = True
        with open(fitxer, "w", encoding="utf-8") as f:
            json.dump(pref, f)
    except Exception:
        pass


def vigilar():
    """Tanca el programa quan es tanca la finestra de CocBot."""
    while True:
        time.sleep(1.5)
        p = proces_finestra[0]
        if p is not None and p.poll() is not None:
            if not trobar_finestra_app():
                bot.estat["aturar"] = True
                time.sleep(0.5)
                os._exit(0)
        if p is None and time.time() - ultim_contacte[0] > 30:
            os._exit(0)


def assegurar_acces_directe():
    """Mode .exe: crea la icona CocBot a l'escriptori la primera vegada."""
    if not CONGELAT:
        return
    try:
        marca = os.path.join(BASE, "analisi", ".acces_directe")
        if os.path.exists(marca):
            return
        ps = ("$ws=New-Object -ComObject WScript.Shell;"
              "$l=$ws.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\CocBot.lnk');"
              f"$l.TargetPath='{sys.executable}';$l.WorkingDirectory='{BASE}';"
              f"$l.IconLocation='{sys.executable},0';$l.Save()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000, timeout=20)
        open(marca, "w").close()
    except Exception:
        pass


def main():
    assegurar_acces_directe()
    from pynput import keyboard
    lis = keyboard.Listener(on_press=bot._on_press)
    lis.daemon = True
    lis.start()
    port = port_lliure()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Gestor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    bot.log("CocBot obert. Prem INICIAR quan tinguis el joc al poble.")
    if not os.path.exists(visio.FITXER_MODEL):
        bot.log("Avís: no trobo la IA de defenses (ia/model.pt). Prem Eines -> Actualitzar o torna a baixar CocBot.")
    proces_finestra[0] = obrir_finestra(f"http://127.0.0.1:{port}/")
    threading.Thread(target=vigilar, daemon=True).start()
    try:
        import overlay
        threading.Thread(target=overlay.executar, args=(sys.modules[__name__],), daemon=True).start()
    except Exception as e:
        bot.log(f"(No he pogut obrir el botó flotant: {e})")
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
