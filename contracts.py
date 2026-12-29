"""Check timed samples against an independent segment traversal."""
from cue_tools import hold_progress, time_range
import csv
import io
import math

CHECK_NAME = 'Cue timing / compatibility'
SCOPE = ('Checks durations, cue positions and pause transitions, including '
         'the first and last frames. No rendering is performed.')


def compare_curve(positions, hold, frames):
    if not positions or len(positions) > 128 or not 2 <= frames <= 1_000_000:
        return False
    if not 0 < hold <= 1 or not all(0 < v < 1 for v in positions):
        return False
    span = 1 + len(positions) * hold
    if span > 1.9:
        return False
    # The reference uses source-relative durations. The library takes a
    # fraction of playback time. Exercise both sides of every discontinuity.
    samples = {i / 64 for i in range(65)} | {1 / frames, 1 - 1 / frames}
    for i, pos in enumerate(positions):
        for j in [i, i + 1]:
            edge = (pos + j * hold) / span
            for delta in (-1 / frames, 0, 1 / frames):
                samples.add(max(0, min(1, edge + delta)))
    previous = 0
    for t in sorted(samples):
        cursor, start = t * span, 0
        for pos in positions:
            if cursor <= pos - start:
                break
            cursor -= pos - start
            start = pos
            cursor = max(0, cursor - hold)
        expected = min(1, start + cursor)
        value = hold_progress(t, positions, hold=hold / span, budget=0.5)
        if not (0 <= value <= 1 and value + 1e-12 >= previous and
                math.isclose(value, expected, abs_tol=1e-11, rel_tol=0)):
            return False
        previous = value
    return True


def check_contract(docs, samples, parse):
    try:
        table = csv.DictReader(io.StringIO(docs[samples['axis']]), strict=True)
        rows = list(table)
        if not 2 <= len(rows) <= 12000:
            return False
        names = [r[samples['column']] for r in rows]
        axis = {v: float(v) for v in names}
        if not all(map(math.isfinite, axis.values())):
            return False
        low, high = min(axis.values()), max(axis.values())
        if low >= high:
            return False
        config = parse(docs[samples['config']])
        for key in samples['path']:
            config = config[key]
        marks = {str(item[samples['field']]) for item in config}
        if 'flag' in samples:
            marks.update(n for n, row in zip(names, rows) if row[samples['flag']])
        positions = sorted({(axis[x] - low) / (high - low) for x in marks} - {0, 1})
        if not positions:
            return False
        for key in samples['clips']:
            clip = parse(docs[key])
            seconds = time_range({'start': 0, 'duration': clip[samples['length']]})[1]
            fps = clip[samples['rate']]
            if type(fps) is not int or not 1 <= fps <= 240:
                return False
            if not compare_curve(positions, samples['hold'], round(seconds * fps)):
                return False
        return bool(samples['clips'])
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, csv.Error):
        return False
