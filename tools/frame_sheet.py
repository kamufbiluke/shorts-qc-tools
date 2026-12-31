#!/usr/bin/env python3
"""每鏡中點幀檢查表 + 控制幀 (2026-12-25 style study).

用法: frame_sheet.py VIDEO.mp4 SHOTS.json OUT.jpg [--control]
SHOTS.json: [{"end": 3.94}, ...] 或 {"ends": [3.94, ...]} (每鏡結束秒數)
預設抽每鏡中點一幀拼成檢查表 (bloxdevguides Claude skill 的 midpoint
frame sheet); --control 改抽每鏡 10%/50%/90% 三幀 (Blender control
frames 做法), 全渲前先用 still 抓比例/表情/景物錯誤。
檢查表要逐格看: 臉有沒有被擋、頭上有沒有長東西、文字有沒有鏡像、
手有沒有接好、主角有沒有太小、門/櫃子有沒有比角色高、單一表情。
"""
import json, subprocess, sys, tempfile, os
from PIL import Image, ImageDraw

def main():
    video, shots_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
    control = "--control" in sys.argv
    data = json.load(open(shots_path, encoding="utf-8"))
    ends = data["ends"] if isinstance(data, dict) else [s["end"] for s in data]
    starts = [0.0] + ends[:-1]
    times = []
    for i, (a, b) in enumerate(zip(starts, ends), 1):
        if control:
            times += [(i, a + (b - a) * f) for f in (0.1, 0.5, 0.9)]
        else:
            times.append((i, (a + b) / 2))
    thumbs = []
    with tempfile.TemporaryDirectory() as td:
        for n, (shot, t) in enumerate(times):
            p = os.path.join(td, f"{n:03d}.jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", video,
                            "-frames:v", "1", "-vf", "scale=180:320", p], check=True)
            im = Image.open(p).convert("RGB")
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 74, 20], fill=(0, 0, 0))
            d.text((4, 4), f"S{shot} {t:.1f}s", fill=(255, 255, 0))
            thumbs.append(im)
    cols = 6 if control else 5
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 180, rows * 320), (20, 20, 20))
    for n, im in enumerate(thumbs):
        sheet.paste(im, ((n % cols) * 180, (n // cols) * 320))
    sheet.save(out, quality=88)
    print(f"{len(thumbs)} frames from {len(ends)} shots -> {out}")

if __name__ == "__main__":
    main()
