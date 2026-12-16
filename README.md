# Magnetometer Neural Studio

> [!WARNING]
> **Experimental machine-learning project.** Magnetometer Neural Studio's neural network teaches itself from a limited record (one amateur magnetometer at one site, mostly off scale) and looks for the patterns in it. Its results are approximations that can be imprecise or wrong. They are **not an authoritative account of the Earth's magnetic field**, and the values are logged volts, not calibrated field strengths. Where they agree with established geomagnetism, that is a check on the method. Where they disagree, the likeliest cause is a limitation of the instrument, the method or the data. For anything important, use calibrated observatory data (for example BGS or INTERMAGNET) and the peer-reviewed literature. See [DISCLAIMER.txt](DISCLAIMER.txt).

Magnetometer records from a **UKRAA magnetometer** (two channels, LabJack U3 logger, Radio-SkyPipe `.spd` files) checked minute by minute, modelled with a small neural network and shown in 3D. Built for the magnetometer at **Lichfield Radio Observatory** (UK).

Andrew Thornett ([astronomy.me.uk](https://astronomy.me.uk)), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0. **Permanent beta**: see [DISCLAIMER.txt](DISCLAIMER.txt). Not made or endorsed by UKRAA.

## What it does

- Reads Radio-SkyPipe `.spd` files (30 s or 0.1 s sampling, any number of channels) and reduces each to one-minute statistics and 10-minute spectra (0.5 s to 170 s periods), cached per file.
- Grades every minute of every channel: good, no data, off scale (stuck at the top or bottom of the ADC), step (a jump of 40 mV or more within seconds) or spike, and finds the clean runs between them.
- Looks for the daily solar-quiet (Sq) curve on whole in-range days, and tests it on days left out.
- Trains an **activity network** (an ensemble of 5 small PyTorch networks, on top of a daily/weekly rhythm model) that predicts, hour by hour, how many jumps and how much noise to expect from the time of day, the day of week, the season, the output level and the last few hours. The model is saved as a portable JSON `.mgnn` file and runs anywhere with numpy.
- Writes an interactive **3D model** for any web browser: instrument health hour by hour, the field landscape, the network's activity surface, a pulsation spectrogram and the daily curve.

## Three versions

| Folder | How to run |
|---|---|
| `Magnetometer_Neural_Studio_V1.0_GRC/` | Open the `.grc` in GNU Radio Companion 3.10+ |
| `Magnetometer_Neural_Studio_V1.0_small_blocks_GRC/` | The same, split into small blocks (see the Block Guide) |
| `Magnetometer_Neural_Studio_Standalone_V1.0/` | No GNU Radio: run `_1_INSTALL_...bat` once, then `_2_RUN_...bat` |

Command line: `python python/mg_pipeline.py "<data folder>" "<output folder>" [--model saved.mgnn]`

## Example: LRO, Oct 2024 to May 2026

`your_magnetometer_model/` holds the model trained on 348 files logged at LRO and its 3D page (open `your_magnetometer_model/3D_model/index.html`).

The honest result:

- **The sensor was off scale most of the time**: CH1 was in range for 10.9 % of logged minutes (87.9 % stuck at a limit), CH2 for 6.1 %.
- **What remains is man-made**: jumps take seconds, often hit both channels together, and follow the household day (fewest at 03 UT, most in the evening) and week (weekends about twice a Wednesday).
- **The network learns that rhythm**: on test weeks it never saw (every 5th week, 298 in-range hours) it explains +19 % of the variation in hourly jumps (the rhythm model alone: -15 %) and +6 % of the noise level (rhythm alone: -22 %).
- **The daily Sq curve was not reliably detected** (13 whole in-range days on CH1; a curve fitted to the others does not predict the day left out).

To measure the Earth's field: re-centre the offset so the output sits mid-range, move the sensor tens of metres from the house, cars and wiring, and bury it for a steady temperature. The network can then flag the quiet hours. Details in [`RELEASE_TEST_REPORT.txt`](RELEASE_TEST_REPORT.txt) and the Manual.

## Downloads

The [latest release](../../releases/latest) has the complete package as a zip, an **offline bundle** (Windows 64-bit) that installs everything, PyTorch included, with no internet, and a 4-minute demonstration video. Make your own bundle with `_0_MAKE_OFFLINE_BUNDLE.bat` or the program's Offline bundle tab.

Manuals: [`Manuals/`](Manuals) and [README.txt](README.txt).

## Demonstration video

A 4-minute narrated tour of the LRO results is attached to the [V1.0 release](../../releases/tag/v1.0-161226), with `.srt` captions.

`video_scripts/` holds the scripts that make it: the narration (`script.json`), speech synthesis (`tts2.ps1`), timing (`timeline.py`), the animated tour (`director.js`, `mkpage.py`, `video.css`) and the frame renderer (`capture.mjs`, Edge headless + ffmpeg).
