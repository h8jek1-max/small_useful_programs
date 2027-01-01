# Agroclimatic indicators and climatic agricultural potential

A web application (Leaflet map, chart, table export) built on a database of Copernicus (C3S) agroclimatic indicators in
10-day steps for the years 2011–2099, plus a simple estimate of "climatic agricultural potential" based on a table of crop species.
Global land (60° S to 90° N), 0.5° × 0.5° grid, 67,420 cells, finished database about 180 MB.

The database is based on the agro-climatic indicators Copernicus (C3S) [cds.climate.copernicus.eu](https://cds.climate.copernicus.eu/datasets/sis-agroclimatic-indicators?tab=overview) experiment RCP6.0 (According to the methodology of the Intergovernmental Panel on Climate Change (IPCC) it is an older medium-high scenario, in which greenhouse gas emissions peak around 2080 and subsequently decrease. The overall radiation effect will thus be stabilized after 2100 to the limit of 6.0 W/m2.) in a grid of 720 × 360 points with a step of 0.5°, in a time step of ten days for 2011 to 2099. It contains 67 420 cells of land.

Created with the help of AI Claude version for free.

> The potential is an indicative estimate based on climatic limits of species. It does not include evapotranspiration, soil, pests
> or management and must not be used as a yield forecast.

## Repository contents

| file | purpose |
|---|---|
| `odhad_indikatoru.py`, `odhad_vq2.py` | netCDF reading and shared functions (value warping, codebooks, annual-total distribution) |
| `odhad_vq3.py` | **optional** estimate of accuracy and size of storage variants (documents why the database is stored the way it is) |
| `stavba_db.py` | **main database build**, batched and resumable (netCDF → `databaze/`) |
| `balit_dlazdice.py` | repacks into 30 × 30 cell tiles, three parts per tile → `databaze/web/` |
| `tnn_entropie.py` | **optional** measurement of whether the decadal TNn could be stored more compactly |
| `klima_agro.html` | the page (map, chart, table, settings bubbles) |
| `klima_dekoder.js`, `klima_agro.js` | in-browser tile decoding and calculations (parameters, statistics, potential); no libraries |
| `get_klima_post.php` | server only sends packed tile parts according to an index (it decodes nothing) |
| `test_dekoder.js` | **optional** test of the JS decoder against Python (needs Node.js) |

## Requirements

- Python 3 with `numpy` and `netCDF4` (`pip install numpy netCDF4`)
- about 4.5 GB free disk space during the build (temporary store `tmp_*`, can be deleted afterwards)
- a server with PHP to run (any web server that can run the PHP script `get_klima_post.php`)
- Node.js is not required, only for the optional test

## Input data

1. **Copernicus (C3S) agroclimatic indicators**, netCDF, 720 × 360 grid with 0.5° spacing, 10-day time step
   (3 files per indicator: 2011–2040, 2041–2070, 2071–2099): `FD`, `TR`, `RR1`, `R20mm`, `SU` (thresholds 20, 25, 30, 35 °C),
   `TG`, `TN`, `TX`, `TNn`, `TXx`, `SDII`. Scenario and model: *(fill in according to the downloaded dataset)*.
   File paths and variable names are set in `odhad_indikatoru.py`.

## Reproduction steps

Order and approximate times (low-end computer, whole world):

```text
1. python stavba_db.py                          # build, resumes after interruption
       phase A  netCDF -> temporary store         ~12 min
       phase B  codebook training                 ~6 min
       phase C  batched encoding                  ~5 h 20 min
       phase D  writes meta.json, bunky.bin etc.
2. python stavba_db.py --overit                 # check from the finished files (~20 s)
3. python balit_dlazdice.py                     # tiles and index                           ~1-2 min
5. python priprav_druhy.py sloucena_ecocrop.csv # -> druhy_klima.json
```

Useful `stavba_db.py` switches: `--max-minut 60` (stops after an hour and continues next time), `--davka 1` (less memory),
`--krok 0.5 --strop 10` (decadal TNn: step in °C and the ceiling above which TNn is not stored exactly), `--sdii-prah 50`
(precipitation intensity from this value is stored exactly), `--smazat-temp` (deletes the temporary store), `--znovu` (start from scratch),
`--znovu-kodovani` (repeat phase C only).

### What the build produces

`databaze/web/` holds what the server needs:

- `celysvet_klima.gz.bin`: tiles; each has three parts (`rocni` ≈ 32 MB in total, `model` ≈ 56 MB, `tnn` ≈ 89 MB)
- `registrace_klima.json`: index (part offsets), land mask, decoder parameters
- `kody_klima.bin`: codebooks (about 1.9 MB, downloaded once)

The page downloads only the parts needed for the chosen view (e.g. a map of exact annual values needs only the `rocni` part).

### Deployment

Put into one server folder: `klima_agro.html`, Leaflet (`leaflet.min.js`, `leaflet.min.css`), `klima_dekoder.js`, `klima_agro.js`,
`druhy_klima.json`, `registrace_klima.json`, `celysvet_klima.gz.bin`, `kody_klima.bin`, `get_klima_post.php`.

## How the data are stored (briefly)

For better compression, values are "warped" by a piecewise linear mapping. For every cell the typical annual course in decades is stored
(a two-stage codebook), for every month and year a number from a codebook of deviations (9 bits) and the monthly spread. Stored exactly:
annual totals of day counts, annual mean temperature (0.5 °C step), annual maximum temperature, and the dates of the last spring and
first autumn frost. Decadal TNn is stored as a residual against the estimate from the codes (zigzag, 0.5 °C step up to +10 °C). SDII
from 50 mm/day is stored exactly as exceptions. On decoding, annual totals are distributed back into decades.

## Accuracy (check on 50 cells from around the world)

| indicator | RMSE | P95 of error |
|---|---|---|
| temperatures TG, TN, TX | 1.2 to 1.6 °C | 2.5 to 3.4 °C |
| TNn (up to +10 °C) | 1.15 °C | 2.7 °C |
| decadal TXx | 2.8 °C | 5.8 °C |
| day counts per decade (FD, TR, SU, RR1, R20mm) | 0.4 to 1.5 days | 1 to 4 days |
| SDII | 3.1 mm/day | 5.8 mm/day |

Annual totals of day counts, annual TG, annual TXx and frost dates are exact. The data contain an exact SDII ceiling of 400 mm/day
(9,131 decades), which probably comes from the source.

## Limitations

- Values per decade (except TNn up to +10 °C) are estimates from the codes and are marked ≈ in the application.
- Total precipitation is not in the database; the application estimates it as number of wet days × intensity (SDII).
- Crop potential: see the warning above. A species' weight is kcal per 100 g, species without calories are not counted.
- `celysvet_klima.gz.bin` is about 180 MB, above GitHub's 100 MB per-file limit. Use Git LFS or attach it to a release (Releases)
  and keep only the scripts in the repository.

 The species table is a compilation made with AI search Google assistance and has not been expertly reviewed.


czech: 

# Agroklimatické ukazatele a klimatický zemědělský potenciál

Webová aplikace (Leaflet mapa, graf, výpis) nad databází agroklimatických indikátorů Copernicus (C3S) v dekádách
pro roky 2011 až 2099 a jednoduchý odhad „klimatického zemědělského potenciálu“ podle tabulky druhů plodin.
Celý svět (pevnina mezi 60° j. š. a 90° s. š.), mřížka 0,5° × 0,5°, 67 420 buněk, hotová databáze má asi 180 MB.

Databáze vychází z agroklimatických indikátorů Copernicus (C3S) [cds.climate.copernicus.eu](https://cds.climate.copernicus.eu/datasets/sis-agroclimatic-indicators?tab=overview) experiment RCP6.0 (Podle metodiky Mezivládního panelu pro změnu klimatu (IPCC) jde o starší středně vysoký scénář, ve kterém emise skleníkových plynů vrcholí kolem roku 2080 a následně klesají. Celkové radiační působení se tak po roce 2100 ustálí na hranici 6,0 W/m².) v mřížce 720 × 360 bodů s krokem 0,5°, v časovém kroku po deseti dnech pro roky 2011 až 2099. Obsahuje 67 420 buněk pevniny. 

Vytvořeno s pomocí AI Claude verzí zdarma.

> Potenciál je orientační odhad podle klimatických mezí druhů. Nezahrnuje například evapotranspiraci, půdu, škůdce ani
> hospodaření a nemá se brát jako předpověď úrody.

## Co v repozitáři je

| soubor | k čemu slouží |
|---|---|
| `odhad_indikatoru.py`, `odhad_vq2.py` | čtení netCDF dat a sdílené funkce (pokřivení hodnot, kódové knihy, rozdělení ročních součtů) |
| `odhad_vq3.py` | **volitelný** odhad přesnosti a velikosti variant ukládání (v repozitáři dokumentuje, proč je databáze ukládána tak, jak je) |
| `stavba_db.py` | **hlavní stavba databáze** po dávkách s pokračováním (netCDF → složka `databaze/`) |
| `balit_dlazdice.py` | přebalení do dlaždic 30 × 30 buněk, tři části na dlaždici → `databaze/web/` |
| `tnn_entropie.py` | **volitelné** měření, zda by šlo TNn po dekádách uložit úsporněji |
| `klima_agro.html` | stránka (mapa, graf, výpis, bubliny nastavení) |
| `klima_dekoder.js`, `klima_agro.js` | dekódování dlaždic v prohlížeči a výpočty (parametry, statistiky, potenciál); bez knihoven |
| `get_klima_post.php` | server posílá jen zabalené části dlaždic podle rejstříku (nic nedekóduje) |
| `test_dekoder.js` | **volitelný** test JS dekodéru proti Pythonu (potřebuje Node.js) |

## Požadavky

- Python 3 s balíčky `numpy` a `netCDF4` (`pip install numpy netCDF4`)
- na disku asi 4,5 GB volného místa při stavbě (dočasné úložiště `tmp_*`, po stavbě jde smazat)
- server s PHP pro provoz (jinak stačí soubory servírovat přes jakýkoli webový server, který umí PHP skript `get_klima_post.php`)
- Node.js není potřeba, jen pro volitelný test

## Vstupní data

1. **Agroklimatické indikátory Copernicus (C3S)**, netCDF, v mřížce 720 × 360 s krokem 0,5°, v časovém kroku 10 dnů
   (3 soubory na indikátor: 2011 až 2040, 2041 až 2070, 2071 až 2099): `FD`, `TR`, `RR1`, `R20mm`, `SU` (prahy 20, 25, 30, 35 °C),
   `TG`, `TN`, `TX`, `TNn`, `TXx`, `SDII`.
   Cesty k souborům a názvy proměnných se nastavují v `odhad_indikatoru.py`.
2. **FAO Ecocrop** (teplotní a srážkové meze, délka cyklu): uložené HTML stránky `datasheet_*.html` a `view_*.html`.
3. **Tabulka druhů** `sloucena_tabulka.csv` (USDA zóna, BEDD_C, tolerance sucha, kalorie, délka vegetační doby a další).
   Byla sestavena ručně s pomocí AI vyhledávače, proto hodnoty před použitím ověřte u zdrojů.

## Postup reprodukce

Pořadí kroků a orientační časy (slabý počítač, celý svět):

```text
1. python stavba_db.py                          # stavba, pokračuje po přerušení
       fáze A  netCDF -> dočasné úložiště         ~12 min
       fáze B  výcvik kódových knih               ~6 min
       fáze C  kódování po dávkách                ~5 h 20 min
       fáze D  zápis meta.json, bunky.bin atd.
2. python stavba_db.py --overit                 # kontrola z hotových souborů (~20 s)
3. python balit_dlazdice.py                     # dlaždice a rejstřík                      ~1 až 2 min
```

Užitečné přepínače `stavba_db.py`: `--max-minut 60` (po hodině se zastaví a příště pokračuje), `--davka 1` (méně paměti),
`--krok 0.5 --strop 10` (TNn po dekádách: krok v °C a strop, nad kterým se TNn neukládá přesně), `--sdii-prah 50`
(intenzita srážek od této hodnoty se ukládá přesně), `--smazat-temp` (smaže dočasné úložiště), `--znovu` (začne od nuly),
`--znovu-kodovani` (zopakuje jen fázi C).

### Co stavba vyrobí

`databaze/web/` obsahuje to, co je potřeba na serveru:

- `celysvet_klima.gz.bin`: dlaždice; každá má tři části (`rocni` ≈ 32 MB celkem, `model` ≈ 56 MB, `tnn` ≈ 89 MB)
- `registrace_klima.json`: rejstřík (offsety částí), maska pevniny, parametry dekodéru
- `kody_klima.bin`: kódové knihy (asi 1,9 MB, stahuje se jednou)

Stránka stahuje jen části, které uživatel pro zvolené zobrazení potřebuje (např. mapa přesných ročních hodnot jen část `rocni`).

### Nasazení

Do jedné složky na serveru: `klima_agro.html`, Leaflet (`leaflet.min.js`, `leaflet.min.css`), `klima_dekoder.js`, `klima_agro.js`,
`druhy_klima.json`, `registrace_klima.json`, `celysvet_klima.gz.bin`, `kody_klima.bin`, `get_klima_post.php`.

## Jak jsou data uložena (stručně)

Hodnoty se pro lepší kompresi „pokřiví“ po částech lineárním převodem. Pro každou buňku se uloží typický roční průběh v dekádách
(kódová kniha ve dvou stupních), pro každý měsíc a rok číslo z kódové knihy odchylek (9 bitů) a rozptyl měsíců. Přesně se ukládají
roční součty počtů dní, roční průměrná teplota (krok 0,5 °C), roční nejvyšší teplota a termíny posledního jarního a prvního
podzimního mrazu. TNn po dekádách se ukládá jako zbytek proti odhadu z kódů (zigzag, krok 0,5 °C do +10 °C). SDII od 50 mm/den
se ukládá přesně jako výjimky. Při dekódování se roční součty rozdělují zpět do dekád.

## Přesnost (kontrola na 50 buňkách z celého světa)

| indikátor | RMSE | P95 chyby |
|---|---|---|
| teploty TG, TN, TX | 1,2 až 1,6 °C | 2,5 až 3,4 °C |
| TNn (do +10 °C) | 1,15 °C | 2,7 °C |
| TXx po dekádách | 2,8 °C | 5,8 °C |
| počty dní po dekádách (FD, TR, SU, RR1, R20mm) | 0,4 až 1,5 dne | 1 až 4 dny |
| SDII | 3,1 mm/den | 5,8 mm/den |

Roční součty počtů dní, roční TG, roční TXx a termíny mrazů jsou přesné. V datech je přesný strop SDII 400 mm/den
(9 131 dekád), který pravděpodobně pochází ze zdroje.

## Omezení

- Hodnoty po dekádách (kromě TNn do +10 °C) jsou odhady z kódů, v aplikaci jsou označeny ≈.
- Úhrn srážek není v databázi; aplikace ho odhaduje jako počet deštivých dnů × intenzita (SDII).
- Potenciál plodin: viz upozornění nahoře. Váha druhu je kcal na 100 g, druhy bez kalorií se nezapočítají.
- Soubor `celysvet_klima.gz.bin` má kolem 180 MB, což je nad limitem GitHubu 100 MB na jeden soubor. Použijte Git LFS nebo ho
  přiložte k vydání (Releases) a v repozitáři ponechte jen skripty.

Tabulka druhů je kompilace s AI vyhledávače Google pomocí a neprošla odbornou kontrolou.






2.

# Agroclimatic Indicators – web map and graphs for agroforestry planning

[English](#english) · [Česky](#česky)

---

## English

A Leaflet web application (Czech UI, vanilla JavaScript, PHP backend) that shows agroclimatic projections for 2011–2099 and observed climate for 2011–2025: map layers, point values, graphs with trends and tables.

### Datasets

| Dataset | Used for | Grid | Time | Period |
|---|---|---|---|---|
| [C3S Agroclimatic indicators](https://cds.climate.copernicus.eu/datasets/sis-agroclimatic-indicators) (RCP 6.0) | projections | 0.5° (~55 km) | 10-day periods (dekads) | 2011–2099 |
| [ERA5 monthly means, single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means): `t2m`, `d2m`, `ssrd`, `u10`, `v10`, `si10` | temperature, humidity, radiation, wind | 0.25° (~28 km) | monthly | 2011–2025 |
| [WorldClim 2.1](https://worldclim.org): `tavg`, `vapr`, `srad` | local spatial detail on land | 30″ (~1 km) | 12 monthly normals | 1970–2000 |

### Running it

Web server with PHP. Put these in one folder:

- `klima_agro.html`, `leaflet.min.js`, `leaflet.min.css`
- projections: `get_klima_post.php`, `registrace_klima.json`, `druhy_klima.json` and the data files listed in the registry
- ERA5: `get_era.php`, `era_dekoder.js`, `era.gz.bin`, `era.idx`, `era.json`
- wind normals: `get_vzp.php`, `vzp_dekoder.js`, `vzp.gz.bin`, `vzp.idx`, `vzp.json`

### Database logic

All databases are flat binary files of independent gzip blocks with an offset index. PHP only seeks and sends a block with `Content-Encoding: gzip`; decoding happens in the browser.

**Projections** (`stavba_db.py` → `balit_dlazdice.py`)
- Land cells only, grouped into square tiles, each split into three parts: exact yearly values, the model, and minimum temperature residuals.
- Vector quantisation: a per-cell base plus an index of a monthly anomaly pattern from a codebook.
- Yearly day counts are kept exactly, extreme daily precipitation intensity (SDII) is stored as exceptions, lag filters are applied before gzip.

**ERA5 refined to 1 km** (`era.*`)
- Coarse series: 1° blocks of 4×4 ERA5 points, one byte per month for temperature (0.5 °C from −75), vapour pressure (0.015 kPa), radiation (150 kJ/m²/day), wind speed (0.1 m/s) and wind direction. The first three are stored as differences from the same month a year earlier.
- 1 km detail (land only): the WorldClim value relative to its smoothed 0.25° mean, as a ratio in % (vapour pressure, radiation) or a difference in 0.1 °C (temperature).
- The browser computes `ERA5 (bilinear) × ratio` or `ERA5 + difference`. This assumes the 1970–2000 local pattern still holds.
- Map overview: monthly blocks at 0.75° (~80 km), including the ocean.

**Wind byte:** `direction = (b >> 3) × 11.25°` (where it blows from), `stability = (b & 7) / 6`. The prevailing wind is the 30° sector with the largest sum of speed × stability over the selected months.

### Compression of the 1 km detail

1. **Annual mean as line segments.** Along each column, south to north: length, start value, slope (one byte each), within ±4 code units.
2. **Monthly residuals** rounded to multiples of 9, so the error never exceeds 4 code units (4 % of the ratio, or 0.4 °C).
3. **Lossless layers** (`komprimuj_era.py`), chosen per block: difference between months, run-length along diagonals, half-bytes with exceptions.
4. gzip.

Also tested and not used: vertical, horizontal and diagonal differences, dictionaries of value or segment combinations (96 % of combinations were unique), one shared segmentation for all series, and repeated run-length passes. For plain rounding plus lossless layers, a test sample gave 0.144 → 0.126 GB; for segments plus residuals 0.148 → 0.132 GB.

### How the line-segment idea works
Each 1° tile has 120 × 120 cells. In every column, going from the southern edge northwards, a run of values is replaced by one straight line (length, start, slope) as long as every cell stays within ±4 code units. Only the cell where a line starts is stored; the browser fills in the rest. A line is a greedy fit, so a column costs as many triples as it has breaks.

This is not claimed to be new: it is piecewise linear approximation with an error bound (for example the swing filter, Elmeleegy et al. 2009), combined with quantised residuals in the spirit of error-bounded compressors such as LERC or SZ. The part specific to this project is the combination: one segmentation of the annual mean shared by 12 months, plus residuals in steps that keep the error bound.

### Test results (1 km, bound 4 %, size in GB; in brackets the share of cases where the step helped)
A = rounded values (mean + residuals), B = line coefficients for the mean + rounded residuals.

| Step (each adds to the previous) | A | B |
|---|---|---|
| base | 0.144 | 0.148 |
| + vertical difference | 0.143 (2 %) | 0.148 (1 %) |
| + horizontal difference | 0.143 (2 %) | 0.147 (1 %) |
| + diagonal difference, left | 0.143 (0 %) | 0.147 (0 %) |
| + diagonal difference, right | 0.143 (0 %) | 0.147 (0 %) |
| + difference between months | 0.139 (9 %) | 0.146 (8 %) |
| + diagonal runs | 0.131 (69 %) | 0.140 (72 %) |
| + vertical runs | 0.130 (46 %) | 0.136 (40 %) |
| + runs again | 0.130 (8 %) | 0.136 (16 %) |
| + coefficients of coefficients | 0.130 (1 %) | 0.136 (1 %) |
| + half-bytes | 0.126 (25 %) | 0.132 (47 %) |

A is about 5 % smaller than B in this test (0.126 vs 0.132 GB). The published builders use variant B (line segments), with the lossless steps that helped most.

In an earlier test of the 1 km ratios, steps of 1, 2 and 4 % gave 1.05, 0.74 and 0.58 GB, and a dictionary of 4096 combinations gave 0.25 GB but with errors up to 141 units, so it was rejected.

### ERA5 precipitation (`srz.*`)
`srazky_era.py` builds a separate database from ERA5 `tp` and WorldClim `prec`, with the same segments and lossless layers. Monthly totals are coded as `5·√mm`; the 1 km ratio is `(WorldClim+1)/(smoothed+1)` in %. The browser computes `(ERA5+1) × ratio − 1`. Server files: `get_srazky.php`, `srazky.js`, `srz.gz.bin`, `srz.idx`, `srz.json`. Size and accuracy on real data have not been recorded here yet.

Map resolution: precipitation 80 km up to zoom 7, 0.25° at zoom 8–9, 1 km from zoom 10 (fine levels only when just ERA5 parameters are selected); wind 0.25° from zoom 9. The point popup always uses the finest data.
### Python scripts

Requirements: `numpy`, `netCDF4`, `rasterio`. Input files go to `databaze/`.

**Build order for the ERA5 and wind databases**

| Step | Script | Purpose |
|---|---|---|
| 1 | `slucovac_vzp.py [--faktor 5]` | wind + WorldClim normals → `vzp.*` |
| 2 | `slucovac_era.py` | ERA5 + 1 km refinement → `era.*` (imports `slucovac_vzp.py`) |
| 3 | `zmensi_era.py` | drops coarse blocks over open ocean |
| 4 | `prehled80.py` | map overviews 0.5° → 0.75° |
| 5 | `pridej_vitr.py` | adds monthly wind overviews by year |
| 6 | `komprimuj_era.py` | lossless recompression |

`--odhad` on the two builders estimates size and run time. Builders resume after interruption. Back up `era.*` before steps 3–5.

**Projection database:** `odhad_indikatoru.py`, `odhad_vq2.py`, `odhad_vq3.py` (size and error estimates), `stavba_db.py` (build), `balit_dlazdice.py` (web tiles), `tnn_entropie.py` (entropy check).

**Experiments** (write no database): `odhad_vzp.py`, `komprese_test.py`, `koef_test.py`, `koef_slovnik.py`, `koef_kombinace.py`, `vrstvy_test.py`.

### Limitations

- ERA5 and wind are monthly means: no gusts, storms or single hot days.
- Wind stays at 0.25°; terrain effects are not modelled.
- Values over the ocean come from the coarse overview.
- Projections and ERA5 are different sources; do not join them without bias correction.

### Attribution

Contains modified Copernicus Climate Change Service information (2026). Neither the European Commission nor ECMWF is responsible for its use. WorldClim 2.1: Fick, S.E. & Hijmans, R.J. (2017), *International Journal of Climatology* 37. Check the WorldClim terms before redistributing derived data: https://worldclim.org/about.html. Map: Leaflet, © OpenStreetMap contributors.

---







## Česky

Webová aplikace v Leafletu (české rozhraní, čistý JavaScript, PHP), která ukazuje agroklimatické projekce 2011–2099 a skutečné klima 2011–2025: mapové vrstvy, hodnoty v bodě, grafy s trendy a výpisy.

### Datové sady

| Dataset | K čemu | Mřížka | Krok | Období |
|---|---|---|---|---|
| [C3S Agroclimatic indicators](https://cds.climate.copernicus.eu/datasets/sis-agroclimatic-indicators) (RCP 6.0) | projekce | 0,5° (~55 km) | dekády | 2011–2099 |
| [ERA5 měsíční průměry](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means): `t2m`, `d2m`, `ssrd`, `u10`, `v10`, `si10` | teplota, vlhkost, záření, vítr | 0,25° (~28 km) | měsíc | 2011–2025 |
| [WorldClim 2.1](https://worldclim.org): `tavg`, `vapr`, `srad` | místní detail na pevnině | 30″ (~1 km) | 12 měsíčních normálů | 1970–2000 |

### Spuštění

Webový server s PHP. Do jedné složky patří:

- `klima_agro.html`, `leaflet.min.js`, `leaflet.min.css`
- projekce: `get_klima_post.php`, `registrace_klima.json`, `druhy_klima.json` a datové soubory uvedené v rejstříku
- ERA5: `get_era.php`, `era_dekoder.js`, `era.gz.bin`, `era.idx`, `era.json`
- normály větru: `get_vzp.php`, `vzp_dekoder.js`, `vzp.gz.bin`, `vzp.idx`, `vzp.json`

### Vnitřní logika databází

Všechny databáze jsou binární soubory z nezávislých gzip bloků s indexem offsetů. PHP jen najde blok a pošle ho s `Content-Encoding: gzip`, dekóduje prohlížeč.

**Projekce** (`stavba_db.py` → `balit_dlazdice.py`)
- Jen buňky pevniny ve čtvercových dlaždicích, každá má tři části: přesné roční hodnoty, model a zbytky minimální teploty.
- Vektorová kvantizace: základ buňky a index vzoru měsíční odchylky z kódové knihy.
- Roční počty dní zůstávají přesné, vysoké denní intenzity srážek (SDII) se ukládají jako výjimky, před gzipem se používají lag filtry.

**ERA5 zjemněná na 1 km** (`era.*`)
- Hrubé řady: bloky 1° po 4×4 bodech ERA5, na měsíc jeden bajt pro teplotu (0,5 °C od −75), tlak vodní páry (0,015 kPa), záření (150 kJ/m²/den), rychlost a směr větru. První tři se ukládají jako rozdíl od téhož měsíce o rok dříve.
- 1km detail (jen pevnina): hodnota WorldClimu vůči svému vyhlazenému průměru 0,25°, jako poměr v % (tlak páry, záření) nebo rozdíl po 0,1 °C (teplota).
- Prohlížeč počítá `ERA5 (bilineárně) × poměr` nebo `ERA5 + rozdíl`. Předpokládá, že místní rozložení z let 1970–2000 stále platí.
- Přehled pro mapu: měsíční bloky 0,75° (~80 km) včetně oceánu.

**Bajt větru:** `směr = (b >> 3) × 11,25°` (odkud fouká), `stálost = (b & 7) / 6`. Převládající vítr je sektor 30° s největším součtem rychlost × stálost za vybrané měsíce.

### Komprese 1km detailu

1. **Roční průměr jako přímkové úseky.** Po sloupcích od jihu k severu: délka, počáteční hodnota, sklon (po jednom bajtu), v mezi ±4 kódové jednotky.
2. **Měsíční odchylky** zaokrouhlené na násobky 9, takže chyba nepřekročí 4 jednotky (4 % poměru, resp. 0,4 °C).
3. **Bezztrátové vrstvy** (`komprimuj_era.py`), vybírané pro každý blok: rozdíl mezi měsíci, úseky po úhlopříčkách, půlbajty s výjimkami.
4. gzip.

Vyzkoušeno a nepoužito: rozdíly svisle, vodorovně a úhlopříčně, slovníky kombinací hodnot či úseků (96 % kombinací bylo jedinečných), společné úseky pro všechny řady a opakované úseky. Na zkušebním vzorku vyšlo u prostého zaokrouhlení s bezztrátovými vrstvami 0,144 → 0,126 GB, u úseků s odchylkami 0,148 → 0,132 GB.

### Jak funguje nápad s přímkovými úseky
Dlaždice 1° má 120 × 120 buněk. V každém sloupci se od jižního okraje k severu řada hodnot nahradí přímkou (délka, počátek, sklon), dokud je každá buňka v mezi ±4 kódové jednotky. Ukládá se jen místo, kde přímka začíná, zbytek dopočítá prohlížeč. Prokládání je postupné, sloupec stojí tolik trojic, kolik má zlomů.

Nejde o tvrzení, že je to nová metoda: je to po částech lineární aproximace s mezí chyby (například swing filter, Elmeleegy a kol. 2009) doplněná o kvantované zbytky, podobně jako u kompresorů s mezí chyby LERC nebo SZ. Vlastní je kombinace: jedna segmentace ročního průměru společná pro 12 měsíců a zbytky v krocích, které mez chyby zachovají.

### Výsledky testů (1 km, mez 4 %, velikost v GB; v závorce, v kolika % případů krok pomohl)
A = zaokrouhlené hodnoty (průměr + odchylky), B = koeficienty přímek pro průměr + zaokrouhlené odchylky.

| Krok (přidává se k předchozímu) | A | B |
|---|---|---|
| základ | 0,144 | 0,148 |
| + rozdíl svisle | 0,143 (2 %) | 0,148 (1 %) |
| + rozdíl vodorovně | 0,143 (2 %) | 0,147 (1 %) |
| + rozdíl úhlopříčně zleva | 0,143 (0 %) | 0,147 (0 %) |
| + rozdíl úhlopříčně zprava | 0,143 (0 %) | 0,147 (0 %) |
| + rozdíl mezi měsíci | 0,139 (9 %) | 0,146 (8 %) |
| + úseky úhlopříčně | 0,131 (69 %) | 0,140 (72 %) |
| + úseky svisle | 0,130 (46 %) | 0,136 (40 %) |
| + úseky znovu | 0,130 (8 %) | 0,136 (16 %) |
| + koeficienty z koeficientů | 0,130 (1 %) | 0,136 (1 %) |
| + půlbajty | 0,126 (25 %) | 0,132 (47 %) |

V tomto testu vyšla varianta A asi o 5 % menší než B (0,126 proti 0,132 GB). Zveřejněné skripty používají variantu B (přímkové úseky) s bezztrátovými kroky, které pomohly nejvíc.

Ve starším testu poměrů v 1 km daly kroky 1, 2 a 4 % velikost 1,05, 0,74 a 0,58 GB a slovník 4096 kombinací 0,25 GB, ale s chybou až 141 jednotek, proto byl zamítnut.

### Srážky ERA5 (`srz.*`)
`srazky_era.py` staví samostatnou databázi z ERA5 `tp` a WorldClim `prec` se stejnými úseky a bezztrátovými vrstvami. Měsíční úhrny se kódují jako `5·√mm`, poměr v 1 km je `(WorldClim+1)/(vyhlazený+1)` v %. Prohlížeč počítá `(ERA5+1) × poměr − 1`. Na server patří `get_srazky.php`, `srazky.js`, `srz.gz.bin`, `srz.idx`, `srz.json`. Velikost a přesnost na skutečných datech tu zatím zapsané nejsou.

Rozlišení v mapě: srážky 80 km do zoomu 7, 0,25° na zoomu 8–9, 1 km od zoomu 10 (jemné úrovně jen při výběru samých parametrů ERA5); vítr 0,25° od zoomu 9. Bublina bodu bere vždy nejjemnější data.

### Skripty v Pythonu

Potřebují `numpy`, `netCDF4`, `rasterio`. Vstupy patří do `databaze/`.

**Pořadí sestavení databází ERA5 a větru**

| Krok | Skript | Účel |
|---|---|---|
| 1 | `slucovac_vzp.py [--faktor 5]` | vítr + normály WorldClim → `vzp.*` |
| 2 | `slucovac_era.py` | ERA5 + zjemnění na 1 km → `era.*` (importuje `slucovac_vzp.py`) |
| 3 | `zmensi_era.py` | odstraní hrubé bloky nad otevřeným oceánem |
| 4 | `prehled80.py` | přehledy mapy 0,5° → 0,75° |
| 5 | `pridej_vitr.py` | přidá měsíční přehledy větru po letech |
| 6 | `komprimuj_era.py` | bezztrátové dokomprimování |

Volba `--odhad` u obou slučovačů odhadne velikost a čas. Po přerušení navazují. Před kroky 3–5 zálohujte `era.*`.

**Databáze projekcí:** `odhad_indikatoru.py`, `odhad_vq2.py`, `odhad_vq3.py` (odhady velikosti a chyb), `stavba_db.py` (stavba), `balit_dlazdice.py` (dlaždice pro web), `tnn_entropie.py` (kontrola entropie).

**Pokusy** (databázi nezapisují): `odhad_vzp.py`, `komprese_test.py`, `koef_test.py`, `koef_slovnik.py`, `koef_kombinace.py`, `vrstvy_test.py`.

### Omezení

- ERA5 a vítr jsou měsíční průměry: nezachytí nárazy, bouře ani jednotlivé horké dny.
- Vítr zůstává v 0,25°, vliv terénu se nemodeluje.
- Hodnoty nad oceánem pocházejí z hrubého přehledu.
- Projekce a ERA5 jsou různé zdroje, bez korekce odchylek je nespojujte.

### Uvedení zdrojů

Obsahuje upravené informace služby Copernicus Climate Change Service (2026). Evropská komise ani ECMWF neodpovídají za jejich použití. WorldClim 2.1: Fick, S.E. a Hijmans, R.J. (2017), *International Journal of Climatology* 37. Před šířením odvozených dat ověřte podmínky WorldClimu: https://worldclim.org/about.html. Mapa: Leaflet, © přispěvatelé OpenStreetMap.


