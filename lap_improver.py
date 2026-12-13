"""lap_improver.py - Compares saved laps to the best lap, corner by corner.

Works only from the files lap_saver.py writes, so Assetto Corsa does not need
to be running:

    python lap_improver.py                         # latest track/car in data/laps.csv
    python lap_improver.py --data-dir sample_data  # use the shared sample laps
    python lap_improver.py --plot                  # also show a time-delta plot

How it works
  1. Every lap is resampled onto the same grid of track positions, so index i
     means "the same spot on track" for every lap (comparing by time would
     compare different corners).
  2. Corners are found on the best lap: zones where the driver brakes or lifts
     and the speed drops.
  3. delta = lap time-at-position minus best time-at-position. The change in
     delta across a corner's section is the time lost (or gained) there.
  4. Brake point, minimum speed and throttle pickup are compared with the best
     lap to explain *why* the time was lost.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

from lap_saver import DATA_DIR

GRID_STEP_M = 2.0            # resample resolution along the track

# Corner detection (run on the best lap)
BRAKE_ON = 0.10              # brake pedal above this = braking
LIFT_BELOW = 0.60            # throttle below this = lifting
FULL_THROTTLE = 0.90         # throttle at/above this = back on the power
MERGE_GAP_M = 40             # brake/lift zones closer than this are one corner
MIN_SPEED_DROP_KMH = 5       # ignore lifts that barely slow the car (gear shifts)
SECTION_LEAD_M = 50          # a corner's section starts this far before its brake point

# Mistake thresholds (compared with the best lap)
BRAKE_POINT_M = 10
THROTTLE_POINT_M = 10
MIN_SPEED_KMH = 3

# Consistency
LOSS_S = 0.05                # a lap "loses" a corner if it is at least this much slower there
CONSISTENT_SHARE = 0.6       # ...in at least this share of laps = a consistent problem

MISTAKE_TEXT = {
    "brake_early": "brakes {:.0f} m early",
    "brake_late": "brakes {:.0f} m late and loses corner speed",
    "slow_mid": "{:.0f} km/h slower at the apex",
    "fast_entry": "{:.0f} km/h too fast in, delays the throttle",
    "throttle_late": "full throttle {:.0f} m late",
}

# Sprint 4: plain-English coaching tip for each mistake
TIP_TEXT = {
    "brake_early": "Brake about {:.0f} m later into {corner}.",
    "brake_late": "Brake a little earlier into {corner}: braking {:.0f} m later is costing you "
                  "corner speed.",
    "slow_mid": "Carry about {:.0f} km/h more through {corner}. Ease off the brake more "
                "gradually as you turn in.",
    "fast_entry": "Enter {corner} a little slower ({:.0f} km/h too fast) so you can get back on "
                  "the throttle earlier.",
    "throttle_late": "Get to full throttle about {:.0f} m sooner out of {corner}.",
}


# ---------------------------------------------------------------- loading ---

def _to_bool(text, default):
    if text is None or text == "":
        return default
    return str(text).strip().lower() == "true"


def load_summary(data_dir):
    """Read laps.csv into a list of dicts with proper types."""
    path = Path(data_dir) / "laps.csv"
    if not path.exists():
        raise SystemExit(f"No laps found: {path} does not exist. Run lap_logger.py first.")
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["lap_time_ms"] = int(r["lap_time_ms"])
        r["track_length_m"] = float(r.get("track_length_m") or 0)
        r["valid"] = _to_bool(r.get("valid"), True)
        r["complete"] = _to_bool(r.get("complete"), True)
        r["out_lap"] = _to_bool(r.get("out_lap"), False)
    return rows


def usable_laps(rows, data_dir, track, track_config, car):
    """Laps worth comparing: same track/car, valid, complete, not an out lap."""
    laps = []
    for r in rows:
        if (r["track"], r["track_config"], r["car"]) != (track, track_config, car):
            continue
        if not (r["valid"] and r["complete"]) or r["out_lap"] or r["lap_time_ms"] <= 0:
            continue
        if not (Path(data_dir) / r["telemetry_file"]).exists():
            continue
        laps.append(r)
    return laps


def find_best_lap(laps):
    return min(laps, key=lambda r: r["lap_time_ms"])


def load_lap(path, lap_time_s):
    """Read one lap's telemetry CSV and clean it so positions only go forward."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}

    # Drop the ~0.99 samples right after the line and ~0.0 samples right before it
    pos = cols["track_pos"]
    start, end = 0, len(pos)
    while start < end and pos[start] > 0.5:
        start += 1
    while end > start and pos[end - 1] < 0.5:
        end -= 1
    lap = {k: v[start:end] for k, v in cols.items()}

    # np.interp needs positions that strictly increase: keep only samples where
    # the car reached a new furthest point (drops jitter and tiny reversals)
    run_max = np.maximum.accumulate(lap["track_pos"])
    keep = np.r_[True, run_max[1:] > run_max[:-1]]
    lap = {k: v[keep] for k, v in lap.items()}

    # Pin the ends: the lap timer is 0 at the line and equals the lap time at the next line
    if lap["track_pos"][0] > 0:
        lap = {k: np.insert(v, 0, v[0]) for k, v in lap.items()}   # copy first sample to the front
        lap["track_pos"][0] = 0.0
        lap["time_s"][0] = 0.0
    if lap["track_pos"][-1] < 1:
        lap = {k: np.append(v, v[-1]) for k, v in lap.items()}     # copy last sample to the end
        lap["track_pos"][-1] = 1.0
        lap["time_s"][-1] = lap_time_s
    return lap


