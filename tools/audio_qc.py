#!/usr/bin/env python3
"""In This Town 音訊 QC (2026-12-30 style study).

研究依據: 高留存 Shorts 音效設計 (CutSFX 2026-12-22 blueprint、Vortex
2026-11): 開場 0s 就要有聲音事件、每 1.8-3.2s 一個微 cue、結尾不要
fade-out 死空氣、音樂 duck 在旁白下。我們已有 -14 LUFS 規則但沒工具
量「死空氣」: 頭尾靜音與中段長停頓是 loop 與留存的隱形殺手。

用法: audio_qc.py <mix.wav|final.mp4> [--pre-master]
檢查:
  FAIL  頭部靜音 >0.20s (第一幀就要有聲; Shorts 前 1.5s 決定滑走)
  FAIL  尾部靜音 >0.35s (loop 接回開頭前死空氣)
  FAIL  中段靜音空檔 >0.50s (旁白停頓太長; 戲劇停頓請 <=0.5s)
  WARN  中段空檔 0.35-0.50s
  FAIL  整合響度不在 -14±1.5 LUFS (非 --pre-master 時)
  WARN  True peak > -1.0 dBTP
靜音門檻 -45dB (低於旁白尾音與音樂床, 高於底噪)。
"""
import json, re, subprocess, sys

def run(args):
    return subprocess.run(args, capture_output=True, text=True).stderr

def main():
    path = sys.argv[1]
    pre = "--pre-master" in sys.argv
    dur = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip())
    err = run(["ffmpeg", "-i", path, "-af",
               "silencedetect=noise=-45dB:d=0.12", "-f", "null", "-"])
    silences = []
    start = None
    for m in re.finditer(r"silence_(start|end): ([\d.]+)(?: \| silence_duration: ([\d.]+))?", err):
        if m.group(1) == "start":
            start = float(m.group(2))
        elif start is not None:
            silences.append((start, float(m.group(2))))
            start = None
    if start is not None:
        silences.append((start, dur))
    # loudnorm measurement (first pass values)
    err2 = run(["ffmpeg", "-i", path, "-af",
                "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                "-f", "null", "-"])
    m = re.search(r"\{\s*\"input_i\".*?\}", err2, re.S)
    loud = json.loads(m.group(0)) if m else {}
    problems, warns = [], []
    head = silences[0][1] if silences and silences[0][0] < 0.05 else 0.0
    tail = dur - silences[-1][0] if silences and silences[-1][1] > dur - 0.05 else 0.0
    print(f"{path}: {dur:.2f}s, 頭部靜音 {head:.2f}s, 尾部靜音 {tail:.2f}s")
    if head > 0.20:
        problems.append(f"頭部靜音 {head:.2f}s > 0.20s: 第一幀就要有聲 (開場 pop/旁白字一)")
    if tail > 0.35:
        problems.append(f"尾部靜音 {tail:.2f}s > 0.35s: loop 前死空氣, 砍尾或加 loop bridge cue")
    for s, e in silences:
        if s < 0.05 or e > dur - 0.05:
            continue
        gap = e - s
        if gap > 0.50:
            problems.append(f"中段死空氣 {s:.2f}-{e:.2f}s ({gap:.2f}s): 旁白停頓太長或 cue 缺席")
        elif gap > 0.35:
            warns.append(f"中段空檔 {s:.2f}-{e:.2f}s ({gap:.2f}s): 確認是戲劇停頓不是漏 cue")
    if loud:
        i, tp = float(loud["input_i"]), float(loud["input_tp"])
        print(f"響度 {i:.2f} LUFS, true peak {tp:.2f} dBTP")
        if not pre and not (-15.5 <= i <= -12.5):
            problems.append(f"響度 {i:.1f} LUFS 不在 -14±1.5: compress+loudnorm 後再量")
        if tp > -1.0:
            warns.append(f"true peak {tp:.1f} dBTP > -1.0: 手機喇叭會破音, limiter 壓一下")
    for w in warns:
        print("WARN:", w)
    for p in problems:
        print("FAIL:", p)
    print("PASS" if not problems else f"FAIL x{len(problems)}")
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
