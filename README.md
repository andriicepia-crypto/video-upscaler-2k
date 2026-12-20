# Local Video Upscaler 2K

A Windows desktop application that upscales short video clips from 360p to 1440p (4×) using Real-ESRGAN, with the whole pipeline wrapped in a simple Tkinter window. No browser, no command line required for daily use.

## Features

- Desktop window (Tkinter) — pick a video, press a button, get the result.
- 4× super-resolution with the Real-ESRGAN anime model.
- Keeps the original audio track.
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

1. Double-click **`Start_Upscaler.bat`** — a desktop window opens (no console window).
2. Click **Select file** and choose a video (`.mp4`, `.mov`, `.avi`, `.mkv`).
3. Wait. A 2-second clip takes a few minutes on a GTX 1650; longer clips take proportionally more.
4. When the window says "Done!", the result is in:

   ```
   <project>\Output\upscaled_<original filename>
   ```

5. When you are finished, double-click **`Stop_Upscaler.bat`** to close the application and free the GPU memory.

> `Start_Upscaler.bat` launches the app with `pythonw.exe`, so no console window appears. Errors are shown in the window itself.

## How it works

The pipeline in `gui.py` mirrors the original Gradio app:

1. **Standardization** — ffmpeg scales the video to fit 640×640 (aspect ratio preserved), forces 24 fps, copies the audio.
2. **Frame extraction** — every frame is written as a JPEG to a temporary folder.
3. **Super-resolution** — `inference_realesrgan.py` upscales each frame 4× with `--tile 800 --fp32 -g 0`.
4. **Assembly** — ffmpeg turns the upscaled frames back into a video (CRF 18, `yuv420p`).
5. **Audio mux** — the original audio is copied into the new video (`-shortest`).

Temporary files live in `%LOCALAPPDATA%\Temp\upscale_temp` and are wiped at the start of each run.

## Project structure

```
.
├── gui.py                  # Desktop app (Tkinter) — the main entry point
├── app.py                  # Legacy Gradio web interface (still works)
├── setup.bat               # Creates the environment, clones repos, downloads the model
├── run.bat                 # Alternative launcher for the Gradio app (app.py)
├── Start_Upscaler.bat      # Launches the desktop app (gui.py) without a console
├── Stop_Upscaler.bat       # Closes the desktop app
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

## License

MIT — see `LICENSE`. The third-party components (`BasicSR`, `Real-ESRGAN`) remain under their own licenses.
