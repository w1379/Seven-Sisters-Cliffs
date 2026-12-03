"""Finish the 16-bit Cycles negatives as a 24-second Rec.709 film."""
import os
from pathlib import Path
import shutil
import subprocess
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
SHOTS = [("09",120),("11",84),("10",96),("14",96),("06",96),("12",84)]
SRGB = np.arange(65536, dtype="f4") / 65535
LINEAR = np.where(SRGB <= .04045, SRGB/12.92, ((SRGB+.055)/1.055)**2.4)

def read(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    a = cv2.imdecode(np.fromfile(path, "u1"),cv2.IMREAD_UNCHANGED)
    if a is None or a.dtype != np.uint16 or a.ndim != 3 or a.shape[2] != 3:
        raise ValueError(f"Expected an RGB16 negative: {path}")
    return a

def resize(image, size):
    channels = []
    for a in cv2.split(image):
        plane = Image.fromarray(LINEAR[a]).resize(size, Image.Resampling.LANCZOS)
        linear = np.clip(np.asarray(plane), 0, 1)
        srgb = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
        channels.append(np.rint(65535 * srgb).astype("u2"))
    return cv2.merge(channels)

def save(path, bgr):
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, data = cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 2])
    if not ok:
        raise IOError(path)
    temp = path.with_suffix(".writing")
    data.tofile(temp)
    os.replace(temp, path)

def film():
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("Install FFmpeg with libx264 and zscale.")
    label = "Birling-Cycles"
    sequence = OUT/label
    start = 1
    for shot,count in SHOTS:
        print("Finishing shot",shot,flush=True)
        for n in range(1, count + 1):
            native = read(OUT / "native" / shot / f"frame_{n:04d}.png")
            if shot == "10" and native.shape == (1088, 2560, 3):
                native = resize(native, (1920, 816))
            if native.shape != (816, 1920, 3):
                raise ValueError(f"Unexpected film gate in shot {shot}, frame {n}")
            save(sequence / f"frame_{start+n-1:04d}.png", native)
        start += count
    audio = ROOT/"work/extended/audio"
    credits = (ROOT/"work/extended/credits.txt").read_text(encoding="utf8")
    temp = OUT/(label+".partial.mp4")
    to_video = ("format=gbrp16le,zscale=primariesin=709:transferin=iec61966-2-1:matrixin=gbr:rangein=full:"
                "primaries=709:transfer=709:matrix=709:range=limited:dither=error_diffusion,format=yuv420p")
    args = [ffmpeg,"-y","-v","error","-framerate","24","-start_number","1","-i",str(sequence/"frame_%04d.png"),
            "-i",str(audio/"sea.wav"),"-i",str(audio/"music.wav"),"-map_metadata","-1",
            "-filter_complex","[1:a][2:a]amix=inputs=2:normalize=0[a]","-map","0:v","-map","[a]",
            "-vf",to_video,"-c:v","libx264","-threads","6","-preset","slow","-crf","15","-g","48",
            "-force_key_frames","5,8.5,12.5,16.5,20.5","-profile:v","high","-level","4.1",
            "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-color_range","tv",
            "-c:a","aac","-b:a","320k","-ar","48000","-ac","2","-t","24","-movflags","+faststart",
            "-metadata","comment="+credits,"-metadata","title=The Chalk Coast | Birling Sunset Cut",str(temp)]
    subprocess.run(args,check=True)
    temp.replace(OUT/(label+".mp4"))

if __name__ == "__main__":
    cv2.setNumThreads(3)
    cv2.ocl.setUseOpenCL(False)
    film()
