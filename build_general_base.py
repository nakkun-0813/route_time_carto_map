#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
時間距離カルトマップ 汎用化フェーズ - ステップ1（離島港優先・BFS到達不可検出・羅臼町補正・空港アクセス路線名対応版）
"""

import csv
import json
import math
import urllib.request
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HABIS_DIR = (BASE_DIR / ".." / "Habis").resolve()
SOURCE_DIR = (HABIS_DIR / "source") if (HABIS_DIR / "source" / "municipalities.csv").exists() else (BASE_DIR / "source")

CSV_MUNICIPALITIES = SOURCE_DIR / "municipalities.csv"
CSV_STATION = SOURCE_DIR / "station20260731free.csv"
CSV_JOIN = SOURCE_DIR / "join20260914.csv"
CSV_LINE = SOURCE_DIR / "line20260618free.csv"
CSV_AIR_ROUTES = BASE_DIR / "source" / "air_routes.csv"
CSV_FERRY_ROUTES = BASE_DIR / "source" / "ferry_routes.csv"

OUT_JS = BASE_DIR / "general_base_data.js"

GEOJSON_URL = "https://raw.githubusercontent.com/dataofjapan/land/master/japan.geojson"
LOCAL_GEOJSON_CANDIDATES = [
    BASE_DIR / "japan.geojson",
    SOURCE_DIR / "japan.geojson",
    HABIS_DIR / "japan.geojson",
]

PREF_NAME_TO_CD = {
    "北海道": 1, "青森県": 2, "岩手県": 3, "宮城県": 4, "秋田県": 5,
    "山形県": 6, "福島県": 7, "茨城県": 8, "栃木県": 9, "群馬県": 10,
    "埼玉県": 11, "千葉県": 12, "東京都": 13, "神奈川県": 14, "新潟県": 15,
    "富山県": 16, "石川県": 17, "福井県": 18, "山梨県": 19, "長野県": 20,
    "岐阜県": 21, "静岡県": 22, "愛知県": 23, "三重県": 24, "滋賀県": 25,
    "京都府": 26, "大阪府": 27, "兵庫県": 28, "奈良県": 29, "和歌山県": 30,
    "鳥取県": 31, "島根県": 32, "岡山県": 33, "広島県": 34, "山口県": 35,
    "徳島県": 36, "香川県": 37, "愛媛県": 38, "高知県": 39, "福岡県": 40,
    "佐賀県": 41, "長崎県": 42, "熊本県": 43, "大分県": 44, "宮崎県": 45,
    "鹿児島県": 46, "沖縄県": 47,
}


def pref_to_block(pref_cd: int) -> int:
    """陸続きの5ブロックに分類（1:北海道, 2:本州, 3:四国, 4:九州, 5:沖縄）"""
    if pref_cd == 1:
        return 1
    if 2 <= pref_cd <= 35:
        return 2
    if 36 <= pref_cd <= 39:
        return 3
    if 40 <= pref_cd <= 46:
        return 4
    if pref_cd == 47:
        return 5
    return 0


ISLAND_AIRPORT_CODES = {
    "RIS", "OIR",
    "OIM", "NII", "KOZ", "MYE", "HAC",
    "SDS", "OKI",
    "TSJ", "IKI", "FUJ",
    "TNE", "KUM", "ASJ", "KKX", "TKN", "OKE", "RNJ",
    "UEO", "AGJ", "KJP", "KTD", "MMD", "MMY", "SHI", "TRA", "ISG", "HTR", "OGN",
}

AIRPORTS = [
    ("CTS", "新千歳空港", 42.7752, 141.6923, 1),
    ("OKD", "札幌丘珠空港", 43.1161, 141.3800, 1),
    ("HKD", "函館空港", 41.7700, 140.8219, 1),
    ("AKJ", "旭川空港", 43.6708, 142.4475, 1),
    ("WKJ", "稚内空港", 45.4042, 141.8008, 1),
    ("KUH", "たんちょう釧路空港", 43.0410, 144.1930, 1),
    ("OBO", "とかち帯広空港", 42.7333, 143.2172, 1),
    ("MMB", "女満別空港", 43.8806, 144.1640, 1),
    ("SHB", "根室中標津空港", 43.5775, 144.9600, 1),
    ("MBE", "オホーツク紋別空港", 44.3039, 143.4042, 1),
    ("RIS", "利尻空港", 45.2422, 141.1864, 1),
    ("OIR", "奥尻空港", 42.0717, 139.4328, 1),
    ("AOJ", "青森空港", 40.7347, 140.6908, 2),
    ("MSJ", "三沢空港", 40.7032, 141.3684, 2),
    ("HNA", "いわて花巻空港", 39.4286, 141.1353, 3),
    ("SDJ", "仙台空港", 38.1397, 140.9169, 4),
    ("AXT", "秋田空港", 39.6156, 140.2186, 5),
    ("ONJ", "大館能代空港", 40.1919, 140.3717, 5),
    ("GAJ", "山形空港", 38.4119, 140.3711, 6),
    ("SYO", "庄内空港", 38.8122, 139.7872, 6),
    ("FKS", "福島空港", 37.2275, 140.4308, 7),
    ("IBR", "茨城空港", 36.1811, 140.4153, 8),
    ("NRT", "成田国際空港", 35.7720, 140.3929, 12),
    ("HND", "羽田空港", 35.5494, 139.7798, 13),
    ("CHOFU", "調布飛行場", 35.6717, 139.5281, 13),
    ("OIM", "大島空港", 34.7820, 139.3603, 13),
    ("NII", "新島空港", 34.3694, 139.2686, 13),
    ("KOZ", "神津島空港", 34.1894, 139.1336, 13),
    ("MYE", "三宅島空港", 34.0736, 139.5603, 13),
    ("HAC", "八丈島空港", 33.1150, 139.7858, 13),
    ("KIJ", "新潟空港", 37.9558, 139.1114, 15),
    ("SDS", "佐渡空港", 38.0611, 138.4139, 15),
    ("TOY", "富山きときと空港", 36.6483, 137.1875, 16),
    ("KMQ", "小松空港", 36.3946, 136.4065, 17),
    ("NTQ", "のと里山空港", 37.2933, 136.9622, 17),
    ("MMJ", "信州まつもと空港", 36.1668, 137.9227, 20),
    ("FSZ", "富士山静岡空港", 34.7961, 138.1894, 22),
    ("NGO", "中部国際空港", 34.8584, 136.8054, 23),
    ("NKM", "県営名古屋空港", 35.2550, 136.9244, 23),
    ("ITM", "大阪国際空港（伊丹）", 34.7855, 135.4382, 27),
    ("KIX", "関西国際空港", 34.4347, 135.2441, 27),
    ("UKB", "神戸空港", 34.6328, 135.2239, 28),
    ("TJH", "コウノトリ但馬空港", 35.5128, 134.7869, 28),
    ("SHM", "南紀白浜空港", 33.6622, 135.3644, 30),
    ("TTJ", "鳥取砂丘コナン空港", 35.5301, 134.1666, 31),
    ("YGJ", "米子鬼太郎空港", 35.4922, 133.2364, 31),
    ("IZO", "出雲縁結び空港", 35.4136, 132.8900, 32),
    ("IWJ", "萩・石見空港", 34.6764, 131.7903, 32),
    ("OKI", "隠岐世界ジオパーク空港", 36.1783, 133.3233, 32),
    ("OKJ", "岡山桃太郎空港", 34.7569, 133.8553, 33),
    ("HIJ", "広島空港", 34.4361, 132.9194, 34),
    ("IWK", "岩国錦帯橋空港", 34.1439, 132.2358, 35),
    ("UBJ", "山口宇部空港", 33.9300, 131.2786, 35),
    ("TKS", "徳島阿波おどり空港", 34.1328, 134.6067, 36),
    ("TAK", "高松空港", 34.2142, 134.0156, 37),
    ("MYJ", "松山空港", 33.8272, 132.6997, 38),
    ("KCZ", "高知龍馬空港", 33.5461, 133.6694, 39),
    ("FUK", "福岡空港", 33.5859, 130.4507, 40),
    ("KKJ", "北九州空港", 33.8459, 131.0347, 40),
    ("HSG", "九州佐賀国際空港", 33.1497, 130.3022, 41),
    ("NGS", "長崎空港", 32.9169, 129.9136, 42),
    ("TSJ", "対馬やまねこ空港", 34.2849, 129.3306, 42),
    ("IKI", "壱岐空港", 33.7490, 129.7854, 42),
    ("FUJ", "五島つばき空港", 32.6663, 128.8328, 42),
    ("KMJ", "阿蘇くまもと空港", 32.8373, 130.8551, 43),
    ("AXJ", "天草飛行場", 32.4822, 130.1589, 43),
    ("OIT", "大分空港", 33.4794, 131.7372, 44),
    ("KMI", "宮崎ブーゲンビリア空港", 31.8772, 131.4486, 45),
    ("KOJ", "鹿児島空港", 31.8034, 130.7194, 46),
    ("TNE", "種子島空港", 30.6051, 130.9917, 46),
    ("KUM", "屋久島空港", 30.3856, 130.6590, 46),
    ("ASJ", "奄美空港", 28.4306, 129.7125, 46),
    ("KKX", "喜界空港", 28.3214, 129.9281, 46),
    ("TKN", "徳之島子宝空港", 27.8364, 128.8813, 46),
    ("OKE", "沖永良部空港", 27.4316, 128.7056, 46),
    ("RNJ", "与論空港", 27.0439, 128.4017, 46),
    ("OKA", "那覇空港", 26.1958, 127.6459, 47),
    ("UEO", "久米島空港", 26.3635, 126.7138, 47),
    ("AGJ", "粟国空港", 26.5928, 127.2403, 47),
    ("KJP", "慶良間空港", 26.1683, 127.2933, 47),
    ("KTD", "北大東空港", 25.9447, 131.3269, 47),
    ("MMD", "南大東空港", 25.8465, 131.2635, 47),
    ("MMY", "宮古空港", 24.7828, 125.2951, 47),
    ("SHI", "みやこ下地島空港", 24.8267, 125.1447, 47),
    ("TRA", "多良間空港", 24.6539, 124.6753, 47),
    ("ISG", "新石垣空港", 24.3964, 124.2450, 47),
    ("HTR", "波照間空港", 24.0583, 123.8039, 47),
    ("OGN", "与那国空港", 24.4675, 122.9789, 47),
]

SHINKANSEN_LINES = {
    "東海道新幹線": [
        ("東京", 13), ("品川", 13), ("新横浜", 14), ("小田原", 14), ("熱海", 22),
        ("三島", 22), ("新富士", 22), ("静岡", 22), ("掛川", 22), ("浜松", 22),
        ("豊橋", 23), ("三河安城", 23), ("名古屋", 23), ("岐阜羽島", 21), ("米原", 25),
        ("京都", 26), ("新大阪", 27),
    ],
    "山陽新幹線": [
        ("新大阪", 27), ("新神戸", 28), ("西明石", 28), ("姫路", 28), ("相生", 28),
        ("岡山", 33), ("新倉敷", 33), ("福山", 34), ("新尾道", 34), ("三原", 34),
        ("東広島", 34), ("広島", 34), ("新岩国", 35), ("徳山", 35), ("新山口", 35),
        ("厚狭", 35), ("新下関", 35), ("小倉", 40), ("博多", 40),
    ],
    "九州新幹線": [
        ("博多", 40), ("新鳥栖", 41), ("久留米", 40), ("筑後船小屋", 40), ("新大牟田", 40),
        ("新玉名", 43), ("熊本", 43), ("新八代", 43), ("新水俣", 43), ("出水", 46),
        ("川内", 46), ("鹿児島中央", 46),
    ],
    "西九州新幹線": [
        ("武雄温泉", 41), ("嬉野温泉", 41), ("新大村", 42), ("諫早", 42), ("長崎", 42),
    ],
    "東北新幹線": [
        ("東京", 13), ("上野", 13), ("大宮", 11), ("小山", 9), ("宇都宮", 9),
        ("那須塩原", 9), ("新白河", 7), ("郡山", 7), ("福島", 7), ("白石蔵王", 4),
        ("仙台", 4), ("古川", 4), ("くりこま高原", 4), ("一ノ関", 3), ("水沢江刺", 3),
        ("北上", 3), ("新花巻", 3), ("盛岡", 3), ("いわて沼宮内", 3), ("二戸", 3),
        ("八戸", 2), ("七戸十和田", 2), ("新青森", 2),
    ],
    "北海道新幹線": [
        ("新青森", 2), ("奥津軽いまべつ", 2), ("木古内", 1), ("新函館北斗", 1),
    ],
    "上越新幹線": [
        ("大宮", 11), ("熊谷", 11), ("本庄早稲田", 11), ("高崎", 10), ("上毛高原", 10),
        ("越後湯沢", 15), ("浦佐", 15), ("長岡", 15), ("燕三条", 15), ("新潟", 15),
    ],
    "北陸新幹線": [
        ("高崎", 10), ("安中榛名", 10), ("軽井沢", 20), ("佐久平", 20), ("上田", 20),
        ("長野", 20), ("飯山", 20), ("上越妙高", 15), ("糸魚川", 15), ("黒部宇奈月温泉", 16),
        ("富山", 16), ("新高岡", 16), ("金沢", 17), ("小松", 17), ("加賀温泉", 17),
        ("芦原温泉", 18), ("福井", 18), ("越前たけふ", 18), ("敦賀", 18),
    ],
    "山形新幹線": [
        ("福島", 7), ("米沢", 6), ("高畠", 6), ("赤湯", 6), ("かみのやま温泉", 6),
        ("山形", 6), ("天童", 6), ("さくらんぼ東根", 6), ("村山", 6), ("大石田", 6), ("新庄", 6),
    ],
    "秋田新幹線": [
        ("盛岡", 3), ("雫石", 3), ("田沢湖", 5), ("角館", 5), ("大曲", 5), ("秋田", 5),
    ],
}

SHINKANSEN_EXPRESS_BYPASSES = [
    (("東京", 13), ("品川", 13), 7.0),
    (("品川", 13), ("新横浜", 14), 11.0),
    (("新横浜", 14), ("名古屋", 23), 78.0),
    (("名古屋", 23), ("京都", 26), 34.0),
    (("京都", 26), ("新大阪", 27), 14.0),
    (("新大阪", 27), ("新神戸", 28), 12.0),
    (("新神戸", 28), ("岡山", 33), 32.0),
    (("岡山", 33), ("広島", 34), 36.0),
    (("広島", 34), ("小倉", 40), 44.0),
    (("小倉", 40), ("博多", 40), 15.0),
    (("博多", 40), ("熊本", 43), 32.0),
    (("熊本", 43), ("鹿児島中央", 46), 43.0),
    (("東京", 13), ("大宮", 11), 23.0),
    (("大宮", 11), ("仙台", 4), 68.0),
    (("仙台", 4), ("盛岡", 3), 39.0),
    (("盛岡", 3), ("新青森", 2), 49.0),
    (("新青森", 2), ("新函館北斗", 1), 57.0),
    (("大宮", 11), ("高崎", 10), 23.0),
    (("大宮", 11), ("新潟", 15), 75.0),
    (("大宮", 11), ("長野", 20), 55.0),
    (("長野", 20), ("富山", 16), 45.0),
    (("富山", 16), ("金沢", 17), 20.0),
    (("金沢", 17), ("福井", 18), 25.0),
    (("福井", 18), ("敦賀", 18), 21.0),
]

AIRPORT_EXPRESS_LINKS = [
    ("CTS", "札幌", 1, 37.0, "JR快速エアポート"),
    ("HND", "品川", 13, 15.0, "京急空港線"),
    ("HND", "浜松町", 13, 13.0, "東京モノレール"),
    ("NRT", "日暮里", 13, 36.0, "京成スカイライナー"),
    ("NRT", "東京", 13, 53.0, "JR成田エクスプレス"),
    ("NGO", "名古屋", 23, 28.0, "名鉄空港線（ミュースカイ）"),
    ("KIX", "天王寺", 27, 35.0, "JR関空特急はるか"),
    ("KIX", "新大阪", 27, 50.0, "JR関空特急はるか"),
    ("KIX", "難波", 27, 34.0, "南海空港線（ラピート）"),
    ("ITM", "大阪", 27, 25.0, "大阪空港リムジンバス"),
    ("UKB", "三ノ宮", 28, 18.0, "ポートライナー"),
    ("FUK", "博多", 40, 5.0, "福岡市地下鉄空港線"),
    ("SDJ", "仙台", 4, 17.0, "仙台空港アクセス線"),
    ("OKA", "県庁前", 47, 13.0, "ゆいレール"),
]
# (起点ラベル, (緯度, 経度), 着点ラベル, (緯度, 経度), 走行分, バッファ分, 路線表示名)
HIGHWAY_BUS_ROUTES = [
    # 1. 東京湾アクアライン系
    ("横浜駅", (35.4658, 139.6223), "木更津駅", (35.3812, 139.9261), 50, 12, "高速バス（アクアライン）"),
    ("横浜駅", (35.4658, 139.6223), "袖ヶ浦/市原", (35.4300, 139.9560), 45, 12, "高速バス（アクアライン）"),
    ("川崎駅", (35.5314, 139.6969), "木更津駅", (35.3812, 139.9261), 40, 12, "高速バス（アクアライン）"),
    ("羽田空港", (35.5494, 139.7798), "木更津駅", (35.3812, 139.9261), 40, 12, "高速バス（アクアライン）"),
    ("羽田空港", (35.5494, 139.7798), "君津駅", (35.3338, 139.8953), 55, 12, "高速バス（アクアライン）"),
    ("羽田空港", (35.5494, 139.7798), "館山駅", (34.9964, 139.8617), 100, 15, "高速バス（アクアライン）"),
    ("品川駅", (35.6285, 139.7388), "木更津駅", (35.3812, 139.9261), 55, 12, "高速バス（アクアライン）"),

    # 2. 瀬戸大橋系
    ("岡山駅", (34.6664, 133.9185), "高松駅", (34.3507, 134.0466), 65, 12, "高速バス（瀬戸大橋）"),
    ("岡山駅", (34.6664, 133.9185), "坂出駅", (34.3128, 133.8569), 55, 12, "高速バス（瀬戸大橋）"),
    ("児島駅", (34.4638, 133.8066), "坂出駅", (34.3128, 133.8569), 25, 10, "高速バス（瀬戸大橋）"),

    # 3. 明石海峡大橋系
    ("神戸三宮", (34.6937, 135.1955), "洲本", (34.3426, 134.8994), 70, 12, "高速バス（明石海峡大橋）"),
    ("高速舞子", (34.6335, 135.0342), "洲本", (34.3426, 134.8994), 55, 12, "高速バス（明石海峡大橋）"),
    ("大阪駅", (34.7025, 135.4959), "洲本", (34.3426, 134.8994), 90, 15, "高速バス（明石海峡大橋）"),
    ("神戸三宮", (34.6937, 135.1955), "徳島駅", (34.0745, 134.5513), 85, 15, "高速バス（明石海峡大橋）"),
    ("大阪駅", (34.7025, 135.4959), "徳島駅", (34.0745, 134.5513), 130, 15, "高速バス（明石海峡大橋）"),

    # 4. しまなみ海道系
    ("尾道駅", (34.4046, 133.1932), "因島/生口島", (34.3075, 133.0885), 40, 12, "高速バス（しまなみ海道）"),
    ("尾道駅", (34.4046, 133.1932), "大三島/伯方島", (34.2481, 133.0044), 55, 12, "高速バス（しまなみ海道）"),
    ("尾道駅", (34.4046, 133.1932), "今治駅", (34.0649, 132.9935), 75, 12, "高速バス（しまなみ海道）"),
    ("福山駅", (34.4892, 133.3612), "今治駅", (34.0649, 132.9935), 90, 15, "高速バス（しまなみ海道）"),

    # 5. 関門海峡系
    ("下関駅", (33.9506, 130.9219), "小倉駅", (33.8867, 130.8825), 25, 10, "高速バス（関門海峡）"),
    ("下関駅", (33.9506, 130.9219), "博多駅", (33.5902, 130.4207), 90, 15, "高速バス（関門海峡）"),

    # 6. 都市間・山越え高速バス系
    ("バスタ新宿", (35.6886, 139.7006), "甲府駅", (35.6672, 138.5689), 120, 20, "高速バス（中央道）"),
    ("バスタ新宿", (35.6886, 139.7006), "松本駅", (36.2308, 137.9643), 180, 20, "高速バス（中央道）"),
    ("バスタ新宿", (35.6886, 139.7006), "長野駅", (36.6431, 138.1887), 225, 25, "高速バス（関越・上信越）"),
    ("バスタ新宿", (35.6886, 139.7006), "新潟駅", (37.9120, 139.0618), 300, 25, "高速バス（関越道）"),
    ("大阪駅", (34.7025, 135.4959), "鳥取駅", (35.4937, 134.2259), 170, 20, "高速バス（山陰）"),
    ("大阪駅", (34.7025, 135.4959), "米子駅", (35.4233, 133.3369), 210, 20, "高速バス（山陰）"),
    ("大阪駅", (34.7025, 135.4959), "松江駅", (35.4641, 133.0638), 255, 25, "高速バス（山陰）"),
    ("岡山駅", (34.6664, 133.9185), "米子駅", (35.4233, 133.3369), 140, 15, "高速バス（岡山・山陰）"),
    ("岡山駅", (34.6664, 133.9185), "松江駅", (35.4641, 133.0638), 185, 20, "高速バス（岡山・山陰）"),
    ("名古屋駅", (35.1709, 136.8815), "高山駅", (36.1408, 137.2513), 150, 20, "高速バス（飛騨）"),
    ("名古屋駅", (35.1709, 136.8815), "飯田駅", (35.5194, 137.8213), 110, 15, "高速バス（中央道）"),
]
PRESETS = [
    {"name": "東京駅", "lat": 35.6812, "lon": 139.7671},
    {"name": "札幌駅", "lat": 43.0687, "lon": 141.3508},
    {"name": "仙台駅", "lat": 38.2601, "lon": 140.8824},
    {"name": "大宮駅", "lat": 35.9063, "lon": 139.6240},
    {"name": "横浜駅", "lat": 35.4658, "lon": 139.6223},
    {"name": "名古屋駅", "lat": 35.1709, "lon": 136.8815},
    {"name": "金沢駅", "lat": 36.5781, "lon": 136.6482},
    {"name": "京都駅", "lat": 34.9858, "lon": 135.7588},
    {"name": "大阪駅", "lat": 34.7025, "lon": 135.4959},
    {"name": "広島駅", "lat": 34.3977, "lon": 132.4754},
    {"name": "松江駅", "lat": 35.4641, "lon": 133.0637},
    {"name": "博多駅", "lat": 33.5897, "lon": 130.4207},
    {"name": "ハービスOSAKA", "lat": 34.6997, "lon": 135.4936},
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def norm_cd(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return s[:-2] if s.endswith(".0") else s


def read_csv_rows(path: Path):
    for enc in ("utf-8-sig", "cp932", "utf-8"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                reader = csv.DictReader(f)
                headers = [h.strip() for h in (reader.fieldnames or [])]
                rows = [
                    {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k is not None}
                    for row in reader
                ]
                return headers, rows
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"CSVの文字コードを判定できませんでした: {path}")


def bus_time_min(dist_km: float) -> float:
    return 5.0 + (dist_km * 1.3 / 25.0) * 60.0


def parse_bool(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes", "t")


def build_network():
    print(f"[1/4] 路線・駅データを読み込み中... ({SOURCE_DIR})")
    _, lines_raw = read_csv_rows(CSV_LINE)
    _, stations_raw = read_csv_rows(CSV_STATION)
    join_headers, joins_raw = read_csv_rows(CSV_JOIN)

    line_info = {}
    for r in lines_raw:
        lcd = norm_cd(r.get("line_cd"))
        if lcd:
            lname = r.get("line_name", "")
            line_info[lcd] = {"name": lname, "is_shinkansen": ("新幹線" in lname)}

    # nodes: [name, lat, lon, type(0:駅, 1:本土空港, 2:離島空港, 3:港), pref_cd]
    nodes = []
    adj = []
    line_names = []
    line_name_to_id = {}

    def get_line_id(name: str) -> int:
        key = name or "その他"
        if key not in line_name_to_id:
            line_name_to_id[key] = len(line_names)
            line_names.append(key)
        return line_name_to_id[key]

    def add_node(name, lat, lon, ntype, pref_cd):
        idx = len(nodes)
        nodes.append([name, round(lat, 5), round(lon, 5), ntype, pref_cd])
        adj.append({})
        return idx

    def add_edge(u, v, cost_min, mode, line_name=""):
        if u == v:
            return
        c = round(max(1.0, cost_min), 1)
        lid = get_line_id(line_name)
        if v not in adj[u] or c < adj[u][v][0]:
            adj[u][v] = (c, mode, lid)
        if u not in adj[v] or c < adj[v][u][0]:
            adj[v][u] = (c, mode, lid)

    st_cd_to_idx = {}
    st_line_cd = []
    group_to_indices = defaultdict(list)
    line_stations = defaultdict(list)
    name_pref_to_indices = defaultdict(list)

    for r in stations_raw:
        if norm_cd(r.get("e_status", "0")) != "0":
            continue
        lcd = norm_cd(r.get("line_cd"))
        scd = norm_cd(r.get("station_cd"))
        sgcd = norm_cd(r.get("station_g_cd"))
        sname = r.get("station_name", "")
        try:
            lat = float(r["lat"])
            lon = float(r["lon"])
            pref_cd = int(float(r["pref_cd"]))
        except (ValueError, KeyError):
            continue

        idx = add_node(sname, lat, lon, 0, pref_cd)
        st_cd_to_idx[scd] = idx
        st_line_cd.append(lcd)
        name_pref_to_indices[(sname, pref_cd)].append(idx)
        if sgcd:
            group_to_indices[sgcd].append(idx)

        try:
            esort = int(float(r.get("e_sort", "0") or "0"))
        except ValueError:
            esort = idx
        line_stations[lcd].append((esort, idx))

    pure_station_count = len(nodes)

    def calc_rail_cost(u, v, lcd):
        dist = haversine_km(nodes[u][1], nodes[u][2], nodes[v][1], nodes[v][2])
        if line_info.get(lcd, {}).get("is_shinkansen", False):
            return (dist / 220.0) * 60.0 + 0.8, 1
        if dist >= 3.0:
            return (dist / 65.0) * 60.0 + 0.5, 0
        return (dist / 52.0) * 60.0 + 0.5, 0

    col_s1 = "station_cd1" if "station_cd1" in join_headers else join_headers[1]
    col_s2 = "station_cd2" if "station_cd2" in join_headers else join_headers[2]
    col_lc = "line_cd" if "line_cd" in join_headers else join_headers[0]

    rail_edges = 0
    lines_with_join = set()
    for r in joins_raw:
        s1, s2 = norm_cd(r.get(col_s1)), norm_cd(r.get(col_s2))
        if s1 not in st_cd_to_idx or s2 not in st_cd_to_idx:
            continue
        u, v = st_cd_to_idx[s1], st_cd_to_idx[s2]
        lcd = norm_cd(r.get(col_lc)) or st_line_cd[u]
        cost, mode = calc_rail_cost(u, v, lcd)
        lname = line_info.get(lcd, {}).get("name", "在来線")
        add_edge(u, v, cost, mode, lname)
        lines_with_join.add(lcd)
        rail_edges += 1

    for lcd, st_list in line_stations.items():
        if lcd in lines_with_join or len(st_list) < 2:
            continue
        st_list.sort(key=lambda x: x[0])
        lname = line_info.get(lcd, {}).get("name", "在来線")
        for i in range(len(st_list) - 1):
            u, v = st_list[i][1], st_list[i + 1][1]
            if haversine_km(nodes[u][1], nodes[u][2], nodes[v][1], nodes[v][2]) <= 120.0:
                cost, mode = calc_rail_cost(u, v, lcd)
                add_edge(u, v, cost, mode, lname)
                rail_edges += 1

    for indices in group_to_indices.values():
        if len(indices) > 1:
            for i in range(len(indices)):
                for j in range(i + 1, len(indices)):
                    add_edge(indices[i], indices[j], 4.0, 2, "乗換")

    grid_step = 0.005
    st_grid = defaultdict(list)
    for i in range(pure_station_count):
        st_grid[(int(nodes[i][2] / grid_step), int(nodes[i][1] / grid_step))].append(i)

    for i in range(pure_station_count):
        lat1, lon1 = nodes[i][1], nodes[i][2]
        gx, gy = int(lon1 / grid_step), int(lat1 / grid_step)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in st_grid.get((gx + dx, gy + dy), ()):
                    if j <= i or st_line_cd[i] == st_line_cd[j] or j in adj[i]:
                        continue
                    if haversine_km(lat1, lon1, nodes[j][1], nodes[j][2]) <= 0.40:
                        add_edge(i, j, 6.0, 2, "徒歩乗換")

    def find_station_idx(sname, pref_cd):
        cands = name_pref_to_indices.get((sname, pref_cd), [])
        return cands[0] if cands else -1

    shink_edges = 0
    for lname, st_list in SHINKANSEN_LINES.items():
        speed = 130.0 if lname in ("山形新幹線", "秋田新幹線") else 210.0
        resolved = [idx for idx in (find_station_idx(sn, pc) for sn, pc in st_list) if idx >= 0]
        for i in range(len(resolved) - 1):
            u, v = resolved[i], resolved[i + 1]
            dist = haversine_km(nodes[u][1], nodes[u][2], nodes[v][1], nodes[v][2])
            add_edge(u, v, (dist / speed) * 60.0 + 1.5, 1, lname)
            shink_edges += 1

    for (s1, p1), (s2, p2), mins in SHINKANSEN_EXPRESS_BYPASSES:
        u, v = find_station_idx(s1, p1), find_station_idx(s2, p2)
        if u >= 0 and v >= 0:
            add_edge(u, v, mins, 1, "新幹線（速達）")
            shink_edges += 1

    # 主要航路（ferry_routes.csv）の港ノード＆航路エッジ注入
    ferry_edges = 0
    port_key_to_idx = {}
    if CSV_FERRY_ROUTES.exists():
        _, ferry_rows = read_csv_rows(CSV_FERRY_ROUTES)

        def get_or_add_port(pname, lat, lon, pref_cd):
            key = (pname, pref_cd)
            if key in port_key_to_idx:
                return port_key_to_idx[key]
            p_idx = add_node(pname, lat, lon, 3, pref_cd)
            port_key_to_idx[key] = p_idx
            p_blk = pref_to_block(pref_cd)
            best_s, best_d = -1, float("inf")
            for s_idx in range(pure_station_count):
                if pref_to_block(nodes[s_idx][4]) != p_blk:
                    continue
                d = haversine_km(lat, lon, nodes[s_idx][1], nodes[s_idx][2])
                if d < best_d:
                    best_d, best_s = d, s_idx
            if best_s >= 0 and best_d <= 15.0:
                add_edge(p_idx, best_s, 5.0 if best_d < 0.8 else bus_time_min(best_d), 4, "港連絡バス")
            return p_idx

        for r in ferry_rows:
            u = get_or_add_port(r["port1"], float(r["lat1"]), float(r["lon1"]), int(r["pref1"]))
            v = get_or_add_port(r["port2"], float(r["lat2"]), float(r["lon2"]), int(r["pref2"]))
            add_edge(u, v, float(r["ferry_min"]) + 15.0, 4, r.get("note") or "フェリー・高速船")
            ferry_edges += 1
    # 鉄道駅・既存港がない島嶼部の高速バス拠点ノードを登録（rail_node_count確定前に入れる）
    add_node("洲本バスセンター", 34.3426, 134.8994, 3, 28)
    add_node("大三島・伯方島BS", 34.2481, 133.0044, 3, 38)

    rail_node_count = len(nodes)
    print(f"  -> 駅+港ノード: {rail_node_count}, 鉄道エッジ: {rail_edges}, 新幹線: {shink_edges}, 航路: {ferry_edges}")

    print("[2/4] 国内全89空港と空路・空港アクセス線を構築中...")
    airport_list = []
    code_to_aidx = {}

    for code, name, lat, lon, pref_cd in AIRPORTS:
        is_island_ap = (code in ISLAND_AIRPORT_CODES)
        ntype = 2 if is_island_ap else 1
        a_idx = add_node(name, lat, lon, ntype, pref_cd)
        code_to_aidx[code] = (a_idx, lat, lon, is_island_ap)
        airport_list.append((a_idx, code, lat, lon, pref_cd, is_island_ap))

        if is_island_ap:
            continue

        a_blk = pref_to_block(pref_cd)
        cands = []
        for s_idx in range(pure_station_count):
            if pref_to_block(nodes[s_idx][4]) != a_blk:
                continue
            s_lat, s_lon, s_pref = nodes[s_idx][1], nodes[s_idx][2], nodes[s_idx][4]
            if abs(lat - s_lat) > 0.6 or abs(lon - s_lon) > 0.6:
                continue
            d = haversine_km(lat, lon, s_lat, s_lon)
            if d > 35.0:
                continue
            score = d if s_pref == pref_cd else (d + 2.5)
            cands.append((score, d, s_idx))
        cands.sort(key=lambda x: x[0])

        for _, d, s_idx in cands[:2]:
            add_edge(a_idx, s_idx, 6.0 if d < 1.2 else bus_time_min(d), 4, "空港連絡バス")

    for ap_code, st_name, pref_cd, mins, link_name in AIRPORT_EXPRESS_LINKS:
        if ap_code in code_to_aidx:
            s_idx = find_station_idx(st_name, pref_cd)
            if s_idx >= 0:
                add_edge(code_to_aidx[ap_code][0], s_idx, mins, 0, link_name)

    if not CSV_AIR_ROUTES.exists():
        raise SystemExit(f"エラー: {CSV_AIR_ROUTES} が見つかりません。先に build_air_routes_csv.py を実行してください。")

    _, air_rows = read_csv_rows(CSV_AIR_ROUTES)
    air_edges = 0
    for r in air_rows:
        c1, c2 = r.get("from_code", "").upper(), r.get("to_code", "").upper()
        if c1 not in code_to_aidx or c2 not in code_to_aidx or c1 == c2:
            continue
        fmin = float(r["flight_min"])
        fcnt = int(float(r.get("flights_count", "3") or "3"))
        u, _, _, isl1 = code_to_aidx[c1]
        v, _, _, isl2 = code_to_aidx[c2]
        overhead = 45.0 if ((isl1 or isl2) and fmin <= 55.0) else 65.0
        freq_penalty = 15.0 if fcnt <= 2 else 0.0
        add_edge(u, v, fmin + overhead + freq_penalty, 3, "空路")
        air_edges += 1

    print(f"  -> 実在空路エッジ: {air_edges}本, 路線名マスター: {len(line_names)}件")
# 高速バス・海峡横断ルートの補完エッジを追加
    def find_nearest_node_idx(lat: float, lon: float, max_km: float = 8.0):
        best_i, best_d = -1, float("inf")
        for i, nd in enumerate(nodes):
            # nd = [name, lat, lon, ntype, pref_cd]
            if abs(lat - nd[1]) > 0.15 or abs(lon - nd[2]) > 0.15:
                continue
            d = haversine_km(lat, lon, nd[1], nd[2])
            if d < best_d:
                best_d, best_i = d, i
        return (best_i, best_d) if best_d <= max_km else (-1, best_d)

    bus_edges = 0
    for o_lbl, (o_lat, o_lon), d_lbl, (d_lat, d_lon), t_min, buf_min, lname in HIGHWAY_BUS_ROUTES:
        u, u_d = find_nearest_node_idx(o_lat, o_lon, max_km=8.0)
        v, v_d = find_nearest_node_idx(d_lat, d_lon, max_km=8.0)
        if u < 0 or v < 0 or u == v:
            print(f"  [BUS SKIP] {o_lbl}({u_d:.1f}km) <-> {d_lbl}({v_d:.1f}km)")
            continue
        # 既存のバス・航路系と同じ mode=4 を使えばフロントエンド改修なしで動作します
        add_edge(u, v, float(t_min + buf_min), 4, lname)
        bus_edges += 1
    print(f"  -> 高速バス補完エッジ: {bus_edges}/{len(HIGHWAY_BUS_ROUTES)}本")
    
    # 全国1,741市町村の最寄り駅(港)・最寄り空港を事前固定
    print("[3/4] 1,741市町村をマッピング中（離島は島内空港25km制限＆港優先）...")
    _, munis_raw = read_csv_rows(CSV_MUNICIPALITIES)
    munis = []

    for r in munis_raw:
        if not r.get("lat") or not r.get("lon"):
            continue
        pref_name, city_name = r.get("pref", ""), r.get("city", "")
        lat, lon = float(r["lat"]), float(r["lon"])
        is_island = parse_bool(r.get("is_island", "False"))
        if city_name == "羅臼町":
            is_island = False
        pref_cd = PREF_NAME_TO_CD.get(pref_name, 0)
        m_blk = pref_to_block(pref_cd)

        best_st_idx, best_st_score, best_st_dist = -1, float("inf"), float("inf")

        if is_island:
            # 離島はまず 25km 以内の「港(ntype==3)」を最優先で探す（海越え駅ワープ防止）
            for s_idx in range(pure_station_count, rail_node_count):
                nd = nodes[s_idx]
                if abs(lat - nd[1]) > 0.35 or abs(lon - nd[2]) > 0.35:
                    continue
                d = haversine_km(lat, lon, nd[1], nd[2])
                if d <= 25.0 and d < best_st_dist:
                    best_st_dist, best_st_idx = d, s_idx

            # 港がなければ 25km 以内の駅を探す（沖縄本島など）
            if best_st_idx < 0:
                for s_idx in range(pure_station_count):
                    nd = nodes[s_idx]
                    if abs(lat - nd[1]) > 0.35 or abs(lon - nd[2]) > 0.35:
                        continue
                    d = haversine_km(lat, lon, nd[1], nd[2])
                    if d <= 25.0 and d < best_st_dist:
                        best_st_dist, best_st_idx = d, s_idx
        else:
            for s_idx in range(rail_node_count):
                nd = nodes[s_idx]
                if m_blk != 0 and pref_to_block(nd[4]) != m_blk:
                    continue
                if abs(lat - nd[1]) > 3.5 or abs(lon - nd[2]) > 3.5:
                    continue
                d = haversine_km(lat, lon, nd[1], nd[2])
                score = d if (pref_cd == 0 or nd[4] == pref_cd) else (d + 2.5)
                if score < best_st_score:
                    best_st_score, best_st_dist, best_st_idx = score, d, s_idx

        best_ap_idx, best_ap_score, best_ap_dist = -1, float("inf"), float("inf")
        for a_idx, code_ap, a_lat, a_lon, a_pref, is_island_ap in airport_list:
            if not is_island:
                if is_island_ap or code_ap == "CHOFU":
                    continue
                if m_blk != 0 and pref_to_block(a_pref) != m_blk:
                    continue
            d = haversine_km(lat, lon, a_lat, a_lon)
            score = d if (pref_cd == 0 or a_pref == pref_cd) else (d + 2.5)
            if score < best_ap_score:
                best_ap_score, best_ap_dist, best_ap_idx = score, d, a_idx

        # 離島は「島内に空港がある場合（25km以内）」のみ空港を認める
        max_ap_dist = 25.0 if is_island else 80.0
        if best_ap_dist > max_ap_dist:
            best_ap_idx, ap_acc = -1, 9999.0
        else:
            ap_acc = bus_time_min(best_ap_dist)

        st_acc = bus_time_min(best_st_dist) if best_st_idx >= 0 else 9999.0

        munis.append({
            "cd": r.get("code", ""),
            "p": pref_name,
            "c": city_name,
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "isl": 1 if is_island else 0,
            "blk": m_blk,
            "st": best_st_idx,
            "sta": round(st_acc, 1),
            "ap": best_ap_idx,
            "apa": round(ap_acc, 1),
        })

    # 東京駅からBFSで到達可能ノードを全探索し、「実際に到達不可な市町村」をあぶり出す
    tokyo_idx = find_station_idx("東京", 13)
    reachable = set()
    if tokyo_idx >= 0:
        stack = [tokyo_idx]
        reachable.add(tokyo_idx)
        while stack:
            u = stack.pop()
            for v in adj[u].keys():
                if v not in reachable:
                    reachable.add(v)
                    stack.append(v)

    unreachable_munis = []
    for m in munis:
        ok_st = (m["st"] >= 0 and m["st"] in reachable)
        ok_ap = (m["ap"] >= 0 and m["ap"] in reachable)
        if not ok_st and not ok_ap:
            reason = "最寄りなし" if (m["st"] < 0 and m["ap"] < 0) else "最寄りノードが孤立（路線なし）"
            unreachable_munis.append(f"{m['p']} {m['c']} ({m['lat']}, {m['lon']}) [{reason}]")

    print(f"  -> 市町村マッピング完了: {len(munis)} 件 (到達可能: {len(munis) - len(unreachable_munis)} 件)")
    if unreachable_munis:
        print(f"  [!] 到達不可の市町村 ({len(unreachable_munis)}件):")
        for msg in unreachable_munis:
            print(f"      - {msg}")

    adj_compact = [[[v, c, m, lid] for v, (c, m, lid) in edge_dict.items()] for edge_dict in adj]

    return {
        "nodes": nodes,
        "adj": adj_compact,
        "lines": line_names,
        "munis": munis,
        "presets": PRESETS,
        "rail_count": rail_node_count,
    }


def simplify_ring(coords, min_dist_deg=0.008):
    if len(coords) < 4:
        return []
    out = [[round(coords[0][0], 4), round(coords[0][1], 4)]]
    last_x, last_y = coords[0][0], coords[0][1]
    for pt in coords[1:-1]:
        if math.hypot(pt[0] - last_x, pt[1] - last_y) >= min_dist_deg:
            out.append([round(pt[0], 4), round(pt[1], 4)])
            last_x, last_y = pt[0], pt[1]
    out.append([round(coords[-1][0], 4), round(coords[-1][1], 4)])
    return out if len(out) >= 4 else []


def build_japan_prefs():
    print("[4/4] 日本地図GeoJSONを読み込み・頂点間引き中...")
    geo_path = next((p for p in LOCAL_GEOJSON_CANDIDATES if p.exists()), None)
    if geo_path:
        with open(geo_path, "r", encoding="utf-8") as f:
            geo = json.load(f)
    else:
        req = urllib.request.Request(GEOJSON_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as res:
            geo = json.loads(res.read().decode("utf-8"))

    prefs = []
    for feat in geo.get("features", []):
        props = feat.get("properties", {})
        name = props.get("nam_ja") or props.get("name") or props.get("N03_001") or "不明"
        geom = feat.get("geometry", {})
        gtype, coords = geom.get("type"), geom.get("coordinates", [])
        polygons = []
        if gtype == "Polygon":
            ring = simplify_ring(coords[0])
            if ring:
                polygons.append(ring)
        elif gtype == "MultiPolygon":
            for poly in coords:
                ring = simplify_ring(poly[0])
                if ring:
                    polygons.append(ring)
        if polygons:
            prefs.append({"name": name, "polys": polygons})
    return prefs


def main():
    net = build_network()
    prefs = build_japan_prefs()
    payload = {
        "meta": {
            "node_count": len(net["nodes"]),
            "rail_count": net["rail_count"],
            "muni_count": len(net["munis"]),
            "pref_count": len(prefs),
        },
        "nodes": net["nodes"],
        "adj": net["adj"],
        "lines": net["lines"],
        "munis": net["munis"],
        "presets": net["presets"],
        "prefs": prefs,
    }
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    OUT_JS.write_text(f"window.GENERAL_BASE_DATA={text};\n", encoding="utf-8")
    print(f"\n出力完了: {OUT_JS.name} ({OUT_JS.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()