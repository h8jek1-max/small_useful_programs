import os, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

Z = 7  # nebo změňte na 8 pro vyšší detail

if Z == 7:
    X_RANGE = range(0, 128)
    Y_RANGE = range(8, 114)
elif Z == 8:
    X_RANGE = range(0, 256)
    Y_RANGE = range(16, 228)

TILE_DIR = f"dlazdice_Z{Z}"
os.makedirs(TILE_DIR, exist_ok=True)

# Kontrolujeme pouze existenci souboru (0 B = platné moře bez pevniny)
ukoly = [
    (Z, x, y) for x in X_RANGE for y in Y_RANGE
    if not os.path.exists(os.path.join(TILE_DIR, f"{Z}_{x}_{y}.mvt"))
]

print(f"Zbyva stahnout pouze {len(ukoly)} skutecne chybejicich dlazdic pro zoom Z={Z}...")

def stahni_jednu(args):
    z, x, y = args
    p = os.path.join(TILE_DIR, f"{z}_{x}_{y}.mvt")
    url = f"https://macrostrat.org{z}/{x}/{y}.mvt"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
        return True
    except Exception:
        return False

hotovo, chyby = 0, 0
t0 = time.time()

with ThreadPoolExecutor(max_workers=4) as ex:
    for ok in ex.map(stahni_jednu, ukoly):
        if ok:
            hotovo += 1
        else:
            chyby += 1
        celkem = hotovo + chyby
        if celkem % 200 == 0 or celkem == len(ukoly):
            print(f"Prubeh: {celkem}/{len(ukoly)} | Stazeno: {hotovo} | Chyby (timeout): {chyby} | Cas: {time.time()-t0:.0f}s")

print(f"\nHOTOVO! Chybejicich dlazdic: {chyby}. Pokud > 0, spustte python3 1_stahni.py znovu.")
