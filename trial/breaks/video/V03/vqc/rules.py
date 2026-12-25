"""Step 2: decide. Every verdict is made here, by ordinary code, from the numbers in step 1.

fault   the measurement alone says it is wrong
person  real, but whether it is wrong depends on what somebody meant
note    looks like a fault, but its shape says it was made on purpose
"""
from itertools import groupby

import numpy as np

from .measure import STEP, to_db


def stretches(flags):
    """Find each run of True. [F,T,T,F,T] gives [(1, 3), (4, 5)]."""
    runs, at = [], 0
    for flag, group in groupby(bool(flag) for flag in flags):
        length = sum(1 for _ in group)
        if flag:
            runs.append((at, at + length))
        at += length
    return runs


def two_places(seconds):
    return None if seconds is None else round(seconds, 2)


def finding(type, verdict, why, start=None, end=None, **measured):
    return {"type": type, "verdict": verdict, "why": why, "start": two_places(start), "end": two_places(end), "measured": measured}


def nearest_frame(pic, time):
    return int(np.argmin(np.abs(np.array(pic["times"]) - time)))


def went_dark_in_one_step(average, first, frames_back, share):
    """Did the light go out at once, or bit by bit?
    Look at the second before the black. Find the biggest drop between two
    neighbouring frames, and compare it with the whole drop."""
    before = average[max(0, first - frames_back): first + 1]
    whole_drop = max(before) - before[-1]
    biggest = max(a - b for a, b in zip(before, before[1:]))
    return biggest >= share * whole_drop


def stopped_in_one_step(change, first, limits):
    """Did a moving picture stop dead, or glide to a stop?
    change[first] is the last move before the hold. In a freeze it is about as big as
    the moves before it. A logo or a slow camera move gets slower and slower first.
    If the picture was hardly moving at all, there was nothing to freeze."""
    before = [c for c in change[max(1, first - 6): first] if c > 0]  # 0 is a repeated frame, not a move
    if not before:
        return False
    usual = float(np.median(before))
    still = limits["freeze_tolerance"] * 255
    return usual > still and change[first] >= limits["one_step_share"] * usual


def on_a_cut(pic, time, limits):
    """Did the picture change to another shot at this moment?"""
    times, change = np.array(pic["times"]), np.array(pic["change"])
    here = change[np.abs(times - time) <= limits["sound_on_cut_s"]]
    before = change[(times > time - 1.5) & (times < time - 0.25)]
    if not len(here) or not len(before):
        return False
    return here.max() >= limits["cut_times_normal_motion"] * max(float(np.median(before)), 1.0)


def check_black(pic, sound, limits):
    found = []
    dark = [b <= limits["black_brightest_pixel"] for b in pic["brightest"]]
    for first, last in stretches(dark):
        start = pic["times"][first]
        end = pic["times"][last] if last < len(dark) else pic["end"]
        length = round(end - start, 2)
        at_the_ends = first == 0 or last == len(dark)
        if at_the_ends:
            if length > limits["black_ends_allowed_s"]:
                found.append(finding("black", "person", "a long stretch of black at the start or end of the file", start, end,
                                     length_s=length, allowed_s=limits["black_ends_allowed_s"]))
            continue
        back = round(1.0 / pic["frame"])
        if not went_dark_in_one_step(pic["average"], first, back, limits["one_step_share"]):
            found.append(finding("black", "note", "the picture faded down gradually, which looks deliberate", start, end, length_s=length))
        elif sound is not None and sound_is_on(sound, start, end, limits):
            found.append(finding("black", "fault", "the picture went black in one step while the sound carried on", start, end, length_s=length))
        else:
            found.append(finding("black", "person", "the picture went black in one step and there was no sound either", start, end, length_s=length))
    return found


def sound_is_on(sound, start, end, limits):
    """Is there sound for at least half of this stretch?"""
    part = to_db(sound["level"][int(start / STEP): max(int(end / STEP), int(start / STEP) + 1)].max(axis=1))
    return len(part) > 0 and (part > limits["silence_dbfs"]).mean() >= 0.5


