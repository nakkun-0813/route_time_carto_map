#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OSRM Table API を使って全1,741市町村間の自動車所要時間行列（car_matrix.bin）を生成する
- 出力形式: リトルエンディアン uint16 (N x N), 単位: 分, 到達不可: 65535
- 順番は build_general_base.py の munis と完全一致
"""

import array
import csv
import http.client
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HABIS_DIR = (BASE_DIR / ".." / "Habis").resolve()
SOURCE_DIR = (HABIS_DIR / "source") if (HABIS_DIR / "source" / "municipalities.csv").exists() else (BASE_DIR / "source")

CSV_MUNICIPALITIES = SOURCE_DIR / "municipalities.csv"
OUT_BIN = BASE_DIR / "car_matrix.bin"

OSRM_HOST = "127.0.0.1"
OSRM_PORT = 5000
BLOCK_SIZE = 300  # 1741 / 300 = 6ブロック -> 計36リクエストで完了
UNREACHABLE = 65535


def read_municipalities(path: Path):
    for enc in ("utf-8-sig", "cp932", "utf-8"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                rows = list(csv.DictReader(f))
                break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"CSVの文字コードを判定できませんでした: {path}")

    munis = []
    for r in rows:
        if not r.get("lat") or not r.get("lon"):
            continue
        munis.append({
            "p": r.get("pref", "").strip(),
            "c": r.get("city", "").strip(),
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
        })
    return munis


def fetch_table_block(conn_box, src_coords, dst_coords, retries=3):
    all_coords = src_coords + dst_coords
    coord_str = ";".join(f"{lon:.5f},{lat:.5f}" for lon, lat in all_coords)
    src_idx = ";".join(str(i) for i in range(len(src_coords)))
    dst_idx = ";".join(str(len(src_coords) + j) for j in range(len(dst_coords)))

    path = f"/table/v1/driving/{coord_str}?sources={src_idx}&destinations={dst_idx}"

    for attempt in range(retries):
        try:
            if conn_box[0] is None:
                conn_box[0] = http.client.HTTPConnection(OSRM_HOST, OSRM_PORT, timeout=60)
            conn_box[0].request("GET", path, headers={"Connection": "keep-alive"})
            res = conn_box[0].getresponse()
            body = res.read().decode("utf-8")
            if res.status != 200:
                raise RuntimeError(f"HTTP {res.status}: {body[:200]}")
            data = json.loads(body)
            if data.get("code") != "Ok":
                raise RuntimeError(f"OSRMエラー: {data.get('code')} - {data.get('message')}")
            return data["durations"]
        except Exception:
            if conn_box[0] is not None:
                try:
                    conn_box[0].close()
                except Exception:
                    pass
                conn_box[0] = None
            if attempt == retries - 1:
                raise
            time.sleep(0.5 * (attempt + 1))


def main():
    munis = read_municipalities(CSV_MUNICIPALITIES)
    n = len(munis)
    coords = [(m["lon"], m["lat"]) for m in munis]
    print(f"市町村数: {n} 件 ({n * n:,} ペアを計算します)")

    matrix = array.array("H", [UNREACHABLE] * (n * n))

    blocks = [(i, min(i + BLOCK_SIZE, n)) for i in range(0, n, BLOCK_SIZE)]
    total_reqs = len(blocks) * len(blocks)
    done_reqs = 0
    t0 = time.time()
    conn_box = [None]

    for s_start, s_end in blocks:
        src_slice = coords[s_start:s_end]
        for d_start, d_end in blocks:
            dst_slice = coords[d_start:d_end]
            durations = fetch_table_block(conn_box, src_slice, dst_slice)

            for i_local, row in enumerate(durations):
                row_offset = (s_start + i_local) * n
                for j_local, sec in enumerate(row):
                    if sec is not None:
                        mins = int(round(sec / 60.0))
                        matrix[row_offset + d_start + j_local] = min(mins, UNREACHABLE - 1)

            done_reqs += 1
            elapsed = time.time() - t0
            print(f"  進捗: {done_reqs}/{total_reqs} ブロック完了 ({elapsed:.1f}秒)", flush=True)

    if conn_box[0] is not None:
        conn_box[0].close()

    for i in range(n):
        matrix[i * n + i] = 0

    with open(OUT_BIN, "wb") as f:
        matrix.tofile(f)

    size_mb = OUT_BIN.stat().st_size / (1024 * 1024)
    print(f"\n出力完了: {OUT_BIN.name} ({size_mb:.2f} MB)")

    def find_idx(city_name):
        for idx, m in enumerate(munis):
            if m["c"] == city_name:
                return idx
        return -1

    samples = [
        ("千代田区", "大阪市"),
        ("横浜市", "木更津市"),
        ("神戸市", "洲本市"),
        ("尾道市", "今治市"),
        ("千代田区", "札幌市"),
        ("千代田区", "那覇市"),
    ]
    print("\n--- サンプル所要時間（自動車） ---")
    for c1, c2 in samples:
        i1, i2 = find_idx(c1), find_idx(c2)
        if i1 >= 0 and i2 >= 0:
            val = matrix[i1 * n + i2]
            txt = "到達不可" if val == UNREACHABLE else f"{val}分 ({val/60:.1f}時間)"
            print(f"  {c1} -> {c2}: {txt}")


if __name__ == "__main__":
    main()