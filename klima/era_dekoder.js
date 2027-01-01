// ERA.bod(lat, lon) -> { rokOd, temp[], vapr[], srad[], vitr[] } po měsících; null = moře.
const ERA = (() => {
  let reg = null; const mezi = new Map();
  const registr = () => reg || (reg = fetch('era.json').then(r => r.json()));
  function bajty(q) {
    if (!mezi.has(q)) mezi.set(q, fetch('get_era.php?' + q).then(async r => {
      if (r.status === 204) return null;
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return new Uint8Array(await r.arrayBuffer());
    }).catch(e => { mezi.delete(q); throw e; }));
    return mezi.get(q);
  }
  const poradi = new Map();
  function uhlopricky(n) {
    if (!poradi.has(n)) { const o = []; for (let d = 1 - n; d < n; d++) for (let i = Math.max(0, d); i < Math.min(n, n + d); i++) o.push(i * n + i - d); poradi.set(n, o); }
    return poradi.get(n);
  }
  // zkomprimované odchylky: příznak (1 rozdíl měsíců, 2 úhlopříčné úseky, 4 půlbajty), počet hodnot, počet výjimek
  function rozbal(a, p, n) {
    const v = new DataView(a.buffer, a.byteOffset + p, 9), flag = v.getUint8(0), N = v.getUint32(1, true), E = v.getUint32(5, true);
    p += 9;
    const L = flag & 4 ? Math.ceil(N / 2) : N, mimo = p + L, delky = mimo + E;
    let e = 0;
    const x = new Int8Array(N);
    for (let i = 0; i < N; i++) {
      if (!(flag & 4)) { x[i] = a[p + i]; continue; }
      const h = i % 2 ? a[p + (i >> 1)] & 15 : a[p + (i >> 1)] >> 4;
      x[i] = h === 15 ? a[mimo + e++] : h - 7;
    }
    let q = x;
    if (flag & 2) {
      q = new Int8Array(12 * n * n);
      const o = uhlopricky(n);
      for (let i = 0, c = 0; i < N; i++) for (let j = 0; j < a[delky + i]; j++, c++) q[c - c % (n * n) + o[c % (n * n)]] = x[i];
    }
    if (flag & 1) for (let i = n * n; i < q.length; i++) q[i] += q[i - n * n];
    return { q, konec: delky + (flag & 2 ? N : 0) };
  }
  async function bod(lat, lon) {
    const R = await registr(), n = R.bunek, T = R.mesicu, krok = 2 * R.tol + 1;
    const x = ((Math.floor(lon + 180) % 360) + 360) % 360, y = Math.floor(90 - lat);
    const a = await bajty(`d=${x},${y}`);
    if (!a) return null;
    const col = Math.min(n - 1, Math.floor((lon + 180 - Math.floor(lon + 180)) * n));
    const row = Math.min(n - 1, Math.floor((90 - lat - y) * n)), jih = n - 1 - row, bunka = row * n + col;
    const maskaB = Math.ceil(n * n / 8);
    if (!(a[12 + (bunka >> 3)] & (128 >> (bunka & 7)))) return null;
    const pocty = new DataView(a.buffer, a.byteOffset, 12);
    let p = 12 + maskaB; const pomery = {};
    ['temp', 'vapr', 'srad'].forEach((q, i) => {
      const S = pocty.getUint32(i * 4, true), cil = col * n + jih;
      let pos = 0, s = 0;
      while (pos + a[p + s] <= cil) pos += a[p + s++];
      const prum = Math.round(a[p + S + s] + (a[p + 2 * S + s] << 24 >> 24) / 4 * (cil - pos));
      let z = p + 3 * S, odch;
      if (R.komp) { const u = rozbal(a, z, n); odch = u.q; p = u.konec; }
      else { odch = new Int8Array(a.buffer, a.byteOffset + z, 12 * n * n); p = z + 12 * n * n; }
      pomery[q] = Array.from({ length: 12 }, (_, m) => prum + odch[m * n * n + col * n + jih] * krok);
    });
    // čtyři okolní body ERA5 (0,25°) a bilineární váhy
    const gy = (90 - lat) * 4, gx = (lon + 180) * 4, r0 = Math.floor(gy), c0 = Math.floor(gx), wy = gy - r0, wx = gx - c0;
    const rohy = await Promise.all([[0, 0, (1 - wy) * (1 - wx)], [0, 1, (1 - wy) * wx], [1, 0, wy * (1 - wx)], [1, 1, wy * wx]].map(async ([dr, dc, w]) => {
      const r = Math.min(600, r0 + dr), c = (((c0 + dc) % 1440) + 1440) % 1440;
      const h = await bajty(`h=${c >> 2},${r >> 2}`), k = (r % 4) * 4 + (c % 4);
      const rady = [0, 1, 2].map(v => {
        const o = new Array(T);
        for (let t = 0; t < T; t++) { const b = h[(v * T + t) * 16 + k]; o[t] = t < 12 ? b : (b + o[t - 12]) & 255; }
        return o;
      });
      return { w, rady, h, k };
    }));
    const out = { rokOd: R.rok_od };
    ['temp', 'vapr', 'srad'].forEach((q, v) => {
      const [s, od] = R.kody[q];
      out[q] = Array.from({ length: T }, (_, t) => {
        const e = rohy.reduce((sum, o) => sum + o.w * (od + s * o.rady[v][t]), 0), k = pomery[q][t % 12];
        return q === 'temp' ? e + (k - 127) * 0.1 : e * k / 100;
      });
    });
    const nej = rohy.reduce((b, o) => (o.w > b.w ? o : b));
    out.vitr = Array.from({ length: T }, (_, t) => {
      const sp = nej.h[3 * T * 16 + t * 16 + nej.k], k = nej.h[4 * T * 16 + t * 16 + nej.k];
      return { rychlost: sp * 0.1, smer: (k >> 3) * 11.25, stalost: (k & 7) / 6 };
    });
    return out;
  }
  return { bod, rozbal };
})();
