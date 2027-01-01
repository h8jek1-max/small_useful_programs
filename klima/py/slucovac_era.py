#!/usr/bin/env python3
# ERA5 (teplota, vlhkost, záření, vítr po měsících) + zjemnění na 1 km podle WorldClim.
#   python3 slucovac_era.py --odhad   |   python3 slucovac_era.py      (po přerušení naváže)
# Potřebuje slucovac_vzp.py ve stejné složce, databaze/*.nc a wc2.1_30s_{vapr,srad,tavg}_MM.tif.
import os, sys, glob, gzip, json, time
import numpy as np
import slucovac_vzp as Z

PPD, ZDE, DB = Z.PPD, Z.ZDE, Z.VSTUP
TOL = 4; KROK = 2 * TOL + 1
VEL = {"temp": ("tavg", "t2m"), "vapr": ("vapr", "d2m"), "srad": ("srad", "ssrd")}
KODY = {"temp": (0.5, -75.0), "vapr": (0.015, 0.0), "srad": (150.0, 0.0)}           # krok, počátek
es = lambda c: 0.6108 * np.exp(17.27 * c / (c + 237.3))
gz = lambda *a: gzip.compress(b"".join(np.ascontiguousarray(x).tobytes() for x in a), 6, mtime=0)

def nacti_era():
    """{veličina: uint8 (T, 601, 1440)}"""
    from netCDF4 import Dataset, num2date
    out, rok = {}, None
    for q, (_, jm) in VEL.items():
        kde = {}
        for p in sorted(glob.glob(os.path.join(DB, "*.nc"))):
            with Dataset(p) as nc:
                if jm not in nc.variables: continue
                t = nc.variables["valid_time" if "valid_time" in nc.variables else "time"]
                for i, d in enumerate(num2date(t[:], t.units, getattr(t, "calendar", "standard"))):
                    kde[(d.year, d.month)] = (p, i)
        if not kde: sys.exit(f"V databaze/*.nc chybí {jm}")
        rok = min(kde)[0]; T = (max(kde)[0] - rok + 1) * 12
        a = np.full((T, 601, 1440), 255, np.uint8)
        for k, ((r, m), (p, i)) in enumerate(sorted(kde.items())):
            with Dataset(p) as nc:
                x = np.ma.filled(nc.variables[jm][i, :601].astype(np.float32), np.nan)
            x = np.roll(x, 720, axis=1)
            x = x - 273.15 if q == "temp" else es(x - 273.15) if q == "vapr" else x / 1000
            s, od = KODY[q]
            a[(r - rok) * 12 + m - 1] = np.where(np.isfinite(x), np.clip(np.rint((np.nan_to_num(x) - od) / s), 0, 254), 255)
            Z.procenta(k + 1, len(kde), t0, jm)
        print(); out[q] = a
    return out, rok

