# Video scripts

These scripts make the 4-minute demonstration video from a finished run's `3D_model` folder (`build/out/3D_model`):

1. `powershell -File tts2.ps1 -Dir .` speaks each line of `script.json` into `wav\` with the Windows OneCore voices (Hazel, George).
2. `python timeline.py` lays the lines out on 240 s and writes `narration.wav`, `timeline.js` and `captions.srt`.
3. `python mkpage.py` copies `out/3D_model` into `page/` and adds `timeline.js`, `video.css` and `director.js`.
4. `node capture.mjs page\index.html video_silent.mp4 30` renders the frames in headless Edge; then mux the narration in with ffmpeg:
   `ffmpeg -i video_silent.mp4 -i narration.wav -c:v copy -c:a aac -b:a 160k -shortest out.mp4`
