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
- [x] Track and store the best lap

## Sprint 3
- [ ] Build `lap_improver.py` to analyze saved laps against the best lap
- [ ] Use normalized track position to know where the car is on track during each sample
- [ ] Split the track into corners/sections based on track position
- [ ] Compare each lap to the best lap section by section and calculate time lost per corner
- [ ] Detect common mistakes:
  - [ ] Braking too early or too late
  - [ ] Getting on the throttle too late out of a corner
  - [ ] Carrying too little (or too much) speed through a corner
- [ ] Flag the corners where the driver loses the most time consistently across laps

## Sprint 4
- [ ] Generate tips from the detected mistakes (brake later, throttle sooner, carry more speed)
- [ ] Build a simple display or GUI for the results
- [ ] Final testing and documentation
