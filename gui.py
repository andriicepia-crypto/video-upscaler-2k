import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# --- CONFIGURATION ---
# The project folder is the location of this script, so the app stays portable.
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_ESRGAN_DIR = os.path.join(PROJECT_DIR, "Real-ESRGAN")
BASICSR_DIR = os.path.join(PROJECT_DIR, "BasicSR")
inference_script = os.path.join(REAL_ESRGAN_DIR, "inference_realesrgan.py")
WORK_DIR = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp", "upscale_temp")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "Output")

# How many episodes are joined into one series.
NUM_EPISODES = 4

# Model and GPU settings tuned for a 4 GB VRAM card (see README).
MODEL_NAME = "RealESRGAN_x4plus_anime_6B"
TILE_SIZE = "800"

# On Windows never attach a console to helper processes (ffmpeg, ffprobe, model),
# so no black console window appears while the app is working.
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# --- HELPER FUNCTIONS (no UI, so they can be tested on their own) ---
def _run(cmd):
    subprocess.run(cmd, check=True, creationflags=CREATE_NO_WINDOW)


def _has_audio(path):
    """True if the file contains at least one audio stream."""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "csv=p=0", path],
            capture_output=True, text=True, creationflags=CREATE_NO_WINDOW
        )
        return bool(result.stdout.strip())
    except Exception:
        return False


def _count(folder, suffix):
    if not os.path.isdir(folder):
        return 0
    return len([f for f in os.listdir(folder) if f.lower().endswith(suffix)])


def upscale_video(src_path, dst_path, work_dir, log=None, progress=None):
    """Upscale one video to 2K (4x) and write it to dst_path, with audio.

    log(text)      -> progress message for the user
    progress(0..1, label) -> overall fraction of this episode
    """
    log = log or (lambda message: None)
    progress = progress or (lambda fraction, label: None)

    if os.path.exists(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    frames_dir = os.path.join(work_dir, "frames")
    results_dir = os.path.join(work_dir, "results")
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    std_video = os.path.join(work_dir, "standardized.mp4")
    video_only = os.path.join(work_dir, "video_only.mp4")
    local_input = os.path.join(work_dir, "input.mp4")

    # 0. Work on a copy, so the source file is never touched
    shutil.copy2(src_path, local_input)

    # 1. Standardize: fit into 640x640 (aspect ratio kept), 24 fps, audio copied
    log("Standardizing the video (640x640, 24 fps)...")
    _run([
        "ffmpeg", "-y", "-i", local_input,
        "-vf", "scale=640:640:force_original_aspect_ratio=decrease",
        "-r", "24", "-c:v", "libx264", "-crf", "23", "-c:a", "copy",
        std_video
    ])

    # 2. Extract one JPEG per frame
    log("Extracting frames...")
    _run(["ffmpeg", "-y", "-i", std_video, "-q:v", "2",
          os.path.join(frames_dir, "%05d.jpg")])

    total_frames = _count(frames_dir, ".jpg")
    if total_frames == 0:
        raise RuntimeError("No frames were extracted from the video.")

    # 3. Upscale every frame with the model (the slow part)
    log("Upscaling frames with the model (this is the slow part)...")
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{BASICSR_DIR}{os.pathsep}{REAL_ESRGAN_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"

    command = [
        sys.executable, inference_script,
        "-n", MODEL_NAME,
        "-i", frames_dir,
        "-o", results_dir,
        "-s", "4",
        "--outscale", "4",
        "--tile", TILE_SIZE,
        "--fp32",
        "-g", "0"
    ]

    process = subprocess.Popen(command, env=env, creationflags=CREATE_NO_WINDOW)
    done = 0
    while process.poll() is None:
        done = _count(results_dir, "_out.jpg")
        progress(min(done / total_frames, 1.0), f"Upscaling frames: {done}/{total_frames}")
        time.sleep(0.5)
    if process.returncode != 0:
        raise RuntimeError(f"Upscaling failed (exit code {process.returncode}).")
    progress(1.0, "Upscaling frames: done")

    # 4. Assemble the upscaled frames into a video (no audio yet)
    log("Assembling the video...")
    _run([
        "ffmpeg", "-y", "-r", "24", "-i", os.path.join(results_dir, "%05d_out.jpg"),
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        video_only
    ])

    # 5. Add the audio, normalized to AAC 48 kHz stereo so episodes can be joined
    log("Adding the audio track...")
    if _has_audio(std_video):
        _run([
            "ffmpeg", "-y", "-i", video_only, "-i", std_video,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-ac", "2", "-shortest",
            dst_path
        ])
    else:
        # No audio in the source: add silence so all episodes stay compatible
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-i", video_only,
            "-map", "1:v:0", "-map", "0:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-ac", "2", "-shortest",
            dst_path
        ])

    return dst_path


