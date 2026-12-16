import unittest

from reader_interactions import SessionClock, TAP_WINDOW, TapAction, TapSequence


class TapSequenceTest(unittest.TestCase):
    def test_single_and_double_ignore_stale_timers(self):
        taps = TapSequence()
        _, first = taps.add(10, 10, 0, "a")
        self.assertEqual(taps.settle(first), TapAction(1, 10, 10, "a"))
        _, old = taps.add(0, 0, 2, "b")
        _, new = taps.add(36, 0, 2.1, "b")
        self.assertIsNone(taps.settle(old))
        self.assertEqual(taps.settle(new), TapAction(2, 36, 0, "b"))
        _, token = taps.add(0, 0, 3, "b")
        taps.cancel()
        self.assertIsNone(taps.settle(token))

    def test_third_tap_fires_immediately_and_cancels_old_tokens(self):
        taps = TapSequence()
        _, first = taps.add(0, 0, 0, "book")
        _, second = taps.add(20, 0, .1, "book")
        action, timeout = taps.add(40, 0, .2, "book")
        self.assertEqual(action, TapAction(3, 40, 0, "book"))
        self.assertIsNone(timeout)
        self.assertIsNone(taps.settle(first))
        self.assertIsNone(taps.settle(second))

    def test_distance_and_window_split_before_a_new_context(self):
        taps = TapSequence()
        _, previous = taps.add(0, 0, 0, "old")
        self.assertIsNone(taps.flush_before(36, 0, TAP_WINDOW-.01))
        self.assertEqual(taps.flush_before(36, 0, TAP_WINDOW), TapAction(1, 0, 0, "old"))
        self.assertIsNone(taps.settle(previous))
        taps.add(1, 1, .31, "new")
        self.assertEqual(taps.flush_before(38, 1, .35), TapAction(1, 1, 1, "new"))


class SessionClockTest(unittest.TestCase):
    def test_pause_and_resume_then_reset(self):
        clock = SessionClock()
        clock.sync(True, 0)
        clock.sync(True, 2)
        self.assertEqual(clock.seconds(4), 4)
        clock.sync(False, 4.7)
        clock.sync(False, 9)
        self.assertEqual(clock.seconds(10), 4)
        clock.sync(True, 11)
        self.assertEqual(clock.seconds(14.5), 8)
        clock.reset()
        self.assertEqual(clock.seconds(100), 0)
