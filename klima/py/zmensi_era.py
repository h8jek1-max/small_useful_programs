#!/usr/bin/env python3
# Zahodí z hotové era databáze hrubé bloky nad mořem (bez přepočtu). Spustit JEDNOU ve složce s era.*
import os, json
import numpy as np
idx = np.fromfile("era.idx", "<u4").reshape(-1, 2).copy()
reg = json.load(open("era.json"))
det = idx[:54000, 1].reshape(150, 360) > 0
d = np.zeros((151, 360), bool); d[:150] = det
nutne = d | np.roll(d, 1, 1); nutne[1:] |= nutne[:-1].copy()
pred = os.path.getsize("era.gz.bin")
with open("era.gz.bin", "rb") as f, open("era.tmp", "wb") as out:
    def presun(off, ln):
        f.seek(int(off)); nove = out.tell(); out.write(f.read(int(ln))); return nove
    for bloky in list(reg["prehled"].values()) + [reg["vitr_normal"]]:
        for e in bloky: e[0] = presun(*e)
    for i in range(len(idx)):
        if i >= 54000 and not nutne.ravel()[i - 54000]: idx[i] = 0
        elif idx[i, 1]: idx[i, 0] = presun(*idx[i])
        if i % 2000 == 0: print(f"\r{100 * i / len(idx):5.1f} %", end="", flush=True)
os.replace("era.tmp", "era.gz.bin"); idx.tofile("era.idx"); json.dump(reg, open("era.json", "w"), separators=(",", ":"))
print(f"\r{pred / 1e9:.2f} GB -> {os.path.getsize('era.gz.bin') / 1e9:.2f} GB")
