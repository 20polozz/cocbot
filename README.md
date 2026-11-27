# 🛡️⚡ CocBot

**© 2026 polozz. Tots els drets reservats.** Ús personal gratuït; prohibit vendre’l o redistribuir-lo com a propi. Veure [LICENSE.txt](LICENSE.txt).

Bot d'atac automàtic per a **Clash of Clans** a PC (Google Play Games), amb interfície pròpia, IA que detecta les defenses i atacs per fases.

> ⚠️ **Avís:** Supercell prohibeix els bots i pot **banejar el compte**. Fes-lo servir sota la teva responsabilitat (millor amb un compte secundari).

---

## 📥 Descàrrega

**[⬇️ Descarregar CocBot.exe](https://github.com/20polozz/cocbot/releases/latest/download/CocBot.exe)**

(O a la secció **Releases** d'aquesta pàgina.)

---

## ✅ Què necessites

| | |
|---|---|
| Sistema | Windows 10 / 11 |
| Joc | Clash of Clans a **Google Play Games per a PC** |
| Pantalla | Joc a **pantalla completa** (F11), millor 1920×1080 |
| Idioma del joc | **Castellà** (els botons estan capturats en castellà) |

---

## 🛠️ Instal·lació

1. Crea una carpeta (per exemple a l'escriptori) i posa-hi **`CocBot.exe`**.
2. Obre'l. La primera vegada crearà la icona **CocBot** a l'escriptori i els seus fitxers (`config.json`, `analisi/`, `plantilles/`) a la mateixa carpeta.

> Si Windows mostra *"Windows protegió su PC"*: clica **Más información → Ejecutar de todas formas** (passa amb tots els programes nous que no són de grans empreses).

No cal instal·lar Python ni res més. La IA de defenses ja va dins el programa.

---

## ▶️ Com fer-lo servir

1. Obre el **Clash of Clans** a **pantalla completa (F11)** i queda't al **poble**.
2. Obre **CocBot** (icona de l'escriptori o `CocBot.exe`).
3. Tria l'**objectiu** (veure a sota) i prem el botó gran **INICIAR**.
4. CocBot s'amaga sol perquè no tapi el joc. **No toquis el ratolí** mentre ataca.

### ⌨️ Controls

| Tecla / acció | Què fa |
|---|---|
| **F10** | Pausa / continuar (CocBot torna a sortir) |
| **F12** | Aturar el bot |
| Ratolí a la **cantonada de dalt a l'esquerra** | Aturada d'emergència |
| **Botó flotant** sobre el joc | Clic = iniciar/aturar · clic dret = menú · arrossega'l per moure'l |

---

## 🎯 Objectius de la sessió (al Tauler)

| Objectiu | Què busca |
|---|---|
| ⭐ **3 estrelles** | Bases on es pot fer el 100% i ataca pel costat més feble |
| 💰 **Botí** | Bases amb molt de botí (no cal que siguin de 3 estrelles) |
| 🏆 **Logros** | Bases amb els edificis que marquis (morters, ballestes, infernals, àguiles, catapultes...) i ataca on n'hi ha més |

---

## 🪖 El teu exèrcit

- CocBot llegeix la pantalla **"Mi ejército"** abans de cada atac i sap quines tropes, herois i encanteris portes.
- A la pàgina **Exèrcit** hi veus les teves cartes. Si n'hi ha alguna que no coneix surt en **groc**: tria què és al desplegable **un sol cop** i ja la reconeixerà sempre.
- Fa servir cada carta segons el que és: tancs primer, herois que obren camí, fúria/curació sobre les tropes, congelació/llamp/verí a les defenses...
- Està especialment pensat per a **atacs aeris amb electrodracs**.

---

## 🖥️ Pantalles de CocBot

| Pantalla | Contingut |
|---|---|
| **Tauler** | Iniciar/aturar, objectiu, estat en directe, % i estrelles de la batalla, botí guanyat, registre |
| **Exèrcit** | Les teves cartes i les que cal etiquetar |
| **Última base** | Imatge de l'anàlisi: defenses, perill de cada costat i per què l'ha atacada o saltada |
| **Historial** | Atacs de la sessió amb %, estrelles i botí, i un gràfic |
| **Ajustos** | Botí mínim, exigència, límits d'atacs i temps... |
| **Eines** | Prova de botons, analitzar base, veure punts, **actualitzacions**, tancar |

---

## 🔄 Actualitzar

CocBot → **Eines → Actualitzacions → Actualitzar ara** (o l'etiqueta verda **"⬆ Nova versió"** de dalt).
Es baixa el nou `CocBot.exe` i es reinicia sol. Es mantenen els teus ajustos, l'historial i les cartes que hagis etiquetat.

*Si tenies la versió antiga (amb Python), en prémer Actualitzar es passa sola al nou `CocBot.exe`.*

---

## ❓ Problemes habituals

| Problema | Solució |
|---|---|
| *"Windows protegió su PC"* | **Más información → Ejecutar de todas formas** |
| L'antivirus l'esborra | Afegeix la carpeta de CocBot a les excepcions de l'antivirus |
| *"Joc no trobat"* | Obre el Clash of Clans abans que CocBot, a pantalla completa |
| No detecta algun botó | Eines → **Prova de botons**. Recorda: joc en **castellà** i a pantalla completa |
| Llença tropes on no toca | Assegura't que el joc és a pantalla completa (F11) |
| Una carta surt com a "desconeguda" | Pàgina **Exèrcit** → tria què és al desplegable |
| Algun error estrany | Envia `analisi/registre.txt` i `analisi/errors_app.txt` |

---

## 📁 Fitxers de la carpeta

| Fitxer / carpeta | Què és |
|---|---|
| `CocBot.exe` | El programa |
| `config.json` | Els teus ajustos |
| `analisi/` | Registre, historial i imatges de les bases (és teu) |
| `plantilles/` | Botons i cartes que reconeix (inclou les que etiquetes) |
