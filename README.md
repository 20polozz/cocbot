# 🛡️⚡ CocBot

**© 2026 polozz. Tots els drets reservats.** Ús personal gratuït; prohibit vendre’l o redistribuir-lo com a propi. Veure [LICENSE.txt](LICENSE.txt).

Bot d'atac automàtic per a **Clash of Clans** a PC (Google Play Games), amb interfície pròpia, IA que detecta les defenses i atacs per fases.

> ⚠️ **Avís:** Supercell prohibeix els bots i pot **banejar el compte**. Fes-lo servir sota la teva responsabilitat (millor amb un compte secundari).

---

## 📥 Descàrrega

**[⬇️ Descarregar CocBot (ZIP)](https://github.com/20polozz/cocbot/archive/refs/heads/main.zip)**

O bé: botó verd **Code → Download ZIP** d'aquesta pàgina.

---

## ✅ Què necessites

| | |
|---|---|
| Sistema | Windows 10 / 11 |
| Joc | Clash of Clans a **Google Play Games per a PC**, o a **BlueStacks / LDPlayer** (sense que agafi el ratolí) |
| Pantalla | Joc a **pantalla completa** (F11), millor 1920×1080 |
| Idioma del joc | **Castellà** (els botons estan capturats en castellà) |
| Programa | **Python 3** (gratuït) |

---

## 🛠️ Instal·lació (només el primer cop)

1. **Instal·la Python**
   - Ves a <https://www.python.org/downloads/> i clica el botó groc.
   - ⚠️ A la primera pantalla de l'instal·lador marca **"Add python.exe to PATH"** (a baix de tot).
   - Clica **Install Now**.

2. **Descomprimeix CocBot**
   - Clic dret al ZIP → **Extraer todo**. Pots posar la carpeta a l'escriptori.

3. **Instal·la CocBot**
   - Dins la carpeta, doble clic a **`INSTALLAR.bat`** i espera el missatge **"Fet!"** (pot trigar uns minuts).
   - Et crearà la icona **CocBot** a l'escriptori.

> La IA que reconeix les defenses ja ve inclosa (`ia/model.pt`): **no cal entrenar res ni cap clau**.

---

## ▶️ Com fer-lo servir

1. Obre el **Clash of Clans** a **pantalla completa (F11)** i queda't al **poble**.
2. Obre **CocBot** (icona de l'escriptori o `COCBOT.bat`).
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

## 🔨 Aldea del constructor

CocBot detecta **automàticament** a quina aldea ets (principal o del constructor) i hi ataca.
A l'aldea del constructor:
- Ataca la base que toca (allà no es pot passar a la següent).
- **Dues fases:** tanc primer, heroi amb l'habilitat repetida, tropes al darrere, i guarda una carta per a la 2a fase si la primera arriba al 100%.
- Si canvies d'aldea amb el vaixell mentre funciona, se n'adona sol.

---

## 🖥️ Jugar amb un emulador (sense que agafi el ratolí)

Amb **Google Play Games** CocBot fa servir el ratolí de veritat, i per tant no pots fer res més mentre ataca.

Si obres el Clash of Clans a **BlueStacks 5** o **LDPlayer 9** (també MEmu o Nox), CocBot ho **detecta sol** i ataca per dins de l'emulador: **no mou el ratolí** i el joc pot estar en un altre escriptori de Windows o tapat per altres finestres.

1. Instal·la BlueStacks 5 o LDPlayer 9 i entra al Clash of Clans amb el teu compte de Supercell.
2. Posa la resolució de l'emulador a **1920×1080** (horitzontal).
3. Activa l'**ADB**:
   - **BlueStacks:** Ajustos → Avançat → **Android Debug Bridge (ADB)** activat.
   - **LDPlayer:** Ajustos → Altres ajustos → **Depuració ADB** → *Obrir connexió local*.
4. Obre CocBot: a dalt ha de sortir **"Joc trobat (BlueStacks)"** (o LDPlayer).
5. Deixa el joc al poble i prem **INICIAR**. El primer cop fa una petita prova de tocs al mig del poble.

> No minimitzis l'emulador (algunes versions deixen de dibuixar el joc). Pots posar-lo en un altre escriptori (Win + Ctrl + D) o deixar-lo darrere d'altres finestres.

## 🪖 El teu exèrcit

- CocBot llegeix la pantalla **"Mi ejército"** abans de cada atac i sap quines tropes, herois i encanteris portes.
- A la pàgina **Exèrcit** hi veus les teves cartes. Si n'hi ha alguna que no coneix surt en **groc**: tria què és al desplegable **un sol cop** i ja la reconeixerà sempre.
- Fa servir cada carta segons el que és: tancs primer, herois que obren camí, fúria/curació sobre les tropes, congelació/llamp/verí a les defenses...
- Està especialment pensat per a **atacs aeris amb electrodracs**.

---

## 🧠 Entrenar la IA (opcional, per atacar millor)

CocBot ja porta una IA que reconeix les defenses de l'aldea principal. Pots fer-la més bona, i crear la de l'aldea del constructor:

1. Fes uns quants atacs amb CocBot (guarda cada base a `analisi/dades_ia` i les fa servir per entrenar).
2. Doble clic a **`ENTRENAR_IA.bat`**.
3. Tria **1** (principal), **2** (constructor) o **3** (les dues).
4. Enganxa la clau gratuïta de Roboflow (https://app.roboflow.com/settings/api → *Private API Key*).
5. Deixa-ho treballant: amb targeta NVIDIA tarda menys d'una hora; sense, unes quantes hores.

Quan acaba, CocBot fa servir la IA nova sol. **Actualitzar** no la trepitja.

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
Es mantenen els teus ajustos, l'historial i les cartes que hagis etiquetat.

---

## ❓ Problemes habituals

| Problema | Solució |
|---|---|
| *"No tens Python instal·lat"* | Instal·la Python marcant **Add python.exe to PATH** i torna a obrir `INSTALLAR.bat` |
| S'obre la Microsoft Store en lloc de Python | Configuració de Windows → *Alias de ejecución de aplicaciones* → desactiva els dos de Python |
| *"Joc no trobat"* | Obre el Clash of Clans abans que CocBot, a pantalla completa |
| No detecta algun botó | Eines → **Prova de botons**. Si un no surt: `AJUSTAR.bat` → opció 1 (joc en un altre idioma) |
| Llença tropes on no toca | Assegura't que el joc és a pantalla completa (F11) |
| Una carta surt com a "desconeguda" | Pàgina **Exèrcit** → tria què és al desplegable |
| Algun error estrany | Obre `COCBOT_AMB_CONSOLA.bat` i fes captura de l'error + `analisi/registre.txt` |

---

## 📁 Fitxers importants

| Fitxer / carpeta | Què és |
|---|---|
| `INSTALLAR.bat` | Instal·la el necessari i crea la icona |
| `COCBOT.bat` | Obre CocBot |
| `COCBOT_AMB_CONSOLA.bat` | Obre CocBot mostrant errors |
| `config.json` | Els teus ajustos |
| `analisi/` | Registre, historial i imatges de les bases (és teu, no el comparteixis) |
| `ia/model.pt` | La IA de defenses |
