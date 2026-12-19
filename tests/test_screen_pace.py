import unittest
from screen_pace import ScreenPace

class ScreenPaceTest(unittest.TestCase):
    def test_pause_preserves_time_and_completion_publishes_once(self):
        p = ScreenPace()
        a,b,c,d = (object() for _ in range(4))
        p.sync(a, True, 0)
        p.sync(a, False, 3)
        p.sync(a, True, 99)
        self.assertEqual(p.last, (0,None))
        p.complete(20, 102)
        self.assertEqual(p.last, (6,200))
        p.sync(b, True, 102)
        p.complete(50, 102.5)
        self.assertEqual(p.last, (0,6000))
        p.sync(b, False, 103)
        p.complete(50, 103)
        self.assertEqual(p.last, (0,None))
        p.sync(c, True, 103)
        p.discard()
        p.sync(a, True, 104)
        self.assertEqual(p.last, (0,None))
        p.sync(d, True, 107)
        p.complete(30, 109)
        self.assertEqual(p.last, (2,900))
        p.reset()
        self.assertEqual(p.last, (0,None))
