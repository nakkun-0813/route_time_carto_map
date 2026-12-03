#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
国交省「国内定期航空路線」＋現行国内定期便（JAL/ANA/LCC/FDA/トキエア/ORC/天草/新中央航空等）
ベースの source/air_routes.csv 生成スクリプト（API不要・完全オフライン）
"""

import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_CSV = BASE_DIR / "source" / "air_routes.csv"
OUT_CSV.parent.mkdir(parents=True, exist_ok=True)

# (出発空港, 到着空港, 標準所要時間[分], 1日便数目安, 備考)
# ※双方向ルートとして自動展開されます
DOMESTIC_AIR_ROUTES = [
    # --- 羽田 (HND) 発着 ---
    ("HND", "CTS", 95, 45, "幹線"),
    ("HND", "HKD", 80, 6, "北海道"),
    ("HND", "AKJ", 100, 7, "北海道"),
    ("HND", "WKJ", 115, 2, "北海道"),
    ("HND", "KUH", 100, 5, "北海道"),
    ("HND", "OBO", 95, 7, "北海道"),
    ("HND", "MMB", 105, 6, "北海道"),
    ("HND", "SHB", 105, 1, "北海道"),
    ("HND", "MBE", 110, 1, "北海道"),
    ("HND", "AOJ", 80, 6, "東北"),
    ("HND", "MSJ", 75, 4, "東北"),
    ("HND", "AXT", 70, 9, "東北"),
    ("HND", "ONJ", 75, 3, "東北"),
    ("HND", "GAJ", 60, 2, "東北"),
    ("HND", "SYO", 65, 4, "東北"),
    ("HND", "TOY", 60, 4, "北陸"),
    ("HND", "KMQ", 65, 10, "北陸"),
    ("HND", "NTQ", 65, 2, "北陸"),
    ("HND", "ITM", 65, 30, "幹線"),
    ("HND", "KIX", 75, 10, "幹線"),
    ("HND", "UKB", 75, 9, "近畿"),
    ("HND", "SHM", 75, 3, "近畿"),
    ("HND", "TTJ", 80, 5, "中国"),
    ("HND", "YGJ", 85, 6, "中国"),
    ("HND", "IZO", 85, 5, "中国"),
    ("HND", "IWJ", 95, 2, "中国"),
    ("HND", "OKJ", 80, 10, "中国"),
    ("HND", "HIJ", 85, 14, "中国"),
    ("HND", "IWK", 95, 5, "中国"),
    ("HND", "UBJ", 100, 10, "中国"),
    ("HND", "TKS", 75, 10, "四国"),
    ("HND", "TAK", 80, 13, "四国"),
    ("HND", "MYJ", 85, 12, "四国"),
    ("HND", "KCZ", 85, 10, "四国"),
    ("HND", "FUK", 115, 50, "幹線"),
    ("HND", "KKJ", 105, 15, "九州"),
    ("HND", "HSG", 115, 5, "九州"),
    ("HND", "NGS", 115, 14, "九州"),
    ("HND", "KMJ", 110, 16, "九州"),
    ("HND", "OIT", 100, 14, "九州"),
    ("HND", "KMI", 110, 16, "九州"),
    ("HND", "KOJ", 115, 22, "九州"),
    ("HND", "ASJ", 135, 1, "離島"),
    ("HND", "OKA", 160, 35, "幹線"),
    ("HND", "MMY", 180, 2, "沖縄離島"),
    ("HND", "ISG", 190, 4, "沖縄離島"),
    ("HND", "HAC", 55, 3, "伊豆諸島"),

    # --- 成田 (NRT) 発着 ---
    ("NRT", "CTS", 105, 15, "LCC/幹線"),
    ("NRT", "NGO", 70, 2, "乗継"),
    ("NRT", "KIX", 85, 6, "LCC"),
    ("NRT", "TAK", 90, 2, "LCC"),
    ("NRT", "MYJ", 100, 2, "LCC"),
    ("NRT", "KCZ", 95, 2, "LCC"),
    ("NRT", "FUK", 125, 12, "LCC/幹線"),
    ("NRT", "OIT", 115, 2, "LCC"),
    ("NRT", "NGS", 125, 2, "LCC"),
    ("NRT", "KMJ", 120, 3, "LCC"),
    ("NRT", "KMI", 120, 2, "LCC"),
    ("NRT", "KOJ", 125, 3, "LCC"),
    ("NRT", "ASJ", 145, 1, "LCC"),
    ("NRT", "OKA", 175, 10, "LCC/幹線"),
    ("NRT", "SHI", 190, 1, "LCC"),
    ("NRT", "ISG", 205, 2, "LCC"),

    # --- 大阪伊丹 (ITM) 発着 ---
    ("ITM", "CTS", 110, 15, "幹線"),
    ("ITM", "HKD", 95, 2, "北海道"),
    ("ITM", "AOJ", 95, 6, "東北"),
    ("ITM", "MSJ", 90, 1, "東北"),
    ("ITM", "HNA", 85, 4, "東北"),
    ("ITM", "SDJ", 75, 14, "東北"),
    ("ITM", "AXT", 85, 6, "東北"),
    ("ITM", "GAJ", 75, 3, "東北"),
    ("ITM", "FKS", 70, 4, "東北"),
    ("ITM", "KIJ", 65, 8, "甲信越"),
    ("ITM", "MMJ", 60, 1, "甲信越"),
    ("ITM", "TJH", 40, 2, "近畿"),
    ("ITM", "OKI", 55, 1, "離島"),
    ("ITM", "IZO", 55, 5, "中国"),
    ("ITM", "MYJ", 55, 10, "四国"),
    ("ITM", "KCZ", 45, 7, "四国"),
    ("ITM", "FUK", 75, 12, "幹線"),
    ("ITM", "OIT", 60, 7, "九州"),
    ("ITM", "NGS", 75, 8, "九州"),
    ("ITM", "KMJ", 70, 10, "九州/天草"),
    ("ITM", "KMI", 65, 10, "九州"),
    ("ITM", "KOJ", 75, 12, "九州"),
    ("ITM", "KUM", 85, 1, "離島"),
    ("ITM", "ASJ", 100, 1, "離島"),
    ("ITM", "OKA", 130, 8, "幹線"),

    # --- 関西 (KIX) 発着 ---
    ("KIX", "CTS", 120, 10, "幹線/LCC"),
    ("KIX", "SDJ", 85, 4, "LCC"),
    ("KIX", "FUK", 75, 4, "LCC"),
    ("KIX", "NGS", 75, 2, "LCC"),
    ("KIX", "KMJ", 75, 2, "LCC"),
    ("KIX", "KMI", 70, 2, "LCC"),
    ("KIX", "KOJ", 75, 3, "LCC"),
    ("KIX", "ASJ", 100, 1, "LCC"),
    ("KIX", "OKA", 130, 12, "幹線/LCC"),
    ("KIX", "MMY", 150, 2, "沖縄離島"),
    ("KIX", "ISG", 160, 3, "沖縄離島"),

    # --- 神戸 (UKB) 発着 ---
    ("UKB", "CTS", 115, 6, "北海道"),
    ("UKB", "AOJ", 95, 1, "FDA"),
    ("UKB", "HNA", 85, 2, "FDA"),
    ("UKB", "SDJ", 80, 4, "東北"),
    ("UKB", "IBR", 75, 2, "関東"),
    ("UKB", "KIJ", 75, 2, "トキエア"),
    ("UKB", "MMJ", 60, 2, "FDA"),
    ("UKB", "KCZ", 45, 2, "FDA"),
    ("UKB", "NGS", 75, 3, "九州"),
    ("UKB", "KOJ", 75, 3, "九州"),
    ("UKB", "OKA", 130, 5, "沖縄"),
    ("UKB", "SHI", 150, 1, "沖縄離島"),

    # --- 中部 (NGO) 発着 ---
    ("NGO", "CTS", 105, 14, "幹線"),
    ("NGO", "HKD", 90, 1, "北海道"),
    ("NGO", "AKJ", 105, 1, "北海道"),
    ("NGO", "MMB", 110, 1, "北海道"),
    ("NGO", "AXT", 75, 2, "ORC/ANA"),
    ("NGO", "SDJ", 70, 6, "東北"),
    ("NGO", "KIJ", 65, 2, "トキエア"),
    ("NGO", "MYJ", 65, 3, "四国"),
    ("NGO", "FUK", 85, 12, "幹線"),
    ("NGO", "NGS", 85, 3, "九州"),
    ("NGO", "KMJ", 85, 3, "九州"),
    ("NGO", "OIT", 75, 3, "九州"),
    ("NGO", "KMI", 75, 4, "ORC/ANA"),
    ("NGO", "KOJ", 85, 6, "九州"),
    ("NGO", "OKA", 140, 10, "幹線"),
    ("NGO", "MMY", 160, 1, "沖縄離島"),
    ("NGO", "ISG", 170, 2, "沖縄離島"),

    # --- 県営名古屋 (NKM / FDA) 発着 ---
    ("NKM", "CTS", 100, 2, "FDA"),
    ("NKM", "OKD", 105, 2, "FDA"),
    ("NKM", "AOJ", 85, 3, "FDA"),
    ("NKM", "HNA", 75, 4, "FDA"),
    ("NKM", "GAJ", 65, 2, "FDA"),
    ("NKM", "KIJ", 60, 2, "FDA"),
    ("NKM", "IZO", 65, 2, "FDA"),
    ("NKM", "KCZ", 65, 2, "FDA"),
    ("NKM", "FUK", 85, 4, "FDA"),
    ("NKM", "KMJ", 85, 3, "FDA"),

    # --- 新千歳 (CTS) 発着（道内・地方幹線） ---
    ("CTS", "WKJ", 55, 2, "道内"),
    ("CTS", "MMB", 50, 6, "道内"),
    ("CTS", "KUH", 45, 3, "道内"),
    ("CTS", "SHB", 50, 3, "道内"),
    ("CTS", "HKD", 40, 2, "道内"),
    ("CTS", "RIS", 55, 1, "離島"),
    ("CTS", "AOJ", 50, 7, "東北"),
    ("CTS", "HNA", 55, 4, "東北"),
    ("CTS", "SDJ", 70, 14, "東北"),
    ("CTS", "AXT", 60, 6, "東北"),
    ("CTS", "FKS", 75, 2, "東北"),
    ("CTS", "KIJ", 80, 6, "甲信越"),
    ("CTS", "TOY", 90, 1, "北陸"),
    ("CTS", "KMQ", 95, 2, "北陸"),
    ("CTS", "MMJ", 95, 2, "FDA"),
    ("CTS", "FSZ", 105, 2, "FDA/ANA"),
    ("CTS", "IBR", 85, 2, "関東"),
    ("CTS", "OKJ", 120, 1, "中国"),
    ("CTS", "HIJ", 125, 2, "中国"),
    ("CTS", "FUK", 145, 8, "幹線"),
    ("CTS", "OKA", 215, 1, "沖縄"),

    # --- 札幌丘珠 (OKD) 発着 ---
    ("OKD", "HKD", 40, 7, "HAC"),
    ("OKD", "KUH", 45, 4, "HAC"),
    ("OKD", "RIS", 55, 2, "HAC"),
    ("OKD", "OIR", 45, 1, "HAC"),
    ("OKD", "SHB", 50, 2, "HAC"),
    ("OKD", "MMB", 50, 2, "HAC"),
    ("OKD", "MSJ", 55, 2, "HAC"),
    ("OKD", "AXT", 60, 2, "HAC"),
    ("OKD", "KIJ", 100, 2, "トキエア"),
    ("OKD", "FSZ", 105, 1, "FDA"),
    ("OKD", "MMJ", 95, 1, "FDA"),
    ("HKD", "OIR", 30, 1, "HAC"),

    # --- 仙台 (SDJ)・静岡 (FSZ)・茨城 (IBR) 地方路線 ---
    ("SDJ", "IZO", 90, 1, "FDA"),
    ("SDJ", "HIJ", 95, 3, "中国"),
    ("SDJ", "FUK", 115, 7, "九州"),
    ("SDJ", "OKA", 190, 1, "沖縄"),
    ("FSZ", "IZO", 75, 1, "FDA"),
    ("FSZ", "FUK", 95, 3, "FDA"),
    ("FSZ", "KMJ", 95, 1, "FDA"),
    ("FSZ", "KOJ", 95, 1, "FDA"),
    ("FSZ", "OKA", 160, 1, "沖縄"),
    ("IBR", "FUK", 115, 1, "九州"),
    ("IBR", "OKA", 175, 1, "沖縄"),

    # --- 福岡 (FUK) 発着（九州ハブ） ---
    ("FUK", "HNA", 115, 1, "FDA"),
    ("FUK", "KIJ", 100, 2, "FDA/IBEX"),
    ("FUK", "KMQ", 75, 2, "ORC"),
    ("FUK", "MMJ", 85, 2, "FDA"),
    ("FUK", "IZO", 55, 2, "JAC"),
    ("FUK", "TKS", 65, 2, "JAC"),
    ("FUK", "MYJ", 45, 6, "四国"),
    ("FUK", "KCZ", 55, 3, "四国"),
    ("FUK", "TSJ", 35, 4, "ORC/ANA"),
    ("FUK", "IKI", 30, 2, "離島"),
    ("FUK", "FUJ", 40, 3, "ORC/ANA"),
    ("FUK", "AXJ", 35, 3, "天草エアライン"),
    ("FUK", "KMI", 45, 12, "九州"),
    ("FUK", "KOJ", 45, 4, "九州"),
    ("FUK", "KUM", 60, 1, "JAC"),
    ("FUK", "ASJ", 70, 1, "JAC"),
    ("FUK", "OKA", 105, 18, "幹線"),
    ("FUK", "ISG", 125, 1, "沖縄離島"),

    # --- 九州・離島ローカル（長崎・熊本・鹿児島・奄美） ---
    ("NGS", "TSJ", 35, 4, "ORC"),
    ("NGS", "IKI", 30, 2, "ORC"),
    ("NGS", "FUJ", 30, 3, "ORC"),
    ("NGS", "OKA", 100, 1, "沖縄"),
    ("KMJ", "AXJ", 20, 1, "天草エアライン"),
    ("KMJ", "OKA", 95, 2, "沖縄"),
    ("KOJ", "TNE", 40, 4, "JAC"),
    ("KOJ", "KUM", 40, 5, "JAC"),
    ("KOJ", "ASJ", 55, 8, "JAC"),
    ("KOJ", "KKX", 65, 2, "JAC"),
    ("KOJ", "TKN", 70, 4, "JAC"),
    ("KOJ", "OKE", 80, 2, "JAC"),
    ("KOJ", "RNJ", 85, 1, "JAC"),
    ("KOJ", "OKA", 85, 5, "沖縄"),
    ("ASJ", "KKX", 20, 3, "JAC"),
    ("ASJ", "TKN", 35, 2, "JAC"),
    ("ASJ", "OKE", 40, 1, "JAC"),
    ("ASJ", "RNJ", 45, 1, "JAC"),
    ("ASJ", "OKA", 55, 2, "RAC/JAC"),

    # --- 那覇 (OKA)・沖縄離島 ---
    ("OKA", "KMQ", 145, 1, "北陸"),
    ("OKA", "OKJ", 125, 1, "中国"),
    ("OKA", "HIJ", 115, 2, "中国"),
    ("OKA", "IWK", 110, 1, "中国"),
    ("OKA", "TAK", 120, 1, "四国"),
    ("OKA", "MYJ", 110, 1, "四国"),
    ("OKA", "KKJ", 105, 1, "九州"),
    ("OKA", "KMI", 90, 2, "九州"),
    ("OKA", "OKE", 50, 1, "離島"),
    ("OKA", "RNJ", 40, 2, "離島"),
    ("OKA", "UEO", 35, 7, "沖縄離島"),
    ("OKA", "AGJ", 25, 2, "沖縄離島"),
    ("OKA", "KTD", 60, 2, "沖縄離島"),
    ("OKA", "MMD", 60, 2, "沖縄離島"),
    ("OKA", "MMY", 50, 16, "沖縄離島"),
    ("OKA", "ISG", 60, 16, "沖縄離島"),
    ("OKA", "OGN", 75, 2, "沖縄離島"),
    ("MMY", "TRA", 25, 2, "沖縄離島"),
    ("MMY", "ISG", 30, 2, "沖縄離島"),
    ("ISG", "HTR", 25, 1, "沖縄離島"),
    ("ISG", "OGN", 35, 3, "沖縄離島"),

    # --- 関東・甲信越・中国 離島コミューター ---
    ("CHOFU", "OIM", 25, 3, "新中央航空"),
    ("CHOFU", "NII", 40, 3, "新中央航空"),
    ("CHOFU", "KOZ", 45, 3, "新中央航空"),
    ("CHOFU", "MYE", 50, 3, "新中央航空"),
    ("KIJ", "SDS", 25, 2, "地域便"),
    ("IZO", "OKI", 30, 1, "JAC"),
]


def main():
    rows = []
    seen = set()
    for a, b, mins, cnt, src in DOMESTIC_AIR_ROUTES:
        for u, v in ((a, b), (b, a)):
            if (u, v) in seen:
                continue
            seen.add((u, v))
            rows.append({
                "from_code": u,
                "to_code": v,
                "flight_min": mins,
                "flights_count": cnt,
                "source": src,
            })

    rows.sort(key=lambda x: (x["from_code"], x["to_code"]))
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["from_code", "to_code", "flight_min", "flights_count", "source"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"出力完了: {OUT_CSV} ({len(rows)} 路線 / 片道 {len(rows)//2} ペア)")


if __name__ == "__main__":
    main()