def check_freeze(pic, black, limits):
    found = []
    for start, end in pic["freezes"]:
        middle = (start + end) / 2
        if any(b["start"] <= middle <= b["end"] for b in black) or picture_is_black(pic, middle, limits):
            continue  # black frames are all alike, so black also counts as frozen: do not report it twice
        length = round(end - start, 2)
        first = nearest_frame(pic, start)
        if first == 0:
            found.append(finding("freeze", "person", "the picture is still from the first frame", start, end, length_s=length))
            continue
        back = round(1.0 / pic["frame"])
        normal = float(np.median(pic["change"][max(1, first - back): first] or [0]))
        came_in_on_a_cut = pic["change"][first] >= limits["cut_times_normal_motion"] * max(normal, 1.0)
        if not came_in_on_a_cut and not stopped_in_one_step(pic["change"], first, limits):
            long = length > limits["still_allowed_s"]
            found.append(finding("freeze", "person" if long else "note", "the picture came to rest gradually, or was hardly moving before",
                                 start, end, length_s=length, **({"allowed_s": limits["still_allowed_s"]} if long else {})))
        elif not came_in_on_a_cut:
            found.append(finding("freeze", "fault", "a moving picture stopped, with no cut into the held frame", start, end, length_s=length))
        elif length > limits["still_allowed_s"]:
            found.append(finding("freeze", "person", "a still came in on a cut and was held a long time", start, end,
                                 length_s=length, allowed_s=limits["still_allowed_s"]))
        else:
            found.append(finding("freeze", "note", "a still came in on a cut, like a title card", start, end, length_s=length))
    return found


def picture_is_black(pic, time, limits):
    return pic["brightest"][nearest_frame(pic, time)] <= limits["black_brightest_pixel"]


def check_silence(pic, sound, black, limits):
    level = sound["level"].max(axis=1)  # the louder channel in each step
    silent = to_db(level) <= limits["silence_dbfs"]
    found = []
    for first, last in stretches(silent):
        start, end = first * STEP, last * STEP
        length = round(end - start, 2)
        if length < limits["silence_min_s"]:
            continue
        if first == 0 and last >= len(silent) - 5:
            found.append(finding("silence", "fault", "the sound track is there but empty", start, end, length_s=length))
            continue
        if any(b["verdict"] == "person" and b["start"] - 0.1 <= start and end <= b["end"] + 0.1 for b in black):
            continue  # already part of a black and silent stretch
        at_the_ends = first == 0 or last >= len(silent) - 5
        if at_the_ends and length <= limits["silence_ends_allowed_s"]:
            continue
        if first == 0:
            found.append(finding("silence", "person", "a long silence at the start of the file", start, end, length_s=length))
            continue
        # A fade passes through every low level on its way down, so just before the
        # silence it is already close to silent. A dropout is not.
        # The last 3 steps are skipped, because encoding smears a sharp edge a little.
        just_before = to_db(level[max(0, first - 8): max(1, first - 3)].mean())
        stopped_at_once = just_before >= limits["silence_dbfs"] + limits["sound_edge_db"]
        if stopped_at_once and last >= len(silent) - 5:
            found.append(finding("silence", "person", "the sound stopped and never came back before the end of the file", start, end, length_s=length))
        elif stopped_at_once and on_a_cut(pic, start, limits):
            found.append(finding("silence", "person", "the sound stopped at the moment the picture cut to another shot", start, end, length_s=length))
        elif stopped_at_once:
            found.append(finding("silence", "fault", "the sound stopped in one step", start, end, length_s=length))
        elif length > limits["soft_silence_allowed_s"]:
            found.append(finding("silence", "person", "the sound faded out and stayed out a long time", start, end, length_s=length))
        else:
            found.append(finding("silence", "note", "the sound faded down gradually, which looks deliberate", start, end, length_s=length))
    return found


def check_channels(sound, limits):
    level = sound["level"]
    if level.shape[1] != 2:
        return []
    db = to_db(level)
    found = []
    for side, other, name in ((0, 1, "left"), (1, 0, "right")):
        alone = (db[:, side] <= limits["silence_dbfs"]) & (db[:, other] > limits["silence_dbfs"])
        runs = [(a, b) for a, b in stretches(alone) if (b - a) * STEP >= limits["silence_min_s"]]
        total = sum(b - a for a, b in runs)
        if not runs:
            continue
        if total >= limits["dead_channel_share"] * len(db):
            found.append(finding("channel_silent", "fault", f"the {name} channel is silent while the other one plays",
                                 runs[0][0] * STEP, runs[-1][1] * STEP, silent_s=round(total * STEP, 2)))
        else:
            for a, b in runs:
                found.append(finding("channel_silent", "person", f"the {name} channel goes silent for a while and the other one plays on",
                                     a * STEP, b * STEP, length_s=round((b - a) * STEP, 2)))
    return found