def resample(lap, grid):
    """Every channel at the same track positions, so laps can be compared index by index."""
    return {k: np.interp(grid, lap["track_pos"], v) for k, v in lap.items() if k != "track_pos"}


# ---------------------------------------------------------------- corners ---

def _runs(mask):
    """[start, end) index pairs of consecutive True values."""
    runs, start = [], None
    for i, on in enumerate(mask):
        if on and start is None:
            start = i
        elif not on and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(mask)))
    return runs


def _first(mask, start, stop):
    idx = np.flatnonzero(mask[start:stop])
    return start + int(idx[0]) if len(idx) else None


def find_corners(best, dist):
    """Corners on the best lap: brake/lift zones where the car really slows down."""
    n = len(dist)
    active = (best["brake"] > BRAKE_ON) | (best["throttle"] < LIFT_BELOW)

    zones = []
    for s, e in _runs(active):
        if zones and dist[s] - dist[zones[-1][1] - 1] < MERGE_GAP_M:
            zones[-1][1] = e
        else:
            zones.append([s, e])

    corners = []
    for s, e in zones:
        exit_ = _first(best["throttle"] >= FULL_THROTTLE, e, n)
        exit_ = n - 1 if exit_ is None else exit_
        apex = s + int(np.argmin(best["speed_kmh"][s:exit_ + 1]))
        if best["speed_kmh"][s] - best["speed_kmh"][apex] < MIN_SPEED_DROP_KMH:
            continue   # a gear-shift lift, not a corner
        corners.append({"entry": s, "apex": apex, "exit": exit_})

    # Each corner owns a section of track: from just before its braking point up
    # to just before the next corner's. Straights are charged to the corner
    # before them, because a bad exit is what costs time on the following straight.
    for i, c in enumerate(corners):
        c["name"] = f"T{i + 1}"
        start = int(np.searchsorted(dist, dist[c["entry"]] - SECTION_LEAD_M))
        if i > 0:
            start = max(start, corners[i - 1]["exit"])
        c["start"] = start
    for i, c in enumerate(corners):
        c["end"] = corners[i + 1]["start"] if i + 1 < len(corners) else n - 1
    return corners


# --------------------------------------------------------------- analysis ---

def corner_time_lost(delta, corners):
    """Seconds lost in each corner's section (positive = slower than best)."""
    lost = {}
    for i, c in enumerate(corners):
        lost[c["name"]] = delta[c["end"]] - delta[c["start"]]
    if corners:   # the bit from the line to T1's section belongs to the last corner
        lost[corners[-1]["name"]] += delta[corners[0]["start"]] - delta[0]
    return lost


