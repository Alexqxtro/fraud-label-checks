import csv
import tempfile
import unittest
from pathlib import Path

from check_labels import check, main


def failed(t, l):
    return {name for name, ok, _ in check(t, l) if not ok}


class CheckLabels(unittest.TestCase):
    def test_clean_files_pass(self):
        self.assertEqual(failed(["a", "b"], ["b", "a"]), set())

    def test_duplicated_label_is_caught(self):
        self.assertEqual(failed(["a", "b"], ["a", "b", "b"]), {"label IDs are unique", "the join keeps the row count"})

    def test_missing_label_is_caught(self):
        self.assertEqual(failed(["a", "b"], ["a"]), {"every transaction has a label", "the join keeps the row count"})

    def test_missing_and_duplicated_labels_that_cancel_out(self):
        # The joined row count is still 3 here, so counting rows alone would miss it.
        self.assertEqual(failed(["a", "b", "c"], ["a", "b", "b"]), {"label IDs are unique", "every transaction has a label"})

    def test_orphan_duplicate_transaction_empty(self):
        self.assertIn("every label has a transaction", failed(["a"], ["a", "x"]))
        self.assertIn("transaction IDs are unique", failed(["a", "a"], ["a"]))
        self.assertIn("no empty IDs", failed(["a", ""], ["a", ""]))
        self.assertIn("files are not empty", failed([], []))

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            def put(name, col, ids):
                p = Path(d) / name
                with open(p, "w", newline="") as f:
                    csv.writer(f).writerows([[col]] + [[i] for i in ids])
                return str(p)
            t, l, bad = put("t.csv", "transaction_id", ["a", "b"]), put("l.csv", "transaction_id", ["a", "b"]), put("d.csv", "transaction_id", ["a", "a"])
            self.assertEqual(main([t, l]), 0)
            self.assertEqual(main([t, bad]), 1)
            self.assertEqual(main([t, put("x.csv", "id", ["a"])]), 2)


if __name__ == "__main__":
    unittest.main()
