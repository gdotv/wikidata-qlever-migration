"""Offline tests for normalization, classification and corpus loading: python -m unittest discover tests"""

import tempfile
import unittest
from pathlib import Path

from wqm.client import excerpt
from wqm.compare import classify
from wqm.corpus import load
from wqm.normalize import normalize_result

XSD = "http://www.w3.org/2001/XMLSchema#"


def select(rows, variables=("n",)):
    return {"head": {"vars": list(variables)}, "results": {"bindings": rows}}


class NormalizeTests(unittest.TestCase):
    def test_count_types_compare_by_value(self):
        v1 = normalize_result(select([{"n": {"type": "literal", "value": "239", "datatype": XSD + "integer"}}]), False)
        v2 = normalize_result(select([{"n": {"type": "literal", "value": "239", "datatype": XSD + "int"}}]), False)
        self.assertNotEqual(v1["raw_hash"], v2["raw_hash"])
        self.assertEqual(v1["norm_hash"], v2["norm_hash"])
        self.assertEqual(classify(v1, v2), "same_after_normalization")

    def test_row_order_ignored_without_order_by(self):
        a = {"type": "uri", "value": "http://www.wikidata.org/entity/Q1"}
        b = {"type": "uri", "value": "http://www.wikidata.org/entity/Q2"}
        x = normalize_result(select([{"n": a}, {"n": b}]), ordered=False)
        y = normalize_result(select([{"n": b}, {"n": a}]), ordered=False)
        self.assertEqual(classify(x, y), "same")
        x = normalize_result(select([{"n": a}, {"n": b}]), ordered=True)
        y = normalize_result(select([{"n": b}, {"n": a}]), ordered=True)
        self.assertEqual(classify(x, y), "different_content")

    def test_datetime_zone_and_lang_case(self):
        v1 = normalize_result(select([{"n": {"type": "literal", "value": "1879-03-14T00:00:00Z", "datatype": XSD + "dateTime"}}]), False)
        v2 = normalize_result(select([{"n": {"type": "literal", "value": "1879-03-14T00:00:00+00:00", "datatype": XSD + "dateTime"}}]), False)
        self.assertEqual(v1["norm_hash"], v2["norm_hash"])
        l1 = normalize_result(select([{"n": {"type": "literal", "value": "Katze", "xml:lang": "de-CH"}}]), False)
        l2 = normalize_result(select([{"n": {"type": "literal", "value": "Katze", "xml:lang": "de-ch"}}]), False)
        self.assertEqual(l1["norm_hash"], l2["norm_hash"])

    def test_empty_versus_rows_is_a_count_difference(self):
        rows = normalize_result(select([{"n": {"type": "uri", "value": "http://www.wikidata.org/entity/Q937"}}]), False)
        empty = normalize_result(select([]), False)
        self.assertEqual(classify(rows, empty), "different_count")

    def test_error_classes(self):
        ok = normalize_result(select([]), False)
        self.assertEqual(classify({"error_class": "timeout"}, ok), "timeout_v1")
        self.assertEqual(classify(ok, {"error_class": "http_4xx"}), "error_v2")
        self.assertEqual(classify({"error_class": "rate_limited"}, ok), "rate_limited_v1")
        self.assertEqual(classify({"error_class": "timeout"}, {"error_class": "timeout"}), "timeout_both")


class ExcerptTests(unittest.TestCase):
    def test_short_body_kept_whole(self):
        self.assertEqual(excerpt(b"short error", 300), "short error")

    def test_long_body_keeps_start_and_end(self):
        body = b"SELECT echoed query " + b"x" * 1000 + b" java.lang.IllegalArgumentException: bad"
        text = excerpt(body, 50)
        self.assertTrue(text.startswith("SELECT echoed query"))
        self.assertTrue(text.endswith("IllegalArgumentException: bad"))
        self.assertIn("bytes ...]", text)


class CorpusTests(unittest.TestCase):
    def test_shared_and_variant_files(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.rq").write_text("#+ feature: shared\nSELECT * WHERE { ?s ?p ?o } ORDER BY ?s LIMIT 1\n")
            Path(d, "b.v1.rq").write_text("#+ graph: scholarly\nSELECT * WHERE { SERVICE wdsubgraph:wikidata_main { } }\n")
            Path(d, "b.v2.rq").write_text("SELECT * WHERE { SERVICE <https://query-next.wikidata.org/sparql> { } }\n")
            queries = {q.id: q for q in load(d)}
            self.assertEqual(set(queries), {"a", "b"})
            self.assertTrue(queries["a"].ordered("v1"))
            self.assertEqual(queries["b"].graph, "scholarly")
            self.assertNotEqual(queries["b"].text["v1"], queries["b"].text["v2"])

    def test_missing_variant_fails(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "c.v1.rq").write_text("ASK {}\n")
            with self.assertRaises(ValueError):
                load(d)


if __name__ == "__main__":
    unittest.main()
