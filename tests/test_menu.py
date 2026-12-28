import unittest
from test_local import LocalSpeed, Player

class Menu(unittest.TestCase):

    def setUp(self):
        self.w = Player(lambda x:None,20)
        self.m = LocalSpeed()

    def press(self, t, dit=False, dah=False, touch=False):
        return self.m.update(t, touch, dit, dah, True, self.w)

    def toggle(self, t=0):
        for offset in (0, 35, 80, 115):
            self.press(t + offset, touch=offset < 80)

    def test_speed(self):
        self.toggle()
        self.assertTrue(self.press(250, dit=True))
        self.press(300, dit=True)
        self.assertEqual(self.w.local, 19)
        self.press(400)
        self.press(450, dah=True)
        self.press(500)
        self.toggle(600)
        self.assertFalse(self.m.edit)
        self.assertEqual(self.w.local, 20)

    def test_timeout(self):
        self.toggle()
        self.assertFalse(self.press(10360))
        self.assertFalse(self.m.edit)

class Memories(Menu):

    def setUp(self):
        super().setUp()
        self.m = LocalSpeed(['cq', 'dl2dbg'])
        self.edges = []
        self.w.key = self.edges.append

    def toggle(self, t=0):
        super().toggle(t)
        if self.m.cq:
            super().toggle(t + 120)

    def test_select(self):
        super().toggle()
        self.assertTrue(self.m.cq)
        self.press(150, dah=True)
        self.press(160, dah=True)
        self.assertEqual(self.m.preview(), 'DL2DBG')
        self.press(170)
        self.press(200, dit=True)
        self.press(500, dit=True)
        self.assertFalse(self.w.queue)
        self.press(510)
        self.assertFalse(self.press(545))
        self.assertEqual(''.join(self.w.queue), 'DL2DBG')
        self.w.cycle(545)
        self.w.stop()
        self.assertEqual(self.edges, [True, False])
        self.assertFalse(self.w.queue)