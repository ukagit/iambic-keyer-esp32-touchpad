import unittest
from pathlib import Path
from unittest.mock import Mock
from test_local import ModeCommand, PaddleDecoder, Player

class CmdTest(unittest.TestCase):

    def setUp(self):
        self.w = Player(Mock(),20)
        self.pad = Mock(iambic_mode=0)
        self.ticker = Mock()
        self.c = ModeCommand(self.pad, self.w, self.ticker)
        self.pad.decoder = PaddleDecoder(60, self.c.emit)
        self.tap(0)

    def tap(self, t):
        for i in [0, 35, 80, 115]:
            self.c.update(t + i, i < 80, True)

    def test_query(self):
        self.c.emit('?')
        self.c.emit('M')
        self.assertEqual(self.w.queue, ['A'])
        self.assertFalse(self.c.active)
        self.ticker.emit.assert_not_called()

    def test_change(self):
        self.c.emit('B')
        self.assertEqual(self.pad.iambic_mode, 16)
        self.assertEqual(self.w.queue, ['B'])
        self.w.stop()
        self.tap(500)
        self.c.emit('A')
        self.assertEqual(self.pad.iambic_mode, 0)

    def test_exit(self):
        self.tap(300)
        self.assertFalse(self.c.active)
        self.tap(600)
        self.c.emit('X')
        self.assertFalse(self.c.active)
        self.tap(900)
        self.c.update(12000, False, True)
        self.assertFalse(self.c.active)

    def test_squeeze(self):
        src = (Path(__file__).resolve().parents[1] / 'main.py').read_text()
        for mode, expected in [(0, 'E'), (16, 'A')]:
            clock = Mock(ticks_ms=lambda: t, ticks_add=lambda a, b: a + b, ticks_diff=lambda a, b: a - b)
            pin = Mock()
            ctx = dict(time=clock, TouchPad=Mock(), Pin=pin, cfg={'threshold_key': 200, 'iambic_mode': mode}, cw=Mock())
            exec(src[src.index('class cw_timing'):src.index('def cw(on)')], ctx)
            ctx['cw_time'] = ctx['cw_timing'](20)
            t = 0
            pad = ctx['Iambic'](32, 33)
            out = []
            pad.decoder = PaddleDecoder(60, out.append)
            pad.state_key_dit = lambda: int(t >= 45)
            pad.state_key_dah = lambda: int(t >= 45)
            for t in range(700):
                pad.cycle()
                pad.decoder.poll(t)
            self.assertEqual(''.join(out).strip(), expected)

    def test_frequency(self):
        sound = self.c.sound = Mock()
        sound.tonfreq.return_value = 720
        self.c.emit('F')
        self.assertTrue(self.c.frequency(300, False, True))
        self.c.frequency(350, False, True)
        sound.set_tonfreq.assert_called_once_with(730)
        self.c.frequency(420, False, False)
        sound.tone.assert_called_with(False)
        self.c.frequency(500, True, False)
        sound.set_tonfreq.assert_called_with(710)
        self.tap(600)
        self.assertFalse(self.c.adjust)
        sound.tone.assert_called_with(False)

    def test_query_frequency(self):
        self.c.sound = Mock()
        self.c.sound.tonfreq.return_value = 720
        self.c.emit('?')
        self.c.emit('F')
        self.assertEqual(self.w.queue, list('720'))
        self.assertFalse(self.c.active)

    def test_volume_steps(self):
        self.c.sound = Mock(cwvolum=800)
        self.c.sound.volume.side_effect = lambda n: setattr(self.c.sound, 'cwvolum', n)
        self.c.emit('V')
        self.assertEqual(self.c.label, 'V 4/30')
        self.c.frequency(200, False, True)
        self.c.frequency(201, False, True)
        self.assertEqual(self.c.sound.cwvolum, 1000)
        self.c.frequency(321, False, False)
        self.c.sound.tone.assert_called_with(False)
        self.c.frequency(350, True, False)
        self.assertEqual(self.c.sound.cwvolum, 800)
        self.c.sound.set_tonfreq.assert_not_called()

    def test_volume_limits(self):
        self.c.sound = Mock(cwvolum=0)
        self.c.emit('V')
        self.c.frequency(200, True, False)
        self.c.sound.volume.assert_called_with(0)
        self.c.frequency(400, False, False)
        self.c.sound.cwvolum = 6000
        self.c.frequency(500, False, True)
        self.c.sound.volume.assert_called_with(6000)

    def test_query_volume(self):
        self.c.sound = Mock(cwvolum=800)
        self.c.emit('?')
        self.c.emit('V')
        self.assertEqual(self.w.queue, ['4'])
        self.assertFalse(self.c.active)

    def test_weighting(self):
        src = (Path(__file__).resolve().parents[1] / 'main.py').read_text()
        ns = {}
        exec(src[src.index('class cw_timing'):src.index('class Iambic')], ns)
        self.c.timing = t = ns['cw_timing'](20)
        self.c.sound = Mock()
        self.c.emit('L')
        self.assertEqual(self.c.label, 'L 50%')
        self.c.frequency(200, False, True)
        self.c.frequency(210, False, True)
        self.assertEqual(t.get_weighting(), 51)
        self.assertGreater(t.dit_time(), 60)
        self.assertLess(t.pdit_time(), 60)
        for i in range(90):
            self.c.frequency(300 + 2 * i, False, False)
            self.c.frequency(301 + 2 * i, True, False)
        self.assertEqual(t.get_weighting(), 10)
        self.assertGreater(1.9 * self.pad.decoder.unit, t.pdit_time())
        self.assertEqual(t.get_ratio(), 3)
        self.assertEqual(t.wpm_t, 20)

    def test_weight_query(self):
        self.c.timing = Mock()
        self.c.timing.get_weighting.return_value = 55
        self.c.emit('?')
        self.c.emit('L')
        self.assertEqual(self.w.queue, list('55'))
        self.assertFalse(self.c.active)

    def test_ratio(self):
        src = (Path(__file__).resolve().parents[1] / 'main.py').read_text()
        ns = {}
        exec(src[src.index('class cw_timing'):src.index('class Iambic')], ns)
        self.c.timing = t = ns['cw_timing'](20, 55, 3)
        self.c.sound = Mock()
        self.c.emit('R')
        self.assertEqual(self.c.label, 'R 3.0')
        self.c.frequency(200, False, True)
        self.c.frequency(210, False, True)
        self.assertEqual(t.get_ratio(), 3.1)
        self.assertEqual(self.c.until, 200 + round(t.dit_time() * 3.1))
        for i in range(120):
            self.c.frequency(300 + 2 * i, False, False)
            self.c.frequency(301 + 2 * i, i >= 60, i < 60)
            if i == 59:
                self.assertEqual(t.get_ratio(), 6)
        self.assertEqual(t.get_ratio(), 1.3)
        self.assertEqual(t.wpm_t, 20)
        self.assertEqual(t.get_weighting(), 55)

    def test_ratio_query(self):
        self.c.timing = Mock()
        self.c.timing.get_ratio.return_value = 3.0
        self.c.emit('?')
        self.c.emit('R')
        self.assertFalse(self.c.active)
        self.assertEqual(self.w.queue, list('3.0'))
        for now in range(4000):
            self.w.cycle(now)
        self.assertFalse(self.w.busy)

    def test_defaults(self):
        src = (Path(__file__).resolve().parents[1] / 'main.py').read_text()
        ns = {}
        exec(src[src.index('class cw_timing'):src.index('class Iambic')], ns)
        self.c.timing = t = ns['cw_timing'](20, 62, 4)
        self.c.emit('H')
        self.assertEqual((t.get_weighting(), t.get_ratio(), t.wpm_t), (50, 3, 20))
        self.assertEqual(self.w.queue, list('OK'))

    def test_local_w(self):
        src = (Path(__file__).resolve().parents[1] / 'main.py').read_text()
        ns = {}
        exec(src[src.index('class cw_timing'):src.index('class Iambic')], ns)
        self.c.timing = ns['cw_timing'](20)
        self.c.sound = Mock()
        self.c.emit('W')
        self.c.frequency(200, False, True)
        self.c.frequency(240, False, True)
        self.assertEqual((self.w.local, self.w.local, self.c.timing.wpm_t), (21, 21, 21))
        self.tap(400)
        self.tap(600)
        self.c.emit('?')
        self.c.emit('W')
        self.assertEqual(self.w.queue, list('21'))

    def test_sidetone(self):
        self.c.emit('O')
        self.assertFalse(self.c.audible)
        self.assertTrue(self.c.feedback)
        self.w.stop()
        self.tap(400)
        self.c.emit('?')
        self.c.emit('O')
        self.assertEqual(self.w.queue, list('OFF'))
        self.assertFalse(self.c.audible)
        self.w.stop()
        self.tap(600)
        self.c.emit('O')
        self.assertTrue(self.c.audible)

    def test_verbose(self):
        self.c.emit('D')
        self.assertTrue(self.pad.decoder.verbose)
        self.w.stop()
        self.tap(400)
        self.c.emit('?')
        self.c.emit('D')
        self.assertTrue(self.pad.decoder.verbose)
        self.pad.decoder.pattern = '.......'
        self.pad.decoder.end(0)
        self.pad.decoder.poll(140)
        self.ticker.emit.assert_called_with('(.......&)')

    def test_overview(self):
        self.c.timing = Mock()
        self.c.timing.get_ratio.return_value = 3
        self.c.timing.get_weighting.return_value = 50
        self.c.sound = Mock(cwvolum=6000)
        self.c.sound.tonfreq.return_value = 1500
        self.c.emit('/')
        self.assertEqual(self.c.overview(), ('A W20 TX OFF', 'F1500 V30 O1 D0', 'L50 R3.0'))
        self.assertFalse(self.c.active)

    def test_query_no_reset(self):
        self.c.emit('?')
        self.c.emit('H')
        self.assertTrue(self.c.active)
        self.assertFalse(self.w.queue)