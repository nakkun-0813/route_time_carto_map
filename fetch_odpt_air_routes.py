#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ODPT API (odpt:FlightSchedule) から国内線の就航路線・最短所要時間・便数を集計し、
source/air_routes.csv を生成するスクリプト（Python標準ライブラリのみ）

実行例 (PowerShell):
  $env:ODPT_API_KEY="0qn664i13s1hk5tvzb5rw883aggn7bjdx8uubiq2rlrih7ho6z48pjizfffzdoao"
  python fetch_odpt_air_routes.py
"""

import csv
import json
import os
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_CSV = BASE_DIR / "source" / "air_routes.csv"
OUT_CSV.parent.mkdir(parents=True, exist_ok=True)

ODPT_ENDPOINT = "https://api.odpt.org/api/v4/odpt:FlightSchedule"
OPERATORS = ["odpt.Operator:JAL", "odpt.Operator:ANA"]

# ODPT（JAL/ANA）でカバーされない主な離島・地域コミューター路線の補完
# (出発コード, 到着コード, 所要時間[分], 便数目安, 備考)
SUPPLEMENTAL_ROUTES = [
    ("CHOFU", "OIM", 25, 3, "新中央航空"),
    ("CHOFU", "NII", 40, 3, "新中央航空"),
    ("CHOFU", "KOZ", 45, 3, "新中央航空"),
    ("CHOFU", "MYE", 50, 3, "新中央航空"),
    ("KIJ", "SDS", 25, 2, "トキエア/地域便"),
    ("NKM", "OKD", 105, 2, "FDA"),
    ("NKM", "AOJ", 85, 3, "FDA"),
    ("NKM", "HNA", 75, 4, "FDA"),
    ("NKM", "GAJ", 65, 2, "FDA"),
    ("NKM", "KIJ", 60, 2, "FDA"),
    ("NKM", "IZO", 65, 2, "FDA"),
    ("NKM", "KCZ", 65, 2, "FDA"),
    ("NKM", "FUK", 85, 4, "FDA"),
    ("NKM", "KMJ", 85, 3, "FDA"),
    ("FUK", "AXJ", 35, 3, "天草エアライン"),
    ("KMJ", "AXJ", 20, 1, "天草エアライン"),
]


def parse_hhmm(t_str: str):
    """'HH:MM' を0時からの経過分に変換"""
    if not t_str or ":" not in t_str:
        return None
    try:
        h, m = t_str.split(":")[:2]
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def extract_airport_code(uri: str) -> str:
    """'odpt.Airport:HND' -> 'HND'"""
    if not uri:
        return ""
    return uri.split(":")[-1].strip().upper()


def fetch_operator_schedules(api_key: str, operator: str):
    params = urllib.parse.urlencode({
        "odpt:operator": operator,
        "acl:consumerKey": api_key,
    })
    url = f"{ODPT_ENDPOINT}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.loads(res.read().decode("utf-8"))


def main():
    api_key = os.environ.get("ODPT_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "エラー: 環境変数 ODPT_API_KEY が設定されていません。\n"
            'PowerShellで $env:ODPT_API_KEY="トークン" を設定してから実行してください。'
        )

    # pair (from, to) -> {"min_dur": int, "count": int, "sources": set}
    routes = defaultdict(lambda: {"min_dur": 9999, "count": 0, "sources": set()})

    for op in OPERATORS:
        op_short = op.split(":")[-1]
        print(f"取得中: {op_short} ...")
        try:
            items = fetch_operator_schedules(api_key, op)
        except Exception as e:
            print(f"  [警告] {op_short} の取得に失敗しました: {e}")
            continue

        print(f"  -> {len(items)} 件のスケジュールレコードを取得")
        for item in items:
            orig = extract_airport_code(item.get("odpt:originAirport", ""))
            dest = extract_airport_code(item.get("odpt:destinationAirport", ""))
            if not orig or not dest or orig == dest:
                continue

            objs = item.get("odpt:flightScheduleObject", [])
            for obj in objs:
                t1 = parse_hhmm(obj.get("odpt:originTime", ""))
                t2 = parse_hhmm(obj.get("odpt:destinationTime", ""))
                if t1 is None or t2 is None:
                    continue
                dur = t2 - t1
                if dur < 0:
                    dur += 1440  # 日付またぎ補正
                if 15 <= dur <= 300:  # 異常値除外
                    rec = routes[(orig, dest)]
                    if dur < rec["min_dur"]:
                        rec["min_dur"] = dur
                    rec["count"] += 1
                    rec["sources"].add(op_short)

    # 補完路線を双方向でマージ（ODPTに既に存在する場合はスキップ）
    for a, b, dur, cnt, src in SUPPLEMENTAL_ROUTES:
        for u, v in ((a, b), (b, a)):
            if (u, v) not in routes:
                routes[(u, v)] = {"min_dur": dur, "count": cnt, "sources": {src}}

    # CSV出力（双方向ペアをソートして保存）
    rows = []
    for (orig, dest), info in sorted(routes.items()):
        if info["min_dur"] >= 9999:
            continue
        rows.append({
            "from_code": orig,
            "to_code": dest,
            "flight_min": info["min_dur"],
            "flights_count": info["count"],
            "source": "/".join(sorted(info["sources"])),
        })

    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["from_code", "to_code", "flight_min", "flights_count", "source"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n出力完了: {OUT_CSV} ({len(rows)} 路線)")


if __name__ == "__main__":
    main()