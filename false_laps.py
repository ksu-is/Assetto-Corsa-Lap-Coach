"""Simulate laps with planted mistakes, written in lap_saver.py's format."""
import csv, sys, numpy as np
from pathlib import Path
sys.path.insert(0, "/home/claude")
from lap_saver import SUMMARY_FIELDS, format_lap_time

OUT = Path(sys.argv[1]); L = 3000; VMAX = 260/3.6
APEX = [(600, 90), (1350, 140), (2100, 70), (2650, 180)]   # (metres, km/h)
FIELDS = ["time_s","track_pos","speed_kmh","throttle","brake","steer","gear","rpm","g_lat","g_long",
          "slip_fl","slip_fr","slip_rl","slip_rr","x","z","tyres_out"]

def simulate(dec=None, apex_delta=None, hold=None, rng=None):
    dec = dec or {}; apex_delta = apex_delta or {}; hold = hold or {}
    s = np.arange(3*L, dtype=float)                     # 3 laps so the loop closes cleanly
    lim = np.full(len(s), VMAX); d = np.full(len(s), 14.0); hold_mask = np.zeros(len(s), bool)
    for k in range(3):
        prev = APEX[-1][0] - L
        for i, (a, v) in enumerate(APEX):
            a0 = a + k*L; vk = (v + apex_delta.get(i, 0)) / 3.6
            lim[a0-15:a0+15] = np.minimum(lim[a0-15:a0+15], vk)
            h = hold.get(i, 0)
            if h: lim[a0+15:a0+15+h] = np.minimum(lim[a0+15:a0+15+h], vk); hold_mask[a0+15:a0+15+h] = True
            d[prev + k*L + 20 : a0] = dec.get(i, 14.0); prev = a
    v = lim.copy()
    for i in range(len(s)-2, -1, -1): v[i] = min(v[i], np.sqrt(v[i+1]**2 + 2*d[i]))
    for i in range(1, len(s)):        v[i] = min(v[i], np.sqrt(v[i-1]**2 + 2*7.0))
    v = v[L:2*L+1]; hm = hold_mask[L:2*L+1]; dist = np.arange(L+1, dtype=float)
    dv = np.r_[np.diff(v), 0]
    brake = (dv < -1e-6).astype(float); throttle = np.where(dv > 1e-6, 1.0, np.where(brake > 0, 0.0, 0.35))
    throttle[(v >= VMAX - 1e-6)] = 1.0; throttle[hm] = 0.35
    t = np.r_[0, np.cumsum(1 / ((v[1:] + v[:-1]) / 2))]
    lap_time = t[-1]
    ts = np.arange(0, lap_time, 0.02)
    pos = np.interp(ts, t, dist) / L
    noise = (rng.normal(0, 0.4, len(ts)) if rng is not None else 0)
    rows = []
    # two samples AC sometimes reports as ~0.99 just after the line
    for p in (0.9995, 0.9998):
        rows.append(dict.fromkeys(FIELDS, 0) | {"time_s": 0.0, "track_pos": p, "speed_kmh": round(v[0]*3.6, 2), "throttle": 1.0})
    for j, tt in enumerate(ts):
        rows.append(dict.fromkeys(FIELDS, 0) | {
            "time_s": round(tt, 3), "track_pos": round(pos[j], 5),
            "speed_kmh": round(np.interp(tt, t, v)*3.6 + (noise[j] if np.ndim(noise) else 0), 2),
            "throttle": round(np.interp(tt, t, throttle), 3), "brake": round(np.interp(tt, t, brake), 3)})
    return rows, int(round(lap_time * 1000))

rng = np.random.default_rng(1)
plans = [  # lap -> planted mistakes  (corner index: T1=0 ... T4=3)
    {},                                              # the best lap
    {"dec": {1: 10.0}, "hold": {2: 30}},             # T2 brakes early, T3 throttle late
    {"dec": {1: 10.0}, "hold": {2: 35}, "apex_delta": {0: -8}},
    {"dec": {1: 10.5}, "hold": {2: 30}},
    {"dec": {1: 10.0}, "apex_delta": {0: -7}},
    {"hold": {2: 28}, "dec": {1: 11.0}},
]
sess = OUT / "telemetry" / "fake_track" / "fake_car" / "20261204_120000"; sess.mkdir(parents=True, exist_ok=True)
with (OUT / "laps.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS); w.writeheader()
    order = [3, 1, 0, 2, 4, 5]          # best lap isn't lap 1
    for lap_no, pi in enumerate(order, start=1):
        rows, ms = simulate(rng=rng, **plans[pi])
        p = sess / f"lap_{lap_no:03d}.csv"
        with p.open("w", newline="", encoding="utf-8") as g:
            gw = csv.DictWriter(g, fieldnames=FIELDS); gw.writeheader(); gw.writerows(rows)
        w.writerow({"saved_at": "2026-12-04T12:00:00", "session_id": "20261204_120000", "track": "fake_track",
            "track_config": "", "track_length_m": L, "car": "fake_car", "lap_number": lap_no, "lap_time_ms": ms,
            "lap_time": format_lap_time(ms), "valid": True, "complete": True, "out_lap": False,
            "samples": len(rows), "telemetry_file": p.relative_to(OUT).as_posix()})
        print(lap_no, format_lap_time(ms), plans[pi])