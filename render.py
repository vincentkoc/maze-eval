"""Encode the player's canvas without relying on real-time screen capture."""

import base64
import json
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright


def encode(page, mode):
    target = Path("media") / (mode + ".mp4")
    temp = target.with_suffix(".part.mp4")
    frames, fps = page.evaluate("[FRAMES, FPS]")
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "image2pipe",
        "-framerate",
        str(fps),
        "-vcodec",
        "png",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "fast",
        "-crf",
        "15",
        "-movflags",
        "+faststart",
        str(temp),
    ]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for frame in range(frames):
                data = page.evaluate(
                    """([n, mode]) => {
                      draw(n, mode);
                      return canvas.toDataURL("image/png").split(",")[1];
                    }""",
                    [frame, mode],
                )
                encoder.stdin.write(base64.b64decode(data, validate=True))
        if encoder.returncode:
            raise RuntimeError(f"ffmpeg failed ({encoder.returncode})")
        meta = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-count_frames",
                "-show_entries",
                "stream=width,height,r_frame_rate,nb_read_frames",
                "-of",
                "json",
                str(temp),
            ]
        )
        stream = json.loads(meta)["streams"][0]
        if stream != {
            "width": 1920,
            "height": 1080,
            "r_frame_rate": f"{fps}/1",
            "nb_read_frames": str(frames),
        }:
            raise ValueError(stream)
        temp.replace(target)
        print(f"{target} · {frames} frames · {fps} fps", flush=True)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    Path("media").mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(Path("index.html").resolve().as_uri() + "?render")
        for name in ("reference", "local"):
            encode(page, name)
        browser.close()
