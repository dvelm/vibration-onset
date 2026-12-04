# vibration-onset

Classifies a single vibration **trend** series and, when the series changes,
reports **when** the change starts.

Each case is one sensor channel sampled unevenly over about 90 days. The task
is not to detect individual vibration events but to decide what the channel's
level did as a whole:

| label | meaning |
| --- | --- |
| `no_change` | the baseline stays put, including negligible drift |
| `step_stable` | the level moves to a new value and holds it |
| `sustained_rise` | the level keeps climbing and does not settle |
| `spike_recovery` | one excursion well above the baseline that comes back down |
| `insufficient_data` | too little usable support to confirm a change |

`onset_time` is the moment the change begins (seconds of the record) when the
label carries a change, `null` otherwise.

## Running

Reads every `*.in` in the input directory and writes a matching `*.out`:

```bash
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

Input is `{"timestamps": [...], "values": [...]}`; output is
`{"label": "...", "onset_time": <number|null>}`.

## How it decides

1. Readings sitting far below the working level are treated as an inactive
   floor (sensor off), not as signal, and a series without enough active
   readings or enough time coverage is `insufficient_data`.
2. The early level and the final level are compared with medians, with the
   noise measured by median absolute deviation, so one overshoot cannot move
   either level. A shift smaller than the noise, or under an eighth of the
   level, counts as the brief's negligible drift.
3. An excursion that peaks in the middle and returns to the early level is a
   spike; otherwise the series is a rise when it is still climbing at the end
   and a step when it settles on the new level.
4. The onset is the first reading leaving the baseline, backed up across a
   short dip when needed; a change is only reported when at least six readings
   over ten days precede it and seven over fourteen days follow it.

## License

MIT
