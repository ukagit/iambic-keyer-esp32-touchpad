import unittest
from unittest.mock import patch
from test_local import MORSE, PaddleDecoder, Player

class EchoTests(unittest.TestCase):

    def decode(self, patterns, unit):
        out = []
        d = PaddleDecoder(unit, out.append)
        t = 0
        for seq in patterns:
            if seq == ' ':
                t += 4 * unit
                continue
            for symbol in seq:
                d.begin(t, symbol)
                t += unit if symbol == '.' else 3 * unit
                d.end(t)
                t += unit
            t += 2 * unit
        d.poll(t + 7 * unit)
        d.poll(t + 20 * unit)
        return ''.join(out)

    def test_call(self):
        for unit in (40, 60, 67, 100):
            self.assertEqual(self.decode([MORSE.get(c, ' ') for c in 'CQ DL2DBG'], unit), 'CQ DL2DBG ')

    def test_prosigns(self):
        self.assertEqual(self.decode(['.-.-.', '...-.-', '.......'], 60), 'ARSK& ')
