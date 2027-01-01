#!/usr/bin/env python3
# Bezztrátová komprese 1km odchylek v hotové era databázi (rozdíl mezi měsíci, úhlopříčné úseky, půlbajty).
# Spustit ve složce s era.*:  python3 komprimuj_era.py   (originály zůstanou jako *.puvodni)
import os, gzip, json, struct
import numpy as np

def poradi(n):
    i, j = np.indices((n, n)); return np.argsort((i - j).ravel(), kind="stable")

def zabal(q, flag):
    """q: int8 (12, n, n). flag: 1 = rozdíl měsíců, 2 = úhlopříčné úseky, 4 = půlbajty."""
    x = q.copy()
    if flag & 1: x[1:] -= q[:-1]
    delky = np.empty(0, np.uint8)
    if flag & 2:
        x = x.reshape(12, -1)[:, poradi(q.shape[1])].ravel()
        z = np.flatnonzero(np.diff(x.astype(np.int16), prepend=999)); d = np.diff(np.append(z, x.size))
        k = (d + 254) // 255; dd = np.full(k.sum(), 255); dd[np.cumsum(k) - 1] = d - (k - 1) * 255
        x = x[np.repeat(z, k)]; delky = dd.astype(np.uint8)          # hodnota se opakuje u dělených úseků
    x = x.ravel(); N, mimo = x.size, np.empty(0, np.int8)
    if flag & 4:
        m = (x < -7) | (x > 7); mimo = x[m]
        h = np.where(m, 15, x.astype(np.int16) + 7).astype(np.uint8)
        if h.size % 2: h = np.append(h, np.uint8(0))
        x = (h[0::2] << 4) | h[1::2]
    return struct.pack("<BII", flag, N, mimo.size) + x.tobytes() + mimo.tobytes() + delky.tobytes()

def rozbal(b, p, n):
    flag, N, E = struct.unpack_from("<BII", b, p); p += 9
    L = (N + 1) // 2 if flag & 4 else N
    x = np.frombuffer(b, np.uint8, L, p); p += L
    mimo = np.frombuffer(b, np.int8, E, p); p += E
    if flag & 4:
        h = np.stack([x >> 4, x & 15], 1).ravel()[:N]
        x = h.astype(np.int16) - 7; x[h == 15] = mimo
    x = x.astype(np.int8)
    if flag & 2:
        d = np.frombuffer(b, np.uint8, N, p); p += N
        y = np.repeat(x, d).reshape(12, n * n); x = np.empty_like(y); x[:, poradi(n)] = y
    x = x.reshape(12, n, n).copy()
    if flag & 1:
        for m in range(1, 12): x[m] += x[m - 1]
    return x, p

def dlazdice(blob, n):
    a = gzip.decompress(blob); S = struct.unpack_from("<3I", a)
    p = 12 + (n * n + 7) // 8; casti = [a[:p]]
    for s in S:
        casti.append(a[p:p + 3 * s]); p += 3 * s
        q = np.frombuffer(a, np.int8, 12 * n * n, p).reshape(12, n, n); p += 12 * n * n
        nej = min((zabal(q, f) for f in range(8)), key=lambda c: len(gzip.compress(c, 6)))
        assert np.array_equal(rozbal(nej, 0, n)[0], q), "kontrola rozbalení selhala"
        casti.append(nej)
    return gzip.compress(b"".join(casti), 9, mtime=0)

def main():
    reg = json.load(open("era.json"))
    if reg.get("komp"): raise SystemExit("Už je zkomprimováno.")
    idx = np.fromfile("era.idx", "<u4").reshape(-1, 2).copy(); n = reg["bunek"]
    pred = os.path.getsize("era.gz.bin"); hotovo = [0, 0]
    with open("era.gz.bin", "rb") as f, open("era.tmp", "wb") as out:
        def cti(off, ln):
            f.seek(int(off)); return f.read(int(ln))
        def zapis(b):
            p = out.tell(); out.write(b); return [p, len(b)]
        for bloky in list(reg["prehled"].values()) + [reg["vitr_normal"]]:
            for k, e in enumerate(bloky): bloky[k] = zapis(cti(*e))
        for i in np.nonzero(idx[:, 1])[0]:
            b = cti(*idx[i])
            if i < 54000:
                nb = dlazdice(b, n); hotovo[0] += len(b); hotovo[1] += len(nb); b = nb
            idx[i] = zapis(b)
            if i % 50 == 0: print(f"\r{100 * i / len(idx):5.1f} %", end="", flush=True)
    for s in ("era.gz.bin", "era.idx", "era.json"): os.replace(s, s + ".puvodni")
    os.replace("era.tmp", "era.gz.bin"); idx.tofile("era.idx")
    reg["komp"] = 1; json.dump(reg, open("era.json", "w"), separators=(",", ":"))
    print(f"\r1km část: {hotovo[0] / 1e6:.0f} -> {hotovo[1] / 1e6:.0f} MB; celá databáze: {pred / 1e6:.0f} -> {os.path.getsize('era.gz.bin') / 1e6:.0f} MB")

if __name__ == "__main__":
    main()
