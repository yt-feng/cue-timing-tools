# Cue timing tools

A small Python library and JSON command for working with timed media. It
uses the Python standard library and operates on numbers and strings.
All bundled examples and offline tests use synthetic inputs.

## Quick start

Run from the checkout using Python 3.10 or newer.

```sh
printf '%s' '{"row":{"start_ms":50,"duration_ms":200}}' | python3 -m cue_tools time_range
```

The result is `[0.05, 0.25]` in seconds. Each command reads a JSON object
whose keys match the corresponding function arguments.

```python
from cue_tools import hold_progress, caption_cues, envelope

position = hold_progress(0.52, markers=[0.5], hold=0.1)
assert position == 0.5
cues = caption_cues("First line\nSecond line", frames=72)
assert cues[0]["start"] == 0 and cues[-1]["end"] == 72
assert envelope(0.5, [(0.25, 1.0, 0.8)]) == 0.8
```

## Operations

| Function | Inputs and behavior |
| --- | --- |
| `time_range(row)` | Parse a start and either end or duration. Plain values use seconds unless the row sets `unit` to `ms` or `cs`. Explicit field suffixes `_seconds` and `_ms` take precedence. Clock strings accept minutes and seconds with optional hours. |
| `hold_progress(progress, markers)` | Map normalized playback time to normalized source time. Each interior marker gets an equal pause. The total pause fraction is capped by `budget`. |
| `envelope(time, spans)` | Sample a smooth value from sorted triples of start, end and value. The transition reaches its target at onset. Overlapping holds release briefly between onsets. |
| `level_cue(samples, rate, time)` | Compute a centered RMS level from normalized mono samples. Optional `markers` add emphasis with a Gaussian profile. The output stays between zero and one. |
| `beat_grid(onsets)` | Estimate a tempo and reference beat from at least three distinct event times. The default search covers 60 to 180 BPM. For ambiguous subdivisions, supply the expected tempo range as `candidates`. Ties favor the first candidate. |
| `caption_cues(text, frames)` | Break mixed-width text at spaces or punctuation. Divide an integer frame budget among lines in proportion to their widths. Each span includes its start and excludes its end. |

Time arguments use seconds unless stated otherwise. Character widths are an
approximation. For precise line fitting, measure the final typeface separately.

Run `python3 -B -m unittest -v test_cues` for unit tests.

## Compatibility checks

Run `python3 -B -m unittest test_compatibility test_contracts` to test the adapter
offline. The separate Compatibility workflow reads approved examples from a
single-repository GitHub App installation per profile. It checks the default
branch, selected branch heads and same-repository pull requests. It ignores
forks. Input files are data only. No external code runs, and the job keeps no
private files, caches or artifacts.

The owner can preview on the default branch or select `record` to add a check
to each tested revision. Each check covers only the selected library interface.
A changed reference fragment requires review. Identical results are not posted
twice. Scheduled checks require the repository variable `CONTRACT_CHECKS` to
equal `enabled`. Store each profile's client ID, private key, repository name,
numeric ID and JSON specification in repository secrets. Do not commit fixtures.

The adapter compares playback positions with a second interval traversal.
It samples both sides of each hold and checks the clip boundaries.
