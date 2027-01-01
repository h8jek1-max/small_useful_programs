#!/usr/bin/env python3
# Přehledy mapy 0,5° -> 0,75° (asi 80 km) průměrem okolních bodů. Spustit jednou ve složce s era.* (po záloze).
import os, gzip, json
import numpy as np
idx = np.fromfile("era.idx", "<u4").reshape(-1, 2).copy(); reg = json.load(open("era.json"))
if reg.get("prehled_krok"): raise SystemExit("Už je zmenšeno.")
pred = os.path.getsize("era.gz.bin")
with open("era.gz.bin", "rb") as f, open("era.tmp", "wb") as out:
    def zapis(b):
        n = out.tell(); out.write(b); return [n, len(b)]
    def cti(off, ln):
        f.seek(int(off)); return f.read(int(ln))
    for q, bloky in reg["prehled"].items():
        for t, e in enumerate(bloky):
            a = np.frombuffer(gzip.decompress(cti(*e)), np.uint8).reshape(301, 720)
            x = np.repeat(np.repeat(a, 2, 0), 2, 1)[:603].astype(np.float32)      # 0,25°
            x = np.roll(np.pad(x, ((1, 603 - x.shape[0]), (0, 0)), "edge"), 1, 1)[:603]
            y = x.reshape(201, 3, 480, 3).mean((1, 3))
            bloky[t] = zapis(gzip.compress(np.rint(y).astype(np.uint8).tobytes(), 9))
        print("\r" + q, end="", flush=True)
    reg["vitr_normal"] = [zapis(cti(*e)) for e in reg["vitr_normal"]]
    for i in np.nonzero(idx[:, 1])[0]:
        idx[i, 0] = zapis(cti(*idx[i]))[0]
reg["prehled_krok"] = 0.75
os.replace("era.tmp", "era.gz.bin"); idx.tofile("era.idx"); json.dump(reg, open("era.json", "w"), separators=(",", ":"))
print(f"\r{pred / 1e6:.0f} MB -> {os.path.getsize('era.gz.bin') / 1e6:.0f} MB")
