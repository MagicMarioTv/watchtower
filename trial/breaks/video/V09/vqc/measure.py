"""Step 1: measure. Nothing in this file decides whether anything is wrong."""
import json
import re
import subprocess

import numpy as np

STEP = 0.01     # sound is measured in steps of 10 milliseconds
RATE = 48000    # samples of sound per second
NOTHING = -120  # what we write, in dB, for a step with no sound at all


class CannotRead(Exception):
    """The file itself is bad. Trying again will not help."""


def run(args, timeout):
    """Run a program. Give back what it printed, and its error text."""
    done = subprocess.run(args, capture_output=True, timeout=timeout)
    return done.returncode, done.stdout, done.stderr.decode(errors="replace").strip()


def probe(path, timeout=30):
    """Ask ffprobe what is in the file."""
    code, out, err = run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)], timeout)
    if code != 0:
        raise CannotRead("ffprobe cannot open the file")
    streams = json.loads(out)["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    if not video:
        raise CannotRead("there is no picture in the file")
    return {"has_audio": bool(audio), "channels": audio[0]["channels"] if audio else 0}


def measure_picture(path, limits, timeout=600):
    """One row of numbers per frame, plus the stretches ffmpeg calls frozen."""
    filters = (
        "fps=5,format=yuv420p,"
        f"freezedetect=n={limits['freeze_tolerance']}:d={limits['freeze_min_s']},"
        "signalstats,metadata=mode=print:file=-"
    )
    code, out, err = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf", filters, "-f", "null", "-"], timeout)
    if code != 0 or err:
        raise CannotRead("ffmpeg found damage while reading the picture")

    times, average, brightest, change = [], [], [], []
    freezes = []
    for line in out.decode().splitlines():
        if line.startswith("frame:"):
            times.append(float(line.split("pts_time:")[1]))
            continue
        name, value = line.split("=")
        if name == "lavfi.signalstats.YAVG":
            average.append(float(value))
        elif name == "lavfi.signalstats.YMAX":
            brightest.append(float(value))
        elif name == "lavfi.signalstats.YDIF":
            change.append(float(value))
        elif name == "lavfi.freezedetect.freeze_start":
            freezes.append([float(value), None])
        elif name == "lavfi.freezedetect.freeze_end":
            freezes[-1][1] = float(value)
    if len(times) < 2:
        raise CannotRead("the file has fewer than two frames of picture")

    frame = (times[-1] - times[0]) / (len(times) - 1)
    end = times[-1] + frame
    for f in freezes:
        if f[1] is None:  # still frozen when the file ended
            f[1] = end
    return {"times": times, "average": average, "brightest": brightest, "change": change,
            "freezes": freezes, "frame": frame, "end": end}


def measure_sound(path, channels, timeout=600):
    """The level of each channel in each 10 ms step, and the whole file's loudness and peak."""
    code, out, err = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ar", str(RATE), "-f", "f32le", "-"], timeout)
    if code != 0 or err:
        raise CannotRead("ffmpeg found damage while reading the sound")
    samples = np.frombuffer(out, np.float32).reshape(-1, channels)
    size = int(RATE * STEP)
    steps = len(samples) // size
    blocks = samples[: steps * size].reshape(steps, size, channels)
    level = np.sqrt((blocks.astype(float) ** 2).mean(axis=1))  # one row per step, one column per channel

    code, out, err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
                          "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], timeout)
    summary = err[err.rfind("Summary:"):]
    loudness = float(re.search(r"I:\s+(-?[\d.]+|-?inf) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", summary).group(1))
    return {"level": level, "loudness": loudness, "true_peak": peak}


def to_db(level):
    """Turn a level between 0 and 1 into decibels."""
    return 20 * np.log10(np.maximum(level, 10 ** (NOTHING / 20)))
