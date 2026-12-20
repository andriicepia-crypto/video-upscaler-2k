import os
import subprocess
import sys
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

# --- CONFIGURATION ---
# The project folder is the location of this script, so the app stays portable.
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_ESRGAN_DIR = os.path.join(PROJECT_DIR, "Real-ESRGAN")
BASICSR_DIR = os.path.join(PROJECT_DIR, "BasicSR")
inference_script = os.path.join(REAL_ESRGAN_DIR, "inference_realesrgan.py")
WORK_DIR = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp", "upscale_temp")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "Output")


class UpscalerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("2K AI Video Upscaler")
        self.root.geometry("420x240")
        self.root.resizable(False, False)

        tk.Label(root, text="Select a video to upscale (x4 to 2K):").pack(pady=(20, 10))

        self.btn_select = tk.Button(root, text="Select file", width=25, command=self.select_file)
        self.btn_select.pack(pady=5)

        self.status_label = tk.Label(root, text="Waiting...", wraplength=400, justify="center")
        self.status_label.pack(pady=15)

        self.progress = tk.Label(root, text="", fg="gray", wraplength=400, justify="center")
        self.progress.pack(pady=5)

    # ---------- MAIN LOGIC ----------
    def select_file(self):
        file_path = filedialog.askopenfilename(
            title="Select a video",
            filetypes=[("Video files", "*.mp4 *.mov *.avi *.mkv"), ("All files", "*.*")]
        )
        if file_path:
            threading.Thread(target=self.run_upscale, args=(file_path,), daemon=True).start()

    def log(self, text):
        self.progress.config(text=text)

    def run_upscale(self, input_path):
        self.btn_select.config(state=tk.DISABLED)
        self.log("Preparing the working folder...")

        try:
            if not os.path.exists(inference_script):
                raise RuntimeError(f"Script not found: {inference_script}")

            # 1. Clean and create the working folder
            if os.path.exists(WORK_DIR):
                shutil.rmtree(WORK_DIR)
            os.makedirs(os.path.join(WORK_DIR, "frames"), exist_ok=True)
            os.makedirs(os.path.join(WORK_DIR, "results"), exist_ok=True)
            os.makedirs(OUTPUT_DIR, exist_ok=True)

            local_input = os.path.join(WORK_DIR, "input.mp4")
            shutil.copy2(input_path, local_input)

            # 2. Standardize the video (640x640, 24 fps, keep audio)
            self.log("Standardizing the video...")
            subprocess.run(
                f'ffmpeg -y -i "{local_input}" -vf "scale=640:640:force_original_aspect_ratio=decrease" '
                f'-r 24 -c:v libx264 -crf 23 -c:a copy "{WORK_DIR}\\temp_std.mp4"',
                shell=True, check=True
            )

            # 3. Extract frames
            self.log("Extracting frames...")
            subprocess.run(
                f'ffmpeg -y -i "{WORK_DIR}\\temp_std.mp4" -q:v 2 "{WORK_DIR}\\frames\\%05d.jpg"',
                shell=True, check=True
            )

            # 4. Upscale frames with the model
            self.log("Upscaling frames with the model (this is the slow part)...")
            env = os.environ.copy()
            env["PYTHONPATH"] = f"{BASICSR_DIR}{os.pathsep}{REAL_ESRGAN_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"

            # Parameters tuned for a 4 GB VRAM GPU (see README)
            cmd = [
                sys.executable, inference_script,
                "-n", "RealESRGAN_x4plus_anime_6B",
                "-i", os.path.join(WORK_DIR, "frames"),
                "-o", os.path.join(WORK_DIR, "results"),
                "-s", "4",
                "--outscale", "4",
                "--tile", "800",
                "--fp32",
                "-g", "0"
            ]
            subprocess.run(cmd, env=env, check=True)

            # 5. Assemble the video from upscaled frames
            self.log("Assembling the video...")
            subprocess.run(
                f'ffmpeg -y -r 24 -i "{WORK_DIR}\\results\\%05d_out.jpg" '
                f'-c:v libx264 -crf 18 -pix_fmt yuv420p "{WORK_DIR}\\final_no_audio.mp4"',
                shell=True, check=True
            )

            # 6. Add the original audio
            self.log("Muxing audio...")
            final_output = os.path.join(OUTPUT_DIR, f"upscaled_{os.path.basename(input_path)}")
            subprocess.run(
                f'ffmpeg -y -i "{WORK_DIR}\\final_no_audio.mp4" -i "{local_input}" '
                f'-c copy -map 0:v:0 -map 1:a:0 -shortest "{final_output}"',
                shell=True, check=True
            )

            # 7. Success
            self.btn_select.config(state=tk.NORMAL)
            self.status_label.config(text="Done!")
            self.progress.config(text="File saved in the Output folder")
            messagebox.showinfo(
                "Success",
                f"The video was upscaled successfully.\n\nFile:\n{final_output}"
            )

        except subprocess.CalledProcessError as e:
            self.btn_select.config(state=tk.NORMAL)
            self.status_label.config(text="Execution error")
            self.progress.config(text="")
            messagebox.showerror("Error", f"The command exited with code {e.returncode}.\n\nMake sure the video is not open in another program.")
        except Exception as e:
            self.btn_select.config(state=tk.NORMAL)
            self.status_label.config(text="Error!")
            self.progress.config(text="")
            messagebox.showerror("Error", str(e))


if __name__ == "__main__":
    root = tk.Tk()
    app = UpscalerApp(root)
    root.mainloop()
