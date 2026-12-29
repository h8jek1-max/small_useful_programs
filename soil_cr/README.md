# Soil, Geology and BPEJ Map of the Czech Republic

**English** | [Česky](#mapa-půd-geologie-a-bpej-čr)

An interactive web map of soil and geological properties in the Czech Republic. It is built with Leaflet, plain JavaScript and a small PHP script, with no database server. The user interface is in Czech.

## Features

- 40 map attributes: BPEJ (Czech soil-ecological evaluation units), soil units (TKSP / WRB 2022) and geology (GeoCR50)
- 41 additional BPEJ detail layers: protection class, land price, yield score, climate, water regime, erosion, slope, soil depth and more
- Colour scales from acidic / poor (red) to alkaline / rich (blue-violet), categorical colours for other attributes
- Combining several layers, filtering individual values in the legend, adjustable opacity
- Click on the map to list all values for that cell
- Only visible tiles are loaded (from zoom level 10), as gzipped binary data

The colour scores are a simplified estimate for visual comparison. They are not measured soil chemistry.

## Requirements

- A web server with PHP 7.0 or newer
- A modern browser with `DecompressionStream` support

## Files

| File | Purpose |
|---|---|
| `pudy_mapa.html` | The map application |
| `get_pudy_tiles.php` | Serves metadata and tile data |
| `pudy_meta.json` | Value dictionaries and tile index |
| `pudy_fast.bin` | Binary tile data |
| `bpej.csv.gz` | BPEJ details (CSV with dictionaries, gzipped) |
| `leaflet.min.js`, `leaflet.min.css` | [Leaflet](https://leafletjs.com/) library |

## Running locally

Place all files in one folder and run:

```bash
php -S localhost:8000
```

Then open <http://localhost:8000/pudy_mapa.html>.

GitHub Pages cannot run PHP, so the map needs your own PHP hosting.

## Data and licence

- Base map: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
- Soil, geological and BPEJ data: • BPEJ Data (Evaluated Soil-Ecological Units): Source: State Land Office (Státní pozemkový úřad – SPÚ) / methodology by Research Institute for Soil and Water Conservation (VÚMOP, v. v. i.). Terms of Use: Public administration open data (free to use for non-commercial and educational purposes with source attribution; data are for informational purposes only and must be verified against the Land Registry for legal acts).
• Soil Units (TKSP / WRB 2022): Source: Research Institute for Soil and Water Conservation (VÚMOP, v. v. i. – SOWAC-GIS Geoportal). WRB 2022 classification system by IUSS Working Group WRB (CC BY 4.0). Terms of Use: Data are provided free of charge for non-commercial, educational, and research purposes with mandatory source attribution (in accordance with the terms of the SOWAC-GIS Laboratory at VÚMOP).
• Geological Data (GEOČR50): Source: Czech Geological Survey (Česká geologická služba – ČGS). Terms of Use: Creative Commons Attribution 4.0 International (CC BY 4.0) – data and map services may be freely used and shared for non-commercial and educational purposes, provided proper attribution is given in the format "(CC BY 4.0) Czech Geological Survey" along with a description of any modifications made.

---

# Mapa půd, geologie a BPEJ ČR

[English](#soil-geology-and-bpej-map-of-the-czech-republic) | **Česky**

Interaktivní webová mapa půdních a geologických vlastností České republiky. Používá Leaflet, čistý JavaScript a malý PHP skript, bez databázového serveru.

## Funkce

- 40 mapových atributů: BPEJ (bonitované půdně ekologické jednotky), půdní jednotky (TKSP / WRB 2022) a geologie (GeoCR50)
- 41 dalších vrstev s podrobnostmi BPEJ: třída ochrany, cena půdy, bodová výnosnost, klima, vodní režim, eroze, sklonitost, hloubka půdy a další
- Barevné škály od kyselých a chudých (červená) po zásadité a bohaté (modrofialová), u ostatních atributů kategorické barvy
- Kombinování více vrstev, filtrování jednotlivých hodnot v legendě, nastavitelná průhlednost
- Klik do mapy vypíše všechny hodnoty dané buňky
- Načítají se jen viditelné dlaždice (od přiblížení 10) jako binární data komprimovaná gzipem

Barevné skóre je zjednodušený odhad pro vizuální porovnání, nejde o změřenou chemii půdy.

## Požadavky

- Webový server s PHP 7.0 nebo novějším
- Moderní prohlížeč s podporou `DecompressionStream`

## Soubory

| Soubor | Účel |
|---|---|
| `pudy_mapa.html` | Mapová aplikace |
| `get_pudy_tiles.php` | Posílá metadata a data dlaždic |
| `pudy_meta.json` | Slovníky hodnot a index dlaždic |
| `pudy_fast.bin` | Binární data dlaždic |
| `bpej.csv.gz` | Podrobnosti BPEJ (CSV se slovníky, gzip) |
| `leaflet.min.js`, `leaflet.min.css` | Knihovna [Leaflet](https://leafletjs.com/) |

## Spuštění na vlastním počítači

Všechny soubory dejte do jedné složky a spusťte:

```bash
php -S localhost:8000
```

Potom otevřete <http://localhost:8000/pudy_mapa.html>.

GitHub Pages neumí spouštět PHP, mapa proto potřebuje vlastní hosting s PHP.

## Data a licence

- Podkladová mapa: © přispěvatelé [OpenStreetMap](https://www.openstreetmap.org/copyright)
- Půdní, geologická data a data BPEJ: • Data BPEJ (Bonitované půdně-ekologické jednotky): Zdroj: Státní pozemkový úřad (SPÚ) / metodika VÚMOP, v. v. i. Podmínky použití: Otevřená data veřejné správy (volné užití s uvedením zdroje; data mají informativní charakter a pro právní úkony je nutné ověřit jejich stav v katastru nemovitostí).
• Půdní jednotky (TKSP / WRB 2022): Zdroj: Výzkumný ústav monitoringu a ochrany půdy, v. v. i. (VÚMOP) (Geoportál SOWAC-GIS). Klasifikační systém WRB 2022 dle IUSS Working Group WRB (CC BY 4.0). Podmínky použití: Data jsou poskytována k volnému nahlížení a využití při uvedení zdroje (u komerčního či specifického dalšího šíření stažených datových sad se řiďte podmínkami laboratoře SOWAC-GIS VÚMOP).
• Geologická data (GEOČR50): Zdroj: Česká geologická služba (ČGS). Podmínky použití: Licence Creative Commons BY 4.0 (CC BY 4.0) – data a mapové služby lze volně užívat a šířit při uvedení původu ve tvaru „(CC BY 4.0) Česká geologická služba“ a případného popisu provedených úprav.