def _corner_points(lap, c):
    """Brake point, apex speed and throttle pickup for one lap in one corner's section."""
    s, e = c["start"], c["end"]
    slowing = (lap["brake"] > BRAKE_ON) | (lap["throttle"] < LIFT_BELOW)
    apex = s + int(np.argmin(lap["speed_kmh"][s:e + 1]))
    return {
        "brake": _first(slowing, s, apex + 1),
        "min_speed": float(lap["speed_kmh"][apex]),
        "throttle": _first(lap["throttle"] >= FULL_THROTTLE, apex, e + 1),
    }


def _gap_m(dist, mine, ref):
    """Metres between two track points, or None if either is missing."""
    if mine is None or ref is None:
        return None
    return dist[mine] - dist[ref]


def detect_mistakes(lap, best, c, dist):
    """List of (mistake_code, size) for one lap in one corner."""
    me, ref = _corner_points(lap, c), _corner_points(best, c)
    brake_m = _gap_m(dist, me["brake"], ref["brake"])           # negative = braked earlier
    throttle_m = _gap_m(dist, me["throttle"], ref["throttle"])  # positive = throttle later
    speed = me["min_speed"] - ref["min_speed"]                  # negative = slower at apex

    braked_early = brake_m is not None and brake_m < -BRAKE_POINT_M
    braked_late = brake_m is not None and brake_m > BRAKE_POINT_M
    throttle_late = throttle_m is not None and throttle_m > THROTTLE_POINT_M
    slower = speed < -MIN_SPEED_KMH
    faster = speed > MIN_SPEED_KMH

    found = []
    if braked_early:
        found.append(("brake_early", -brake_m))
    if braked_late and slower:
        found.append(("brake_late", brake_m))      # braked later but it cost corner speed
    elif slower:
        found.append(("slow_mid", -speed))
    if faster and throttle_late:
        found.append(("fast_entry", speed))        # too fast in, so had to wait for the throttle
    elif throttle_late:
        found.append(("throttle_late", throttle_m))
    return found


def analyze(data_dir=DATA_DIR, track=None, track_config=None, car=None):
    """Compare every usable lap with the best one. Returns a results dict."""
    data_dir = Path(data_dir)
    rows = load_summary(data_dir)
    if track is None:
        last = rows[-1]
        track, track_config, car = last["track"], last["track_config"], last["car"]

    laps = usable_laps(rows, data_dir, track, track_config, car)
    if len(laps) < 2:
        raise SystemExit(f"Need at least 2 valid, complete laps for {track} / {car} "
                         f"(found {len(laps)}).")

    best_row = find_best_lap(laps)
    track_len = best_row["track_length_m"] or 1000.0
    n = max(500, int(track_len / GRID_STEP_M))
    grid = np.linspace(0.0, 1.0, n)
    dist = grid * track_len

    def prepared(row):
        lap = load_lap(data_dir / row["telemetry_file"], row["lap_time_ms"] / 1000)
        return resample(lap, grid)

    best = prepared(best_row)
    corners = find_corners(best, dist)

    per_corner = {c["name"]: {"losses": [], "mistakes": defaultdict(list)} for c in corners}
    lap_results = []
    for row in laps:
        if row is best_row:
            continue
        lap = prepared(row)
        delta = lap["time_s"] - best["time_s"]
        lost = corner_time_lost(delta, corners)
        mistakes = {}
        for c in corners:
            per_corner[c["name"]]["losses"].append(lost[c["name"]])
            mistakes[c["name"]] = detect_mistakes(lap, best, c, dist)
            if lost[c["name"]] < LOSS_S:
                continue   # didn't lose time here, so whatever was different wasn't a mistake
            for code, size in mistakes[c["name"]]:
                per_corner[c["name"]]["mistakes"][code].append(size)
        lap_results.append({"row": row, "delta": delta, "lost": lost, "mistakes": mistakes})

    summary = []
    n_laps = len(lap_results)
    for c in corners:
        pc = per_corner[c["name"]]
        losses = np.array(pc["losses"])
        laps_losing = int((losses >= LOSS_S).sum())
        mistakes = sorted(
            ((code, len(v), float(np.mean(v))) for code, v in pc["mistakes"].items()),
            key=lambda m: -m[1])
        summary.append({
            "corner": c["name"],
            "at_m": float(dist[c["apex"]]),
            "avg_lost_s": float(losses.mean()),
            "laps_losing": laps_losing,
            "consistent": (laps_losing / n_laps >= CONSISTENT_SHARE
                           and losses.mean() >= LOSS_S),
            "mistakes": mistakes,     # [(code, laps, average size)], most common first
        })
    summary.sort(key=lambda s: -s["avg_lost_s"])

    return {"track": track, "track_config": track_config, "car": car,
            "track_length_m": track_len, "best": best_row, "dist": dist,
            "corners": corners, "laps": lap_results, "summary": summary}


