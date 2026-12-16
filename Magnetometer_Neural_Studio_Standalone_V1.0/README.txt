=====  MAGNETOMETER NEURAL STUDIO  V1.0 BETA (161226)  =====
A UKRAA magnetometer's record from Lichfield Radio Observatory, read, checked minute by minute and modelled with a
neural network, with an interactive 3D model. Made for the Radio-SkyPipe (.spd) files the magnetometer's LabJack U3
logger writes.
Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0.

WHAT IT DOES
  * Reads every .spd file in a folder (any depth): the Radio-SkyPipe header and the records (time, then one value
    per channel, in volts). Reduces each file once to one-minute statistics (mean, spread, lowest, highest) and,
    for fast logging (every 0.1 s), the spectrum of every 10 minutes from 0.5 s to 170 s periods; kept in a cache.
  * The instrument, minute by minute and channel by channel: in range; off scale (at the limit of the amplifier
    or ADC: the field is beyond the range the sensor is set to); a step (the output jumps by STEP_MIN or more
    within a minute or two and stays); a spike (it jumps and comes back); no data. Clean runs: stretches with no
    step, spike or off-scale minute, 2 hours or more.
  * Local magnetic activity, the neural network: in range, the record holds sudden jumps (steps and spikes) and a
    background noise. Both follow the human day - fewest in the small hours, most in the evening, more at weekends -
    so they are local magnetic disturbance (people, vehicles, doors, appliances, metal moved near the sensor), not
    the Earth's field, which does not jump in seconds. A rhythm model (daily harmonics, weekend, fast logging) is
    the baseline; an ensemble of five small networks (PyTorch, as in 1420MHz Neural Studio and 143MHz Meteor
    Scatter Studio) learns a correction on top, from the hour, the weekday, the season, the sensor's level, the
    channel and how disturbed the last 1, 3 and 24 hours were. Every 5th week is held out as the test.
  * The daily (solar-quiet, Sq) variation: the whole days in range, with the jumps of the steps taken out and each
    day's straight line removed, are averaged by local time (with a bootstrap error), and an Sq model (four
    harmonics of local time) is fitted and tested on days left out of the fit.
  * Writes an interactive 3D model (a folder: index.html, data.js, lib/) and opens it in your web browser:
      Instrument health      every hour of every day as a column: in range, off scale (top or bottom), jumps.
      Field landscape        the output itself, every half-hour of every day, as a landscape: the plateaus
                             are the sensor stuck at its limits.
      Local activity         the network's jumps per hour over weekday x hour of day, with the observed averages.
      Pulsation spectrogram  the power of the fast data from 0.5 s to 170 s periods, hour by hour.
      Daily curve            the whole days in range as ribbons, their mean and the Sq model.

RESULTS AT LICHFIELD RADIO OBSERVATORY (19 Oct 2024 - 18 May 2026, 348 files)
  CH1: of 478340 logged minutes, 10.9% in range and 87.9% off scale; 5451 step and 368 spike minutes;
        63 clean runs of 2 h or more (262 h).
  CH2: of 478340 logged minutes, 6.1% in range and 93.3% off scale; 2845 step and 156 spike minutes;
        30 clean runs of 2 h or more (103 h).
  ADC step about 5.1 mV; quiet noise within a minute about 5.1 mV.
  Network of local activity, test weeks (298 in-range hours, never seen): hourly jumps - rhythm model -15.2%,
        network 19.2% of the deviance explained; noise level - rhythm -22.1%, network 6.4% of the variance.
  CH1 jumps per in-range hour: fewest 2.6 at 03 UT, most 10.4 at 22 UT; Mon-Sun 6.3 4.3 4.0 5.3 6.5 8.6 7.8.
  CH1 daily curve: 13 whole days in range; the Sq model explains 10.4% of them in sample but -3.1%
        of a day left out - not a reliable detection.
  CH2 daily curve: 7 whole days in range; the Sq model explains 22.7% of them in sample but -0.9%
        of a day left out - not a reliable detection.
  What this means: the sensor was set so that the field was outside its range most of the time (CH1 at the top
  limit, CH2 at the bottom, for most of Oct 2025 - May 2026). In range, local disturbance dominates: it follows the
  household's day and week, and the network can follow its spells. A geomagnetic daily variation (tens of nT) is
  not reliably seen. To measure the Earth's field: re-centre the sensor's output (offset) so it sits near the middle
  of the range, move it away from house, cars and wiring (tens of metres) and bury it to steady its temperature.

THE WINDOW
  Run             choose the data folder and the output folder, the off-scale limits and the smallest jump,
                  train the network or use a saved .mgnn model; Run.
                  Output: magnetometer_activity_model.mgnn, magnetometer_report.json, 3D_model/ (the page).
  Results         jumps through the day and the week (observed and network), the network against the rhythm
                  model on training, stopping and test weeks, the daily curve.
  Instrument      the state of each channel every hour of every day.
  Offline bundle  makes a folder and .zip to give to someone else: the program, your 3D model, the Miniforge
                  Python installer, the Python packages for Windows (and PyTorch if ticked) and the 3D library
                  files, so the other computer needs no internet.
  About           this manual.

THREE VERSIONS (the same program)
  Magnetometer_Neural_Studio_V1.0_GRC/               open Magnetometer_Neural_Studio_V1.0.grc in GNU Radio Companion (3.10+)
  Magnetometer_Neural_Studio_V1.0_small_blocks_GRC/  the same, its code split into small blocks (one per job)
  Magnetometer_Neural_Studio_Standalone_V1.0/        no GNU Radio needed: run _1_INSTALL_... once, then _2_RUN_...
  GNU Radio versions: training needs PyTorch in GNU Radio's Python (python -m pip install torch --index-url
  https://download.pytorch.org/whl/cpu). With a saved .mgnn model, nothing extra is needed.

THE COMMAND LINE
  python python/mg_pipeline.py "<data folder>" "<output folder>" [--model saved.mgnn]
  python python/mg_bundle.py "<bundle folder>" "<output folder>" [--torch]

ASSUMPTIONS (change them in the Run tab, or SETTINGS in mg_clean)
  Off scale below 0.08 V or above 4.98 V (the logger's 0-5 V range); a jump is at least 0.04 V and 12 times the
  local minute-to-minute noise; gaps up to 10 minutes do not end a run; Lichfield 52.68 N, 1.83 W. Values are the
  logged volts: no calibration to nT is applied (enter none: the sensor's scale was not known for this record).

PERMANENT BETA - see DISCLAIMER.txt. Licence: LICENSE.txt and LICENSING.txt.
Feedback: contact@astronomy.me.uk
