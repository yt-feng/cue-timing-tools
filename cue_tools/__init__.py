"""Numerical utilities for planning and sampling timed media cues."""
from bisect import bisect_right
import cmath
import math
import re
import unicodedata

__all__ = ["time_range", "hold_progress", "envelope", "level_cue", "beat_grid", "caption_cues"]


def _number(value, lower=0, upper=math.inf):
    if isinstance(value, bool):
        raise ValueError("booleans are not numbers")
    value = float(value)
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError("number out of range")
    return value


def _positive(value):
    value = _number(value)
    if value <= 0:
        raise ValueError("expected a positive value")
    return value


def _clock(value, unit):
    if isinstance(value, str) and ":" in value:
        match = re.fullmatch(r"(?:(\d+):)?(\d+):([0-5]\d(?:\.\d+)?)", value.strip())
        if match is None or (match[1] is not None and int(match[2]) >= 60):
            raise ValueError("invalid clock time")
        return _number(int(match[1] or 0) * 3600 + int(match[2]) * 60 + float(match[3]))
    scales = {"s": 1, "ms": 1000, "cs": 100}
    if unit not in scales:
        raise ValueError("unknown time unit")
    return _number(value) / scales[unit]


def time_range(row):
    """Return an increasing pair of seconds from start and end or duration."""
    def field(name):
        matches = [key for key in (name, name + "_ms", name + "_seconds") if key in row]
        if len(matches) != 1:
            raise ValueError("expected one " + name + " field")
        key = matches[0]
        unit = {"_ms": "ms", "_seconds": "s"}.get(key[len(name):], row.get("unit", "s"))
        return _clock(row[key], unit)

    start = field("start")
    has_end = any(key in row for key in ("end", "end_ms", "end_seconds"))
    has_duration = any(key in row for key in ("duration", "duration_ms", "duration_seconds"))
    if has_end == has_duration:
        raise ValueError("supply either an end or a duration")
    end = field("end") if has_end else _number(start + field("duration"))
    if end <= start:
        raise ValueError("empty or reversed cue")
    return start, end


def hold_progress(progress, markers, hold=0.05, budget=0.25):
    """Map playback progress to source progress with equal pauses at markers."""
    p = _number(progress, 0, 1)
    positions = sorted({_number(x, 0, 1) for x in markers} - {0, 1})
    limit = _number(budget, 0, 0.95)
    pause = min(_number(hold, 0, 1), limit / max(1, len(positions)))
    travel = 1 - len(positions) * pause
    for index, position in enumerate(positions):
        arrival = position * travel + index * pause
        if p < arrival:
            return (p - index * pause) / travel
        if p <= arrival + pause:
            return position
    return min(1.0, (p - len(positions) * pause) / travel)


def _smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def envelope(time, spans, attack=0.08, release=0.12, baseline=0):
    """Sample (start, end, value) holds. Approach the target before each onset."""
    t = _number(time)
    attack, release = _positive(attack), _positive(release)
    base = _number(baseline, -math.inf)
    values = [(_number(start), _number(end), _number(v, -math.inf)) for start, end, v in spans]
    if any(end <= start for start, end, _ in values):
        raise ValueError("empty hold")
    starts = [s for s, _, _ in values]
    if any(a >= b for a, b in zip(starts, starts[1:])):
        raise ValueError("onsets must be strictly increasing")
    i = bisect_right(starts, t)
    if not i:
        return base if not values else base + (values[0][2] - base) * _smooth(1 - (starts[0] - t) / attack)
    start, end, height = values[i - 1]
    if i == len(values):
        return base + (height - base) * _smooth(1 - (t - end) / release)
    upcoming = starts[i]
    transition = min(attack + release, (upcoming - start) / 2)
    end = min(end, upcoming - transition)
    reset = end + min(release, (upcoming - end) / 2)
    if t <= reset:
        strength = 1 if t <= end else _smooth(1 - (t - end) / (reset - end))
        return base + (height - base) * strength
    lead = min(attack, upcoming - reset)
    return base + (values[i][2] - base) * _smooth(1 - (upcoming - t) / lead)


def level_cue(samples, rate, time, markers=(), window=0.025, width=0.07, gain=1.0):
    """Blend a centered RMS level with a Gaussian emphasis around marked times."""
    rate, t = _positive(rate), _number(time)
    radius = max(1, round(_positive(window) * rate / 2))
    center = round(t * rate)
    block = samples[max(0, center - radius):center + radius + 1]
    rms = math.sqrt(math.fsum(_number(v, -1, 1) ** 2 for v in block) / max(1, len(block)))
    width = _positive(width)
    distance = min((abs(t - _number(point)) for point in markers), default=math.inf)
    return min(1.0, max(rms * _number(gain), math.exp(-((distance / width) ** 2))))


def beat_grid(onsets, candidates=range(60, 181)):
    """Estimate tempo and one nearby beat from phase agreement of event times."""
    times = sorted({_number(t) for t in onsets})
    if len(times) < 3:
        raise ValueError("at least three different onsets required")
    if len(times) > 4096:
        raise ValueError("supply at most 4096 distinct onsets")
    best = None
    for bpm in candidates:
        period = 60 / _positive(bpm)
        phase = [cmath.exp(1j * math.tau * (t - times[0]) / period) for t in times]
        fundamental = sum(phase) / len(times)
        doubled = sum(z * z for z in phase) / len(times)
        score = abs(fundamental) + 0.5 * abs(doubled)
        if best is None or score > best[0] + 1e-10:
            wave = fundamental if abs(fundamental) >= abs(doubled) / 2 else doubled
            step = period if wave == fundamental else period / 2
            offset = times[0] + cmath.phase(wave) * step / math.tau
            best = (score, float(bpm), max(0, offset))
    if best is None:
        raise ValueError("no tempo candidates")
    return {"bpm": best[1], "anchor": best[2]}


def _width(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1


def caption_cues(text, frames, columns=36):
    """Wrap at punctuation or spaces and distribute a whole number of frames."""
    if type(frames) is not int or frames <= 0 or type(columns) is not int or columns < 2:
        raise ValueError("invalid frame count or width")
    lines = []
    for paragraph in text.splitlines():
        pending = paragraph.strip()
        while pending:
            used = limit = preferred = 0
            for i, c in enumerate(pending):
                used += _width(c)
                if used > columns:
                    break
                limit = i + 1
                if c.isspace() or c in ",.!?;:，。！？、；：":
                    preferred = limit
            cut = limit if limit == len(pending) else (preferred or limit)
            lines.append(pending[:cut].strip())
            pending = pending[cut:].lstrip()
    if len(lines) > frames:
        raise ValueError("need at least one frame per caption")
    weights = [max(1, sum(_width(c) for c in line if not c.isspace())) for line in lines]
    total = sum(weights)
    cues = []
    cursor = cumulative = 0
    for index, (line, weight) in enumerate(zip(lines, weights), 1):
        cumulative += weight
        end = index + ((frames - len(lines)) * cumulative + total // 2) // total
        cues.append({"start": cursor, "end": end, "text": line})
        cursor = end
    return cues
