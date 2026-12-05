import heapq
import json
import struct
import math
import re
import time
from collections import defaultdict
from pathlib import Path

import osmium

# ===== パス設定 =====
PBF_PATH = Path(r"C:\Users\mario\Desktop\osrm-japan\japan-latest.osm.pbf")
BASE_DIR = Path(r"C:\Users\mario\Desktop\btrip_caos\General")
BASE_JS_PATH = BASE_DIR / "general_base_data.js"
OUT_JSON_PATH = BASE_DIR / "car_route_graph.json"

# ===== パラメータ =====
MAX_EDGE_MERGE_KM = 60.0   # 中間座標をPolyline保持するため上限を緩和しノード数を削減
DP_EPSILON_DEG = 0.002     # Douglas-Peucker間引き許容誤差（約200m）
BRIDGE_RADIUS_KM = 3.0     # IC出口・フェリー港を近隣幹線へ橋渡しする半径(km)
MUNI_CONNECT_K = 3         # 各市町村から最寄り道路ノードへ繋ぐ本数

# 道路種別: 1=高速, 2=国道(幹線・一般国道), 3=フェリー, 4=一般道(接続)
SPEED_KMH = {
    "motorway": 80.0,
    "motorway_link": 45.0,
    "trunk": 50.0,
    "trunk_link": 40.0,
    "primary": 42.0,
    "primary_link": 35.0,
    "ferry": 30.0,
    "local": 35.0,
}


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def parse_duration_min(val):
    if not val:
        return None
    s = val.strip()
    m = re.match(r"^(\d+):(\d+)(?::(\d+))?$", s)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        sec = int(m.group(3) or 0)
        return h * 60.0 + mi + sec / 60.0
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?$", s, re.IGNORECASE)
    if m and (m.group(1) or m.group(2)):
        return int(m.group(1) or 0) * 60.0 + int(m.group(2) or 0)
    try:
        return float(s)
    except ValueError:
        return None


def clean_road_name(tags, kind):
    name = tags.get("name") or tags.get("name:ja") or ""
    ref = tags.get("ref") or ""
    if kind == "ferry":
        return name.strip() if name.strip() else "カーフェリー"
    if kind in ("motorway_link", "trunk_link", "primary_link"):
        return "IC・接続路"
    if name.strip():
        n = re.sub(r"\s*[（(][上下内外]り?[)）]", "", name).strip()
        return n if n else name.strip()
    if ref.strip():
        r = ref.split(";")[0].strip()
        return f"国道{r}号" if r.isdigit() else r
    return "高速道路" if kind == "motorway" else "主要国道"


