import unittest
from cue_tools import beat_grid, caption_cues, envelope, hold_progress, level_cue, time_range


class TimingTests(unittest.TestCase):
    def test_clock_and_units(self):
        self.assertEqual(time_range(dict(start="1:02:03.5", duration_ms=500)), (3723.5, 3724.0))
        self.assertEqual(time_range(dict(start=30, unit="cs", end_seconds=2)), (0.3, 2))
        self.assertEqual(time_range(dict(start="3:04", end="3:05")), (184, 185))

    def test_ranges_are_unambiguous(self):
        for row in [dict(start=1, end=0), dict(start=False, end=1),
                    dict(start="2:60", duration=1), dict(start=1, end=2, duration=1),
                    dict(start=0, start_ms=2, end=3), dict(start=0, end=float("inf"))]:
            with self.assertRaises(ValueError):
                time_range(row)

    def test_holds_and_edges(self):
        for p in [0.46, 0.51, 0.54]:
            self.assertAlmostEqual(hold_progress(p, [0, 0.5, 0.5, 1], hold=0.1), 0.5)
        self.assertEqual(hold_progress(0.3, []), 0.3)
        self.assertEqual(hold_progress(0.3, [0.6], budget=0), 0.3)

    def test_holds_are_monotonic(self):
        markers = [i / 10 for i in range(11)]
        values = [hold_progress(i / 100, markers, hold=0.4) for i in range(101)]
        self.assertEqual(sorted(values), values)
        self.assertEqual((values[0], values[-1]), (0, 1))

    def test_envelope_boundaries(self):
        spans = [(1, 2, 0.75)]
        for t, expected in [(0, 0), (1, 0.75), (2, 0.75), (3, 0)]:
            self.assertAlmostEqual(envelope(t, spans), expected)
        self.assertAlmostEqual(envelope(0.96, spans), 0.375)
        self.assertEqual(envelope(0, [], baseline=2), 2)

    def test_repeated_holds_have_a_release(self):
        spans = [(1, 2, 1), (1.2, 2.5, 2)]
        self.assertAlmostEqual(envelope(1.15, spans), 0)
        self.assertEqual(envelope(1.2, spans), 2)
        with self.assertRaises(ValueError):
            envelope(1, spans[::-1])

    def test_window_clipping_and_markers(self):
        self.assertEqual(level_cue([0.5, -0.5], 100, 0), 0.5)
        self.assertEqual(level_cue([], 100, 3), 0)
        self.assertEqual(level_cue([0] * 10, 10, 0.3, markers=[0.3]), 1)
        self.assertGreater(level_cue([], 100, 1, markers=[1.03]), 0.8)
        with self.assertRaises(ValueError):
            level_cue([2], 10, 0)

    def test_beat_grid(self):
        times = [0.1 + i / 2 for i in range(10)]
        result = beat_grid(list(reversed(times)) + [times[0]])
        self.assertEqual(result["bpm"], 120)
        self.assertAlmostEqual(result["anchor"], 0.1)
        self.assertEqual(beat_grid(times, [120, 240])["bpm"], 120)
        with self.assertRaises(ValueError):
            beat_grid([1, 1, 2])

    def test_caption_boundaries(self):
        cues = caption_cues("Hello, world!\n你好，世界。", frames=31, columns=6)
        self.assertEqual([c["text"] for c in cues], ["Hello,", "world!", "你好，", "世界。"])
        self.assertEqual(cues[0]["start"], 0)
        self.assertEqual(cues[-1]["end"], 31)
        self.assertTrue(all(c["end"] > c["start"] for c in cues))
        self.assertTrue(all(a["end"] == b["start"] for a, b in zip(cues, cues[1:])))

    def test_short_caption_budget(self):
        self.assertEqual(caption_cues("  ", 5), [])
        self.assertEqual(caption_cues("e\u0301a", 1, columns=2)[0]["text"], "e\u0301a")
        with self.assertRaises(ValueError):
            caption_cues("one\ntwo", 1)
