#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Slučovač: vítr (ERA5 .nc) + záření a tlak vodní páry (WorldClim 2.1, 30") -> jedna databáze pro PHP/Leaflet.

    python3 slucovac_vzp.py --odhad        jen odhad velikosti a času (nic nezapisuje)
    python3 slucovac_vzp.py                plný běh (po přerušení naváže)
    python3 slucovac_vzp.py --faktor 5     detail 2,5' (~5 km) místo 30" (~1 km); povoleno 1, 2, 5, 10

Výstup (vedle tohoto skriptu):
    vzp.gz.bin   gzip bloky: PŘEHLED 0,25° (veličina x měsíc, celý svět) a DETAIL (dlaždice 1° x 1°)
    vzp.idx      pro každou dlaždici detailu 2x uint32 LE: offset, délka (0 = moře)
    vzp.json     popis mřížek, kódování a offsety přehledu
"""
import os, sys, glob, json, gzip, time, argparse
import numpy as np

ZDE = os.path.dirname(os.path.abspath(__file__))
VSTUP = os.path.join(ZDE, "databaze")
VYSTUP = ZDE                # databáze vzniká vedle tohoto skriptu

PPD = 120                  # pixelů WorldClim na stupeň (30")
LAT_MIN = -60
SRAD_KROK = 150.0          # kJ/m2/den na 1 kód (0..254 -> 38 100)
VAPR_KROK = 0.015          # kPa na 1 kód    (0..254 -> 3,81)
CHYBI = 255
GZ = 6                     # level 9 je na slabém PC mnohem pomalejší a ušetří jen málo
ULOZ_PO = 10               # po kolika pásech uložit stav pro navázání


def gz(a):
    return gzip.compress(np.ascontiguousarray(a).tobytes(), GZ, mtime=0)


def delta_x(a):
    """Rozdíl od levého souseda (modulo 256); JavaScript ho vrátí postupným sčítáním."""
    d = a.copy()
    d[..., 1:] = a[..., 1:] - a[..., :-1]
    return d


def koduj(a, krok):
    ok = np.isfinite(a)
    out = np.full(a.shape, CHYBI, np.uint8)
    out[ok] = np.clip(np.rint(a[ok] / krok), 0, 254)
    return out


def procenta(hotovo, celkem, t0, popis, od=0):
    zb = (time.time() - t0) / max(hotovo - od, 1) * (celkem - hotovo)
    sys.stdout.write(f"\r{popis}: {100 * hotovo / celkem:5.1f} %  zbývá ~{int(zb // 60)} min {int(zb % 60)} s   ")
    sys.stdout.flush()


# ------------------------------ VÍTR ------------------------------
def zakoduj_vitr(u, v, r):
    """(rychlost uint8 po 0,1 m/s, směr uint8: bajt>>3 = 11,25°, bajt&7 = stálost/6)"""
    ok = np.isfinite(u + v + r)
    u, v, r = (np.nan_to_num(x) for x in (u, v, r))
    rych = np.clip(np.rint(r * 10), 0, 254).astype(np.uint8)
    smer = np.mod(np.rint(np.mod(270 - np.degrees(np.arctan2(v, u)), 360) / 11.25), 32)
    stal = np.rint(np.clip(np.hypot(u, v) / np.maximum(r, 1e-6), 0, 1) * 6)
    kod = (smer * 8 + stal).astype(np.uint8)
    rych[~ok] = CHYBI
    kod[~ok] = CHYBI
    return rych, kod


def nacti_vitr():
    """Vrátí řadu po měsících (2, T, 601, 1440), normály (2, 12, 601, 1440) a první rok."""
    from netCDF4 import Dataset, num2date
    radku = int((90 - LAT_MIN) * 4) + 1
    soubory = sorted(glob.glob(os.path.join(VSTUP, "*.nc")))
    kde = {}                                            # (rok, měsíc) -> (soubor, index)
    for p in soubory:
        with Dataset(p) as nc:
            if not all(j in nc.variables for j in ("u10", "v10", "si10")):
                continue
            t = nc.variables["valid_time" if "valid_time" in nc.variables else "time"]
            for i, d in enumerate(num2date(t[:], t.units, getattr(t, "calendar", "standard"))):
                kde.setdefault((d.year, d.month), (p, i))
    if not kde:
        sys.exit("V databaze/*.nc nejsou proměnné u10, v10, si10")
    rok_od, rok_do = min(kde)[0], max(kde)[0]
    T = (rok_do - rok_od + 1) * 12
    rada = np.full((2, T, radku, 1440), CHYBI, np.uint8)
    soucet = np.zeros((3, 12, radku, 1440), np.float32)
    pocet = np.zeros(12, int)
    t0, hotovo = time.time(), 0
    for p in soubory:
        ukoly = [(k, i) for k, (soub, i) in sorted(kde.items()) if soub == p]
        if not ukoly:
            continue
        with Dataset(p) as nc:
            lat, lon = nc.variables["latitude"][:], nc.variables["longitude"][:]
            if len(lon) != 1440 or len(lat) != 721 or lat[0] < lat[-1] or abs(lon[0]) > 0.01:
                sys.exit(f"{p}: čekám mřížku 1440x721, lon od 0, lat od 90")
            for (rok, mes), i in ukoly:
                pole = []
                for j in ("u10", "v10", "si10"):
                    a = np.ma.filled(nc.variables[j][i, :radku, :].astype(np.float32), np.nan)
                    if j == "si10":
                        if np.nanmin(a) < -0.5 or np.nanmax(a) > 60:
                            sys.exit(f"\nsi10 má nesmyslný rozsah {np.nanmin(a):.2f} až {np.nanmax(a):.2f} m/s")
                        a = np.maximum(a, 0)
                    pole.append(np.roll(a, 720, axis=1))        # 0..360 -> -180..180
                ti = (rok - rok_od) * 12 + mes - 1
                rada[0, ti], rada[1, ti] = zakoduj_vitr(*pole)
                for k in range(3):
                    soucet[k, mes - 1] += pole[k]
                pocet[mes - 1] += 1
                hotovo += 1
                procenta(hotovo, len(kde), t0, "vítr")
    print()
    if pocet.min() == 0:
        sys.exit("Pro některý měsíc v roce chybí data větru")
    normal = np.stack(zakoduj_vitr(*(soucet / pocet[None, :, None, None])))
    return rada, normal, rok_od


# ------------------------------ WORLDCLIM ------------------------------
def otevri(velicina):
    import rasterio
    ds = []
    for m in range(1, 13):
        nal = glob.glob(os.path.join(VSTUP, "**", f"wc2.1_30s_{velicina}_{m:02d}.tif"), recursive=True)
        if not nal:
            sys.exit(f"Chybí wc2.1_30s_{velicina}_{m:02d}.tif")
        d = rasterio.open(nal[0])
        if (d.width, d.height) != (360 * PPD, 180 * PPD):
            sys.exit(f"{nal[0]}: rozměr {d.width}x{d.height}, čekám {360 * PPD}x{180 * PPD}")
        ds.append(d)
    return ds


def cti_pas(ds, r0, vyska, horni_mez):
    from rasterio.windows import Window
    out = np.empty((12, vyska, 360 * PPD), np.float32)
    for m, d in enumerate(ds):
        a = d.read(1, window=Window(0, r0, 360 * PPD, vyska)).astype(np.float32)
        if d.nodata is not None:
            a[a == np.float32(d.nodata)] = np.nan
        a[(a < 0) | (a > horni_mez)] = np.nan
        out[m] = a
    return out


def zmensi(a, f):
    """Průměr bloků f x f (12, v, s), prázdné hodnoty se vynechávají."""
    if f == 1:
        return a
    m, v, s = a.shape
    b = a.reshape(m, v // f, f, s // f, f)
    ok = np.isfinite(b)
    soucet = np.where(ok, b, 0).sum(axis=(2, 4), dtype=np.float32)
    pocet = ok.sum(axis=(2, 4))
    return np.where(pocet > 0, soucet / np.maximum(pocet, 1), np.nan)


def pricti_prehled(a, r0, soucet, pocet):
    """Průměr pixelů do buněk 0,25° se středy shodnými s ERA5."""
    p = PPD // 4                       # pixelů na buňku přehledu (30)
    pul = p // 2
    for m in range(12):
        ok = np.isfinite(a[m])
        for pole, cil in ((np.where(ok, a[m], 0), soucet), (ok, pocet)):
            x = np.roll(pole, pul, axis=1).reshape(a.shape[1], 1440, p).sum(axis=2, dtype=np.float32)
            radek = (np.arange(a.shape[1]) + r0 + pul) // p
            for i in np.unique(radek):
                if i < cil.shape[1]:
                    cil[m, i] += x[radek == i].sum(axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--odhad", action="store_true")
    ap.add_argument("--faktor", type=int, default=1, choices=[1, 2, 5, 10])
    arg = ap.parse_args()
    f = arg.faktor

    import rasterio
    with rasterio.Env(GDAL_CACHEMAX=256 * 1024 * 1024):
        vapr, srad = otevri("vapr"), otevri("srad")
        pasu, sloupcu = 90 - LAT_MIN, 360          # dlaždice 1° x 1°
        n = PPD // f                               # buněk v hraně dlaždice
        radku = pasu * 4 + 1

        def pas(y):
            v = cti_pas(vapr, y * PPD, PPD, 20.0)
            s = cti_pas(srad, y * PPD, PPD, 60000.0)
            return v, s

        def bloky(v, s, rada, y):
            kv = koduj(zmensi(v, f), VAPR_KROK)
            ks = koduj(zmensi(s, f), SRAD_KROK)
            for x in range(sloupcu):
                a = kv[:, :, x * n:(x + 1) * n]
                b = ks[:, :, x * n:(x + 1) * n]
                if (a == CHYBI).all() and (b == CHYBI).all():
                    yield x, b""
                    continue
                # řada větru: 4x4 buňky (středy uvnitř dlaždice, od SZ), všechny měsíce
                w = rada[:, :, y * 4:y * 4 + 4][:, :, :, [(x * 4 + k) % 1440 for k in range(4)]]
                yield x, gzip.compress(delta_x(a).tobytes() + delta_x(b).tobytes() + w.tobytes(), GZ, mtime=0)

        if arg.odhad:
            rada, _, _ = nacti_vitr()
            vzorek = list(range(10, pasu, 15))
            velikost, t0 = 0, time.time()
            for i, y in enumerate(vzorek):
                v, s = pas(y)
                velikost += sum(len(b) for _, b in bloky(v, s, rada, y))
                procenta(i + 1, len(vzorek), t0, "odhad")
            k = pasu / len(vzorek)
            print(f"\nDetail: asi {velikost * k / 1e9:.2f} GB, asi {(time.time() - t0) * k / 60:.0f} min "
                  f"(hrubý odhad z {len(vzorek)} pásů; přehled přidá desítky MB)")
            return

        os.makedirs(VYSTUP, exist_ok=True)
        data_p = os.path.join(VYSTUP, "vzp.gz.bin")
        stav_p = os.path.join(VYSTUP, "vzp_stav.npz")
        rada, normal, rok_od = nacti_vitr()
        idx = np.zeros((pasu, sloupcu, 2), "<u4")
        agr = [np.zeros((12, radku, 1440), np.float32) for _ in range(4)]   # vapr součet/počet, srad součet/počet
        od, konec = 0, 0
        if os.path.exists(stav_p):
            z = np.load(stav_p)
            if int(z["faktor"]) != f:
                sys.exit("Rozpracovaný běh má jiný --faktor. Smažte vzp_stav.npz.")
            od, konec, idx = int(z["y"]), int(z["konec"]), z["idx"]
            agr = [z[f"a{i}"] for i in range(4)]
            print(f"Navazuji od pásu {od}/{pasu}")

        with open(data_p, "r+b" if od else "wb") as out:
            out.truncate(konec); out.seek(konec)
            t0 = time.time()
            for y in range(od, pasu):
                v, s = pas(y)
                pricti_prehled(v, y * PPD, agr[0], agr[1])
                pricti_prehled(s, y * PPD, agr[2], agr[3])
                for x, b in bloky(v, s, rada, y):
                    if b:
                        if konec + len(b) >= 2 ** 32:
                            sys.exit("\nSoubor by přesáhl 4 GB, použijte --faktor 2")
                        idx[y, x] = (konec, len(b))
                        out.write(b); konec += len(b)
                procenta(y + 1, pasu, t0, "detail", od)
                if (y + 1) % ULOZ_PO == 0 or y + 1 == pasu:
                    out.flush(); os.fsync(out.fileno())
                    np.savez(stav_p + ".tmp.npz", faktor=f, y=y + 1, konec=konec, idx=idx,
                             **{f"a{i}": a for i, a in enumerate(agr)})
                    os.replace(stav_p + ".tmp.npz", stav_p)

            # poslední řádek přehledu (střed přesně na LAT_MIN) potřebuje i pixely těsně pod hranicí
            p = PPD // 4
            for ds, mez, s_, c_ in ((vapr, 20.0, agr[0], agr[1]), (srad, 60000.0, agr[2], agr[3])):
                pricti_prehled(cti_pas(ds, pasu * PPD, p // 2, mez), pasu * PPD, s_, c_)

            prehled = {"vapr": [], "srad": [], "vitr": []}
            with np.errstate(invalid="ignore", divide="ignore"):
                kody = {"vapr": koduj(agr[0] / agr[1], VAPR_KROK), "srad": koduj(agr[2] / agr[3], SRAD_KROK),
                        "vitr": normal}
            for jm, k in kody.items():
                for m in range(12):
                    b = gz(k[:, m] if jm == "vitr" else delta_x(k[m]))
                    prehled[jm].append([konec, len(b)])
                    out.write(b); konec += len(b)

        idx.tofile(os.path.join(VYSTUP, "vzp.idx"))
        reg = {
            "chybi": CHYBI,
            "kroky": {"vapr_kPa": VAPR_KROK, "srad_kJ": SRAD_KROK},
            "vitr": {"rok_od": rok_od, "mesicu": int(rada.shape[1]), "krok_rychlosti": 0.1},
            "prehled": {"ncols": 1440, "nrows": radku, "lat0": 90, "lon0": -180, "krok": 0.25,
                        "delta": ["vapr", "srad"], "bloky": prehled},
            "detail": {"lat_horni": 90, "lon_levy": -180, "dlazdic_x": sloupcu, "dlazdic_y": pasu, "bunek": n,
                       "obsah": "vapr[12][n][n] delta, srad[12][n][n] delta, rychlost[T][4][4], smer[T][4][4]"},
        }
        with open(os.path.join(VYSTUP, "vzp.json"), "w") as fj:
            json.dump(reg, fj, separators=(",", ":"))
        os.remove(stav_p)
        print(f"\nHotovo: {data_p} ({konec / 1e9:.2f} GB)")


if __name__ == "__main__":
    main()
