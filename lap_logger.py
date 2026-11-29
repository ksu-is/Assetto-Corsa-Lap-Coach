"""lap_logger.py - Detects laps in Assetto Corsa and records telemetry per lap."""
import time

from sim_info import info
from lap_saver import LapSaver, format_lap_time

POLL_HZ = 20
AC_LIVE = 2          # graphics.status: 2 = driving (not paused)
MAX_TYRES_OUT = 2    # AC cuts a lap when more than 2 wheels leave the track
SAVE_DELAY_S = 0.3   # give AC time to update iLastTime after the line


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
        "x": round(g.carCoordinates[0], 2),
        "z": round(g.carCoordinates[2], 2),
        "tyres_out": p.numberOfTyresOut,
    }


def wait_for_session():
    print("Waiting for Assetto Corsa session...")
    while info.graphics.status != AC_LIVE or not info.static.track:
        time.sleep(0.5)


def new_saver():
    s = info.static
    saver = LapSaver(s.track, s.trackConfiguration, s.carModel)
    config = f" ({s.trackConfiguration})" if s.trackConfiguration else ""
    print(f"Track: {s.track}{config} | Car: {s.carModel}")
    return saver


def main():
    wait_for_session()
    saver = new_saver()

    last_completed = info.graphics.completedLaps
    samples, max_tyres_out = [], 0
    out_lap = True       # first lap of a stint is an out lap / partial lap
    pending = None       # a finished lap waiting for iLastTime to update

    print("Logging... drive a lap. Ctrl+C to stop.")
    try:
        while True:
            g = info.graphics
            if g.status != AC_LIVE:
                time.sleep(1 / POLL_HZ)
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
                    "out_lap": out_lap,
                    "due": time.time() + SAVE_DELAY_S,
                }
                last_completed = g.completedLaps
                samples, max_tyres_out, out_lap = [], 0, False

            # Session restarted (lap count went back down)
            elif g.completedLaps < last_completed:
                last_completed = g.completedLaps
                samples, max_tyres_out, out_lap, pending = [], 0, True, None

            # Save the pending lap once iLastTime has updated (no blocking sleep)
            if pending and time.time() >= pending["due"]:
                lap_ms = info.graphics.iLastTime
                saver.save_lap(pending["lap"], lap_ms, pending["samples"],
                               pending["valid"], pending["out_lap"])
                tags = []
                if not pending["valid"]:
                    tags.append("INVALID")
                if pending["out_lap"]:
                    tags.append("out lap")
                tag_str = f" [{', '.join(tags)}]" if tags else ""
                print(f"Lap {pending['lap']}: {format_lap_time(lap_ms)}{tag_str} "
                      f"({len(pending['samples'])} samples) saved")
                pending = None

            sample = read_sample()
            samples.append(sample)
            max_tyres_out = max(max_tyres_out, sample["tyres_out"])
            time.sleep(1 / POLL_HZ)

    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()