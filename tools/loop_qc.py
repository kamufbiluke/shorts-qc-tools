#!/usr/bin/env python3
"""Loop-seam QC (2026-12-27 style study).

Shorts auto-replay: a last frame/line that flows back into frame 1 turns one
view into a rewatch. Checks, on the finished file:
  1. visual seam: mean abs diff last-frame -> first-frame vs typical
     within-shot frame diff (a seam no bigger than normal motion = invisible)
  2. dead air: leading/trailing silence (ffmpeg silencedetect) - a silent
     tail reads as "video ended", killing the loop
  3. audio seam jump: RMS of last 0.3s vs first 0.3s (huge jump = audible cut)
Usage: loop_qc.py video.mp4 [--strict]
Exit 1 only with --strict when a check FAILs; default report-only, because a
deliberate sting ending can be a valid choice - but then it is a choice.
"""
import json, re, subprocess, sys
import numpy as np

def probe(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
        'stream=codec_type,width,height,r_frame_rate', '-show_entries',
        'format=duration', '-of', 'json', path])
    d = json.loads(out)
    v = next(s for s in d['streams'] if s['codec_type'] == 'video')
    num, den = v['r_frame_rate'].split('/')
    return v['width'], v['height'], float(num) / float(den), float(d['format']['duration'])

def frames_gray(path, w, h, fps, dur):
    # downscale to 90x160 gray, all frames
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path,
        '-vf', 'scale=90:160,format=gray', '-f', 'rawvideo', '-'])
    n = len(raw) // (90 * 160)
    return np.frombuffer(raw[:n * 90 * 160], dtype=np.uint8).reshape(n, 90 * 160).astype(np.float32)

def silence_edges(path, dur):
    p = subprocess.run(['ffmpeg', '-i', path, '-af',
        'silencedetect=noise=-45dB:d=0.15', '-f', 'null', '-'],
        capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', p.stderr)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', p.stderr)]
    lead = ends[0] if starts and starts[0] < 0.05 and ends else 0.0
    trail = dur - starts[-1] if starts and (len(ends) < len(starts) or starts[-1] > dur - 2) else 0.0
    if ends and starts and ends[-1] > starts[-1] and starts[-1] < dur - 2:
        trail = 0.0
    return lead, max(trail, 0.0)

def audio_rms_edges(path, dur, win=0.3):
    def rms(ss):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(ss), '-t', str(win),
            '-i', path, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
            capture_output=True).stdout
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
        return float(np.sqrt((a ** 2).mean())) if len(a) else 0.0
    return rms(0), rms(max(dur - win, 0))

def main():
    path = sys.argv[1]
    strict = '--strict' in sys.argv
    w, h, fps, dur = probe(path)
    f = frames_gray(path, w, h, fps, dur)
    diffs = np.abs(np.diff(f, axis=0)).mean(axis=1)
    # typical within-shot motion: median of diffs below the 90th pct (cuts excluded)
    typical = float(np.median(diffs[diffs <= np.percentile(diffs, 90)]))
    seam = float(np.abs(f[0] - f[-1]).mean())
    ratio = seam / typical if typical else 999
    lead, trail = silence_edges(path, dur)
    r0, r1 = audio_rms_edges(path, dur)
    db = lambda r: 20 * np.log10(r / 32768) if r > 0 else -99
    fails = []
    print(f'{path}: {dur:.2f}s {w}x{h} {fps:.0f}fps {len(f)} frames')
    print(f'  visual seam diff {seam:.2f} vs typical motion {typical:.2f} (x{ratio:.1f})'
          + ('  OK invisible-ish' if ratio < 4 else '  WARN hard visual cut at loop'))
    if ratio >= 8: fails.append('visual seam')
    print(f'  silence lead {lead:.2f}s trail {trail:.2f}s'
          + ('  OK' if lead < 0.2 and trail < 0.35 else '  WARN dead air at an end'))
    if lead >= 0.4 or trail >= 0.6: fails.append('dead air')
    print(f'  audio RMS first0.3s {db(r0):.1f}dB last0.3s {db(r1):.1f}dB'
          + ('  OK' if abs(db(r0) - db(r1)) < 12 else '  WARN audible level jump at loop'))
    print('  verdict:', 'FAIL ' + ', '.join(fails) if fails else 'PASS (report-only checks above)')
    sys.exit(1 if strict and fails else 0)

if __name__ == '__main__':
    main()
