# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Botó flotant de CocBot a sobre del joc (sota els recursos, a la dreta).

Clic esquerre  -> iniciar / aturar
Clic dret      -> menú (pausa, obrir CocBot, amagar)
Arrossegar     -> moure'l (es recorda la posició)
"""
import ctypes
import time
import tkinter as tk

TRANSP = "#010203"
AMPLE, ALT = 178, 46


def _sense_focus(root):
    """Que clicar el botó no tregui el focus al joc."""
    try:
        u = ctypes.windll.user32
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = -20, 0x08000000, 0x00000080
        estil = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, estil | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
    except Exception:
        pass


def _rodo(c, x1, y1, x2, y2, r, **kw):
    p = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
         x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(p, smooth=True, **kw)


def executar(app):
    bot = app.bot
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    try:
        root.attributes("-transparentcolor", TRANSP)
    except tk.TclError:
        pass
    root.configure(bg=TRANSP)
    c = tk.Canvas(root, width=AMPLE, height=ALT, bg=TRANSP, highlightthickness=0, cursor="hand2")
    c.pack()

    vora = _rodo(c, 1, 1, AMPLE - 1, ALT - 1, 20, fill="#5a3000", outline="")
    fons = _rodo(c, 3, 3, AMPLE - 3, ALT - 3, 18, fill="#151d31", outline="")
    # escut
    c.create_polygon(14, 10, 33, 6, 52, 10, 52, 24, 33, 41, 14, 24, smooth=False, fill="#ffb21e", outline="#5a3000", width=2)
    c.create_polygon(19, 13, 33, 10, 47, 13, 47, 23, 33, 36, 19, 23, fill="#1d1538", outline="")
    c.create_polygon(36, 12, 27, 26, 33, 26, 30, 36, 40, 21, 34, 21, 37, 12, fill="#7ee8ff", outline="")
    titol = c.create_text(62, 15, text="COCBOT", anchor="w", fill="#ffd34d", font=("Segoe UI Black", 11, "bold"))
    estat = c.create_text(62, 32, text="Clic per iniciar", anchor="w", fill="#8a94ad", font=("Segoe UI", 9, "bold"))
    punt = c.create_oval(AMPLE - 24, 17, AMPLE - 12, 29, fill="#5b6580", outline="")

    menu = tk.Menu(root, tearoff=0, bg="#151d31", fg="#e9edf7", activebackground="#ffb21e",
                   activeforeground="#2b1600", font=("Segoe UI", 10))
    menu.add_command(label="Pausa / continuar", command=lambda: app.pausa())
    menu.add_command(label="Obrir CocBot", command=lambda: app.mostrar_app())
    menu.add_separator()
    menu.add_command(label="Amagar aquest botó", command=lambda: amagar_temporal())

    st = {"x0": 0, "y0": 0, "mogut": False, "rel": tuple(bot.cfg.get("ui", {}).get("overlay_pos", (0.855, 0.20))),
          "amagat_fins": 0, "pols": 0}

    def amagar_temporal():
        st["amagat_fins"] = time.time() + 1e9   # fins que es reobri CocBot
        root.withdraw()

    def premut(e):
        st.update(x0=e.x_root, y0=e.y_root, mogut=False, wx=root.winfo_x(), wy=root.winfo_y())

    def arrossegar(e):
        dx, dy = e.x_root - st["x0"], e.y_root - st["y0"]
        if abs(dx) + abs(dy) > 6:
            st["mogut"] = True
        if st["mogut"]:
            root.geometry(f"+{st['wx'] + dx}+{st['wy'] + dy}")

    def deixat(e):
        if st["mogut"]:
            try:
                x, y, w, h = bot.fin.rect
                st["rel"] = ((root.winfo_x() - x) / w, (root.winfo_y() - y) / h)
                bot.cfg.setdefault("ui", {})["overlay_pos"] = [round(st["rel"][0], 4), round(st["rel"][1], 4)]
                app.desar_config(bot.cfg)
            except Exception:
                pass
            return
        c.itemconfigure(fons, fill="#222d4f")
        root.after(120, lambda: c.itemconfigure(fons, fill="#151d31"))
        if app.en_marxa():
            app.aturar()
            c.itemconfigure(estat, text="Aturant...")
        else:
            r = app.iniciar()
            c.itemconfigure(estat, text="Començant..." if r.get("ok") else "Obre el joc!")

    c.bind("<ButtonPress-1>", premut)
    c.bind("<B1-Motion>", arrossegar)
    c.bind("<ButtonRelease-1>", deixat)
    c.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def actualitzar():
        try:
            joc = bot.fin.w is not None and bot.fin.actualitzar()
            visible = joc and not bot.fin.w.isMinimized and time.time() > st["amagat_fins"]
            if visible:
                x, y, w, h = bot.fin.rect
                if not st["mogut"] or not (root.winfo_ismapped()):
                    root.geometry(f"+{int(x + st['rel'][0] * w)}+{int(y + st['rel'][1] * h)}")
                if not root.winfo_ismapped():
                    root.deiconify()
                    root.attributes("-topmost", True)
                marxa, pausa = app.en_marxa(), bot.estat["pausa"]
                if marxa:
                    st["pols"] = (st["pols"] + 1) % 6
                    col = "#ffbf3c" if pausa else ("#3ee08f" if st["pols"] < 3 else "#1f7a4d")
                    d = bot.estat_ui.get("dany")
                    txt = "En pausa" if pausa else (bot.estat_ui.get("fase", "")[:18])
                    if d and "batalla" in bot.estat_ui.get("fase", "").lower() or (d and "Atacant" in bot.estat_ui.get("fase", "")):
                        txt = f"Atacant · {d}%"
                    c.itemconfigure(punt, fill=col)
                    c.itemconfigure(vora, fill="#11935a" if not pausa else "#a86b00")
                    c.itemconfigure(estat, text=txt, fill="#c9f5dc" if not pausa else "#ffe0a0")
                    c.itemconfigure(titol, text="ATURAR ■")
                else:
                    c.itemconfigure(punt, fill="#5b6580")
                    c.itemconfigure(vora, fill="#5a3000")
                    c.itemconfigure(estat, text="Clic per iniciar", fill="#8a94ad")
                    c.itemconfigure(titol, text="COCBOT ▶")
            elif root.winfo_ismapped():
                root.withdraw()
        except Exception:
            pass
        root.after(400, actualitzar)

    root.after(300, lambda: (_sense_focus(root), actualitzar()))
    root.mainloop()
