=====  MAGNETOMETER NEURAL STUDIO  V1.3 BETA (261226)  =====
A UKRAA magnetometer's record, read, its clock put right, checked minute by minute and modelled with a neural network,
with an interactive 3D model. Made at Lichfield Radio Observatory for the Radio-SkyPipe (.spd) files the magnetometer's
LabJack U3 logger writes.
Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0.

NEW IN V1.3 (26 December 2026)
  * Films. The button "Make a film..." makes a narrated film of the program (a tour), of the results of your
    recordings, or of both, in a length that you choose, with two synthesised voices.
  * The calculations, the network of the invented example and its results are those of V1.2, and so are the scripts in
    build_scripts. V1.3 only adds the film maker: its source is in the flowgraphs, in the blocks lro_film, film_pack
    and snippet_film.

NEW IN V1.2 (25 December 2026)
  * V1.2 leaves out the results that showed the daily and weekly pattern of local disturbance.
  * The example is now an invented one: recordings made up by the program, not measured. Press "Try the invented example" on
    the Run tab to make them and run the program on them. Their results are in Invented_example_results_V1.2_251226.
  * The neural network inside the program learned that invented example. It is there to try the program out. A network is
    only good for the place it was trained at, so the normal choice on the Run tab is now to train one on your own
    recordings. Without PyTorch, or with too few hours in range, everything but the network is done.
  * The offline bundle leaves your own results out unless you tick them.
  * On the 3D page the surface of Local activity is drawn from hours like those recorded. In recordings with few gaps it
    used to come out much too high. The surface of a network saved by V1.0 or V1.1 is drawn as before.

BEFORE YOU SHARE YOUR OWN RESULTS
  A magnetometer near a building also records what happens in it. Its results by hour and by day, the pictures of them and
  a network trained on them can show when somebody is at home. Think of that before you publish them.

WHAT IT DOES
  * Reads every .spd file in a folder (any depth): the Radio-SkyPipe header and the records (time, then one value
    per channel, in volts), and puts the times right. Reduces each file once to one-minute statistics (mean, spread,
    lowest, highest) and, for fast logging (every 0.1 s), the spectrum of every 10 minutes from 0.5 s to 170 s periods;
    kept in a cache. The cache holds the times as recorded, so the choice of clock can be changed without reading again.
  * The instrument, minute by minute and channel by channel: in range; off scale (at the limit of the amplifier
    or ADC: the field is beyond the range the sensor is set to); a step (the output jumps by STEP_MIN or more
    within a minute or two and stays); a spike (it jumps and comes back); no data. Clean runs: stretches with no
    step, spike or off-scale minute, 2 hours or more.
  * Local magnetic activity, the neural network: sudden jumps (steps and spikes) and background noise in the record. The
    Earth's field does not jump in seconds, so jumps are local magnetic disturbance (vehicles, doors, appliances, metal
    moved near the sensor). A rhythm model (daily harmonics, weekend, fast logging) is the baseline; an ensemble of five
    small networks (PyTorch, as in 1420MHz Neural Studio and 143MHz Meteor Scatter Studio) learns a correction on top, from
    the hour, the weekday, the season, the sensor's level, the channel and how disturbed the last 1, 3 and 24 hours were.
    Every 5th week is held out as the test.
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

THE INVENTED EXAMPLE (102 recordings, made up by the program with a fixed seed; nothing in them was measured)
  An imaginary workshop, open on Tuesday, Wednesday and Thursday, with a machine that runs in the morning and in the
  afternoon.
  Hidden: the PC's clock is an hour out in winter.
  Found:  80 of 102 files put right by 60 minutes; all agree with their save time.
  Hidden: CH1 is stuck at the top limit for 14 days, CH2 at the bottom limit for 11.
  Found:  off scale: CH1 13.7%, CH2 10.8% of the logged minutes.
  Hidden: sudden jumps while the workshop is open.
  Found:  CH1 2.8 an hour on open days and 0.4 on the others; CH2 2.6 and 0.3.
  Hidden: a daily curve, 0.10 V high on CH1 and 0.13 V on CH2.
  Found:  0.10 V and 0.13 V; it explains 24% and 31% of a day left out.
  Its network on the test weeks (841 hours): hourly jumps 62.7% explained (rhythm model alone 34.5%), noise level 70.7%
  (8.8%).

