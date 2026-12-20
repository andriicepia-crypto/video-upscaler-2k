import os
import subprocess
import sys
import shutil
import urllib.request

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_ESRGAN_DIR = os.path.join(BASE_DIR, "Real-ESRGAN")
BASICSR_DIR = os.path.join(BASE_DIR, "BasicSR")
WEIGHTS_DIR = os.path.join(REAL_ESRGAN_DIR, "weights")
MODEL_PATH = os.path.join(WEIGHTS_DIR, "RealESRGAN_x4plus_anime_6B.pth")
MODEL_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth"
WORK_DIR = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp", "upscale_temp")

# Add paths to sys.path
sys.path.append(REAL_ESRGAN_DIR)
sys.path.append(BASICSR_DIR)

import gradio as gr


def check_environment():
    """Check that all required components are present"""
    if not os.path.exists(REAL_ESRGAN_DIR):
        return False, "Real-ESRGAN folder not found. Run setup.bat first."

    if not os.path.exists(MODEL_PATH):
        print(f"Downloading model... this will take a while.")
        os.makedirs(WEIGHTS_DIR, exist_ok=True)
        try:
            urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
            print("Model downloaded.")
        except Exception as e:
            print(f"Download error: {e}")
    return True, ""


def upscale_video(input_video):
    if input_video is None:
        return None

    # Working folder inside the system temp dir (allowed by Gradio)
    work_dir = WORK_DIR
    if os.path.exists(work_dir): shutil.rmtree(work_dir)
    os.makedirs(work_dir, exist_ok=True)

    local_input = os.path.join(work_dir, "input.mp4")
    temp_std = os.path.join(work_dir, "temp_std.mp4")
    frames_dir = os.path.join(work_dir, "frames")
    results_dir = os.path.join(work_dir, "results")
    temp_final_no_audio = os.path.join(work_dir, "final_no_audio.mp4")
    final_output = os.path.join(work_dir, "upscaled_video.mp4")

    shutil.copy(input_video, local_input)
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)

    try:
        # Step A: Standardization (640x640, preserves aspect ratio)
        scale_filter = "scale=640:640:force_original_aspect_ratio=decrease"
        subprocess.run(f'ffmpeg -i "{local_input}" -vf {scale_filter} -r 24 -c:v libx264 -crf 23 -c:a copy "{temp_std}"', shell=True, check=True)

        # Step B: Frame extraction
        subprocess.run(f'ffmpeg -i "{temp_std}" -q:v 2 "{frames_dir}/%05d.jpg"', shell=True, check=True)

        # Step C: Real-ESRGAN inference
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{BASICSR_DIR}{os.pathsep}{REAL_ESRGAN_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"

        # Hide the GPU from the script so it is forced to use the CPU
        # env["CUDA_VISIBLE_DEVICES"] = "-1"

        inference_script = os.path.join(REAL_ESRGAN_DIR, "inference_realesrgan.py")
        # Note: these parameters were tuned for this machine (see README):
        cmd = [
            sys.executable, inference_script,
            "-n", "RealESRGAN_x4plus_anime_6B",
            "-i", frames_dir,
            "-o", results_dir,
            "-s", "4",
            "--outscale", "4",
            "--tile", "800", # Tile size: 800 fits 4 GB VRAM when using fp32
            "--fp32",        # fp32 avoids black frames on GTX 1650
            "-g", "0"
        ]

        subprocess.run(cmd, env=env, check=True)

        # Step D: Video assembly from upscaled frames
        subprocess.run(f'ffmpeg -r 24 -i "{results_dir}/%05d_out.jpg" -c:v libx264 -crf 18 -pix_fmt yuv420p "{temp_final_no_audio}"', shell=True, check=True)

        # Add the original audio track
        subprocess.run(f'ffmpeg -i "{temp_final_no_audio}" -i "{local_input}" -c copy -map 0:v:0 -map 1:a:0 -shortest "{final_output}"', shell=True, check=True)

        return final_output

    except Exception as e:
        print(f"Error: {e}")
        return None

# Initialize the interface
ok, msg = check_environment()
if not ok:
    print(msg)
    sys.exit(1)

with gr.Blocks(title="IAdvantage Local Upscaler") as demo:
    gr.Markdown("# 🎬 Local Video Upscaler 2K")
    gr.Markdown("The application runs on your computer. Videos are processed locally.")
    
    with gr.Row():
        with gr.Column():
            input_vid = gr.Video(label="Upload video")
            btn = gr.Button("🚀 Start upscaling", variant="primary")
        with gr.Column():
            output_vid = gr.Video(label="Result (2K)")

    btn.click(fn=upscale_video, inputs=input_vid, outputs=output_vid)

if __name__ == "__main__":
    demo.launch(share=True, allowed_paths=[WORK_DIR])
