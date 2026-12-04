"""lap_logger.py - Detects laps in Assetto Corsa and records telemetry per lap."""
import time

from sim_info import info
from lap_saver import LapSaver, format_lap_time

POLL_HZ = 50
TICK_S = 1 / POLL_HZ
AC_LIVE = 2          # graphics.status: 2 = driving (not paused)
MAX_TYRES_OUT = 2    # AC cuts a lap when more than 2 wheels leave the track
SAVE_DELAY_S = 0.3   # give AC time to update iLastTime after the line

# Completeness checks (track_pos is a fraction of the lap, 0.0 -> 1.0)
START_MAX_POS = 0.05  # lap must start within the first 5% of the track
END_MIN_POS = 0.95    # ...and end within the last 5%
MAX_POS_JUMP = 0.02   # a bigger jump between samples = teleport / pit / restart


def read_sample():
    p, g = info.physics, info.graphics
    return {
        "time_s": round(g.iCurrentTime / 1000, 3),   # game lap timer, pauses correctly
        "track_pos": round(g.normalizedCarPosition, 5),
        "speed_kmh": round(p.speedKmh, 2),
        "throttle": round(p.gas, 3),
        "brake": round(p.brake, 3),
        "steer": round(p.steerAngle, 3),
        "gear": p.gear - 1,
        "rpm": p.rpms,
        "g_lat": round(p.accG[0], 3),     # sideways g (cornering)
        "g_long": round(p.accG[2], 3),    # forward/back g (braking, acceleration)
        "slip_fl": round(p.wheelSlip[0], 3),
        "slip_fr": round(p.wheelSlip[1], 3),
        "slip_rl": round(p.wheelSlip[2], 3),
        "slip_rr": round(p.wheelSlip[3], 3),
        "x": round(g.carCoordinates[0], 2),
        "z": round(g.carCoordinates[2], 2),
        "tyres_out": p.numberOfTyresOut,
    }


def is_complete(samples):
    """True if the samples cover the whole lap with no teleports or restarts."""
    pos = [s["track_pos"] for s in samples]

    # Around the start/finish line AC can report ~0.99 for the first few samples
    # of a new lap (and ~0.0 for the last few). Skip those before checking.
    start, end = 0, len(pos)
    while start < end and pos[start] > 0.5:
        start += 1
    while end > start and pos[end - 1] < 0.5:
        end -= 1
    pos = pos[start:end]

    if len(pos) < 2:
        return False
    if pos[0] > START_MAX_POS or pos[-1] < END_MIN_POS:
        return False
    return all(abs(b - a) <= MAX_POS_JUMP for a, b in zip(pos, pos[1:]))


def wait_for_session():
    print("Waiting for Assetto Corsa session...")
    while info.graphics.status != AC_LIVE or not info.static.track:
        time.sleep(0.5)


def new_saver():
    s = info.static
    track_length_m = round(s.trackSPlineLength, 1)
    saver = LapSaver(s.track, s.trackConfiguration, s.carModel, track_length_m)
    config = f" ({s.trackConfiguration})" if s.trackConfiguration else ""
    print(f"Track: {s.track}{config} ({track_length_m} m) | Car: {s.carModel}")
    return saver


def main():
    wait_for_session()
    saver = new_saver()

    last_completed = info.graphics.completedLaps
    samples, max_tyres_out = [], 0
    out_lap = True       # first lap of a stint is an out lap / partial lap
    pending = None       # a finished lap waiting for iLastTime to update

    print(f"Logging at {POLL_HZ} Hz... drive a lap. Ctrl+C to stop.")
    next_tick = time.perf_counter()
    try:
        while True:
            g = info.graphics
            if g.status != AC_LIVE:
                time.sleep(TICK_S)
                next_tick = time.perf_counter()   # don't "catch up" after a pause
                continue

            # Track or car changed without restarting the script
            if info.static.track != saver.track or info.static.carModel != saver.car:
                saver = new_saver()
                last_completed = g.completedLaps
                samples, max_tyres_out, out_lap, pending = [], 0, True, None

            # Lap completed: hand off the samples and start a fresh lap
            if g.completedLaps > last_completed:
                pending = {
                    "lap": g.completedLaps,
                    "samples": samples,
                    "valid": max_tyres_out <= MAX_TYRES_OUT,
                    "complete": is_complete(samples),
                    "out_lap": out_lap,
                    "due": time.perf_counter() + SAVE_DELAY_S,
                }
                last_completed = g.completedLaps
                samples, max_tyres_out, out_lap = [], 0, False

            # Session restarted (lap count went back down)
            elif g.completedLaps < last_completed:
                last_completed = g.completedLaps
                samples, max_tyres_out, out_lap, pending = [], 0, True, None

            # Save the pending lap once iLastTime has updated (no blocking sleep)
            if pending and time.perf_counter() >= pending["due"]:
                lap_ms = info.graphics.iLastTime
                saver.save_lap(pending["lap"], lap_ms, pending["samples"],
                               pending["valid"], pending["complete"], pending["out_lap"])
                tags = []
                if not pending["valid"]:
                    tags.append("INVALID")
                if not pending["complete"]:
                    tags.append("incomplete")
                if pending["out_lap"]:
                    tags.append("out lap")
                tag_str = f" [{', '.join(tags)}]" if tags else ""
                print(f"Lap {pending['lap']}: {format_lap_time(lap_ms)}{tag_str} "
                      f"({len(pending['samples'])} samples) saved")
                pending = None

            sample = read_sample()
            samples.append(sample)
            max_tyres_out = max(max_tyres_out, sample["tyres_out"])

            # Sleep until the next tick on a fixed clock, so the real rate stays
            # at POLL_HZ no matter how long the loop body took.
            next_tick += TICK_S
            sleep_s = next_tick - time.perf_counter()
            if sleep_s > 0:
                time.sleep(sleep_s)
            else:
                next_tick = time.perf_counter()   # fell behind; reset instead of bursting

    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()