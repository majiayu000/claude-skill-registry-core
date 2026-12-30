"""Stable search keys must not contain blank or padded identity fields."""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from artifact_api_records import search_key_errors


class SearchKeyFieldTests(unittest.TestCase):
    def test_reject_blank_and_padded_fields_without_polluting_seen(self):
        for field in ("i", "b"):
            original = "example/repo/path" if field == "i" else "main"
            for value in (" ", "\t\n", "\u00a0", " " + original, original + " ",
                          "\t" + original, original + "\n"):
                with self.subTest(field=field, value=repr(value)):
                    record = {"i": "example/repo/path", "b": "main"}
                    record[field] = value
                    seen = {("example/existing", "main")}
                    self.assertEqual(search_key_errors([record], seen),
                                     ["invalid_search_stable_key"])
                    self.assertEqual(seen, {("example/existing", "main")})

    def test_exact_valid_keys_keep_path_spaces_unicode_and_distinct_branches(self):
        records = [
            {"i": "example/repo/path with spaces", "b": "main"},
            {"i": "example/repo/path with spaces", "b": "release/v1"},
            {"i": "example/repo/\u6771\u4eac", "b": "main"},
            {"i": "local/data/example", "b": "main"},
        ]
        seen = set()
        self.assertEqual(search_key_errors(records, seen), [])
        self.assertEqual(seen, {(row["i"], row["b"]) for row in records})
        self.assertEqual(search_key_errors([records[0]], seen),
                         ["duplicate_search_stable_key"])

    def test_bad_record_does_not_hide_later_valid_record_or_duplicate(self):
        valid = {"i": "example/repo", "b": "main"}
        malformed = {"i": " " + valid["i"], "b": valid["b"]}
        seen = set()
        self.assertEqual(search_key_errors([malformed, valid, valid], seen),
                         ["invalid_search_stable_key", "duplicate_search_stable_key"])
        self.assertEqual(seen, {(valid["i"], valid["b"])})


if __name__ == "__main__":
    unittest.main()
