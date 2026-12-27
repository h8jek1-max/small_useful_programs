#!/usr/bin/env python3
"""Macrostrat + GLiM -> svet_dlazdice.bin. Lze přerušit (Ctrl+C) a spustit znovu."""
import gzip, json, os, pickle, struct, sys, time, urllib.request, urllib.error
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions(); ogr.UseExceptions()
gdal.SetCacheMax(256 * 1024 * 1024)
gdal.SetConfigOption("OGR_ORGANIZE_POLYGONS", "ONLY_CCW")   # řádově rychlejší čtení FileGDB
gdal.SetConfigOption("OGR_SQLITE_CACHE", "256")
gdal.SetConfigOption("OGR_SQLITE_SYNCHRONOUS", "OFF")

Z, GRID, BLOCK = 8, 512, 4          # blok 4x4 dlaždic Z8 = 1 přehledová dlaždice Z6
VYPLN = 4                            # max. dosah doplnění v pixelech
TEST = "test" in sys.argv            # jen okolí ČR a Jáva
TILE_DIR, DOPLNEK = "dlazdice_Z7", "macro_doplnek"
GLIM_GDB = "LiMW_GIS 2015.gdb"
GPKG = "glim_full.gpkg"      # bez zjednodušení
TMP_BIN, STATE = ("test_" if TEST else "") + "svet2.tmp", ("test_" if TEST else "") + "stav2.pkl"
MACRO = ["name", "lith", "lith_class1", "lith_type1", "best_age_top", "best_age_bottom", "t_int", "color"]
GLIM = ["xx", "Litho"]
ORIGIN = 20037508.342789244
SPAN = 2 * ORIGIN / 2 ** Z

srs = osr.SpatialReference(); srs.ImportFromEPSG(3857)
srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

def prevod_glim():
    """Jednorázově: GDB -> GPKG v EPSG:3857 s prostorovým indexem."""
    if os.path.exists(GPKG):
        return
    posledni = [-1]
    def cb(p, *_):
        if int(p * 100) > posledni[0]:
            posledni[0] = int(p * 100)
            print(f"\r  převod GLiM: {posledni[0]:3d} %", end="", flush=True)
        return 1
    tmp = "glim_tmp.gpkg"
    if os.path.exists(tmp):
        os.remove(tmp)
    gdal.VectorTranslate(tmp, GLIM_GDB, format="GPKG", layers=["GLiM_export"],
        layerName="glim", dstSRS="EPSG:3857", reproject=True, selectFields=GLIM,
        explodeCollections=True, geometryType="POLYGON", callback=cb)
    os.replace(tmp, GPKG)
    print()

def grid_ds(w, h, x0, y1, typ):
    ds = gdal.GetDriverByName("MEM").Create("", w, h, 1, typ)
    ds.SetProjection(srs.ExportToWkt())
    px = SPAN / GRID
    ds.SetGeoTransform((x0, px, 0, y1, 0, -px))
    return ds

def vrstva(pole):
    ds = ogr.GetDriverByName("Memory").CreateDataSource("m")
    lyr = ds.CreateLayer("l", srs, ogr.wkbUnknown)
    lyr.CreateField(ogr.FieldDefn(pole, ogr.OFTInteger))
    return ds, lyr

def pridej(lyr, hodnota, geom):
    f = ogr.Feature(lyr.GetLayerDefn())
    f.SetField(0, hodnota); f.SetGeometry(geom); lyr.CreateFeature(f)

def klic_id(slovnik, seznam, klic, atributy):
    if klic not in slovnik:
        slovnik[klic] = len(seznam); seznam.append(atributy)
    return slovnik[klic]

def atributy(feat, pole):
    d = feat.GetDefnRef(); a = {}
    for n in pole:
        i = d.GetFieldIndex(n)
        if i != -1 and feat.IsFieldSetAndNotNull(i) and feat.GetField(i) != "":
            a[n] = feat.GetField(i)
    return a

