# Magnetometer Neural Studio

> [!WARNING]
> **Experimental machine-learning project.** Magnetometer Neural Studio's neural network teaches itself from the recordings you give it and looks for the patterns in them. Its results are approximations that can be imprecise or wrong. They are **not an authoritative account of the Earth's magnetic field**, and the values are logged volts, not calibrated field strengths. Where they agree with established geomagnetism, that is a check on the method. Where they disagree, the likeliest cause is a limitation of the instrument, the method or the data. For anything important, use calibrated observatory data (for example BGS or INTERMAGNET) and the peer-reviewed literature. See [DISCLAIMER.txt](DISCLAIMER.txt).

> [!IMPORTANT]
> **Do you have V1.0 or V1.1? Please change to V1.3.** V1.0 took the times in Radio SkyPipe files as they were. On a logging PC that follows UK clock time they can be an hour out for part of the year, so run those recordings again. Since V1.2 the program leaves out the results that showed the daily and weekly pattern of local disturbance.

Records from a **UKRAA magnetometer** (two channels, LabJack U3 logger, Radio SkyPipe `.spd` files), with their clock put right, checked minute by minute, modelled with a small neural network and shown in 3D. Built for the magnetometer at **Lichfield Radio Observatory** (UK).

Current version: **V1.3 BETA, 26 December 2026 (261226)**. New: the program can make films. The calculations are those of V1.2.

Andrew Thornett ([astronomy.me.uk](https://astronomy.me.uk)), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0. **Permanent beta**: amateur-produced, no guarantees, no liability for damage, no guaranteed security, use at your own risk. See [DISCLAIMER.txt](DISCLAIMER.txt). Not made or endorsed by UKRAA. Please report problems to contact@astronomy.me.uk

## What it does

- Reads Radio SkyPipe `.spd` files (30 s or 0.1 s sampling, any number of channels) and works out UTC from the time setting stored in each file. The Clock tab shows what was done to every file, checked against the moment Windows saved it. Your files are never changed.
- Grades every minute of every channel: good, no data, off scale (stuck at a limit), step (a sudden jump) or spike, and finds the clean runs between them.
- Looks for the daily solar-quiet (Sq) curve on whole in-range days, and tests it on days left out.
- Models local magnetic disturbance with an **activity network** (five small networks on top of a daily and weekly rhythm model). It predicts, hour by hour, how many jumps and how much noise to expect. You train it on your own recordings (this needs PyTorch). Without PyTorch, everything but the network is done. A network that learned the invented example is inside, for trying the program out.
- Writes an interactive **3D model** for any web browser: instrument health hour by hour, the field landscape, the network's activity surface, a pulsation spectrogram and the daily curve.
- **Makes narrated films** (.mp4, with subtitles) of itself, of the results of the last run, or of both: press "Make a film...", choose a length of about 2, 5, 10 or 15 minutes, and two synthesised voices, a woman and a man, do the rest. Everything is made on your computer; nothing is sent anywhere. The voices are those of Windows 10 or 11.

## Before you add your recordings

- **Try it first:** "Try the invented example" on the Run tab makes a set of invented recordings and runs the program on them.
- **Clock:** on the Run tab, say which clock your logging PC followed: UK clock time (GMT/BST), UTC, or UK clock time until a day you give. You can also leave the times as recorded. Look at the Clock tab after every run. A warning there means that the choice doesn't fit your files.
- **Site:** the program is set to Lichfield in whole degrees (53 N, 2 W). For your own site, change `SITE` in the block `mg_physics` (or in `python/mg_physics.py`). Only the longitude is used, to show the daily curve in local solar time.

## Before you share your own results

A magnetometer near a building also records what happens in it. The results by hour and by day, the pictures of them, the 3D page and a network trained on your recordings can show when somebody is at home. Think of that before you publish them. The offline bundle leaves your own results out unless you tick them. A film of your results gives no hours, weekdays or dates of local disturbance; still, look at it before you give it to anybody.

## Three versions

| Folder | How to run |
|---|---|
| `Magnetometer_Neural_Studio_V1.3_261226_GRC/` | Open the `.grc` in GNU Radio Companion 3.10+ |
| `Magnetometer_Neural_Studio_V1.3_261226_small_blocks_GRC/` | The same, split into small blocks (one per job) |
| `Magnetometer_Neural_Studio_V1.3_261226_Standalone/` | No GNU Radio: run `_1_INSTALL_...bat` once, then `_2_RUN_...bat` |

Command line: `python python/mg_pipeline.py "<data folder>" "<output folder>" [--model saved.mgnn] [--clock uk|utc|recorded] [--utc-from YYYY-MM-DD]`

Manuals: [`Manuals/`](Manuals) (they also open from the About tab) and [README.txt](README.txt).

## The example is invented

[`Invented_example_results_V1.2_251226/`](Invented_example_results_V1.2_251226) holds the results of 102 recordings that the program made up, and their 3D page (open `3D_model/index.html` in that folder). Nothing in them was measured: they imitate an imaginary workshop, with a fixed seed. They were made with V1.2, and V1.3 gives the same. They show what the program finds when the answer is known.

## Lichfield Radio Observatory, October 2024 to May 2026

The recordings, the network trained on them and the results by hour and day are not in this package. In short:

- **The clock:** 196 of the 348 recordings were an hour slow and are put right. All 348 now end within 3 minutes of the moment Windows saved them.
- **The sensor was off scale most of the time:** channel 1 was in range for 10.9% of the logged minutes, channel 2 for 6.1%.
- **What remains is mostly local and man-made**, not the Earth's field, which does not jump within seconds.
- **The network learns part of it:** on test weeks it never saw (298 in-range hours) it explains 19% of the variation in hourly jumps and 6% of the variation in noise level. The simple rhythm model alone does worse than a constant (-15% and -22%).
- **The daily Sq curve was not reliably detected.**

To measure the Earth's field, re-centre the sensor's output so that it sits near the middle of the range, move the sensor tens of metres from buildings, cars and wiring, and bury it for a steady temperature.

## Downloads

The [latest release](../../releases/latest) has:

- the complete package as a ZIP: the three versions, the manuals and the example;
- an **offline bundle** (Windows 64-bit, about 350 MB): the same package with Python, the packages and PyTorch, for a PC with no internet. You can also make your own with `_0_MAKE_OFFLINE_BUNDLE.bat` or the program's Offline bundle tab.

What was tested, and what was not, is in [`RELEASE_TEST_REPORT.txt`](RELEASE_TEST_REPORT.txt).
