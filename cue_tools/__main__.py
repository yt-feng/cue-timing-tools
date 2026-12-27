"""Run one timing calculation from a JSON object on standard input."""
import argparse
import json
import sys
from . import beat_grid, caption_cues, envelope, hold_progress, level_cue, time_range

operations = {fn.__name__: fn for fn in (time_range, hold_progress, level_cue, beat_grid, envelope, caption_cues)}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("operation", choices=sorted(operations))
args = parser.parse_args()
try:
    value = operations[args.operation](**json.load(sys.stdin))
    print(json.dumps(value, ensure_ascii=False, allow_nan=False))
except (TypeError, ValueError, OverflowError, KeyError) as e:
    parser.error(str(e))
