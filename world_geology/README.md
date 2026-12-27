# World Geology Map (GLiM + Macrostrat)

[Česká verze níže](#mapa-geologie-světa-glim--macrostrat)

A lightweight web map of the world's lithology. Shapes come from the detailed GLiM database; Macrostrat adds unit names, lithology and ages pixel by pixel. Built to run on modest hardware (4 GB RAM, hard disk).

## Features
- Zoom levels 4, 6 and 8 (512 px tiles; level 8 is about 300 m per pixel at the equator)
- Gaps in Macrostrat are filled from coarser levels and from neighbouring pixels
- Resumable processing with progress and time estimate
- Compact binary tiles (about 190 MB for the whole world), served by a small PHP script
- Click a point to see its attributes; colour and filter layers in the browser (Czech UI)

## Requirements
- Python 3 with GDAL bindings and NumPy (`sudo apt install python3-gdal python3-numpy`)
- PHP 7.4+ web server
- A browser with `DecompressionStream`

## Build the data
1. Download the GLiM geodatabase and unpack `LiMW_GIS 2015.gdb` next to the script.
2. Run a quick test (two small areas, needs internet): `python3 4_svet_komplet_bin.py test`
3. Build the world: `python3 4_svet_komplet_bin.py`

Missing Macrostrat tiles are downloaded automatically. The full run takes hours on a slow machine; stop it with Ctrl+C and start it again to continue. A test run overwrites the `svet2_*` output files.

## Deploy
Put these files in one web directory: `svet_mapa.html`, `get_svet_tiles.php`, `svet2_dlazdice.bin`, `svet2_index.bin`, `svet2_meta.json.gz`, `svet2_kombinace.bin.gz`.

## Limitations
The source maps have uneven detail (GLiM averages about 1:3,750,000). Gap filling is an approximation. Do not use the map for engineering or site decisions.

## Data sources
- Hartmann, J. & Moosdorf, N. (2012): The new global lithological map database GLiM. *Geochemistry, Geophysics, Geosystems*, 13, Q12004.
- [Macrostrat](https://macrostrat.org), CC BY 4.0. This project rasterizes and modifies the data.

The data sources keep their own terms of use.

---

# Mapa geologie světa (GLiM + Macrostrat)

Úsporná webová mapa hornin celého světa. Tvary určuje podrobná databáze GLiM, Macrostrat po pixelech doplňuje názvy jednotek, litologii a stáří. Navrženo i pro slabý počítač (4 GB RAM, pevný disk).

## Vlastnosti
- Úrovně přiblížení 4, 6 a 8 (dlaždice 512 px; na úrovni 8 má pixel na rovníku asi 300 m)
- Mezery v Macrostratu se doplňují z hrubších úrovní a ze sousedních pixelů
- Zpracování lze přerušit a obnovit, ukazuje procenta a odhad času
- Kompaktní binární dlaždice (celý svět asi 190 MB), odesílá je malý PHP skript
- Kliknutím zobrazíte vlastnosti bodu, vrstvy lze v prohlížeči barvit a filtrovat (české rozhraní)

## Požadavky
- Python 3 s GDAL a NumPy (`sudo apt install python3-gdal python3-numpy`)
- Webový server s PHP 7.4+
- Prohlížeč s podporou `DecompressionStream`

## Příprava dat
1. Stáhněte geodatabázi GLiM a rozbalte `LiMW_GIS 2015.gdb` vedle skriptu.
2. Rychlá zkouška (dvě malé oblasti, potřebuje internet): `python3 4_svet_komplet_bin.py test`
3. Celý svět: `python3 4_svet_komplet_bin.py`

Chybějící dlaždice Macrostratu se stáhnou samy. Celý běh trvá na pomalém počítači hodiny; lze ho ukončit pomocí Ctrl+C a po spuštění pokračuje. Zkouška přepíše výstupní soubory `svet2_*`.

## Nasazení
Do jedné složky na webu dejte: `svet_mapa.html`, `get_svet_tiles.php`, `svet2_dlazdice.bin`, `svet2_index.bin`, `svet2_meta.json.gz`, `svet2_kombinace.bin.gz`.

## Omezení
Zdrojové mapy nejsou všude stejně podrobné (GLiM má v průměru měřítko asi 1:3 750 000). Doplňování mezer je jen přibližné. Mapa neslouží k projektování ani k rozhodování o konkrétních pozemcích.

## Zdroje dat
- Hartmann, J. & Moosdorf, N. (2012): The new global lithological map database GLiM. *Geochemistry, Geophysics, Geosystems*, 13, Q12004.
- [Macrostrat](https://macrostrat.org), CC BY 4.0. Projekt data rasterizuje a upravuje.

Pro zdrojová data platí jejich vlastní podmínky užití.
