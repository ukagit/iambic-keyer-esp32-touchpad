from pathlib import Path
import unittest
from unittest.mock import Mock
exec((Path(__file__).resolve().parents[1] / 'main.py').read_text().split('import sys, time, machine')[0])
class LocalTest(unittest.TestCase):
    def test_gate(self):
        pin=Mock()
        gate=TxGate(pin)
        gate.drive(True)
        pin.value.assert_not_called()
        gate.enabled=True
        gate.drive(True)
        gate.disable()
        self.assertEqual([x.args[0] for x in pin.value.call_args_list],[1,0])
    def test_player(self):
        events=[]
        p=Player(events.append,20)
        p.queue=list("ET")
        for t in (0,59,60,239,240,419,420,600):
            p.cycle(t)
        self.assertEqual(events,[True,False,True,False])
        self.assertFalse(p.busy)