def check_loudness(sound, limits):
    found = []
    target, tolerance = limits["loudness_target_lufs"], limits["loudness_tolerance_lu"]
    away = round(sound["loudness"] - target, 1)
    if abs(away) > tolerance:
        found.append(finding("loudness", "fault", "the file is too loud overall" if away > 0 else "the file is too quiet overall",
                             loudness_lufs=sound["loudness"], target_lufs=target, difference_lu=abs(away), tolerance_lu=tolerance))
    peak, limit = sound["true_peak"], limits["true_peak_limit_dbtp"]
    if peak > limit:
        sure = peak > round(limit + limits["true_peak_meter_error_db"], 2)
        found.append(finding("true_peak", "fault" if sure else "person",
                             "the loudest peak is over the limit" if sure else "the loudest peak is over the limit, but by less than the meter's own error",
                             true_peak_dbtp=peak, limit_dbtp=limit, meter_error_db=limits["true_peak_meter_error_db"]))
    return found


def check_captions(cues, broken, video_end, sound, limits):
    found = []
    for n in broken:
        found.append(finding("caption_format", "fault", "the caption's time line cannot be read", caption_number=n))
    good = []
    for c in cues:
        n, length = c["number"], round(c["end"] - c["start"], 3)
        if length <= 0:
            found.append(finding("caption_format", "fault", "the caption ends before it starts", c["start"], c["end"], caption_number=n))
            continue
        good.append(c)
        letters = sum(len(line) for line in c["lines"])
        speed = round(letters / length, 1)
        widest = max((len(line) for line in c["lines"]), default=0)
        if not c["lines"]:
            found.append(finding("caption_format", "fault", "the caption has no words in it", c["start"], c["end"], caption_number=n))
        if c["end"] > video_end + 0.05:
            found.append(finding("caption_past_end", "fault", "the caption is still up after the video ends", c["start"], c["end"],
                                 caption_number=n, over_by_s=round(c["end"] - video_end, 2), video_length_s=round(video_end, 2)))
        if length < limits["caption_min_s"] or length > limits["caption_max_s"]:
            short = length < limits["caption_min_s"]
            found.append(finding("caption_duration", "fault", "the caption is not up long enough" if short else "the caption is up too long",
                                 c["start"], c["end"], caption_number=n, length_s=round(length, 2),
                                 limit_s=limits["caption_min_s"] if short else limits["caption_max_s"]))
        if speed > limits["caption_max_chars_per_s"]:
            found.append(finding("caption_speed", "fault", "the caption is too fast to read", c["start"], c["end"],
                                 caption_number=n, reading_characters_per_s=speed, limit_characters_per_s=limits["caption_max_chars_per_s"]))
        if len(c["lines"]) > limits["caption_max_lines"]:
            found.append(finding("caption_layout", "fault", "the caption has too many lines", c["start"], c["end"],
                                 caption_number=n, lines=len(c["lines"]), limit_lines=limits["caption_max_lines"]))
        if widest > limits["caption_max_chars_per_line"]:
            found.append(finding("caption_layout", "fault", "a caption line is too long", c["start"], c["end"],
                                 caption_number=n, characters=widest, limit_characters=limits["caption_max_chars_per_line"]))
    good.sort(key=lambda c: c["start"])
    for a, b in zip(good, good[1:]):
        if b["start"] < a["end"]:
            found.append(finding("caption_overlap", "fault", "two captions are up at the same time", b["start"], min(a["end"], b["end"]),
                                 first_caption=a["number"], second_caption=b["number"], overlap_s=round(min(a["end"], b["end"]) - b["start"], 2)))
    if sound is not None:
        edges = [0.0] + [c["end"] for c in good] + [video_end]
        starts = [min(c["start"], video_end) for c in good] + [video_end]  # a caption can start after the video is over
        shown_until = 0.0
        for previous_end, next_start in zip(edges, starts):
            shown_until = max(shown_until, previous_end)
            gap = round(next_start - shown_until, 2)
            if gap > limits["caption_gap_s"] and sound_is_on(sound, shown_until, next_start, limits):
                found.append(finding("caption_gap", "person", "there is sound but no caption for a long time", shown_until, next_start,
                                     length_s=gap, allowed_s=limits["caption_gap_s"]))
    return found


def decide(pic, sound, captions, limits):
    """Run every rule and give each finding a number."""
    black = check_black(pic, sound, limits)
    found = black + check_freeze(pic, black, limits)
    if sound is None:
        found.append(finding("no_audio", "fault", "the file has no sound track"))
    else:
        silence = check_silence(pic, sound, black, limits)
        found += silence + check_channels(sound, limits)
        if not any(s["why"] == "the sound track is there but empty" for s in silence):
            found += check_loudness(sound, limits)
    if captions is None:
        found.append(finding("captions_missing", "fault", "there is no caption file beside the video"))
    else:
        found += check_captions(*captions, pic["end"], sound, limits)
    found.sort(key=lambda f: (f["start"] is None, f["start"] or 0))
    for i, f in enumerate(found, start=1):
        f["id"] = f"F{i}"
    return found