def coaching_tips(res, limit=3):
    """Top tips: the most common mistake in each corner that costs time, biggest loss first."""
    tips = []
    for s in res["summary"]:          # already sorted by time lost
        if s["avg_lost_s"] < LOSS_S or not s["mistakes"]:
            continue
        code, _, size = s["mistakes"][0]
        tips.append({"corner": s["corner"], "lost_s": s["avg_lost_s"],
                     "text": TIP_TEXT[code].format(size, corner=s["corner"])})
    return tips[:limit]


# ----------------------------------------------------------------- output ---

def print_report(res):
    config = f" ({res['track_config']})" if res["track_config"] else ""
    best = res["best"]
    n = len(res["laps"])
    print(f"\n{res['track']}{config} | {res['car']}")
    print(f"Best lap: {best['lap_time']} (lap {best['lap_number']}, session {best['session_id']})"
          f" | compared against {n} other lap{'s' if n != 1 else ''}"
          f" | {len(res['corners'])} corners found\n")

    print(f"{'Corner':<8}{'Apex':>8}{'Avg lost':>11}{'Laps losing':>14}   Main issue")
    print("-" * 78)
    for s in res["summary"]:
        flag = " !" if s["consistent"] else "  "
        issue = "-"
        if s["mistakes"]:
            code, count, size = s["mistakes"][0]
            issue = f"{MISTAKE_TEXT[code].format(size)} ({count}/{n} laps)"
        print(f"{s['corner']:<8}{s['at_m']:>6.0f} m{s['avg_lost_s']:>+10.3f}s"
              f"{s['laps_losing']:>9}/{n:<3}{flag}  {issue}")

    worst = [s for s in res["summary"] if s["consistent"]]
    print("\n! = loses time in at least "
          f"{CONSISTENT_SHARE:.0%} of laps")
    if worst:
        print("Focus on: " + ", ".join(s["corner"] for s in worst[:3]))

    tips = coaching_tips(res)
    if tips:
        print("\nCoaching tips:")
        for i, tip in enumerate(tips, start=1):
            print(f"  {i}. {tip['text']} (worth ~{tip['lost_s']:.2f} s per lap)")


def plot_delta(res, save_to=None):
    """Show the delta plot, or save it to an image file if save_to is given."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("Install matplotlib to see the plot:  pip install matplotlib")
        return
    dist = res["dist"]
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for lap in res["laps"]:
        ax.plot(dist, lap["delta"], lw=1, alpha=0.7,
                label=f"Lap {lap['row']['lap_number']} ({lap['row']['lap_time']})")
    ax.axhline(0, color="black", lw=0.8)
    for c in res["corners"]:
        ax.axvspan(dist[c["start"]], dist[c["end"]], color="grey",
                   alpha=0.08 if int(c["name"][1:]) % 2 else 0.0)
        ax.annotate(c["name"], (dist[c["apex"]], 1.0), xycoords=("data", "axes fraction"),
                    ha="center", va="bottom", fontsize=8)
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel(f"Seconds behind best lap ({res['best']['lap_time']})")
    ax.set_title("Time delta vs best lap (rising = losing time)", pad=18)
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    if save_to:
        fig.savefig(save_to, dpi=110)
        plt.close(fig)
    else:
        plt.show()


def main():
    parser = argparse.ArgumentParser(description="Find the corners where you lose time.")
    parser.add_argument("--data-dir", default=DATA_DIR, help="folder containing laps.csv")
    parser.add_argument("--plot", action="store_true", help="show a time-delta plot")
    args = parser.parse_args()

    res = analyze(args.data_dir)
    print_report(res)
    if args.plot:
        plot_delta(res)


if __name__ == "__main__":
    main()