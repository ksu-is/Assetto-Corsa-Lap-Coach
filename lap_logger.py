"""lap_logger.py - Detects laps in Assetto Corsa and records telemetry per lap."""
import time

from sim_info import info

POLL_HZ = 20
AC_LIVE = 2  # graphics.status: 2 = driving (not paused)


def read_sample(lap_start):
    p, g = info.physics, info.graphics
    return {
        "time_s": round(time.time() - lap_start, 3),
        "track_pos": round(g.normalizedCarPosition, 5),
        "speed_kmh": round(p.speedKmh, 2),
        "throttle": round(p.gas, 3),
        "brake": round(p.brake, 3),
        "gear": p.gear - 1,
    }


def main():
    last_completed = info.graphics.completedLaps
    samples = []
    lap_start = time.time()
    print("Logging... drive a lap. Ctrl+C to stop.")

    try:
        while True:
            g = info.graphics
            if g.status == AC_LIVE:
                if g.completedLaps > last_completed:
                    time.sleep(0.2)  # let AC update iLastTime
                    print(f"Lap {g.completedLaps} finished: "
                          f"{info.graphics.iLastTime / 1000:.3f}s, {len(samples)} samples")
                    last_completed = g.completedLaps
                    samples = []
                    lap_start = time.time()
                samples.append(read_sample(lap_start))
            time.sleep(1 / POLL_HZ)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()