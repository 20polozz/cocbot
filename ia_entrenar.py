# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Entrena la IA que reconeix les defenses (YOLO) amb un dataset públic de Roboflow.

Dataset: "targetArch" (Roboflow Universe, llicència CC BY 4.0)
Classes: AD, Inferno, Scattershot, Eagle, AirSweeper, TH4-TH16, Xbow, WizzTower, monolith...
"""
import os
import shutil
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DIR_IA = os.path.join(BASE, "ia")
DATASETS = [("clash-of-clans-ukhb0", "targetarch-re7mk"),     # el més nou (TH16)
            ("find-this-base", "clash-of-clans-vop4y")]       # alternativa (TH13)


def titol(t):
    print("\n" + "=" * 62)
    print("  " + t)
    print("=" * 62)


API = "https://api.roboflow.com"


def _json(url):
    import json
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        cos = e.read().decode(errors="replace")
        if e.code in (401, 403):
            raise RuntimeError("la clau no és vàlida (copia la Private API Key)") from None
        raise RuntimeError(f"error {e.code}: {cos[:200]}") from None


def descarregar(clau):
    """Descarrega el dataset en format YOLOv8 amb l'API web de Roboflow (sense la llibreria)."""
    import time
    import urllib.request
    import zipfile
    desti = os.path.join(DIR_IA, "dataset")
    for ws, proj in DATASETS:
        try:
            print(f"\n  Buscant el dataset {proj}...")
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
            enllac = exp["export"]["link"]
            zip_path = os.path.join(DIR_IA, "dataset.zip")
            print("  Descarregant (pot trigar uns minuts)...")

            def progres(blocs, mida_bloc, total):
                if total > 0:
                    pct = min(100, blocs * mida_bloc * 100 // total)
                    print(f"\r    {pct}%  ", end="", flush=True)
            urllib.request.urlretrieve(enllac, zip_path, progres)
            print("\n  Descomprimint...")
            if os.path.isdir(desti):
                shutil.rmtree(desti)
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(desti)
            os.remove(zip_path)
            return desti
        except Exception as e:
            print(f"  No ha funcionat: {e}")
            if "clau" in str(e):
                return None
            print("  Provo l'altre dataset...")
    return None


def arreglar_yaml(carpeta):
    """Roboflow posa rutes relatives que de vegades fallen: les posem absolutes."""
    try:
        import yaml
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyyaml", "-q"])
        import yaml
    fitxer = os.path.join(carpeta, "data.yaml")
    with open(fitxer, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    d["path"] = carpeta
    d["train"] = "train/images"
    d["val"] = "valid/images" if os.path.isdir(os.path.join(carpeta, "valid", "images")) else "train/images"
    if os.path.isdir(os.path.join(carpeta, "test", "images")):
        d["test"] = "test/images"
    else:
        d.pop("test", None)
    with open(fitxer, "w", encoding="utf-8") as f:
        yaml.safe_dump(d, f, allow_unicode=True)
    return fitxer, d.get("names")


def main():
    titol("ENTRENAR LA IA QUE RECONEIX LES DEFENSES")
    print("""
  Això es fa UN SOL COP. Necessites un compte GRATUÏT de Roboflow:

   1. Ves a  https://app.roboflow.com  i crea un compte (amb Google va ràpid).
   2. Quan entris, clica la teva foto/nom (dalt a l'esquerra) -> Settings
      -> API Keys  (o ves a https://app.roboflow.com/settings/api)
   3. Copia la "Private API Key" i enganxa-la aquí (clic dret per enganxar).
""")
    os.makedirs(DIR_IA, exist_ok=True)
    ja = os.path.join(DIR_IA, "dataset")
    if os.path.exists(os.path.join(ja, "data.yaml")):
        print("  Ja tens les imatges descarregades d'abans: no cal la clau.")
        carpeta = ja
    else:
        clau = input("  API Key: ").strip()
        if not clau:
            print("  Sense clau no puc descarregar el dataset.")
            return
        titol("PAS 1/2 - DESCARREGANT IMATGES D'ENTRENAMENT")
        carpeta = descarregar(clau)
    if not carpeta:
        print("\n  No he pogut descarregar cap dataset. Revisa la clau i la connexió.")
        return
    fitxer_yaml, noms = arreglar_yaml(carpeta)
    print(f"\n  Dataset a punt. Classes: {noms}")

    titol("PAS 2/2 - ENTRENANT LA IA")
    import torch
    from ultralytics import YOLO
    gpu = torch.cuda.is_available()
    print(f"  {'Tens targeta gràfica NVIDIA: anirà ràpid (10-20 min).' if gpu else 'Sense targeta NVIDIA: anirà amb el processador (pot trigar 1-2 hores).'}")
    print("  Pots deixar-ho treballant. NO tanquis aquesta finestra.\n")
    model = YOLO("yolov8n.pt")
    model.train(data=fitxer_yaml, epochs=80, patience=20, imgsz=960, batch=8 if gpu else 4,
                device=0 if gpu else "cpu", workers=0, project=os.path.join(DIR_IA, "entrenament"),
                name="run", exist_ok=True, verbose=False, plots=False)
    millor = os.path.join(DIR_IA, "entrenament", "run", "weights", "best.pt")
    if not os.path.exists(millor):
        print("\n  L'entrenament no ha generat cap model. Envia una captura d'aquesta finestra.")
        return
    shutil.copy(millor, os.path.join(DIR_IA, "model.pt"))
    titol("FET! IA INSTAL·LADA")
    print("  El bot ja analitzarà les defenses de cada base.")
    print("  Prova-ho amb una base enemiga a la pantalla i ANALITZAR.bat")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit()
    except Exception as e:
        print(f"\n  ERROR: {e}\n  Envia una captura d'aquesta finestra.")
