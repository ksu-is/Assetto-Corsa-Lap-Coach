# Project Roadmap

## Sprint 1 
- [x] Create GitHub team and repository in ksu-is
- [x] Write README.md and ROADMAP.md
- [x] Fork S1napse into ksu-is and get it running with Assetto Corsa; document any setup issues
- [x] Evaluate live-telemetry's `sim_info.py` and note which values we need
- [x] Write a Python script that prints live speed, throttle, and brake from AC shared memory

## Sprint 2 
- [x] Add `sim_info.py` from albertowd/live-telemetry
- [x] Detect when a lap starts and finishes (`lap_logger.py`)
- [x] Save each lap's telemetry to a CSV file (`lap_saver.py`)
- [x] Track and store the best lap (best lap is found from `data/laps.csv`)

## Sprint 3
- [x] Improve the logger before analysis:
  - [x] Log at a true 50 Hz (fixed-clock timing instead of plain `sleep`)
  - [x] Log RPM, lateral/longitudinal g and wheel slip
  - [x] Save track length so positions can be shown in metres
  - [x] Flag incomplete laps (restarts, teleports, pit visits)
- [x] Build `lap_improver.py` to analyze saved laps against the best lap
- [x] Use normalized track position to know where the car is on track during each sample
- [x] Split the track into corners/sections based on track position
- [x] Compare each lap to the best lap section by section and calculate time lost per corner
- [x] Detect common mistakes:
  - [x] Braking too early or too late
  - [x] Getting on the throttle too late out of a corner
  - [x] Carrying too little (or too much) speed through a corner
- [x] Flag the corners where the driver loses the most time consistently across laps
- [x] Time-delta plot (`python lap_improver.py --plot`)
- [x] Simulated test laps with planted mistakes (`tests/make_fake_laps.py`)
- [x] Tested on real laps (Road Atlanta, Porsche GT3 RS)

## Sprint 4
- [x] Generate tips from the detected mistakes (brake later, throttle sooner, carry more speed)
  - [x] Top 3 tips, ranked by time they're worth per lap, printed by `lap_improver.py`
- [x] Build a simple display for the results (`lap_report.py` web page with tips, corner table and delta plot)
- [x] Final testing and documentation
  - [x] Tested on simulated laps and real Road Atlanta laps
  - [x] README updated with how to run every script