def glim_blok(lyr, bx, by, st):
    """Rastr GLiM pro blok; 2. průchod spojí úzké nivy (su)."""
    n = BLOCK * GRID
    x0, y1 = -ORIGIN + bx * BLOCK * SPAN, ORIGIN - by * BLOCK * SPAN
    ras, poc = None, 0
    lyr.SetSpatialFilterRect(x0, y1 - BLOCK * SPAN, x0 + BLOCK * SPAN, y1)
    for filtr, volby in ((None, []), ("xx = 'su'", ["ALL_TOUCHED=TRUE"])):
        lyr.SetAttributeFilter(filtr); lyr.ResetReading()
        mds, mem = vrstva("v")
        for f in lyr:
            g = f.GetGeometryRef()
            if g is None:
                continue
            if ras is None:
                ras = grid_ds(n, n, x0, y1, gdal.GDT_UInt16)
            a = atributy(f, GLIM)
            pridej(mem, klic_id(st["gk"], st["glim"], (a.get("xx"), a.get("Litho")), a), g)
            poc += 1
            if poc % 5000 == 0:
                gdal.RasterizeLayer(ras, [1], mem, options=["ATTRIBUTE=v"] + volby)
                mds, mem = vrstva("v")
        if ras is not None and mem.GetFeatureCount():
            gdal.RasterizeLayer(ras, [1], mem, options=["ATTRIBUTE=v"] + volby)
    lyr.SetAttributeFilter(None)
    return None if ras is None else ras.ReadAsArray()

def stahni(z, x, y):
    """Vrátí cestu k dlaždici Macrostratu, chybějící dostáhne."""
    if z == 7:
        p = os.path.join(TILE_DIR, f"7_{x}_{y}.mvt")
        if os.path.exists(p) and os.path.getsize(p):
            return p
    p = os.path.join(DOPLNEK, f"{z}_{x}_{y}.mvt")
    if os.path.exists(p):
        return p
    req = urllib.request.Request(f"https://tiles.macrostrat.org/carto/{z}/{x}/{y}.mvt",
                                 headers={"User-Agent": "svet-geologie/1.0"})
    for pokus in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                data = b""
                break
            chyba = e
        except OSError as e:
            chyba = e
        time.sleep(5 * (pokus + 1))
    else:
        sys.exit(f"\nStahování selhalo ({chyba}). Spusťte skript znovu, bude pokračovat.")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    with open(p + ".new", "wb") as f:
        f.write(data)
    os.replace(p + ".new", p)
    return p

def vypln(a, kroku=VYPLN):
    """Prázdný pixel dostane nejčastější nenulovou hodnotu z 8 sousedů."""
    for _ in range(kroku):
        p = np.pad(a, 1)
        ma = p > 0
        soused = ma[:-2, 1:-1] | ma[2:, 1:-1] | ma[1:-1, :-2] | ma[1:-1, 2:]
        y, x = np.nonzero((a == 0) & soused)
        if not y.size:
            break
        n = np.stack([p[y + dy, x + dx] for dy in (0, 1, 2) for dx in (0, 1, 2) if (dy, dx) != (1, 1)])
        pocty = np.stack([(n == radek).sum(0, dtype=np.uint8) for radek in n])
        pocty[n == 0] = 0
        a[y, x] = n[pocty.argmax(0), np.arange(y.size)]
    return a

