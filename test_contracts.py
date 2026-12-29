import unittest
from contracts import compare_curve, check_contract
from compatibility import parse


class ContractTests(unittest.TestCase):
    def test_whole_curves_and_both_boundaries(self):
        for positions in [[0.2], [0.2, 0.6], [0.1, 0.12, 0.7, 0.85]]:
            self.assertTrue(compare_curve(positions, 0.05, 48))
        self.assertFalse(compare_curve([0], 0.05, 48))
        self.assertFalse(compare_curve([], 0.05, 48))

    def test_positions_come_from_uneven_times(self):
        docs = dict(axis='x\n0\n2\n10\n', config='{"marks":[{"at": 2}], "s":5, "hz":24}')
        case = dict(axis='axis', column='x', config='config', path=['marks'],
                    field='at', hold=0.03, clips=['config'], length='s', rate='hz')
        self.assertTrue(check_contract(docs, case, parse))
        for value in ['x\n0\n10', 'x\n2\n2\n2', 'x\nNaN\n2\n10']:
            self.assertFalse(check_contract(dict(docs, axis=value), case, parse))
