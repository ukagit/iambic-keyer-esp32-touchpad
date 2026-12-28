import tempfile, json, unittest
from pathlib import Path
from unittest.mock import Mock
from test_local import Settings, ModeCommand

class Storage(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.s=Settings(json)
        self.s.paths=[str(Path(folder.name)/p) for p in self.s.paths]
        self.val=dict(wpm=18,ratio=3.0,weighting=50,sidetone_freq=800,
            sidetone_volume=4,sidetone_enable=1,decoder_enable=0,iambic_mode=16)
    def test_interruption(self):
        self.assertEqual(self.s.latest()[0],[0,{}])
        self.assertTrue(self.s.save(self.val))
        self.assertTrue(self.s.save(dict(self.val,wpm=22)))
        self.assertEqual(self.s.latest()[0][1]['wpm'],22)
        Path(self.s.paths[1]).write_text('[2,')
        self.assertEqual(self.s.latest()[0][1],self.val)
    def test_invalid(self):
        for k,v in [('iambic_mode',5),('wpm',0),('ratio',8),('tx_enable',1)]:
            self.assertFalse(self.s.save(dict(self.val,**{k:v})))
    def test_repeat(self):
        self.s.save(self.val)
        self.s.save(self.val)
        self.assertEqual(self.s.latest()[0][0],1)
    def test_commands(self):
        cmd=ModeCommand(Mock(iambic_mode=16),Mock(local=18),Mock(),Mock(cwvolum=800),Mock())
        cmd.sound.tonfreq.return_value=800
        cmd.timing.get_weighting.return_value=50
        cmd.timing.get_ratio.return_value=3.0
        cmd.pad.decoder.verbose=False
        cmd.settings=self.s
        cmd.active=True
        cmd.emit('S')
        self.assertEqual(cmd.label,'SAVE OK')
        self.assertEqual(self.s.latest()[0][1],self.val)
        cmd.active=True
        cmd.emit('C')
        self.assertTrue(cmd.active)
        cmd.active=True
        cmd.settings.save=Mock(side_effect=OSError())
        cmd.emit('S')
        self.assertEqual(cmd.label,'SAVE ERROR')
