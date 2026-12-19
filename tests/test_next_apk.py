import json
import tempfile
import unittest
from pathlib import Path

from android_reader_gestures import AndroidReaderGestures, request_orientation
from pomodoro import Pomodoro, delivery_ack, locked_snapshot, request_schedule, restore_locked
from locked_reading import accept_result
from reader_interactions import SessionSummary
from reader_prefs import Preferences
from reading_goals import add_words, daily_totals
from datetime import date


class NextApkTest(unittest.TestCase):
    def test_only_current_three_finger_request_consumes_once(self):
        with tempfile.TemporaryDirectory() as d:
            gestures = AndroidReaderGestures(d)
            root = Path(d)
            request = root / ".pulso-reader-catalog"
            gestures.set_enabled(True)
            previous = gestures.token
            gestures.set_enabled(False)
            self.assertFalse((root / ".pulso-reader-gestures").exists())
            gestures.set_enabled(True)
            request.write_text(previous)
            self.assertFalse(gestures.take_catalog())
            request.write_text(gestures.token)
            self.assertTrue(gestures.take_catalog())
            self.assertFalse(gestures.take_catalog())

    def test_preferences_store_orientation_and_exit_summary_starting_off(self):
        with tempfile.TemporaryDirectory() as d:
            prefs = Preferences(d)
            self.assertEqual(prefs.values["orientation"], "Vertical")
            self.assertFalse(prefs.values["exit_summary"])
            prefs.save(dict(orientation="Horizontal", exit_summary=True))
            request_orientation(d)
            self.assertTrue((Path(d) / ".pulso-orientation").exists())
            self.assertEqual(Preferences(d).values["orientation"], "Horizontal")
            self.assertTrue(Preferences(d).values["exit_summary"])

    def test_session_does_not_count_skips_or_repeat_screens(self):
        summary = SessionSummary()
        summary.complete(0, reached_last=False, measured_words=90)
        summary.complete(50, reached_last=True, measured_words=0)
        summary.complete(100, reached_last=True, measured_words=60)
        summary.complete(100, reached_last=True, measured_words=3)
        self.assertEqual(dict(summary.rows(60, 30)), {
            "Pantallas leídas": "1", "Palabras medidas": "60",
            "Tiempo activo": "0 min 30 s", "Palabras por minuto": "120"})
        summary.reset()
        self.assertEqual(dict(summary.rows(0, 0))["Palabras por minuto"], "Sin datos")

    def test_gamification_does_not_reuse_text_after_reflow(self):
        book = {}
        day = date(2026, 12, 19)
        add_words(book, 3, day, span=(0, 14))
        add_words(book, 5, day, span=(0, 22))
        add_words(book, 3, day, span=(14, 28))
        add_words(book, 1, day, span=(28, 28))
        self.assertEqual(daily_totals([book]), {day: 6})
        self.assertEqual(book["goal_text_spans"], [[0, 28]])

    def test_locked_pomodoro_handoff_keeps_deadline_and_rejects_stale_sessions(self):
        old = Pomodoro()
        old.reset(100)
        snapshot = locked_snapshot(old, "same", (1, 1, 4, 8), True)
        self.assertEqual(snapshot["origin_ms"], 100000)
        self.assertFalse(snapshot["waiting"])
        self.assertTrue(snapshot["sound"])
        self.assertFalse(restore_locked(old, snapshot, "another", 140, 4))
        resumed = {**snapshot, "revision": old.revision + 1, "origin_ms": 161000,
                   "resting": True, "completed_blocks": 1}
        with tempfile.TemporaryDirectory() as d:
            result = Path(d) / ".pulso-lock-result"
            result.write_text(json.dumps({"token": "wrong", "positions": {}, "pomodoro": resumed}))
            received = []
            self.assertFalse(accept_result(d, ("right", set()), {}, on_pomodoro=received.append))
            self.assertEqual(received, [])
            result.write_text(json.dumps({"token": "right", "positions": {}, "pomodoro": resumed}))
            accept_result(d, ("right", set()), {}, on_pomodoro=received.append)
            self.assertEqual(received, [resumed])
            self.assertFalse(result.exists())
        self.assertTrue(restore_locked(old, received[0], "same", 180, 4))
        self.assertEqual(old.deadline(1, 1, 4, 8), 221)
        self.assertTrue(old.resting)

    def test_native_due_request_and_matching_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertTrue(request_schedule(d, "phase-3", 75, "lectura", True, fire=True))
            payload = json.loads((root / ".pulso-pomodoro-schedule").read_text())
            self.assertTrue(payload.pop("fire"))
            self.assertEqual(payload, dict(token="phase-3", due=75000, cue="lectura", sound=True))
            ack = root / ".pulso-pomodoro-delivery"
            self.assertEqual(delivery_ack(d, "phase-3"), {})
            ack.write_text("not json")
            self.assertEqual(delivery_ack(d, "phase-3"), {})
            ack.write_text('{"token":"phase-2","vibration_started":true}')
            self.assertEqual(delivery_ack(d, "phase-3"), {})
            ack.write_text('{"token":"phase-3","vibration_started":true,"sound_started":false}')
            self.assertIs(delivery_ack(d, "phase-3")["vibration_started"], True)


if __name__ == "__main__":
    unittest.main()
