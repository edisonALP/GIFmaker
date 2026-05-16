import json
import os
import re
import subprocess
import sys
import tempfile
import threading


def _ffmpeg_path():
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(__file__)
    bundled = os.path.join(base, "assets", "ffmpeg.exe")
    if os.path.exists(bundled):
        return bundled
    return "ffmpeg"


def probe(video_path):
    """Return dict with width, height, duration (seconds) or raise RuntimeError.
    Uses ffmpeg -i stderr parsing — no ffprobe binary needed."""
    cmd = [_ffmpeg_path(), "-i", video_path]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=15,
            creationflags=0x08000000,
        )
    except FileNotFoundError:
        raise RuntimeError("ffmpeg nicht gefunden.")
    # ffmpeg -i always exits non-zero when no output file given — that's expected
    output = result.stderr

    # Duration: 00:01:23.45
    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", output)
    if not dur_m:
        raise RuntimeError("Videodatei konnte nicht gelesen werden.")
    duration = int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3))

    # Video stream: ... 1920x1080
    res_m = re.search(r"Stream #\S+: Video:.*?(\d{2,5})x(\d{2,5})", output)
    if not res_m:
        raise RuntimeError("Keine Videospur gefunden.")
    w, h = int(res_m.group(1)), int(res_m.group(2))

    return {"width": w, "height": h, "duration": duration}


def _run_pass(cmd, total_frames, progress_cb, stop_event):
    """Run ffmpeg subprocess, parse progress, call progress_cb(0.0-1.0)."""
    CREATE_NO_WINDOW = 0x08000000
    proc = subprocess.Popen(
        cmd,
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        text=True,
        creationflags=CREATE_NO_WINDOW,
    )
    stderr_lines = []
    for line in proc.stderr:
        stderr_lines.append(line)
        if stop_event.is_set():
            proc.terminate()
            return None, "Abgebrochen."
        m = re.search(r"frame=\s*(\d+)", line)
        if m and total_frames > 0 and progress_cb:
            progress_cb(int(m.group(1)) / total_frames)
    proc.wait()
    if proc.returncode != 0:
        return None, "".join(stderr_lines[-20:])
    return True, None


def convert(
    input_path,
    output_path,
    fps,
    colors,
    loop_flag,
    width,
    height,
    strip_metadata,
    progress_cb,
    done_cb,
    stop_event=None,
):
    """
    Two-pass GIF conversion. Runs in caller's thread — wrap in threading.Thread.
    progress_cb(float 0-1), done_cb(output_path or None, error_str or None).
    loop_flag: 0=infinite, -1=once, 1=2×, 2=3×  (ffmpeg -loop semantics)
    """
    if stop_event is None:
        stop_event = threading.Event()

    ffmpeg = _ffmpeg_path()
    scale = f"scale={width}:{height}:flags=lanczos"
    vf_base = f"fps={fps},{scale}"

    palette_fd, palette_path = tempfile.mkstemp(suffix=".png")
    os.close(palette_fd)

    try:
        total_frames = fps * probe(input_path)["duration"]

        # Pass 1 — palettegen
        cmd1 = [
            ffmpeg, "-y", "-i", input_path,
            "-vf", f"{vf_base},palettegen=max_colors={colors}:reserve_transparent=0",
            palette_path,
        ]
        ok, err = _run_pass(cmd1, total_frames, lambda p: progress_cb(p * 0.3), stop_event)
        if not ok:
            done_cb(None, err)
            return

        # Pass 2 — paletteuse
        meta_args = ["-map_metadata", "-1"] if strip_metadata else []
        cmd2 = [
            ffmpeg, "-y",
            "-i", input_path,
            "-i", palette_path,
            "-lavfi", f"{vf_base} [x]; [x][1:v] paletteuse=dither=bayer",
            "-loop", str(loop_flag),
            *meta_args,
            output_path,
        ]
        ok, err = _run_pass(cmd2, total_frames, lambda p: progress_cb(0.3 + p * 0.7), stop_event)
        if not ok:
            done_cb(None, err)
            return

        progress_cb(1.0)
        done_cb(output_path, None)

    except Exception as e:
        done_cb(None, str(e))
    finally:
        try:
            os.unlink(palette_path)
        except OSError:
            pass


def convert_threaded(input_path, output_path, fps, colors, loop_flag, width, height,
                     strip_metadata, progress_cb, done_cb):
    """Convenience wrapper — starts thread, returns stop_event."""
    stop_event = threading.Event()
    t = threading.Thread(
        target=convert,
        args=(input_path, output_path, fps, colors, loop_flag, width, height,
              strip_metadata, progress_cb, done_cb, stop_event),
        daemon=True,
    )
    t.start()
    return stop_event
