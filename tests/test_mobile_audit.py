"""No publisher rows or network calls in routine tests."""
import hashlib
import unittest

from tools import mobile_audit as audit


class InventoryTests(unittest.TestCase):
    def test_only_inventory_leaves_acquisition(self):
        data = b"Road,Category\r\nprivate,unknown\r\n"
        result = audit.inventory(data)
        self.assertEqual(result["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(result["columns"], ["Road", "Category"])
        self.assertEqual(result["records"], 1)
        self.assertNotIn("private", str(result))
        self.assertFalse(result["analytical_admission"])

    def test_non_csv_ragged_empty_duplicate_and_unsafe_headers_refused(self):
        for data in (b"<html>failed", b"a,b\nx", b"a,b\n", b"a,A\nx,y",
                     b"a,b\nx,y,z", b"a,b\x00\nc,d", b"=a,b\nc,d"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                audit.inventory(data)
