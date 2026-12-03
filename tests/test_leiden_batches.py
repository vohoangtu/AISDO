import os
import unittest

from app.code_graph import leiden_communities, package_key, partition_graph_batches, set_community_detector


def _node(node_id: str, source_file: str) -> dict:
    return {"id": node_id, "label": node_id, "source_file": source_file}


def _graph(nodes, links=None):
    return {"nodes": nodes, "links": links or []}


class LeidenBatchTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_community_detector(None)
        os.environ.pop("AISDO_LEIDEN_BATCH_NODES", None)

    def test_package_key_skips_generic_roots(self) -> None:
        self.assertEqual(package_key("src/billing/charge.py"), "billing")
        self.assertEqual(package_key("inventory/stock.py"), "inventory")
        self.assertEqual(package_key("charge.py"), "_unscoped")

    def test_large_graph_clusters_per_package_not_once(self) -> None:
        seen = []

        def detector(graph):
            ids = [node["id"] for node in graph["nodes"]]
            seen.append(ids)
            return {0: ids}

        set_community_detector(detector)
        graph = _graph([
            _node("b2", "src/billing/b.py"),
            _node("i1", "src/inventory/a.py"),
            _node("b1", "billing/a.py"),
            _node("i2", "inventory/b.py"),
        ])
        first = leiden_communities(graph, threshold=2)
        second = leiden_communities(graph, threshold=2)
        self.assertEqual(first, second)
        self.assertEqual(seen[0], ["b1", "b2"])
        self.assertEqual(seen[1], ["i1", "i2"])
        self.assertNotIn(["b1", "b2", "i1", "i2"], seen)
        self.assertEqual(sorted(first), ["0:0", "1:0"])
        self.assertEqual(first["0:0"], ["b1", "b2"])

    def test_oversized_component_is_chunked_in_id_order(self) -> None:
        seen = []

        def detector(graph):
            ids = [node["id"] for node in graph["nodes"]]
            seen.append(ids)
            return {0: ids}

        set_community_detector(detector)
        nodes = [_node(f"n{i}", "src/billing/m.py") for i in range(5)]
        links = [{"source": "n0", "target": f"n{i}"} for i in range(1, 5)]
        communities = leiden_communities(_graph(nodes, links), threshold=2)
        self.assertEqual(seen, [["n0", "n1"], ["n2", "n3"], ["n4"]])
        self.assertEqual(communities["2:0"], ["n4"])

    def test_failed_batch_keeps_file_wiki_fallback(self) -> None:
        def detector(graph):
            if len(graph["nodes"]) == 1 and graph["nodes"][0]["id"] == "i1":
                raise RuntimeError("batch failed")
            return {0: [node["id"] for node in graph["nodes"]]}

        set_community_detector(detector)
        graph = _graph([
            _node("b1", "billing/a.py"),
            _node("b2", "billing/b.py"),
            _node("i1", "inventory/a.py"),
        ])
        self.assertIsNone(leiden_communities(graph, threshold=2))

    def test_threshold_comes_from_env_and_small_graph_stays_one_batch(self) -> None:
        os.environ["AISDO_LEIDEN_BATCH_NODES"] = "3"
        batches = partition_graph_batches(_graph([
            _node("a", "billing/a.py"),
            _node("b", "inventory/b.py"),
        ]), 3)
        self.assertEqual(len(batches), 1)
        seen = []
        set_community_detector(lambda graph: seen.append([node["id"] for node in graph["nodes"]]) or {0: ["a"]})
        communities = leiden_communities(_graph([
            _node("a", "billing/a.py"),
            _node("b", "inventory/b.py"),
            _node("c", "payments/c.py"),
        ]))
        self.assertEqual(seen, [["a", "b", "c"]])
        self.assertEqual(communities["0:0"], ["a"])