def nacti_macro(x, y, st, cache, pevnina):
    """Jednotky pro dlaždici Z8 z rodiče Z7; prázdná místa doplní z Z6 a Z5."""
    vysledek = np.zeros((GRID, GRID), np.uint32)
    for z in (7, 6, 5):
        k = (z, x >> (Z - z), y >> (Z - z))
        if k not in cache:
            cache[k] = None
            cesta = stahni(*k)
            if os.path.getsize(cesta):
                try:
                    ds = gdal.OpenEx("MVT:" + cesta, gdal.OF_VECTOR,
                                     open_options=[f"X={k[1]}", f"Y={k[2]}", f"Z={z}"])
                    lyr = ds.GetLayerByName("units")
                except RuntimeError:
                    lyr = None
                if lyr:
                    mds, mem = vrstva("v")
                    for f in lyr:
                        g = f.GetGeometryRef()
                        if g is None:
                            continue
                        a = atributy(f, MACRO)
                        pridej(mem, klic_id(st["mk"], st["macro"], tuple(a.get(n) for n in MACRO), a), g)
                    if mem.GetFeatureCount():
                        cache[k] = (mds, mem)
        if cache[k]:
            o = VYPLN * SPAN / GRID      # okraj, aby se díry vyplnily i na hraně dlaždice
            ras = grid_ds(GRID + 2 * VYPLN, GRID + 2 * VYPLN, -ORIGIN + x * SPAN - o,
                          ORIGIN - y * SPAN + o, gdal.GDT_UInt32)
            gdal.RasterizeLayer(ras, [1], cache[k][1], options=["ATTRIBUTE=v"])
            arr = ras.ReadAsArray()
            if arr.any():
                arr = vypln(arr)[VYPLN:-VYPLN, VYPLN:-VYPLN]
                maska = (vysledek == 0) & (arr > 0)     # jen dosud prázdná místa
                vysledek[maska] = arr[maska]
        if not ((vysledek == 0) & pevnina).any():       # na pevnině už nic nechybí
            break
    return vysledek

def zapis(out, st, klic, arr):
    """arr = globální cid 512x512 -> lokální indexy + seznam cid."""
    u, inv = np.unique(arr, return_inverse=True)
    if not u.any():
        return
    w = 1 if len(u) <= 256 else 2
    data = gzip.compress(struct.pack("<HBx", len(u) & 0xFFFF, w) + u.astype("<u4").tobytes()
                         + inv.astype("<u1" if w == 1 else "<u2").tobytes(), 6)
    st["idx"][klic] = (out.tell(), len(data))
    out.write(data)

def precti(out, off, n):
    out.seek(off); b = gzip.decompress(out.read(n))
    pocet, w = struct.unpack_from("<HB", b); pocet = pocet or 65536
    u = np.frombuffer(b, "<u4", pocet, 4)
    return u[np.frombuffer(b, "<u1" if w == 1 else "<u2", offset=4 + 4 * pocet)].reshape(GRID, GRID)

def uloz_stav(st):
    with open(STATE + ".new", "wb") as f:
        pickle.dump(st, f, protocol=4)
    os.replace(STATE + ".new", STATE)

