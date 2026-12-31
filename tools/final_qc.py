#!/usr/bin/env python3
"""成品最後檢查 (2026-12-31 style study): 編碼規格 + 第一幀封面。

為什麼: Shorts 第一幀就是封面/縮圖 (搜尋與頻道頁), 第一幀黑/淡入/糊/
不飽和 = 還沒滑就輸了; 低碼率會 pixelated, 碼率與銳利度要量測不要感覺。
用法: final_qc.py <video.mp4> [--cover cover.png]
檢查: 解析度 720x1280 或 1080x1920、30fps、影片碼率 >=1.2Mbps、
片長 26-45s (WARN)、第一幀亮度/飽和/銳利度、抽樣幀平均飽和。
--cover 另存 180x320 縮圖, 用眼睛確認小尺寸還讀得懂規則大字。
"""
import json, subprocess, sys, tempfile, os
import numpy as np
from PIL import Image

def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
        "-show_format", "-of", "json", path], text=True)
    return json.loads(out)

def frame_at(path, t, tmp):
    out = os.path.join(tmp, f"f{t}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", path,
                    "-frames:v", "1", out], check=True)
    return np.asarray(Image.open(out).convert("RGB"), dtype=float)

def stats(img):
    mx, mn = img.max(2), img.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0).mean()
    gray = img.mean(2)
    lap = -4*gray[1:-1,1:-1] + gray[:-2,1:-1] + gray[2:,1:-1] + gray[1:-1,:-2] + gray[1:-1,2:]
    return gray.mean(), sat, lap.var()

def main():
    path = sys.argv[1]
    cover = sys.argv[sys.argv.index("--cover")+1] if "--cover" in sys.argv else None
    info = probe(path)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    fps = eval(v["r_frame_rate"])
    vbr = int(v.get("bit_rate", 0)) / 1e6
    problems, warns = [], []
    print(f"{v['width']}x{v['height']} {fps:.0f}fps {v['codec_name']} "
          f"video {vbr:.2f}Mbps dur {dur:.1f}s size {int(info['format']['size'])/1e6:.1f}MB")
    if (v["width"], v["height"]) not in [(720,1280),(1080,1920)]:
        problems.append(f"解析度 {v['width']}x{v['height']} 不是 720x1280/1080x1920")
    if abs(fps - 30) > 0.5:
        problems.append(f"fps {fps:.1f} 不是 30")
    if vbr < 1.2:
        problems.append(f"影片碼率 {vbr:.2f}Mbps < 1.2 (pixelated 主因, CRF18-20 重編)")
    if not (26 <= dur <= 45):
        warns.append(f"片長 {dur:.1f}s 不在 26-45s 標準區間")
    with tempfile.TemporaryDirectory() as tmp:
        first = frame_at(path, 0.0, tmp)
        b, s, sharp = stats(first)
        print(f"第一幀: 亮度 {b:.0f}/255 飽和 {s:.3f} 銳利度(laplacian var) {sharp:.0f}")
        if b < 25:
            problems.append("第一幀太暗/黑幀開場 (封面就是它, 不能 fade-in)")
        if s < 0.25:
            problems.append(f"第一幀飽和 {s:.3f} 太低 (高飽和標準:, 參考片牆面都是飽和色塊)")
        if sharp < 60:
            problems.append(f"第一幀銳利度 {sharp:.0f} 太低 (糊/低碼率/貼圖過濾錯)")
        sats = []
        for t in [dur*0.25, dur*0.5, dur*0.75]:
            _, ss, _ = stats(frame_at(path, t, tmp))
            sats.append(ss)
        print(f"抽樣幀飽和: {' '.join(f'{x:.3f}' for x in sats)}")
        if np.mean(sats) < 0.20:
            problems.append(f"全片平均飽和 {np.mean(sats):.3f} 太低, 顏色太淡")
        if cover:
            Image.fromarray(first.astype('uint8')).resize((180,320)).save(cover)
            print(f"封面縮圖已存 {cover} (180x320, 眼睛確認小尺寸讀得懂)")
    for w in warns: print("WARN:", w)
    for p in problems: print("FAIL:", p)
    print(f"RESULT: {'PASS' if not problems else str(len(problems)) + ' problem(s)'}")
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
