# Local Video Upscaler 2K

A Windows desktop application that upscales short video clips from 360p to 1440p (4×) using Real-ESRGAN, with the whole pipeline wrapped in a simple Tkinter window. No browser, no command line required for daily use.

## Features

- Desktop window (Tkinter) — no browser, no command line for daily use.
- **Four episode slots**: load up to four videos (episode 1/4, 2/4, 3/4, 4/4), they are processed in that order and joined into a single file.
- 4× super-resolution with the Real-ESRGAN anime model.
- Keeps the original audio track; episodes without audio get a silent track so the join stays clean.
- Safe for a 4 GB VRAM GPU: tiled inference (`--tile 800`) in fp32.
- Cleans temporary files between runs and writes results to the `Output` folder.

## Requirements

- Windows 10/11, 64-bit
- Python 3.11 (installed by you, or use the venv created by `setup.bat`)
- ffmpeg on the `PATH` (the launcher checks this)
- GPU with at least 4 GB VRAM is recommended; the current parameters target a GTX 1650 / 4 GB. On a CPU the same pipeline works but is much slower.
- About 2 GB of free disk space for the dependencies and the model.

## Installation

1. Install Python 3.11 and make sure `git` is available.
2. Install ffmpeg (e.g. from ffmpeg.org) and add it to `PATH`.
3. Clone or copy this folder somewhere stable, e.g. `D:\Upscaler`.
4. Double-click **`setup.bat`**. It will:
   - create the `venv` virtual environment,
   - install Python dependencies,
   - clone `BasicSR` and `Real-ESRGAN`,
   - fix the `version.py` files for Python 3.11,
   - download the model weights.
5. Wait until the message "Setup complete!" appears.

## Usage

### A single video

1. Double-click **`Start_Upscaler.vbs`** — the desktop window opens and no console window appears at all.
2. Click **Select video...** in one of the four episode boxes and choose a video (`.mp4`, `.mov`, `.avi`, `.mkv`).
3. Click **Process and join**. With only one episode selected, the upscaled clip is saved directly (no joining).
4. When the window says "Done!", the result is in:

   ```
   <project>\Output\upscaled_<original filename>
   ```

### A series of four episodes

1. Open the app and fill the boxes from top to bottom: **Episode 1 of 4**, then 2, 3, 4.
2. The order in the window is the order of the final video — the files are processed and joined exactly in that sequence.
3. Click **Process and join**. Each episode is upscaled one after another (this is the slow part: a 2-second clip takes a few minutes on a GTX 1650).
4. The progress bar shows the current episode and the frame being upscaled.
5. When the window says "Done!", the joined series is in:

   ```
   <project>\Output\series_YYYYMMDD_HHMMSS.mp4
   ```

6. Fewer than four videos is allowed: the selected ones are joined in the order shown (you will be asked to confirm). If you only load one video, you get a single upscaled file instead of a join.

> `Start_Upscaler.vbs` starts the app with `pythonw.exe` in a hidden process, so no console window is opened. `Start_Upscaler.bat` also works, but the console window that belongs to the .bat file may flash for a moment. Errors are shown in the app window itself.
>
> Helper processes (ffmpeg, ffprobe and the model) are started with a hidden-window flag, so no console pops up while a video is being processed.
>
> `setup.bat` is the exception: it shows a console window by design, because it prints the installation progress. Run it once, then use the .vbs launchers.
>
> To close the app use **Stop_Upscaler.vbs** (no console). `Stop_Upscaler.bat` works too, but may show a console for a moment. Closing the window with the X button also frees the GPU.

## How it works

The pipeline in `gui.py` mirrors the original Gradio app:

1. **Standardization** — ffmpeg scales the video to fit 640×640 (aspect ratio preserved), forces 24 fps, copies the audio.
2. **Frame extraction** — every frame is written as a JPEG to a temporary folder.
3. **Super-resolution** — `inference_realesrgan.py` upscales each frame 4× with `--tile 800 --fp32 -g 0`.
4. **Assembly** — ffmpeg turns the upscaled frames back into a video (CRF 18, `yuv420p`).
5. **Audio mux** — the original audio is encoded to AAC 48 kHz stereo and muxed into the video (`-shortest`). Episodes without audio get a silent track, so every episode has the same audio layout.
6. **Joining** — when more than one episode was processed, the files are concatenated with the ffmpeg concat demuxer (`-c copy`). All episodes share the same parameters (1440×2560, 24 fps, `yuv420p`, AAC 48 kHz stereo), so the join is lossless and keeps the loading order. If the parameters ever differ, the app falls back to a re-encode of the join.

Temporary files live in `%LOCALAPPDATA%\Temp\upscale_temp` (one subfolder per episode) and are removed after a successful run.

## Project structure

```
.
├── gui.py                  # Desktop app (Tkinter) — the main entry point
├── app.py                  # Legacy Gradio web interface (still works)
├── setup.bat               # Creates the environment, clones repos, downloads the model
├── run.bat                 # Alternative launcher for the Gradio app (app.py)
├── Start_Upscaler.vbs      # Launches the desktop app with no console window at all
├── Start_Upscaler.bat      # Same launch, but a console may flash briefly
├── Stop_Upscaler.vbs       # Closes the app with no console window
├── Stop_Upscaler.bat       # Same stop, from a console
├── requirements.txt        # Python dependencies
├── BasicSR/                # cloned by setup.bat (not in git)
├── Real-ESRGAN/            # cloned by setup.bat (not in git)
├── Output/                 # results are written here (not in git)
└── venv/                   # virtual environment (not in git)
```

## Configuration notes (GPU / accuracy)

The parameters in `gui.py` were tuned for a 4 GB VRAM card:

- `--tile 800` — larger tiles mean fewer seams and more speed, but 800 is the practical maximum here.
- `--fp32` — fp16/bf16 produce black frames on Turing cards; fp32 is slower but stable.
- `-g 0` — use the first GPU.

If you get black frames, lower `--tile` to 400 first. If you get an out-of-memory error, lower it further (200) or run on CPU (`-g -1` with `CUDA_VISIBLE_DEVICES=-1`), accepting a much longer runtime.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "ffmpeg was not found" | Install ffmpeg and add it to `PATH`, then restart the terminal. |
| Window closes immediately | Run `python gui.py` from a terminal to see the error. |
| Black frames in the output | Reduce `--tile` to 400 (or 200) and keep `--fp32`. |
| Very slow | Expected on CPU / small VRAM. Shorten the clip or use a smaller tile. |
| "No running instance found" | The app was already closed or was started outside `Start_Upscaler.bat`. |
| Output is empty | Check that the source file is not locked by another program and that the model file exists in `Real-ESRGAN\weights`. |
| "Fewer than four episodes" prompt appears | It is only a confirmation: the selected videos are still processed and joined in the order shown. |
| Join fails or shows a glitch at a boundary | Make sure the episodes are not corrupted; the app falls back to re-encoding the join. Check the log line in the window. |

## License

MIT — see `LICENSE`. The third-party components (`BasicSR`, `Real-ESRGAN`) remain under their own licenses.