def _write_concat_list(files, list_path):
    """Write the concat demuxer list (forward slashes, quotes escaped)."""
    lines = []
    for path in files:
        clean = os.path.abspath(path).replace("\\", "/")
        clean = clean.replace("'", "'\\''")
        lines.append(f"file '{clean}'")
    with open(list_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def join_episodes(files, dst_path, work_dir, log=None):
    """Concatenate already-upscaled episodes into one file, in the given order."""
    log = log or (lambda message: None)
    os.makedirs(work_dir, exist_ok=True)

    list_path = os.path.join(work_dir, "concat_list.txt")
    joined = os.path.join(work_dir, "joined.mp4")
    _write_concat_list(files, list_path)

    log("Joining the episodes...")
    result = subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path,
         "-c", "copy", joined],
        capture_output=True, text=True, creationflags=CREATE_NO_WINDOW
    )
    if result.returncode != 0:
        # Fallback: re-encode. Happens only if stream parameters differ.
        log("Stream copy failed, re-encoding the join (safe fallback)...")
        _run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path,
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            joined
        ])

    shutil.move(joined, dst_path)
    return dst_path


class UpscalerApp:
    def __init__(self, root):
        self.root = root
        self.episodes = [None] * NUM_EPISODES
        self.path_labels = []
        self.select_buttons = []
        self.clear_buttons = []
        self.process_button = None
        self.progress = None
        self.status_label = None
        self.log_label = None
        self.busy = False
        self.ui_queue = queue.Queue()

        self.root.title("2K AI Video Upscaler — 4-episode series")
        self.root.geometry("680x790")
        self.root.minsize(660, 760)
        self.build_ui()
        self.root.after(100, self.poll_ui_queue)

    # ---------- UI ----------
    def build_ui(self):
        header = tk.Label(
            self.root,
            text="Upscale videos (x4 to 2K) and join the episodes of a series",
            font=("Segoe UI", 11, "bold")
        )
        header.pack(pady=(14, 2))

        subtitle = tk.Label(
            self.root,
            text=f"Up to {NUM_EPISODES} videos. They are processed in the order shown and joined into one file.",
            fg="#555555"
        )
        subtitle.pack(pady=(0, 8))

        for index in range(NUM_EPISODES):
            self.build_episode_row(index)

        controls = tk.Frame(self.root)
        controls.pack(pady=12)
        self.process_button = tk.Button(
            controls, text="Process and join", width=24,
            command=self.start_processing
        )
        self.process_button.pack()

        self.progress = ttk.Progressbar(
            self.root, orient="horizontal", length=620, mode="determinate", maximum=100
        )
        self.progress.pack(pady=12, padx=20)

        self.status_label = tk.Label(self.root, text="Waiting...", wraplength=640, justify="center")
        self.status_label.pack(pady=(0, 2))

        self.log_label = tk.Label(self.root, text="", fg="gray", wraplength=640, justify="center")
        self.log_label.pack(pady=(0, 14))

    def build_episode_row(self, index):
        frame = tk.LabelFrame(
            self.root,
            text=f"Episode {index + 1} of {NUM_EPISODES}   ({(index + 1) / NUM_EPISODES:.0%} of the series)",
            padx=10, pady=8
        )
        frame.pack(fill="x", padx=16, pady=5)

        row = tk.Frame(frame)
        row.pack(fill="x")

        button = tk.Button(row, text="Select video...", width=18,
                           command=lambda i=index: self.select_episode(i))
        button.pack(side="left")

        label = tk.Label(row, text="No video selected", anchor="w", fg="#666666")
        label.pack(side="left", padx=8, fill="x", expand=True)

        clear = tk.Button(frame, text="Clear", width=8,
                          command=lambda i=index: self.clear_episode(i))
        clear.pack(anchor="w", pady=(6, 0))

        self.path_labels.append(label)
        self.select_buttons.append(button)
        self.clear_buttons.append(clear)

    def set_episode_label(self, index):
        path = self.episodes[index]
        if not path:
            self.path_labels[index].config(text="No video selected", fg="#666666")
            return
        name = os.path.basename(path)
        if len(name) > 45:
            name = name[:42] + "..."
        self.path_labels[index].config(text=name, fg="#111111")

    def select_episode(self, index):
        if self.busy:
            return
        file_path = filedialog.askopenfilename(
            title=f"Select the video for episode {index + 1}",
            filetypes=[("Video files", "*.mp4 *.mov *.avi *.mkv"), ("All files", "*.*")]
        )
        if file_path:
            self.episodes[index] = file_path
            self.set_episode_label(index)

    def clear_episode(self, index):
        if self.busy:
            return
        self.episodes[index] = None
        self.set_episode_label(index)

    def set_controls_enabled(self, enabled):
        state = tk.NORMAL if enabled else tk.DISABLED
        self.process_button.config(state=state)
        for button in self.select_buttons:
            button.config(state=state)
        for button in self.clear_buttons:
            button.config(state=state)

    def ui(self, func, *args):
        """Queue a GUI update; the main thread applies it (Tk is not thread-safe)."""
        self.ui_queue.put((func, args))

    def poll_ui_queue(self):
        """Apply everything the worker thread queued, then schedule the next check."""
        try:
            while True:
                func, args = self.ui_queue.get_nowait()
                func(*args)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_ui_queue)

    def set_status(self, text):
        self.status_label.config(text=text)

    def set_log(self, text):
        self.log_label.config(text=text)

    def update_progress(self, fraction, label=None):
        self.progress["value"] = max(0.0, min(1.0, fraction)) * 100
        if label:
            self.log_label.config(text=label)

    # ---------- MAIN LOGIC ----------
    def start_processing(self):
        if self.busy:
            return

        selected = [path for path in self.episodes if path]
        if not selected:
            messagebox.showwarning("No videos", "Please select at least one video first.")
            return

        if len(selected) < NUM_EPISODES:
            if not messagebox.askyesno(
                "Fewer than four episodes",
                f"Only {len(selected)} video(s) selected.\n\n"
                "They will be processed and joined in the order shown.\nContinue?"
            ):
                return

        self.busy = True
        self.set_controls_enabled(False)
        self.process_button.config(text="Processing...")
        self.progress["value"] = 0
        self.set_status("Starting...")
        self.set_log("")

        threading.Thread(target=self.worker, args=(selected,), daemon=True).start()

    def worker(self, paths):
        total = len(paths)
        outputs = []
        current = "starting"
        try:
            if not os.path.exists(inference_script):
                raise RuntimeError(f"Script not found: {inference_script}")

            if os.path.exists(WORK_DIR):
                shutil.rmtree(WORK_DIR)
            os.makedirs(WORK_DIR, exist_ok=True)

            for index, src in enumerate(paths, start=1):
                current = f"Episode {index} of {total} ({os.path.basename(src)})"

                def log(message, i=index, n=total):
                    self.ui(self.set_log, f"Episode {i}/{n}: {message}")

                def progress(fraction, label, i=index, n=total):
                    overall = (i - 1 + max(0.0, min(1.0, fraction))) / n
                    self.ui(self.update_progress, overall, f"Episode {i}/{n}: {label}")

                self.ui(self.set_status, f"Episode {index} of {total}: {os.path.basename(src)}")

                episode_work = os.path.join(WORK_DIR, f"episode_{index:02d}")
                dst = os.path.join(WORK_DIR, f"episode_{index:02d}.mp4")
                upscale_video(src, dst, episode_work, log=log, progress=progress)
                outputs.append(dst)

            if len(outputs) == 1:
                base = os.path.splitext(os.path.basename(paths[0]))[0]
                final_path = os.path.join(OUTPUT_DIR, f"upscaled_{base}.mp4")
                shutil.move(outputs[0], final_path)
            else:
                stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                final_path = os.path.join(OUTPUT_DIR, f"series_{stamp}.mp4")
                join_episodes(outputs, final_path, WORK_DIR,
                              log=lambda message: self.ui(self.set_log, message))

            shutil.rmtree(WORK_DIR, ignore_errors=True)
            self.ui(self.finish_success, final_path, len(outputs))

        except subprocess.CalledProcessError as error:
            self.ui(self.finish_error,
                    f"A processing step failed while running: {current}\n\n"
                    f"ffmpeg/ffprobe exited with code {error.returncode}.\n\n"
                    "Make sure the file is a valid video and is not open in another program.")
        except Exception as error:
            self.ui(self.finish_error, f"Something went wrong while running: {current}\n\n{error}")

    def finish_success(self, final_path, count):
        self.busy = False
        self.set_controls_enabled(True)
        self.process_button.config(text="Process and join")
        self.progress["value"] = 100
        self.set_status("Done!")
        self.set_log(f"{count} episode(s) joined and saved")
        messagebox.showinfo(
            "Success",
            f"The final video was created from {count} episode(s).\n\nFile:\n{final_path}"
        )

    def finish_error(self, message):
        self.busy = False
        self.set_controls_enabled(True)
        self.process_button.config(text="Process and join")
        self.set_status("Error!")
        self.set_log("Check the message above")
        messagebox.showerror("Error", message)


if __name__ == "__main__":
    root = tk.Tk()
    app = UpscalerApp(root)
    root.mainloop()