def hrube(a, p):
    """Průměry 0,25° se středy jako ERA5, plynule interpolované zpět do pixelů."""
    v, s = a.shape; ok = np.isfinite(a)
    def bloky(x):
        x = np.roll(np.pad(x, ((p//2, p//2), (0, 0))), p//2, axis=1)
        return x.reshape(x.shape[0]//p, p, s//p, p).sum(axis=(1, 3), dtype=np.float32)
    so, po = bloky(np.where(ok, a, 0)), bloky(ok)
    m = np.where(po > 0, so / np.maximum(po, 1), np.nan)
    m[~np.isfinite(m)] = np.nanmean(a) if ok.any() else 0
    f = (np.arange(v) + .5) / p; iy = f.astype(int); wy = (f - iy)[:, None].astype(np.float32)
    r = m[iy] * (1 - wy) + m[np.minimum(iy + 1, len(m) - 1)] * wy
    f = (np.arange(s) + .5) / p; ix = f.astype(int); wx = (f - ix).astype(np.float32)
    return r[:, ix] * (1 - wx) + r[:, (ix + 1) % m.shape[1]] * wx

def pas_kody(q, y):
    """(12, PPD, 360*PPD): poměr v % (teplota: rozdíl po 0,1 °C + 127), 255 = moře."""
    import rasterio
    p = PPD // 4; r0, r1 = y * PPD - p, (y + 1) * PPD + p
    out = np.empty((12, PPD, 360 * PPD), np.uint8)
    for m in range(12):
        f = glob.glob(os.path.join(DB, "**", f"wc2.1_30s_{VEL[q][0]}_{m+1:02d}.tif"), recursive=True)
        if not f: sys.exit(f"Chybí wc2.1_30s_{VEL[q][0]}_{m+1:02d}.tif")
        with rasterio.open(f[0]) as d:
            a = np.full((r1 - r0, d.width), np.nan, np.float32)
            v0, v1 = max(r0, 0), min(r1, d.height)
            a[v0 - r0:v1 - r0] = d.read(1, window=((v0, v1), (0, d.width))).astype(np.float32)
            if d.nodata is not None: a[a == np.float32(d.nodata)] = np.nan
        a[(a < -90) | (a > 60000)] = np.nan
        h = hrube(a, p)[p:p + PPD]; a = a[p:p + PPD]
        k = (a - h) * 10 + 127 if q == "temp" else a / np.maximum(h, 1e-3) * 100
        out[m] = np.where(np.isfinite(k), np.clip(np.rint(k), 0, 254), 255)
    return out

def useky(a):
    """a: (řádky od jihu, sloupce). Úseky délka/start/sklon s chybou nejvýše TOL; vrací i rekonstrukci."""
    R, S = a.shape; M = 31.75
    lo = np.full(S, -M); hi = -lo; start = a[0].copy(); od = np.zeros(S, int)
    zac = np.zeros((R, S), bool); zac[0] = True; sk = np.zeros((R, S))
    for r in range(1, R + 1):
        if r < R:
            nlo = np.maximum(lo, (a[r] - TOL - start) / (r - od)); nhi = np.minimum(hi, (a[r] + TOL - start) / (r - od))
            zlom = np.ceil(nlo * 4) > np.floor(nhi * 4)
        else:
            zlom = np.ones(S, bool)
        s = np.nonzero(zlom)[0]
        sk[od[s], s] = np.clip(0, np.ceil(lo[s] * 4), np.floor(hi[s] * 4)) / 4
        if r == R: break
        zac[r] = zlom; lo = np.where(zlom, -M, nlo); hi = np.where(zlom, M, nhi)
        start = np.where(zlom, a[r], start); od = np.where(zlom, r, od)
    rek = np.empty_like(a); v = a[0].copy(); k = np.zeros(S)
    for r in range(R):
        v = np.where(zac[r], a[r], v + k); k = np.where(zac[r], sk[r], k); rek[r] = v
    return zac, sk, np.rint(rek)

def dlazdice_pasu(y):
    """Vrátí {x: gzip blok} pro jeden pás 1°."""
    n = PPD; K = {q: pas_kody(q, y) for q in VEL}
    maska = (K["vapr"] != 255).all(axis=0)
    xs = [x for x in range(360) if maska[:, x*n:(x+1)*n].any()]
    if not xs: return {}
    sl = np.concatenate([np.arange(x*n, (x+1)*n) for x in xs])
    casti = {x: [np.packbits(maska[:, x*n:(x+1)*n]).tobytes()] for x in xs}
    hlav = {x: [] for x in xs}
    for q in VEL:
        a = K[q][:, ::-1][:, :, sl].astype(np.float64)                  # řádek 0 = jih
        for r in range(1, n): a[:, r] = np.where(a[:, r] == 255, a[:, r-1], a[:, r])
        a[a == 255] = 127 if q == "temp" else 100
        zac, sk, rek = useky(np.rint(a.mean(axis=0)))
        zbyt = np.rint((a - rek) / KROK).astype(np.int8)
        for i, x in enumerate(xs):
            c = slice(i*n, (i+1)*n)
            poz = np.flatnonzero(zac[:, c].T.ravel())
            d = np.diff(np.append(poz, n*n)).astype(np.uint8)
            st = np.rint(a[:, :, c].mean(axis=0)).T.ravel()[poz].astype(np.uint8)
            s4 = (sk[:, c].T.ravel()[poz] * 4).astype(np.int8)
            hlav[x].append(len(poz))
            casti[x] += [d.tobytes(), st.tobytes(), s4.tobytes(), zbyt[:, :, c].transpose(0, 2, 1).tobytes()]
    return {x: gzip.compress(np.array(hlav[x], "<u4").tobytes() + b"".join(casti[x]), 6, mtime=0) for x in xs}

def main():
    global t0
    t0 = time.time()
    if "--odhad" in sys.argv:
        vz = list(range(10, 150, 15)); vel = 0
        for i, y in enumerate(vz):
            vel += sum(map(len, dlazdice_pasu(y).values())); Z.procenta(i + 1, len(vz), t0, "odhad")
        print(f"\n1km část: asi {vel * 150 / len(vz) / 1e9:.2f} GB, asi {(time.time() - t0) * 150 / len(vz) / 60:.0f} min "
              "(řady ERA5 a přehled mapy se přidají navíc)")
        return
    era, rok = nacti_era()
    vitr, vnorm, rok_v = Z.nacti_vitr()
    T = len(era["temp"])
    if rok_v != rok or vitr.shape[1] != T: sys.exit("Vítr a ostatní .nc mají jiné roky")
    data_p, stav_p = os.path.join(ZDE, "era.gz.bin"), os.path.join(ZDE, "era_stav.npz")
    od = 0
    if os.path.exists(stav_p):
        z = np.load(stav_p); od, konec, idx, reg = int(z["y"]), int(z["konec"]), z["idx"], json.loads(str(z["reg"]))
        print(f"Navazuji od pásu {od}/150")
    with open(data_p, "r+b" if od else "wb") as out:
        if od:
            out.truncate(konec); out.seek(konec)
        else:
            konec = 0
            idx = np.zeros((150*360 + 151*360, 2), "<u4")
            def zapis(b):
                nonlocal konec
                out.write(b); konec += len(b); return [konec - len(b), len(b)]
            reg = {"rok_od": rok, "mesicu": T, "bunek": PPD, "tol": TOL, "kody": KODY, "prehled": {}, "vitr_normal": []}
            for q in VEL:                                   # přehled mapy 0,5° po měsících
                reg["prehled"][q] = [zapis(gz(era[q][t, ::2, ::2])) for t in range(T)]
            reg["vitr_normal"] = [zapis(gz(vnorm[:, m])) for m in range(12)]
            for y in range(151):                            # hrubé řady po blocích 1°
                r = np.minimum(np.arange(y*4, y*4+4), 600)
                for x in range(360):
                    c = slice(x*4, x*4+4)
                    casti = []
                    for q in VEL:
                        b = era[q][:, r, c]; d = b.copy(); d[12:] -= b[:-12]; casti.append(d)
                    idx[150*360 + y*360 + x] = zapis(gz(*casti, vitr[:, :, r, c]))
                Z.procenta(y + 1, 151, t0, "řady ERA5")
            print()
        del era, vitr
        t1 = time.time()
        for y in range(od, 150):
            for x, b in dlazdice_pasu(y).items():
                if konec + len(b) >= 2**32: sys.exit("\nSoubor přesáhl 4 GB")
                idx[y*360 + x] = (konec, len(b)); out.write(b); konec += len(b)
            Z.procenta(y + 1, 150, t1, "1 km", od)
            if (y + 1) % 5 == 0 or y == 149:
                out.flush(); os.fsync(out.fileno())
                np.savez(stav_p + ".tmp.npz", y=y+1, konec=konec, idx=idx, reg=json.dumps(reg))
                os.replace(stav_p + ".tmp.npz", stav_p)
    idx.tofile(os.path.join(ZDE, "era.idx"))
    json.dump(reg, open(os.path.join(ZDE, "era.json"), "w"), separators=(",", ":"))
    os.remove(stav_p)
    print(f"\nHotovo: {data_p} ({konec / 1e9:.2f} GB)")

t0 = time.time()
if __name__ == "__main__":
    main()
