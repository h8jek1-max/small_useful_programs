#!/usr/bin/env python3
# Srážky ERA5 (tp) zjemněné na 1 km podle WorldClim prec -> srz.gz.bin, srz.idx, srz.json
# Jeden příkaz: python3 srazky_era.py   (po přerušení naváže)
import os, glob, gzip, json, time, calendar
import numpy as np
import slucovac_vzp as Z
from slucovac_era import useky, hrube, KROK
from komprimuj_era import zabal

n, DB, ZDE = 120, Z.VSTUP, Z.ZDE
gz = lambda a: gzip.compress(np.ascontiguousarray(a).tobytes(), 9, mtime=0)

def nacti():
    """kód = 5*odmocnina(mm za měsíc), uint8 (T, 601, 1440)"""
    from netCDF4 import Dataset, num2date
    kde = {}
    for p in sorted(glob.glob(os.path.join(DB, "*.nc"))):
        with Dataset(p) as nc:
            if "tp" not in nc.variables: continue
            t = nc.variables["valid_time" if "valid_time" in nc.variables else "time"]
            for i, d in enumerate(num2date(t[:], t.units, getattr(t, "calendar", "standard"))):
                kde[(d.year, d.month)] = (p, i)
    if not kde: raise SystemExit("V databaze/*.nc chybí proměnná tp (total precipitation)")
    rok = min(kde)[0]; T = (max(kde)[0] - rok + 1) * 12
    out = np.full((T, 601, 1440), 255, np.uint8); t0 = time.time()
    for k, ((r, m), (p, i)) in enumerate(sorted(kde.items())):
        with Dataset(p) as nc:
            a = np.ma.filled(nc.variables["tp"][i, :601].astype(np.float32), np.nan)
        a = np.roll(a, 720, 1) * 1000 * calendar.monthrange(r, m)[1]      # m/den -> mm/měsíc
        out[(r - rok) * 12 + m - 1] = np.where(np.isfinite(a), np.minimum(np.rint(5 * np.sqrt(np.maximum(np.nan_to_num(a), 0))), 254), 255)
        Z.procenta(k + 1, len(kde), t0, "ERA5 tp")
    print(); return out, rok

def pas(y):
    """(12, n, 360*n): poměr k vyhlazenému průměru 0,25° v %, 255 = moře"""
    import rasterio
    p = n // 4; r0, r1 = y * n - p, (y + 1) * n + p
    out = np.empty((12, n, 360 * n), np.uint8)
    for m in range(12):
        f = glob.glob(os.path.join(DB, "**", f"wc2.1_30s_prec_{m+1:02d}.tif"), recursive=True)
        if not f: raise SystemExit(f"Chybí wc2.1_30s_prec_{m+1:02d}.tif")
        with rasterio.open(f[0]) as d:
            a = np.full((r1 - r0, d.width), np.nan, np.float32)
            v0, v1 = max(r0, 0), min(r1, d.height)
            a[v0 - r0:v1 - r0] = d.read(1, window=((v0, v1), (0, d.width)))
        a[a < 0] = np.nan
        h = hrube(a, p)[p:p + n]; a = a[p:p + n]
        out[m] = np.where(np.isfinite(a), np.clip(np.rint((a + 1) / (h + 1) * 100), 0, 254), 255)
    return out

def dlazdice(K):
    """K: (12, n, n) jedné dlaždice 1°, řádek 0 = sever -> blok, nebo None"""
    maska = (K != 255).all(0)
    if not maska.any(): return None
    a = K[:, ::-1].astype(np.float64)                                   # řádek 0 = jih
    for r in range(1, n): a[:, r] = np.where(a[:, r] == 255, a[:, r-1], a[:, r])
    a[a == 255] = 100
    zac, sk, rek = useky(np.rint(a.mean(0)))
    q = np.rint((a - rek) / KROK).astype(np.int8).transpose(0, 2, 1)
    poz = np.flatnonzero(zac.T.ravel())
    casti = (np.array([len(poz)], "<u4"), np.packbits(maska), np.diff(np.append(poz, n*n)).astype(np.uint8),
             np.rint(a.mean(0)).T.ravel()[poz].astype(np.uint8), (sk.T.ravel()[poz] * 4).astype(np.int8))
    nej = min((zabal(q, f) for f in range(8)), key=lambda c: len(gzip.compress(c, 1)))
    return gzip.compress(b"".join(c.tobytes() for c in casti) + nej, 9, mtime=0)

def main():
    data, idxp, stav = [os.path.join(ZDE, s) for s in ("srz.gz.bin", "srz.idx", "srz_stav.npz")]
    era, rok = nacti(); T = len(era)
    od = 0
    if os.path.exists(stav):
        z = np.load(stav); od, konec, idx, reg = int(z["y"]), int(z["konec"]), z["idx"], json.loads(str(z["reg"]))
    with open(data, "r+b" if od else "wb") as out:
        def zapis(b):
            p = out.tell(); out.write(b); return [p, len(b)]
        if od:
            out.truncate(konec); out.seek(konec)
        else:
            idx = np.zeros((150*360 + 151*360, 2), "<u4")
            reg = {"rok_od": rok, "mesicu": T, "prehled": []}
            for t in range(T):                               # přehled 0,75° (~80 km) i nad oceánem
                a = np.where(era[t] == 255, np.nan, (era[t] / 5.0) ** 2)
                a = np.roll(np.pad(a, ((1, 201*3 - 602), (0, 0)), "edge"), 1, 1)
                m = np.nanmean(a.reshape(201, 3, 480, 3), (1, 3))
                reg["prehled"].append(zapis(gz(np.rint(5 * np.sqrt(np.nan_to_num(m))).clip(0, 254).astype(np.uint8))))
        t0 = time.time()
        for y in range(od, 150):
            K = pas(y)
            for x in range(360):
                b = dlazdice(K[:, :, x*n:(x+1)*n])
                if b: idx[y*360 + x] = zapis(b)
            Z.procenta(y + 1, 150, t0, "1 km", od)
            if (y + 1) % 5 == 0 or y == 149:
                out.flush(); os.fsync(out.fileno())
                np.savez(stav + ".tmp.npz", y=y+1, konec=out.tell(), idx=idx, reg=json.dumps(reg))
                os.replace(stav + ".tmp.npz", stav)
        # hrubé řady 0,25° jen na pevnině a v jejím okolí (kvůli interpolaci u pobřeží)
        d = idx[:54000, 1].reshape(150, 360) > 0
        d = np.vstack([d, d[-1:]]); d = d | np.roll(d, 1, 1) | np.roll(d, -1, 1)
        d[1:] |= d[:-1].copy(); d[:-1] |= d[1:].copy()
        for y, x in zip(*np.nonzero(d)):
            r = np.minimum(np.arange(y*4, y*4+4), 600)
            idx[54000 + y*360 + x] = zapis(gz(era[:, r, x*4:x*4+4]))
        if out.tell() >= 2**32: raise SystemExit("Soubor přesáhl 4 GB")
        velikost = out.tell()
    idx.tofile(idxp); json.dump(reg, open(os.path.join(ZDE, "srz.json"), "w"), separators=(",", ":"))
    os.remove(stav); print(f"\nHotovo: {velikost / 1e6:.0f} MB")

if __name__ == "__main__":
    main()
