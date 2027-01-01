#!/usr/bin/env python3
# Přidá do hotové era databáze směr a rychlost větru pro mapu po jednotlivých měsících (i nad oceánem).
# Spustit jednou ve složce s era.*, databaze/*.nc a slucovac_vzp.py:   python3 pridej_vitr.py
import os, glob, gzip, json
import numpy as np
from netCDF4 import Dataset, num2date
import slucovac_vzp as Z

reg = json.load(open("era.json"))
if "vitr" in reg["prehled"]: raise SystemExit("Vítr po letech už v databázi je.")
krok = reg.get("prehled_krok", 0.5); f = round(krok * 4); NR, NC = round(150 / krok) + 1, round(360 / krok)
kde = {}
for p in sorted(glob.glob("databaze/*.nc")):
    with Dataset(p) as nc:
        if "u10" not in nc.variables: continue
        t = nc.variables["valid_time" if "valid_time" in nc.variables else "time"]
        for i, d in enumerate(num2date(t[:], t.units, getattr(t, "calendar", "standard"))):
            kde[((d.year - reg["rok_od"]) * 12 + d.month - 1)] = (p, i)
bloky = []
with open("era.gz.bin", "ab") as out:
    out.seek(0, 2)
    for t in range(reg["mesicu"]):
        if t not in kde: raise SystemExit(f"V .nc chybí měsíc č. {t}")
        p, i = kde[t]; pole = []
        with Dataset(p) as nc:
            for j in ("u10", "v10", "si10"):
                a = np.roll(np.ma.filled(nc.variables[j][i, :601].astype(np.float32), np.nan), 720, 1)
                a = np.roll(np.pad(a, ((f // 2, NR * f - 601 - f // 2), (0, 0)), "edge"), f // 2, 1)
                pole.append(a.reshape(NR, f, NC, f).mean((1, 3)))
        b = gzip.compress(np.stack(Z.zakoduj_vitr(*pole)).tobytes(), 9)
        bloky.append([out.tell(), len(b)]); out.write(b)
        print(f"\r{100 * (t + 1) / reg['mesicu']:5.1f} %", end="", flush=True)
reg["prehled"]["vitr"] = bloky
json.dump(reg, open("era.json", "w"), separators=(",", ":"))
print(f"\rPřidáno {sum(l for _, l in bloky) / 1e6:.0f} MB")