def main():
    t0 = time.time()
    print("1/3: GLiM"); prevod_glim()
    if os.path.exists(STATE):
        with open(STATE, "rb") as f:
            st = pickle.load(f)
    else:
        st = {"gk": {}, "glim": [{}], "mk": {}, "macro": [{}],
              "pary": {0: 0}, "combo": [(0, 0)], "idx": {}, "hotovo": set(), "size": 0}

    os.makedirs(DOPLNEK, exist_ok=True)
    bloky = [(34, 21), (51, 33)] if TEST else [(x, y) for y in range(64) for x in range(64)]
    celkem = len(bloky)
    zacatek = len(st["hotovo"])
    print(f"2/3: {celkem} bloků, hotovo z minula {zacatek}")
    glim_ds = ogr.Open(GPKG); glim = glim_ds.GetLayerByName("glim")
    mode = "r+b" if os.path.exists(TMP_BIN) and st["size"] else "w+b"
    t1 = ulozeno = time.time()
    with open(TMP_BIN, mode) as out:
        out.seek(st["size"]); out.truncate()
        for blok in bloky:
            if blok in st["hotovo"]:
                continue
            bx, by = blok
            velky = glim_blok(glim, bx, by, st)
            if velky is not None and velky.any():
                maly, cache = np.zeros((BLOCK * GRID,) * 2, np.uint32), {}
                for j in range(BLOCK):
                    for i in range(BLOCK):
                        r, c = j * GRID, i * GRID
                        g = velky[r:r + GRID, c:c + GRID]
                        if not g.any():
                            continue
                        x, y = bx * BLOCK + i, by * BLOCK + j
                        m = nacti_macro(x, y, st, cache, g > 0)
                        u, inv = np.unique((m.astype(np.uint64) << np.uint64(16)) | g, return_inverse=True)
                        cids = np.empty(len(u), np.uint32)
                        for n, p in enumerate(u.tolist()):
                            cid = st["pary"].get(p)
                            if cid is None:
                                cid = st["pary"][p] = len(st["combo"])
                                st["combo"].append((p >> 16, p & 0xFFFF))
                            cids[n] = cid
                        arr = cids[inv].reshape(GRID, GRID)
                        maly[r:r + GRID, c:c + GRID] = arr
                        zapis(out, st, (Z, x, y), arr)
                zapis(out, st, (6, bx, by), maly[2::4, 2::4])
                del maly
            st["hotovo"].add(blok); st["size"] = out.tell()
            hotove = len(st["hotovo"])
            if time.time() - ulozeno > 60 or hotove == celkem:
                out.flush(); os.fsync(out.fileno()); uloz_stav(st); ulozeno = time.time()
            zbyva = (time.time() - t1) / (hotove - zacatek) * (celkem - hotove)
            print(f"\r  {100 * hotove / celkem:5.1f} % | blok {hotove}/{celkem} | "
                  f"BIN {st['size'] / 1048576:.1f} MB | zbývá asi {zbyva / 60:.0f} min  ", end="", flush=True)
        print("\n  přehledová úroveň Z4")
        out.seek(st["size"]); out.truncate()
        for k in [k for k in st["idx"] if k[0] == 4]:
            del st["idx"][k]
        for y in range(16):
            for x in range(16):
                maly = np.zeros((BLOCK * GRID,) * 2, np.uint32)
                for j in range(4):
                    for i in range(4):
                        e = st["idx"].get((6, x * 4 + i, y * 4 + j))
                        if e:
                            maly[j * GRID:(j + 1) * GRID, i * GRID:(i + 1) * GRID] = precti(out, *e)
                out.seek(0, 2)
                zapis(out, st, (4, x, y), maly[2::4, 2::4])

    print("3/3: slovníky a tabulka kombinací")
    keys = sorted(MACRO + GLIM)
    vals = {k: [None] for k in keys}; ids = {k: {} for k in keys}
    radky = []
    for mid, gid in st["combo"]:
        a = {**st["glim"][gid], **st["macro"][mid]}
        for k in keys:
            v = a.get(k)
            if v is not None and v not in ids[k]:
                ids[k][v] = len(vals[k]); vals[k].append(v)
            radky.append(0 if v is None else ids[k][v])
    u32 = max(len(v) for v in vals.values()) > 65535
    with gzip.open("svet2_kombinace.bin.gz", "wb", 9) as f:
        f.write(np.array(radky, "<u4" if u32 else "<u2").tobytes())
    with gzip.open("svet2_meta.json.gz", "wt", 9, encoding="utf-8") as f:
        json.dump({"keys": keys, "values": vals, "u32": u32, "z": Z, "grid_size": GRID},
                  f, ensure_ascii=False, separators=(",", ":"))
    zakl = {4: 0, 6: 256, 8: 256 + 4096}
    index = np.zeros((256 + 4096 + 65536, 2), "<u4")
    for (z, x, y), e in st["idx"].items():
        index[zakl[z] + x * 2 ** z + y] = e
    index.tofile("svet2_index.bin")
    os.replace(TMP_BIN, "svet2_dlazdice.bin")
    os.remove(STATE)
    print(f"HOTOVO za {(time.time() - t0) / 60:.1f} min, {len(st['idx'])} dlaždic, "
          f"{len(st['macro']) - 1} jednotek Macrostratu, "
          f"BIN {os.path.getsize('svet2_dlazdice.bin') / 1048576:.1f} MB")

if __name__ == "__main__":
    main()
