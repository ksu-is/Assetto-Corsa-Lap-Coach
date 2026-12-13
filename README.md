# Assetto-Corsa-Lap-Coach

A Python app that reads live telemetry from Assetto Corsa, saves every lap, and compares it to your best lap. It shows exactly which corners you're losing time in and gives simple tips like "brake later" or "get on the throttle sooner."

## Features
- Read live telemetry (speed, throttle, brake, gear, RPM, g-forces, wheel slip, position) from AC shared memory at 50 Hz
- Automatically save every lap to a file
- Compare any lap to your personal best
- Find the corners where you lose the most time
- Give plain-English driving tips per corner
- Web page report with tips, a corner table and a time-delta plot

## Requirements
- Windows (AC shared memory is Windows-only)
- Assetto Corsa (Steam)
- Python 3.11+
- `pip install numpy matplotlib`

## How to Run
- Start a practice session in Assetto Corsa and run `python lap_logger.py`, then drive at least 5 laps (Ctrl+C to stop)
- Run `python lap_improver.py --plot` to see time lost per corner, your top 3 tips and a time-delta plot
- Run `python lap_report.py` to open the results as a web page
- Optional: run `python tests/make_fake_laps.py sample_fake` then `python lap_improver.py --data-dir sample_fake` to test without the game

## Related Projects
- [S1napse](https://github.com/Par-python/s1napse): telemetry dashboard and lap comparison
- [live-telemetry](https://github.com/albertowd/live-telemetry): AC shared memory reader

## Team
- @cwats105

## License
MIT
