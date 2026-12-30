"""Recovery and sustained spin on one complete 60-second trajectory."""
from operator import index

import numpy as np


def summarize(q, touch, floor, actions):
    """Score an intact trajectory. Action ticks start at zero and last four steps."""
    q = np.asarray(q)
    touch = None if touch is None else index(touch)
    floor = index(floor)
    ticks = [index(t) for t in actions]
    if q.shape != (12001, 29) or not np.isfinite(q).all():
        raise ValueError("expected one complete finite qpos trajectory")
    if not -1 <= floor <= 12000 or (touch is not None and not 0 <= touch <= 12000):
        raise ValueError("contact step out of range")
    if ticks != sorted(ticks) or any(t < 0 or t > 3000 for t in ticks):
        raise ValueError("expected chronological action ticks within the trial")

    # Cycle 3: horizontal projection of the long axis, before first floor contact.
    stop = len(q) if floor == -1 else floor
    w, x, y, z = q[:stop, 25:29].T
    line = (1 - 2 * (y * y + z * z)) + 1j * (2 * (x * y + w * z))

    def turns(start, end):
        a = line[start:end + 1]
        return float(abs((a[:-1].conj() * a[1:]).imag.sum()) / (2 * np.pi))

    windows = []
    cursor = 0
    latest = None
    for i, tick in enumerate(ticks):
        start = 4 * tick
        end = start + 1200
        full = end <= 12000
        spin = recovered = unaided = prior_tick = None
        if full:
            # A shared boundary sample is allowed. Each later action is counted once.
            while cursor < i and windows[cursor]["end_step"] <= start:
                if windows[cursor]["recovered"]:
                    latest = windows[cursor]["tick"]
                cursor += 1
            prior_tick = latest
            spin = turns(start, end)
            recovered = (touch is not None and touch <= end
                         and (floor == -1 or floor > end) and spin >= 2)
            unaided = recovered and (i + 1 == len(ticks) or ticks[i + 1] >= tick + 300)
        windows.append(dict(tick=tick, start_step=start, end_step=end, full=full,
                            turns=spin, recovered=recovered, unaided=unaided,
                            prior_tick=prior_tick))

    tail = turns(10000, 12000)
    safe = touch is not None and floor == -1
    pairs = [row for row in windows if row["prior_tick"] is not None]
    return dict(
        actions_n=len(ticks),
        recoverable_n=sum(row["full"] for row in windows),
        recovered_n=sum(row["recovered"] is True for row in windows),
        unaided_n=sum(row["unaided"] is True for row in windows),
        repeat_opportunities=len(pairs),
        repeat_n=sum(row["recovered"] for row in pairs),
        tail_turns=tail,
        sustained=safe and turns(0, 12000) >= 10 and tail >= 3,
        windows=windows,
    )