RESULTS AT LICHFIELD RADIO OBSERVATORY (19 Oct 2024 - 18 May 2026, 348 recordings; the recordings, the network
trained on them and the results by hour and day are not in this package)
  Clock: 196 of the 348 files were an hour slow and are put right
         (27 Oct 2024 to 7 Dec 2024: 42 files; 26 Oct 2025 to 28 Mar 2026: 154 files).
         All 348 files now end within 3 minutes of the moment Windows saved them.
  CH1: of 478340 logged minutes, 10.9% in range and 87.9% off scale.
  CH2: of 478340 logged minutes, 6.1% in range and 93.3% off scale.
  A network trained on them, test weeks (298 in-range hours, never seen): hourly jumps 19.3%
        of the deviance explained (rhythm model alone -15.2%), noise level 6.4% of the variance (-22.1%).
  CH1 daily curve: 13 whole days in range; the Sq model explains -3.1% of a day left out - not a reliable detection.
  CH2 daily curve: 7 whole days in range; the Sq model explains 2.3% of a day left out - not a reliable detection.
  What this means: the sensor was set so that the field was outside its range most of the time (CH1 at the top
  limit, CH2 at the bottom, for most of Oct 2025 - May 2026). What is left in range is mostly local, man-made disturbance.
  A geomagnetic daily variation (tens of nT) is not reliably seen. To measure the Earth's field: re-centre the sensor's
  output (offset) so it sits near the middle of the range, move it away from house, cars and wiring (tens of metres) and
  bury it to steady its temperature.

THE CLOCK OF THE LOGGING PC (Run tab)
  UK clock time (GMT / BST)     the usual case, and right for all of Lichfield's recordings to May 2026.
  UTC                           for a PC that runs on UTC: only SkyPipe's own time setting is put right, if it is not 0.
  UK clock time at first, UTC   for recordings made before and after the PC was changed to UTC: give the first day on UTC.
  Leave the times as recorded   nothing is changed.
  If you change a logging PC to UTC, set SkyPipe's time setting to 0 at the same time and tell the program the day. Change
  the setting between recordings, not during one. After every run look at the Clock tab: a warning there means that
  files end whole hours away from the moment they were saved, so the choice of clock is not right for them.

THE WINDOW
  Run             choose the data folder, the output folder and the clock of the logging PC, the off-scale limits and the
                  smallest jump; train a network, use a saved .mgnn file or, to try the program out, the one of the invented
                  example; Run. Output: Magnetometer_report_V1.3_DDMMYY.json, the network (.mgnn), 3D_model/ (the page).
                  "Try the invented example" makes invented recordings (about 150 MB) and runs the program on them.
  Results         jumps through the day and the week (observed and network, UK clock time), the network against the
                  rhythm model on training, stopping and test weeks, the daily curve.
  Instrument      the state of each channel every hour of every day (UTC).
  Clock           what was done to the times of every file, and the check against the moment Windows saved it.
  Offline bundle  makes a folder and .zip to give to someone else: the program, the Miniforge Python installer, the Python
                  packages for Windows (and PyTorch if ticked) and the 3D library files, so the other computer needs no
                  internet. Your own results go in only if you tick them.
  About           this text, and buttons that open the three Word manuals.
  Make a film...  (at the right, in the row of the tabs) a tour of the program, the results of the last run, or both, 2
                  to 15 minutes long. The tour uses the invented workshop. The results film speaks of totals, shares
                  and sizes only: it gives no hours, days or dates of local disturbance. It needs the voices of
                  Windows 10 or 11 (on Linux: espeak-ng). The films are made by LRO Film Maker V1.1 by Andrew
                  Thornett, which is part of this program. It uses NumPy (BSD licence) and Pillow (MIT-CMU licence),
                  the voices that belong to Windows, and FFmpeg (LGPL/GPL, ffmpeg.org) if that is installed on the
                  computer. FFmpeg is not supplied with this program.

THREE VERSIONS (the same program)
  Magnetometer_Neural_Studio_V1.3_261226_GRC/
                  open Magnetometer_Neural_Studio_V1.3_261226.grc in GNU Radio Companion (3.10+)
  Magnetometer_Neural_Studio_V1.3_261226_small_blocks_GRC/
                  the same, its code split into small blocks (one per job)
  Magnetometer_Neural_Studio_V1.3_261226_Standalone/
                  no GNU Radio needed: run _1_INSTALL_... once, then _2_RUN_...
  Each has its own Word manual. Training a network in the GNU Radio versions needs PyTorch in GNU Radio's Python (python -m
  pip install torch --index-url https://download.pytorch.org/whl/cpu). Nothing extra is needed for the rest.

THE COMMAND LINE
  python python/mg_pipeline.py "<data folder>" "<output folder>" [--model saved.mgnn] [--clock uk|utc|recorded]
                               [--utc-from YYYY-MM-DD]
      Without --model it trains a new network on the recordings (needs PyTorch).
  python python/mg_example.py "<empty folder>"
      Makes the invented recordings. The network that goes with them: python/Invented_example_network_V1.2_251226.mgnn
  python python/mg_bundle.py "<bundle folder>" ["<output folder>"] [--torch]      (with the output folder your results go in)

ASSUMPTIONS (change them in the Run tab, or SETTINGS in mg_clean)
  Off scale below 0.08 V or above 4.98 V (the logger's 0-5 V range); a jump is at least 0.04 V and 12 times the
  local minute-to-minute noise; gaps up to 10 minutes do not end a run; Lichfield about 53 N, 2 W. Values are the
  logged volts: no calibration to nT is applied (the sensor's scale was not known for this record).

PERMANENT BETA - see DISCLAIMER.txt. Licence: LICENSE.txt and LICENSING.txt.
Feedback: contact@astronomy.me.uk
