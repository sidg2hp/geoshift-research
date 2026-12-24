import unittest

from geoshift.blocked_tabular import blocked_summary


class BlockedTabularContract(unittest.TestCase):
    def test_balances_cells_not_rows(self):
        result = blocked_summary([[0] * 10, [2], [4], [6]])
        self.assertEqual(result["cell_balanced_log_mae"], 3)
        self.assertEqual(result["delete_one_cell_min"], 2)
        self.assertEqual(result["delete_one_cell_max"], 4)

    def test_rejects_sparse_cells(self):
        with self.assertRaises(ValueError):
            blocked_summary([[1], [2], [3]])
