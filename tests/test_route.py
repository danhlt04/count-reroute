import sys
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from route import camera_weights, edges_near, length_of, nearest_node, shortest_path  # noqa: E402


def graph():
    """1 -> 2 -> 4 dài 200; 1 -> 3 -> 4 dài 300."""
    G = nx.MultiDiGraph()
    for n, (y, x) in {1: (0, 0), 2: (0.001, 0.001), 3: (-0.001, 0.001), 4: (0, 0.002)}.items():
        G.add_node(n, y=y, x=x)
    for u, v, length in ((1, 2, 100), (2, 4, 100), (1, 3, 150), (3, 4, 150)):
        G.add_edge(u, v, length=length)
    return G


class RouteTest(unittest.TestCase):
    def test_jam_changes_route(self):
        G = graph()
        before, _ = shortest_path(G, 1, 4)
        after, cost = shortest_path(G, 1, 4, {(1, 2, 0): 3.0})
        self.assertEqual([e[1] for e in before], [2, 4])
        self.assertEqual([e[1] for e in after], [3, 4])
        self.assertEqual((cost, length_of(G, after)), (300, 300))

    def test_small_factor_keeps_route(self):
        after, cost = shortest_path(graph(), 1, 4, {(1, 2, 0): 1.5})
        self.assertEqual((after[0][1], cost), (2, 250))

    def test_every_camera_counts_and_worst_level_wins(self):
        def camera(level, lat, lon):
            return {"level": level, "lat": lat, "lon": lon, "radius": 5}

        G = graph()
        cameras = [camera("đông", 0.0005, 0.0005), camera("kẹt", -0.0005, 0.0005), camera("vắng", 0.0005, 0.0015),
                   camera("kẹt", None, None), camera(None, 0.0005, 0.0015)]
        self.assertEqual(camera_weights(G, cameras), {(1, 2, 0): 1.5, (1, 3, 0): 3.0})
        both = camera_weights(G, [camera("kẹt", 0.0005, 0.0005), camera("đông", 0.0005, 0.0005)])
        self.assertEqual(both, {(1, 2, 0): 3.0})

    def test_unreachable(self):
        self.assertIsNone(shortest_path(graph(), 4, 1)[0])

    def test_picking_points(self):
        G = graph()
        self.assertEqual(nearest_node(G, 0.0009, 0.0009), 2)
        self.assertEqual(edges_near(G, 0.0005, 0.0005, 5), {(1, 2, 0)})


if __name__ == "__main__":
    unittest.main()
