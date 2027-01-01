// Dekodér pro get_vzp.php (gzip rozbalí prohlížeč sám).
const VZP = (() => {
  let reg = null;
  const registr = () => reg || (reg = fetch('vzp.json').then(r => {
    if (!r.ok) throw new Error('vzp.json: HTTP ' + r.status);
    return r.json();
  }).catch(e => { reg = null; throw e; }));

  function vratDeltu(a, sirka) {
    for (let i = 0; i < a.length; i++) if (i % sirka) a[i] = (a[i] + a[i - 1]) & 255;
    return a;
  }
  async function bajty(url) {
    const r = await fetch(url);
    if (r.status === 204) return null;
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return new Uint8Array(await r.arrayBuffer());
  }
  // Přehled 1440 x 601. 'vitr' vrací dvě vrstvy za sebou: rychlost a směr se stálostí.
  async function prehled(vrstva, mesic) {
    const a = await bajty(`get_vzp.php?vrstva=${vrstva}&mesic=${mesic}`);
    return vrstva === 'vitr' ? a : vratDeltu(a, 1440);
  }
  // Jeden bod: měsíční normály záření a vlhkosti + řada větru po měsících.
  async function bod(lat, lon) {
    const R = await registr(), a = await bajty(`get_vzp.php?lat=${lat}&lon=${lon}`);
    if (!a) return null;
    const n = R.detail.bunek, T = R.vitr.mesicu, blok = n * n * 12;
    vratDeltu(a.subarray(0, blok * 2), n);
    const zlomek = x => x - Math.floor(x);
    const fy = zlomek(90 - lat), fx = zlomek(lon + 180);
    const r = Math.min(n - 1, Math.floor(fy * n)), c = Math.min(n - 1, Math.floor(fx * n));
    const w = Math.min(3, Math.round(fy * 4)) * 4 + Math.min(3, Math.round(fx * 4));
    const hodnota = (k, krok) => (k === 255 ? null : k * krok);
    return {
      mesice: Array.from({ length: 12 }, (_, m) => {
        const i = m * n * n + r * n + c;
        return { vapr: hodnota(a[i], R.kroky.vapr_kPa), srad: hodnota(a[blok + i], R.kroky.srad_kJ) };
      }),
      rokOd: R.vitr.rok_od,
      vitr: Array.from({ length: T }, (_, t) => {
        const sp = a[blok * 2 + t * 16 + w], k = a[blok * 2 + T * 16 + t * 16 + w];
        return sp === 255 || k === 255 ? null : { rychlost: sp * 0.1, smer: (k >> 3) * 11.25, stalost: (k & 7) / 6 };
      })
    };
  }
  return { prehled, bod };
})();
