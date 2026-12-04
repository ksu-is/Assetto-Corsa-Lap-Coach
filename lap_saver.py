"""lap_saver.py - Writes completed laps to disk."""
import csv
import re
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
SUMMARY_FILE = DATA_DIR / "laps.csv"
SUMMARY_FIELDS = [
    "saved_at", "session_id", "track", "track_config", "track_length_m", "car",
    "lap_number", "lap_time_ms", "lap_time", "valid", "complete", "out_lap",
    "samples", "telemetry_file",
]


def _safe(name):
    """Make a string safe to use in a file or folder name."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip()) or "default"


def format_lap_time(ms):
    minutes, rem = divmod(ms, 60000)
    return f"{minutes}:{rem / 1000:06.3f}"


class LapSaver:
    def __init__(self, track, track_config, car, track_length_m):
        self.track = track
        self.track_config = track_config
        self.car = car
        self.track_length_m = track_length_m
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        track_dir = _safe(track) + (f"__{_safe(track_config)}" if track_config else "")
        self.telemetry_dir = DATA_DIR / "telemetry" / track_dir / _safe(car) / self.session_id
        self.telemetry_dir.mkdir(parents=True, exist_ok=True)

    def save_lap(self, lap_number, lap_time_ms, samples, valid, complete, out_lap):

        tel_path = self.telemetry_dir / f"lap_{lap_number:03d}.csv"
        if samples:
            with tel_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(samples[0].keys()))
                writer.writeheader()
                writer.writerows(samples)

        new_file = not SUMMARY_FILE.exists()
        with SUMMARY_FILE.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerow({
                "saved_at": datetime.now().isoformat(timespec="seconds"),
                "session_id": self.session_id,
                "track": self.track,
                "track_config": self.track_config,
                "track_length_m": self.track_length_m,
                "car": self.car,
                "lap_number": lap_number,
                "lap_time_ms": lap_time_ms,
                "lap_time": format_lap_time(lap_time_ms),
                "valid": valid,
                "complete": complete,
                "out_lap": out_lap,
                "samples": len(samples),
                "telemetry_file": tel_path.relative_to(DATA_DIR).as_posix(),
            })
        return tel_path