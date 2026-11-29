# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Entrena les IA que reconeixen les defenses (YOLOv8).

  1) Aldea principal:  datasets públics de Roboflow (targetArch + Find This Base, CC BY 4.0)
                       + les teves pròpies bases (analisi/dades_ia/principal), etiquetades per la IA actual.
  2) Aldea del constructor: datasets públics del constructor de Roboflow (CC BY 4.0)
                       + les teves bases del constructor (analisi/dades_ia/constructor) si ja hi ha un model.

Resultat: ia/model.onnx (principal) i ia/bb/model.onnx (constructor). Els fa servir CocBot sol.
"""
import json
import os
import random
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
DIR_IA = os.path.join(BASE, "ia")
API = "https://api.roboflow.com"

DATASETS = {
    "principal": [("clash-of-clans-ukhb0", "targetarch-re7mk"),      # TH4-TH16, 34 classes
                  ("find-this-base", "clash-of-clans-vop4y")],        # 16 classes (mateixos noms)
    "constructor": [("duwal", "clasherhub-builder-base-detector")],  # aldea del constructor
}
SORTIDA = {"principal": DIR_IA, "constructor": os.path.join(DIR_IA, "bb")}
CAPTURES = {"principal": os.path.join(BASE, "analisi", "dades_ia", "principal"),
            "constructor": os.path.join(BASE, "analisi", "dades_ia", "constructor")}


def titol(t):
    print("\n" + "=" * 66)
    print("  " + t)
    print("=" * 66)


def _json(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        cos = e.read().decode(errors="replace")
        if e.code in (401, 403):
            raise RuntimeError("la clau no és vàlida (copia la Private API Key)") from None
        raise RuntimeError(f"error {e.code}: {cos[:200]}") from None


def _yaml():
    try:
        import yaml
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyyaml", "-q"])
        import yaml
    return yaml


def descarregar(ws, proj, clau, desti):
    """Descarrega un dataset de Roboflow Universe en format YOLOv8."""
    if os.path.exists(os.path.join(desti, "data.yaml")):
        print(f"  {proj}: ja descarregat.")
        return desti
    print(f"\n  Buscant {ws}/{proj}...")
    _, info = _json(f"{API}/{ws}/{proj}?api_key={clau}")
    versions = info.get("versions") or []
    if not versions:
        raise RuntimeError("no té versions publicades")
    num = max(int(str(v["id"]).split("/")[-1]) for v in versions)
    print(f"  Versió {num}. Preparant la descàrrega...")
    for _ in range(60):
        codi, exp = _json(f"{API}/{ws}/{proj}/{num}/yolov8?api_key={clau}&nocache=true")
        if codi == 200 and "export" in exp:
            break
        print(f"    Roboflow ho està preparant... {exp.get('progress', '')}")
        time.sleep(5)
    else:
        raise RuntimeError("Roboflow tarda massa a preparar-ho")
    zip_path = desti + ".zip"
    print("  Descarregant...")

    def progres(blocs, mida_bloc, total):
        if total > 0:
            print(f"\r    {min(100, blocs * mida_bloc * 100 // total)}%  ", end="", flush=True)
    urllib.request.urlretrieve(exp["export"]["link"], zip_path, progres)
    print()
    if os.path.isdir(desti):
        shutil.rmtree(desti)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(desti)
    os.remove(zip_path)
    return desti


def _noms(carpeta):
    with open(os.path.join(carpeta, "data.yaml"), encoding="utf-8") as f:
        d = _yaml().safe_load(f)
    n = d.get("names")
    return list(n.values()) if isinstance(n, dict) else list(n)


def ajuntar(carpetes, desti):
    """Ajunta diversos datasets en un de sol, unificant les classes pel nom."""
    noms = []
    per = {}
    for c in carpetes:
        per[c] = _noms(c)
        for n in per[c]:
            if n not in noms:
                noms.append(n)
    if os.path.isdir(desti):
        shutil.rmtree(desti)
    total = 0
    for c in carpetes:
        mapa = {i: noms.index(n) for i, n in enumerate(per[c])}
        pref = os.path.basename(c)[:12]
        for split_o, split_d in (("train", "train"), ("valid", "valid"), ("test", "valid")):
            di, dl = os.path.join(c, split_o, "images"), os.path.join(c, split_o, "labels")
            if not os.path.isdir(di):
                continue
            oi, ol = os.path.join(desti, split_d, "images"), os.path.join(desti, split_d, "labels")
            os.makedirs(oi, exist_ok=True)
            os.makedirs(ol, exist_ok=True)
            for f in os.listdir(di):
                base, _ = os.path.splitext(f)
                shutil.copy(os.path.join(di, f), os.path.join(oi, f"{pref}_{f}"))
                lab = os.path.join(dl, base + ".txt")
                linies = []
                if os.path.exists(lab):
                    with open(lab, encoding="utf-8") as fl:
                        for l in fl:
                            p = l.split()
                            if len(p) >= 5 and int(p[0]) in mapa:
                                linies.append(" ".join([str(mapa[int(p[0])])] + p[1:]))
                with open(os.path.join(ol, f"{pref}_{base}.txt"), "w", encoding="utf-8") as fo:
                    fo.write("\n".join(linies))
                total += 1
    if not os.path.isdir(os.path.join(desti, "valid", "images")):
        # sense validació: en separem un 10%
        oi, ol = os.path.join(desti, "train", "images"), os.path.join(desti, "train", "labels")
        vi, vl = os.path.join(desti, "valid", "images"), os.path.join(desti, "valid", "labels")
        os.makedirs(vi, exist_ok=True)
        os.makedirs(vl, exist_ok=True)
        fitxers = os.listdir(oi)
        random.shuffle(fitxers)
        for f in fitxers[:max(1, len(fitxers) // 10)]:
            b = os.path.splitext(f)[0]
            shutil.move(os.path.join(oi, f), os.path.join(vi, f))
            if os.path.exists(os.path.join(ol, b + ".txt")):
                shutil.move(os.path.join(ol, b + ".txt"), os.path.join(vl, b + ".txt"))
    print(f"  {total} imatges, {len(noms)} classes.")
    return noms


def afegir_propies(desti, noms, model_actual, carpeta_captures, conf=0.55, maxim=300):
    """Les teves bases reals, etiquetades per la IA actual (només el que veu amb molta seguretat)."""
    if not model_actual or not os.path.exists(model_actual) or not os.path.isdir(carpeta_captures):
        return 0
    fitxers = sorted(f for f in os.listdir(carpeta_captures) if f.lower().endswith(".jpg"))[-maxim:]
    if len(fitxers) < 5:
        return 0
    from ultralytics import YOLO
    m = YOLO(model_actual, task="detect")
    oi, ol = os.path.join(desti, "train", "images"), os.path.join(desti, "train", "labels")
    n = 0
    print(f"  Etiquetant {len(fitxers)} bases teves amb la IA actual...")
    for f in fitxers:
        ruta = os.path.join(carpeta_captures, f)
        try:
            r = m.predict(ruta, conf=conf, imgsz=960, verbose=False)[0]
        except Exception:
            continue
        linies = []
        for b, c in zip(r.boxes.xywhn.tolist(), r.boxes.cls.tolist()):
            nom = r.names[int(c)]
            if nom in noms:
                linies.append(f"{noms.index(nom)} " + " ".join(f"{v:.6f}" for v in b))
        if len(linies) < 3:            # poques deteccions: millor no fer-la servir
            continue
        shutil.copy(ruta, os.path.join(oi, f"propia_{f}"))
        with open(os.path.join(ol, f"propia_{os.path.splitext(f)[0]}.txt"), "w", encoding="utf-8") as fo:
            fo.write("\n".join(linies))
        n += 1
    print(f"  Afegides {n} bases teves.")
    return n


def escriure_yaml(desti, noms):
    fitxer = os.path.join(desti, "data.yaml")
    with open(fitxer, "w", encoding="utf-8") as f:
        _yaml().safe_dump({"path": desti, "train": "train/images", "val": "valid/images",
                           "names": {i: n for i, n in enumerate(noms)}}, f, allow_unicode=True)
    return fitxer


def entrenar(fitxer_yaml, sortida, mida, epochs):
    import torch
    from ultralytics import YOLO
    gpu = torch.cuda.is_available()
    print(f"  {'Targeta gràfica NVIDIA: anirà ràpid (20-60 min).' if gpu else 'Sense targeta NVIDIA: anirà amb el processador (unes quantes hores).'}")
    print("  Pots deixar-ho treballant. NO tanquis aquesta finestra.\n")
    model = YOLO(mida)
    model.train(data=fitxer_yaml, epochs=epochs, patience=30, imgsz=960, batch=8 if gpu else 4,
                device=0 if gpu else "cpu", workers=0, project=os.path.join(sortida, "entrenament"),
                name="run", exist_ok=True, verbose=False, plots=False,
                mosaic=1.0, scale=0.3, fliplr=0.5, hsv_v=0.3)       # variacions perquè aprengui millor
    millor = os.path.join(sortida, "entrenament", "run", "weights", "best.pt")
    if not os.path.exists(millor):
        raise RuntimeError("l'entrenament no ha generat cap model")
    return millor


def instal_lar(millor, sortida):
    from ultralytics import YOLO
    print("\n  Convertint el model perquè CocBot el pugui fer servir sense Python pesat...")
    m = YOLO(millor)
    onnx = m.export(format="onnx", imgsz=960, opset=12)
    os.makedirs(sortida, exist_ok=True)
    shutil.copy(onnx, os.path.join(sortida, "model.onnx"))
    shutil.copy(millor, os.path.join(sortida, "model.pt"))
    with open(os.path.join(sortida, "noms.json"), "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in m.names.items()}, f)
    open(os.path.join(sortida, ".entrenat_local"), "w").close()    # "Actualitzar" no la trepitjarà


def fer(mode, clau):
    sortida = SORTIDA[mode]
    dades = os.path.join(sortida, "datasets")
    os.makedirs(dades, exist_ok=True)
    carpetes = []
    for ws, proj in DATASETS[mode]:
        try:
            carpetes.append(descarregar(ws, proj, clau, os.path.join(dades, proj)))
        except Exception as e:
            print(f"  {proj}: no ha funcionat ({e})")
            if "clau" in str(e):
                return False
    if not carpetes:
        print("  No he pogut descarregar cap dataset.")
        return False
    titol("Preparant les imatges")
    tot = os.path.join(sortida, "dataset")
    noms = ajuntar(carpetes, tot)
    actual = os.path.join(sortida, "model.pt")
    if not os.path.exists(actual):
        actual = os.path.join(sortida, "model.onnx")
    afegir_propies(tot, noms, actual, CAPTURES[mode])
    fitxer = escriure_yaml(tot, noms)
    titol("Entrenant (" + ("aldea principal" if mode == "principal" else "aldea del constructor") + ")")
    millor = entrenar(fitxer, sortida, "yolov8s.pt", 150 if mode == "principal" else 200)
    instal_lar(millor, sortida)
    print("\n  FET! IA instal·lada a", sortida)
    return True


def main():
    titol("ENTRENAR LES IA DE COCBOT")
    print("""
  Quina vols entrenar?
    1) Aldea principal (millora la que tens, amb més imatges i les teves bases)
    2) Aldea del constructor (nova)
    3) Les dues (una darrere l'altra; deixa-ho treballant)
""")
    op = input("  Tria 1, 2 o 3: ").strip()
    modes = {"1": ["principal"], "2": ["constructor"], "3": ["principal", "constructor"]}.get(op)
    if not modes:
        print("  Opció no vàlida.")
        return
    print("""
  Necessites la clau GRATUÏTA de Roboflow (la mateixa d'abans):
    https://app.roboflow.com/settings/api  ->  copia la "Private API Key"
""")
    clau = input("  API Key: ").strip()
    if not clau:
        print("  Sense clau no puc descarregar les imatges.")
        return
    for m in modes:
        fer(m, clau)
    titol("ACABAT")
    print("  Obre CocBot: farà servir les IA noves automàticament.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit()
    except Exception as e:
        print(f"\n  ERROR: {e}\n  Envia una captura d'aquesta finestra.")
    input("\n  Prem Enter per tancar...")
