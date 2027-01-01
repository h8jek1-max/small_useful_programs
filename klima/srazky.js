// Data srážek ERA5: zoom <8 přehled 80 km, 8–9 body 0,25°, od 10 detail 1 km.
(() => {
const n = 120, N = n * n, pam = new Map();
let reg;
const bajty = q => {
    if (!pam.has(q)) pam.set(q, fetch('get_srazky.php?' + q).then(async r => {
        if (r.status === 204) return null;
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return new Uint8Array(await r.arrayBuffer());
    }).catch(e => { pam.delete(q); throw e; }));
    return pam.get(q);
};
const rint = v => { const f = Math.floor(v), d = v - f; return d > 0.5 || (d === 0.5 && f % 2) ? f + 1 : f; };
const poradi = [];
for (let k = 1 - n; k < n; k++) for (let i = Math.max(0, k); i <= Math.min(n - 1, n - 1 + k); i++) poradi.push(i * n + i - k);
function rozbal(a) {                       // -> { maska, zaklad[sloupec*n + řádek od jihu], q }
    const dv = new DataView(a.buffer, a.byteOffset), S = dv.getUint32(0, true);
    let p = 4;
    const vezmi = l => a.subarray(p, p += l);
    const maska = vezmi(N / 8), d = vezmi(S), st = vezmi(S), sk = new Int8Array(vezmi(S).slice().buffer);
    const zaklad = new Int16Array(N);
    for (let s = 0, i = 0; s < S; s++) for (let j = 0; j < d[s]; j++) zaklad[i++] = rint(st[s] + j * sk[s] / 4);
    const flag = a[p], M = dv.getUint32(p + 1, true), E = dv.getUint32(p + 5, true);
    p += 9;
    const u = vezmi(flag & 4 ? (M + 1) >> 1 : M), mimo = new Int8Array(vezmi(E).slice().buffer), delky = flag & 2 ? vezmi(M) : null;
    let x = new Int8Array(M);
    if (flag & 4) for (let i = 0, e = 0; i < M; i++) { const h = i & 1 ? u[i >> 1] & 15 : u[i >> 1] >> 4; x[i] = h === 15 ? mimo[e++] : h - 7; }
    else x.set(u);
    if (delky) {
        const y = new Int8Array(12 * N);
        for (let i = 0, o = 0; i < M; o += delky[i++]) y.fill(x[i], o, o + delky[i]);
        x = new Int8Array(12 * N);
        for (let m = 0; m < 12; m++) for (let i = 0; i < N; i++) x[m * N + poradi[i]] = y[m * N + i];
    }
    if (flag & 1) for (let i = N; i < 12 * N; i++) x[i] += x[i - N];
    return { maska, zaklad, q: x };
}
window.SRZ_rozbal = rozbal;
if (typeof document === 'undefined') return;
const mm = k => (k / 5) ** 2;
const det = new Map();
const detail = async (x, y) => {
    const k = x + ',' + y;
    if (!det.has(k)) { const a = await bajty('d=' + k); det.set(k, a && rozbal(a)); if (det.size > 60) det.delete(det.keys().next().value); }
    return det.get(k);
};
// průměrný měsíční úhrn v mm, kombinace podle přiblížení
async function hodnota(lat, lon, z, casy) {
    lon = ((lon + 540) % 360) - 180;
    const prumer = f => casy.reduce((s, [t, , w]) => s + f(t) * w, 0) / casy.reduce((s, c) => s + c[2], 0);
    const hruby = async () => {
        const r = Math.round((90 - lat) / 0.75), c = Math.round((lon + 180) / 0.75) % 480;
        if (r < 0 || r > 200) return null;
        const a = await Promise.all(casy.map(([t]) => bajty('t=' + t)));
        return prumer(t => mm(a[casy.findIndex(q => q[0] === t)][r * 480 + c]));
    };
    if (z < 8 || lat < -60) return hruby();
    const bod = async (r, c) => {
        c = (c + 1440) % 1440; r = Math.min(600, r);
        const b = await bajty(`h=${c >> 2},${r >> 2}`);
        return b && prumer(t => mm(b[t * 16 + (r % 4) * 4 + c % 4]));
    };
    const fr = (90 - lat) * 4, fc = (lon + 180) * 4;
    if (z < 10) { const v = await bod(Math.round(fr), Math.round(fc)); return v ?? hruby(); }
    const y = Math.floor(90 - lat), x = Math.floor(lon + 180) % 360, d = y >= 0 && y < 150 && await detail(x, y);
    if (!d) return hruby();
    const ry = Math.min(n - 1, Math.floor((90 - lat - y) * n)), cx = Math.min(n - 1, Math.floor((lon + 180) % 1 * n)), i = ry * n + cx;
    if (!(d.maska[i >> 3] & (128 >> (i & 7)))) return hruby();
    const r0 = Math.floor(fr), c0 = Math.floor(fc), wy = fr - r0, wx = fc - c0;
    const [a, b, c, e] = await Promise.all([bod(r0, c0), bod(r0, c0 + 1), bod(r0 + 1, c0), bod(r0 + 1, c0 + 1)]);
    if (a === null || b === null || c === null || e === null) return hruby();
    const E = (a * (1 - wx) + b * wx) * (1 - wy) + (c * (1 - wx) + e * wx) * wy;
    const j = cx * n + n - 1 - ry, pomer = prumer2(d, j, casy);
    return Math.max(0, (E + 1) * pomer / 100 - 1);
}
const prumer2 = (d, j, casy) => casy.reduce((s, [, m, w]) => s + (d.zaklad[j] + 9 * d.q[m * N + j]) * w, 0) / casy.reduce((s, c) => s + c[2], 0);
const nactiReg = () => reg || (reg = fetch('srz.json').then(r => r.json()));
const vyber = (R, rok, v) => v.map((w, m) => [(rok - R.rok_od) * 12 + m, m, w]).filter(c => c[2] && c[0] >= 0 && c[0] < R.mesicu);
window.SRZ = {
    async hodnota(lat, lon, z, rok, v) { const c = vyber(await nactiReg(), rok, v); return c.length ? hodnota(lat, lon, z, c) : null; },
    async mapa(rok, v) {                                  // přehled 80 km
        const c = vyber(await nactiReg(), rok, v); if (!c.length) return null;
        const a = await Promise.all(c.map(([t]) => bajty('t=' + t))), W = c.reduce((s, q) => s + q[2], 0);
        return (lat, lon) => { const i = Math.min(200, Math.round((90 - lat) / 0.75)) * 480 + Math.round((lon + 180) / 0.75) % 480; return c.reduce((s, q, n) => s + mm(a[n][i]) * q[2], 0) / W; };
    },
    async bod(lat, lon) {                                 // celá řada po měsících v 1 km
        const R = await nactiReg();
        const rada = await Promise.all(Array.from({ length: R.mesicu }, (_, t) => hodnota(lat, lon, 10, [[t, t % 12, 1]])));
        return { rokOd: R.rok_od, rada: rada.map(v => v ?? NaN) };
    }
};
})();
