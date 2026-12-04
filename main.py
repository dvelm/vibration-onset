import json
import os
import sys
from statistics import median

IND = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
OUTD = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")


def mad_sigma(xs):
    m = median(xs)
    return max(1.4826 * median([abs(x - m) for x in xs]), 1e-9)


def onset_index(series, base, need):
    """First reading clearly above the base that stays above it."""
    for i in range(1, len(series)):
        if series[i] > base + need and series[i - 1] <= base + need:
            return i
    for i in range(len(series)):
        if series[i] > base + need:
            return i
    return None


def classify(ts, vs):
    n = len(vs)
    if n < 15:
        return "insufficient_data", None
    lo, med = min(vs), median(vs)
    # an off sensor logs a floor far below the working level, not a baseline
    floor = lo if lo > 0 and med > lo * 3 else 0.0
    cut = floor + (med - floor) * 0.05
    act = [(t, v) for t, v in zip(ts, vs) if v > cut]
    if len(act) < 15:
        return "insufficient_data", None
    at = [a[0] for a in act]
    av = [a[1] for a in act]
    m = len(av)
    if at[-1] - at[0] < 14:
        return "insufficient_data", None

    # the baseline is the quiet level at the start: drop the top fifth of the
    # early window so an overshoot or an early rise cannot lift it
    w = max(8, m * 2 // 5)
    early = sorted(av[:w])[:max(6, int(w * 0.8))]
    base = median(early)
    late = median(av[-max(6, m // 5):])
    sig = mad_sigma(early)
    delta = late - base
    scale = max(abs(base), 1e-9)

    # a peak in the middle that comes back down, and holds for days rather
    # than a restart's one-reading decay
    p = av.index(max(av))
    peak_drop = av[p] - base
    tail = av[-max(4, m // 6):]
    if 0.1 * m < p < 0.9 * m and peak_drop > max(4 * sig, 0.15 * scale):
        th = base + max(2.5 * sig, 0.25 * peak_drop)
        hi = [i for i, v in enumerate(av) if v > th]
        # one cluster around the peak, not isolated readings days apart
        run, best = 1, 1
        for a, b in zip(hi, hi[1:]):
            run = run + 1 if b - a <= 2 else 1
            best = max(best, run)
        if abs(median(tail) - base) < max(2 * sig, 0.3 * peak_drop):
            if best >= 3 and hi and at[hi[-1]] - at[hi[0]] >= 2:
                i = onset_index(av, base, max(2.5 * sig, 0.15 * peak_drop))
                return "spike_recovery", at[i] if i is not None else at[p]

    # is there a persistent level change at all? a drift under an eighth of the
    # level is the brief's negligible drift, however quiet the sensor
    if abs(delta) <= max(3 * sig, 0.12 * scale):
        # rule C: a departure only at the very end, 2 to 5 readings, too close
        # to the end to be confirmed, is not enough data rather than no change
        th = base + max(4 * sig, 0.20 * scale)
        hi = [i for i, v in enumerate(av) if v > th]
        if 2 <= len(hi) <= 5 and hi[-1] == m - 1 and hi[0] >= m - 8:
            last_pre = at[hi[0] - 1] if hi[0] > 0 else at[0]
            if at[-1] - (last_pre + at[hi[0]]) / 2 < 7:
                return "insufficient_data", None
        return "no_change", None
    if delta <= 0:
        return "no_change", None

    need = max(2.5 * sig, 0.08 * delta)
    i = onset_index(av, base, need)
    if i is None:
        return "no_change", None
    while i > 0 and av[i - 1] > base + 1.5 * sig:
        i -= 1
    if i == 0:
        return "insufficient_data", None

    def confirmed(onset):
        """The brief's support: 6 readings over 10 days before, 7 over 14 after."""
        bef = [t for t in at if t < onset]
        aft = [t for t in at if t >= onset]
        return (len(bef) >= 6 and len(aft) >= 7
                and bef[-1] - bef[0] >= 10 and aft[-1] - aft[0] >= 14)

    onset = (at[i - 1] + at[i]) / 2
    if not confirmed(onset):
        # an overshoot at the start of the record can catch the first crossing.
        # When it carries no support, use the confirmed crossing whose readings
        # settle closest to the final level instead.
        best = None
        for c in range(1, m):
            if av[c] > base + need and av[c - 1] <= base + need:
                cand = (at[c - 1] + at[c]) / 2
                if confirmed(cand):
                    score = abs(median(av[c:c + 5]) - late)
                    if best is None or score < best[0]:
                        best = (score, cand)
        if best is not None:
            onset = best[1]
    if not confirmed(onset):
        return "insufficient_data", None

    # a step settles on the new level; a rise keeps leaving it behind
    aftv = [v for t, v in zip(at, av) if t >= onset]
    k1 = max(4, len(aftv) // 3)
    k2 = max(4, len(aftv) // 2)
    climb = median(aftv[-k2:]) - median(aftv[:k1])
    return ("sustained_rise" if climb > 0.3 * delta else "step_stable"), onset


def main():
    names = sorted(f for f in os.listdir(IND) if f.endswith(".in"))
    os.makedirs(OUTD, exist_ok=True)
    for name in names:
        with open(os.path.join(IND, name), encoding="utf-8") as fh:
            data = json.loads(fh.read())
        label, onset = classify(data["timestamps"], data["values"])
        stem = name[:-3]
        with open(os.path.join(OUTD, stem + ".out"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"label": label, "onset_time": onset}, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    sys.exit(main())
