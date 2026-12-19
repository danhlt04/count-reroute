"""Buổi 7: mức kẹt -> trọng số cạnh -> đường né (mô phỏng)."""

import heapq
import math

FACTORS = {"vắng": 1.0, "đông": 1.5, "kẹt": 3.0}


def meters(lat1, lon1, lat2, lon2):
    """Khoảng cách gần đúng, đủ dùng trong phạm vi một thành phố."""
    x = (lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 111_195 * math.hypot(x, lat2 - lat1)


def nearest_node(G, lat, lon):
    return min(G.nodes, key=lambda n: meters(lat, lon, G.nodes[n]["y"], G.nodes[n]["x"]))


def edge_points(G, u, v, data):
    """Các điểm (vĩ độ, kinh độ) của một cạnh."""
    if "geometry" in data:
        return [(y, x) for x, y in data["geometry"].coords]
    return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in (u, v)]


def _distance_to_line(lat, lon, points):
    k = math.cos(math.radians(lat))
    xy = [((x - lon) * k * 111_195, (y - lat) * 111_195) for y, x in points]
    best = math.hypot(*xy[0])
    for (ax, ay), (bx, by) in zip(xy, xy[1:]):
        dx, dy = bx - ax, by - ay
        size = dx * dx + dy * dy
        t = max(0.0, min(1.0, -(ax * dx + ay * dy) / size)) if size else 0.0
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def edges_near(G, lat, lon, radius):
    """Các cạnh (cả hai chiều) đi qua trong bán kính radius mét quanh điểm."""
    return {(u, v, k) for u, v, k, d in G.edges(keys=True, data=True)
            if _distance_to_line(lat, lon, edge_points(G, u, v, d)) <= radius}


def camera_weights(G, cameras, near=edges_near):
    """{cạnh: hệ số} từ các camera đã có vị trí; cạnh gần nhiều camera lấy hệ số nặng nhất."""
    weights = {}
    for c in cameras:
        factor = FACTORS.get(c["level"], 1.0)
        if c["lat"] is None or factor == 1.0:
            continue
        for edge in near(G, c["lat"], c["lon"], c["radius"]):
            weights[edge] = max(factor, weights.get(edge, 1.0))
    return weights


def shortest_path(G, source, target, weights=None):
    """Dijkstra (chép từ đồ án, thêm hệ số nhân chiều dài cho các cạnh có trong weights).

    Trả về (danh sách cạnh, chi phí), hoặc (None, inf) nếu không tới được.
    """
    weights = weights or {}
    dist, prev, done = {source: 0.0}, {}, set()
    heap = [(0.0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        if u == target:
            edges = []
            while u != source:
                p, key = prev[u]
                edges.append((p, u, key))
                u = p
            return edges[::-1], d
        done.add(u)
        for _, v, key, data in G.out_edges(u, keys=True, data=True):
            if v in done:
                continue
            new = d + data["length"] * weights.get((u, v, key), 1.0)
            if new < dist.get(v, math.inf):
                dist[v], prev[v] = new, (u, key)
                heapq.heappush(heap, (new, v))
    return None, math.inf


def length_of(G, edges):
    return sum(G[u][v][k]["length"] for u, v, k in edges)