def _perp_dist_sq(p, a, b):
    """点pと線分abの距離の2乗（緯度経度平面近似）"""
    dx = b[1] - a[1]
    dy = b[0] - a[0]
    if dx == 0.0 and dy == 0.0:
        return (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2
    t = ((p[1] - a[1]) * dx + (p[0] - a[0]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_y = a[0] + t * dy
    proj_x = a[1] + t * dx
    return (p[0] - proj_y) ** 2 + (p[1] - proj_x) ** 2


def douglas_peucker(pts, eps):
    """反復版 Douglas-Peucker法で座標列を間引く"""
    if len(pts) <= 2:
        return pts
    eps_sq = eps * eps
    keep = [False] * len(pts)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]

    while stack:
        start, end = stack.pop()
        max_d2 = -1.0
        idx = -1
        a, b = pts[start], pts[end]
        for i in range(start + 1, end):
            d2 = _perp_dist_sq(pts[i], a, b)
            if d2 > max_d2:
                max_d2 = d2
                idx = i
        if max_d2 > eps_sq and idx != -1:
            keep[idx] = True
            stack.append((start, idx))
            stack.append((idx, end))

    return [pts[i] for i, k in enumerate(keep) if k]


def _encode_signed_int(v):
    v = ~(v << 1) if v < 0 else (v << 1)
    chunks = []
    while v >= 0x20:
        chunks.append(chr((0x20 | (v & 0x1F)) + 63))
        v >>= 5
    chunks.append(chr(v + 63))
    return "".join(chunks)


def encode_polyline(pts):
    """Google Encoded Polyline 形式（精度 1e5）へエンコード"""
    out = []
    prev_lat = 0
    prev_lon = 0
    for lat, lon in pts:
        ilat = round(lat * 1e5)
        ilon = round(lon * 1e5)
        out.append(_encode_signed_int(ilat - prev_lat))
        out.append(_encode_signed_int(ilon - prev_lon))
        prev_lat = ilat
        prev_lon = ilon
    return "".join(out)


class RoadExtractor(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.node_coords = {}  # osm_id -> (lat, lon)
        self.name_to_id = {"一般道": 0, "IC・接続路": 1}
        self.names = ["一般道", "IC・接続路"]
        # adj[u][v] = (cost_min, dist_km, mode, name_id, pts_u_to_v)
        self.adj = defaultdict(dict)
        self.ferry_nodes = set()
        self.way_count = 0

    def get_name_id(self, name):
        nid = self.name_to_id.get(name)
        if nid is None:
            nid = len(self.names)
            self.name_to_id[name] = nid
            self.names.append(name)
        return nid

    def add_edge(self, u, v, cost, dist_km, mode, name_id, pts):
        if u == v:
            return
        cur = self.adj[u].get(v)
        if cur is None or cost < cur[0]:
            self.adj[u][v] = (cost, dist_km, mode, name_id, pts)
            self.adj[v][u] = (cost, dist_km, mode, name_id, pts[::-1])

    def way(self, w):
        tags = w.tags
        hw = tags.get("highway")
        rt = tags.get("route")

        if hw in ("motorway", "motorway_link", "trunk", "trunk_link"):
            kind = hw
            mode = 1 if hw.startswith("motorway") else 2
        elif hw in ("primary", "primary_link"):
            ref = (tags.get("ref") or "").split(";")[0].strip()
            name = tags.get("name") or tags.get("name:ja") or ""
            if ref.isdigit() or ("国道" in name):
                kind = hw
                mode = 2
            else:
                return
        elif rt == "ferry":
            if tags.get("motor_vehicle") == "no" or tags.get("motorcar") == "no":
                return
            if tags.get("foot") == "only" or tags.get("bicycle") == "only":
                return
            kind = "ferry"
            mode = 3
        else:
            return

        pts = []
        for n in w.nodes:
            if n.location.valid():
                pts.append((n.ref, n.lat, n.lon))
        if len(pts) < 2:
            return

        self.way_count += 1
        rname = clean_road_name(tags, kind)
        name_id = self.get_name_id(rname)

        if kind == "ferry":
            u_id, u_lat, u_lon = pts[0]
            v_id, v_lat, v_lon = pts[-1]
            total_km = 0.0
            for i in range(len(pts) - 1):
                total_km += haversine_km(pts[i][1], pts[i][2], pts[i + 1][1], pts[i + 1][2])
            dur = parse_duration_min(tags.get("duration"))
            if dur is None:
                dur = (total_km / SPEED_KMH["ferry"]) * 60.0
            cost = dur + 30.0
            self.node_coords[u_id] = (u_lat, u_lon)
            self.node_coords[v_id] = (v_lat, v_lon)
            self.ferry_nodes.add(u_id)
            self.ferry_nodes.add(v_id)
            coords = [(p[1], p[2]) for p in pts]
            self.add_edge(u_id, v_id, cost, total_km, mode, name_id, coords)
            return

        speed = SPEED_KMH[kind]
        for i in range(len(pts) - 1):
            u_id, u_lat, u_lon = pts[i]
            v_id, v_lat, v_lon = pts[i + 1]
            d = haversine_km(u_lat, u_lon, v_lat, v_lon)
            cost = (d / speed) * 60.0
            self.node_coords[u_id] = (u_lat, u_lon)
            self.node_coords[v_id] = (v_lat, v_lon)
            self.add_edge(u_id, v_id, cost, d, mode, name_id, [(u_lat, u_lon), (v_lat, v_lon)])


def contract_degree2_nodes(adj, ferry_nodes):
    """次数2ノードを縮約しつつ、中間座標列を連結して保持する"""
    merged = 0
    while True:
        removed_this_round = 0
        for u in list(adj.keys()):
            if u in ferry_nodes:
                continue
            nbrs = adj.get(u)
            if not nbrs or len(nbrs) != 2:
                continue
            (a, _), (b, _) = list(nbrs.items())
            if a == b:
                continue
            ea = adj[a][u]  # a -> u
            eb = adj[u][b]  # u -> b
            if ea[2] != eb[2] or ea[3] != eb[3]:
                continue
            new_dist = ea[1] + eb[1]
            if new_dist > MAX_EDGE_MERGE_KM:
                continue
            new_cost = ea[0] + eb[0]
            new_pts = ea[4][:-1] + eb[4]  # a -> ... -> u -> ... -> b

            existing = adj[a].get(b)
            if existing is None or new_cost < existing[0]:
                adj[a][b] = (new_cost, new_dist, ea[2], ea[3], new_pts)
                adj[b][a] = (new_cost, new_dist, ea[2], ea[3], new_pts[::-1])
            del adj[a][u]
            del adj[b][u]
            del adj[u]
            removed_this_round += 1
        merged += removed_this_round
        if removed_this_round == 0:
            break
    return merged


def load_munis_from_base_js(path):
    text = path.read_text(encoding="utf-8")
    s = text.find("{")
    e = text.rfind("}")
    data = json.loads(text[s : e + 1])
    return data["munis"]


def build_grid(nodes_list, step=0.05):
    grid = defaultdict(list)
    for idx, (lat, lon) in enumerate(nodes_list):
        grid[(int(lat / step), int(lon / step))].append(idx)
    return grid


def test_sample_route(names, nodes, adj_out, muni_links, munis, from_kw, to_kw):
    from_i = next(i for i, m in enumerate(munis) if from_kw in m["c"])
    to_i = next(i for i, m in enumerate(munis) if to_kw in m["c"])

    n = len(nodes)
    dist = [float("inf")] * n
    prev_n = [-1] * n
    prev_name = [-1] * n
    pq = []

    for nid, acc in muni_links[from_i]:
        if acc < dist[nid]:
            dist[nid] = acc
            prev_name[nid] = 0
            heapq.heappush(pq, (acc, nid))

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u] + 1e-6:
            continue
        for v, c, mode, name_id, _pid in adj_out[u]:
            nd = d + c
            if nd < dist[v]:
                dist[v] = nd
                prev_n[v] = u
                prev_name[v] = name_id
                heapq.heappush(pq, (nd, v))

    best_t = float("inf")
    best_end = -1
    for nid, acc in muni_links[to_i]:
        if dist[nid] + acc < best_t:
            best_t = dist[nid] + acc
            best_end = nid

    if best_end < 0:
        print(f"  {munis[from_i]['c']} -> {munis[to_i]['c']}: 到達不可")
        return

    segs = []
    cur = best_end
    while cur >= 0:
        p = prev_n[cur]
        if p >= 0:
            rn = names[prev_name[cur]]
            dt = dist[cur] - dist[p]
            segs.append((rn, dt))
        cur = p
    segs.reverse()

    merged = []
    for rn, dt in segs:
        if rn == "IC・接続路":
            continue
        if merged and merged[-1][0] == rn:
            merged[-1][1] += dt
        else:
            merged.append([rn, dt])

    major = [f"{rn}({round(t)}分)" for rn, t in merged if t >= 8.0]
    print(f"  {munis[from_i]['c']} -> {munis[to_i]['c']} (グラフ計{round(best_t)}分):")
    print("    " + " -> ".join(major[:12]))


def main():
    t0 = time.time()
    print(f"[1/5] OSMデータ読み込み中: {PBF_PATH}")
    handler = RoadExtractor()
    handler.apply_file(str(PBF_PATH), locations=True, idx="flex_mem")
    print(f"  抽出Way数: {handler.way_count:,} / 初期ノード数: {len(handler.adj):,} ({time.time() - t0:.1f}s)")

    print("[2/5] 次数2ノードを縮約中（中間座標を連結保持）...")
    merged = contract_degree2_nodes(handler.adj, handler.ferry_nodes)
    print(f"  縮約ノード数: {merged:,} / 残存ノード数: {len(handler.adj):,}")

    osm_ids = list(handler.adj.keys())
    id_map = {oid: i for i, oid in enumerate(osm_ids)}
    nodes = [handler.node_coords[oid] for oid in osm_ids]
    ferry_idx_set = {id_map[oid] for oid in handler.ferry_nodes if oid in id_map}

    # Douglas-Peucker間引き + Encoded Polyline化（無向エッジで1回だけ保存）
    polylines = []
    adj_dict = [dict() for _ in range(len(nodes))]
    for oid, nbrs in handler.adj.items():
        u = id_map[oid]
        for v_oid, (cost, dist_km, mode, name_id, pts) in nbrs.items():
            v = id_map[v_oid]
            if u < v:
                simp = douglas_peucker(pts, DP_EPSILON_DEG)
                if len(simp) > 2:
                    polylines.append(encode_polyline(simp))
                    pid = len(polylines)  # 1-based
                else:
                    pid = 0
                adj_dict[u][v] = (cost, mode, name_id, pid)
                adj_dict[v][u] = (cost, mode, name_id, -pid)

    print(f"  生成Encoded Polyline数: {len(polylines):,}")

    print("[3/5] IC出口・フェリー港の近隣橋渡し接続中...")
    step = 0.04
    grid = build_grid(nodes, step=step)
    bridge_cnt = 0
    for u, (lat, lon) in enumerate(nodes):
        is_endpoint = (len(adj_dict[u]) == 1) or (u in ferry_idx_set)
        if not is_endpoint:
            continue
        gx, gy = int(lat / step), int(lon / step)
        best_v = -1
        best_d = BRIDGE_RADIUS_KM
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for v in grid.get((gx + dx, gy + dy), ()):
                    if v == u or v in adj_dict[u]:
                        continue
                    d = haversine_km(lat, lon, nodes[v][0], nodes[v][1])
                    if d < best_d:
                        best_d = d
                        best_v = v
        if best_v >= 0:
            cost = (best_d * 1.3 / SPEED_KMH["local"]) * 60.0 + 2.0
            adj_dict[u][best_v] = (cost, 4, 0, 0)
            adj_dict[best_v][u] = (cost, 4, 0, 0)
            bridge_cnt += 1
    print(f"  橋渡しエッジ追加: {bridge_cnt:,} 本")

    print("[4/5] 全1,741市町村との接続リンク作成中...")
    munis = load_munis_from_base_js(BASE_JS_PATH)
    muni_links = []
    for m in munis:
        mlat, mlon = m["lat"], m["lon"]
        gx, gy = int(mlat / step), int(mlon / step)
        cands = []
        for rad in (1, 3, 8, 25):
            for dx in range(-rad, rad + 1):
                for dy in range(-rad, rad + 1):
                    for idx in grid.get((gx + dx, gy + dy), ()):
                        d = haversine_km(mlat, mlon, nodes[idx][0], nodes[idx][1])
                        cands.append((d, idx))
            if len(cands) >= MUNI_CONNECT_K:
                break
        if not cands:
            cands = [(haversine_km(mlat, mlon, lat, lon), i) for i, (lat, lon) in enumerate(nodes)]
        cands.sort(key=lambda x: x[0])
        links = []
        seen = set()
        for d, idx in cands:
            if idx in seen:
                continue
            seen.add(idx)
            acc_min = round((d * 1.3 / SPEED_KMH["local"]) * 60.0 + 3.0, 1)
            links.append([idx, acc_min])
            if len(links) >= MUNI_CONNECT_K:
                break
        muni_links.append(links)

    nodes_out = [[round(lat, 4), round(lon, 4)] for lat, lon in nodes]
    adj_out = [
        [[v, round(c, 1), mode, nid, pid] for v, (c, mode, nid, pid) in nbrs.items()]
        for nbrs in adj_dict
    ]

    payload = {
        "names": handler.names,
        "nodes": nodes_out,
        "adj": adj_out,
        "polylines": polylines,
        "muni_links": muni_links,
    }

    print(f"[5/5] 保存中: {OUT_JSON_PATH}")
    OUT_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_mb = OUT_JSON_PATH.stat().st_size / (1024 * 1024)
    print(f"完了！ ファイルサイズ: {size_mb:.2f} MB / 所要時間: {time.time() - t0:.1f}s")

# ===== Phase 4: CSRバイナリ出力 (car_route_graph.bin + car_route_meta.json) =====
    import struct

    node_count = len(nodes_out)
    adj_offsets = [0]
    edge_to = []
    edge_cost = []
    edge_name = []
    edge_poly = []

    for nbrs in adj_out:
        for v, c, _mode, nid, pid in nbrs:
            edge_to.append(v)
            edge_cost.append(c)
            edge_name.append(nid)
            edge_poly.append(pid)
        adj_offsets.append(len(edge_to))

    edge_count = len(edge_to)

    muni_offsets = [0]
    muni_node = []
    muni_acc = []
    for links in muni_links:
        for nid, acc in links:
            muni_node.append(nid)
            muni_acc.append(acc)
        muni_offsets.append(len(muni_node))

    muni_count = len(muni_links)
    muni_link_count = len(muni_node)

    out_bin = BASE_DIR / "car_route_graph.bin"
    out_meta = BASE_DIR / "car_route_meta.json"

    with out_bin.open("wb") as f:
        # Header: 4 x uint32 (16 bytes)
        f.write(struct.pack("<4I", node_count, edge_count, muni_count, muni_link_count))
        # nodeCoords: float32[node_count * 2]
        flat_coords = [coord for pt in nodes_out for coord in pt]
        f.write(struct.pack(f"<{len(flat_coords)}f", *flat_coords))
        # adjOffsets: uint32[node_count + 1]
        f.write(struct.pack(f"<{len(adj_offsets)}I", *adj_offsets))
        # edgeTo: uint32[edge_count]
        f.write(struct.pack(f"<{edge_count}I", *edge_to))
        # edgeCost: float32[edge_count]
        f.write(struct.pack(f"<{edge_count}f", *edge_cost))
        # edgeNameId: uint32[edge_count]
        f.write(struct.pack(f"<{edge_count}I", *edge_name))
        # edgePolyId: int32[edge_count]
        f.write(struct.pack(f"<{edge_count}i", *edge_poly))
        # muniOffsets: uint32[muni_count + 1]
        f.write(struct.pack(f"<{len(muni_offsets)}I", *muni_offsets))
        # muniNodeId: uint32[muni_link_count]
        f.write(struct.pack(f"<{muni_link_count}I", *muni_node))
        # muniAccMin: float32[muni_link_count]
        f.write(struct.pack(f"<{muni_link_count}f", *muni_acc))

    meta_payload = {
        "names": handler.names,
        "polylines": polylines,
    }
    out_meta.write_text(json.dumps(meta_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    bin_mb = out_bin.stat().st_size / (1024 * 1024)
    meta_mb = out_meta.stat().st_size / (1024 * 1024)
    print(f"バイナリ出力完了: car_route_graph.bin ({bin_mb:.2f} MB) + car_route_meta.json ({meta_mb:.2f} MB)")
    
    print("\n--- サンプル経路テスト ---")
    test_sample_route(handler.names, nodes_out, adj_out, muni_links, munis, "千代田区", "大阪市")
    test_sample_route(handler.names, nodes_out, adj_out, muni_links, munis, "千代田区", "新篠津村")
    test_sample_route(handler.names, nodes_out, adj_out, muni_links, munis, "神戸市", "洲本市")


if __name__ == "__main__":
    main()