import gzip
import json
import os
import sqlite3
import struct
import time
import numpy as np

# ==========================================
# NASTAVENÍ CEST
# ==========================================
IN_JSON = "pudy_geo_index.json"
IN_BIN = "pudy_geo_cz.bin"

OUT_FAST_BIN = "pudy_fast.bin"
OUT_META_JSON = "pudy_meta.json"
OUT_SQLITE = "pudy.sqlite"

def flatten_combo(combo):
    if not isinstance(combo, dict):
        return {}
    flat = {}
    for layer_id, val in combo.items():
        if isinstance(val, dict):
            for sub_k, sub_v in val.items():
                if sub_v != "" and sub_v is not None:
                    flat[f"{layer_id}__{sub_k}"] = sub_v
        elif val != "" and val is not None:
            flat[layer_id] = val
    return flat

def main():
    t0 = time.time()
    print(f"Načítám {IN_JSON}...")
    with open(IN_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    combinations = data["combinations"]
    tiles = data["tiles"]
    num_combos = len(combinations)
    print(f"Načteno {num_combos} kombinací a {len(tiles)} dlaždic ({time.time() - t0:.2f}s).")

    # 1. Zploštění vrstev a sběr všech klíčů
    flat_combos = [flatten_combo(c) for c in combinations]
    all_keys_set = set()
    for fc in flat_combos:
        all_keys_set.update(fc.keys())

    keys = sorted(all_keys_set)
    num_keys = len(keys)
    print(f"Nalezeno {num_keys} datových sloupců.")

    # 2. Slovníky unikátních hodnot (ID 0 = None)
    val_to_id = {k: {None: 0} for k in keys}
    id_to_val = {k: [None] for k in keys}

    combo_matrix = []
    for fc in flat_combos:
        if not fc:
            combo_matrix.append([0] * num_keys)
            continue
        row_ids = []
        for k in keys:
            val = fc.get(k)
            if val is None:
                row_ids.append(0)
                continue
            vmap = val_to_id[k]
            if val not in vmap:
                vid = len(id_to_val[k])
                vmap[val] = vid
                id_to_val[k].append(val)
            row_ids.append(vmap[val])
        combo_matrix.append(row_ids)

    max_dict_size = max(len(v) for v in id_to_val.values())
    use_uint32 = max_dict_size > 65535
    val_char = "I" if use_uint32 else "H"
    pack_fmt = f"<{num_keys}{val_char}"
    row_bytes = struct.calcsize(pack_fmt)

    # Předpřipravíme binární bajty pro každou kombinaci (rychlé skládání pro dlaždice)
    print("Připravuji binární řádky kombinací...")
    packed_combos = [struct.pack(pack_fmt, *row) for row in combo_matrix]

    # ==========================================
    # VERZE A: SPOLEČNÝ BIN + PŘEDPOČÍTANÉ LEGENDY DLAŽDIC
    # ==========================================
    t_bin = time.time()
    print(f"\nGeneruji {OUT_FAST_BIN} a {OUT_META_JSON}...")

    tile_legends_cache = {}  # Uložíme si legend_blob i pro následný zápis do SQLite

    with open(OUT_FAST_BIN, "wb") as f_out, open(IN_BIN, "rb") as f_in:
        # 1. Globální tabulka kombinací (pro kliknutí na 1 bod)
        for p_row in packed_combos:
            f_out.write(p_row)

        # 2. Dlaždice + jejich předpočítané legendy
        new_tiles = {}
        for tile_key, t_info in tiles.items():
            old_offset, length = t_info["b"]
            f_in.seek(old_offset)
            grid_chunk = f_in.read(length)

            # Zjistíme unikátní cid v této dlaždici pomocí rychlého NumPy
            raw_grid = gzip.decompress(grid_chunk)
            arr = np.frombuffer(raw_grid, dtype="<u4")
            unique_cids = np.unique(arr)

            # Sestavíme binární legendu pro tuto dlaždici: [cid (uint32) + row_bytes]
            legend_parts = []
            for u_cid in unique_cids:
                cid_int = int(u_cid)
                if cid_int == 0:
                    continue
                legend_parts.append(struct.pack("<I", cid_int))
                legend_parts.append(packed_combos[cid_int])

            legend_raw = b"".join(legend_parts)
            legend_chunk = gzip.compress(legend_raw, compresslevel=6) if legend_raw else b""
            tile_legends_cache[tile_key] = legend_chunk

            # Zápis rastru dlaždice
            grid_offset = f_out.tell()
            f_out.write(grid_chunk)

            # Zápis předpočítané legendy dlaždice hned za rastr
            leg_offset = f_out.tell()
            if legend_chunk:
                f_out.write(legend_chunk)

            new_tiles[tile_key] = {
                "b": [grid_offset, length],
                "l": [leg_offset, len(legend_chunk)],
                "bbox": t_info["bbox"],
            }

    meta_export = {
        "keys": keys,
        "row_bytes": row_bytes,
        "pack_char": "V" if use_uint32 else "v",
        "values": id_to_val,
        "tiles": new_tiles,
        "grid_info": {k: v for k, v in data.items() if k not in ("combinations", "tiles")},
    }

    with open(OUT_META_JSON, "w", encoding="utf-8") as f_json:
        json.dump(meta_export, f_json, ensure_ascii=False, separators=(",", ":"))

    print(
        f"BIN verze hotova za {time.time() - t_bin:.2f}s "
        f"(BIN: {os.path.getsize(OUT_FAST_BIN)/1024/1024:.2f} MB, "
        f"META JSON: {os.path.getsize(OUT_META_JSON)/1024:.1f} KB)"
    )

    # ==========================================
    # VERZE B: SQLITE DATABÁZE S LEGEND_BLOB
    # ==========================================
    t_sql = time.time()
    print(f"\nGeneruji {OUT_SQLITE}...")
    if os.path.exists(OUT_SQLITE):
        os.remove(OUT_SQLITE)

    conn = sqlite3.connect(OUT_SQLITE)
    cur = conn.cursor()
    cur.execute("PRAGMA synchronous = OFF;")
    cur.execute("PRAGMA journal_mode = MEMORY;")

    cur.execute("CREATE TABLE dict (key_name TEXT, val_id INTEGER, val_text TEXT, PRIMARY KEY (key_name, val_id)) WITHOUT ROWID;")
    dict_rows = []
    for k, vals in id_to_val.items():
        for vid, v in enumerate(vals):
            dict_rows.append((k, vid, v))
    cur.executemany("INSERT INTO dict VALUES (?, ?, ?)", dict_rows)

    col_defs = ", ".join([f'"{k}" INTEGER' for k in keys])
    cur.execute(f"CREATE TABLE combinations (cid INTEGER PRIMARY KEY, {col_defs});")

    placeholders = ", ".join(["?"] * (num_keys + 1))
    combo_sql_rows = [(cid, *row) for cid, row in enumerate(combo_matrix)]
    cur.executemany(f"INSERT INTO combinations VALUES ({placeholders})", combo_sql_rows)

    for k in keys:
        cur.execute(f'CREATE INDEX "idx_combo_{k}" ON combinations ("{k}");')

    # Přidán sloupec legend_blob!
    cur.execute("""
        CREATE TABLE tiles (
            tile_key TEXT PRIMARY KEY,
            lat_min REAL, lon_min REAL, lat_max REAL, lon_max REAL,
            grid_blob BLOB,
            legend_blob BLOB
        ) WITHOUT ROWID;
    """)

    with open(IN_BIN, "rb") as f_in:
        tile_sql_rows = []
        for tile_key, t_info in tiles.items():
            old_offset, length = t_info["b"]
            f_in.seek(old_offset)
            blob = f_in.read(length)
            b = t_info["bbox"]
            tile_sql_rows.append((tile_key, b[0], b[1], b[2], b[3], blob, tile_legends_cache[tile_key]))
        cur.executemany("INSERT INTO tiles VALUES (?, ?, ?, ?, ?, ?, ?)", tile_sql_rows)

    conn.commit()
    conn.close()
    print(f"SQLite verze hotova za {time.time() - t_sql:.2f}s (SQLite: {os.path.getsize(OUT_SQLITE)/1024/1024:.2f} MB)")

if __name__ == "__main__":
    main()
