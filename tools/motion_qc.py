#!/usr/bin/env python3
"""連續幀動作 QC (2026-12-26 style study).

標準:「重點是不會僵硬,幾乎沒有 Lag 或是出錯」。單幀檢查表看不出
死凍/跳幀,所以這支直接量連續幀:把影片縮成小灰階逐幀算差異。
- 死凍 (frozen): 連續 >=0.4s 畫面幾乎不動 = moving hold 失效/渲染卡住
- 跳幀/瞬移 (pop): 鏡頭內單幀差異暴增 (不是切鏡) = 穿模/瞬移/表情疊加類錯誤
- 黑幀: 平均亮度接近 0
- 動作量: 每鏡平均幀差,太低的鏡頭就是僵硬鏡
用法: motion_qc.py VIDEO.mp4 [--shots shots.json] [--fps 30]
shots.json 同 frame_sheet: [{"end": 秒},...] 或 {"ends":[...]};沒給就用
差異尖峰自動偵測切鏡。切鏡幀不算 pop。
"""
import json, subprocess, sys
import numpy as np

W, H = 90, 160

def load_frames(video, fps):
    cmd = ["ffmpeg", "-v", "error", "-i", video,
           "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo",
           "-pix_fmt", "gray", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H)
    return np.frombuffer(raw[:n * W * H], dtype=np.uint8).reshape(n, H, W)

def main():
    video = sys.argv[1]
    fps = 30
    shots_path = None
    args = sys.argv[2:]
    for i, a in enumerate(args):
        if a == "--fps":
            fps = int(args[i + 1])
        if a == "--shots":
            shots_path = args[i + 1]
    frames = load_frames(video, fps).astype(np.int16)
    n = len(frames)
    diff = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))  # n-1
    bright = frames.mean(axis=(1, 2))
    # 切鏡: 給了 shots 用邊界,沒給用差異 > 25 自動偵測
    cut_frames = set()
    ends = []
    if shots_path:
        data = json.load(open(shots_path, encoding="utf-8"))
        ends = data["ends"] if isinstance(data, dict) else [s["end"] for s in data]
        cut_frames = {round(e * fps) - 1 for e in ends[:-1]}
    else:
        cut_frames = set(np.where(diff > 25)[0].tolist())
    problems = []
    # 黑幀
    black = np.where(bright < 4)[0]
    if len(black):
        problems.append(f"黑幀 {len(black)} 幀,首幀在 {black[0]/fps:.2f}s")
    # 死凍: diff < 0.15 連續 >= 0.4s (字幕 pop/眨眼都會讓 diff 明顯 > 此值)
    frozen, run = [], 0
    for i, d in enumerate(diff):
        if d < 0.15 and i not in cut_frames:
            run += 1
            if run == int(0.4 * fps):
                frozen.append(i - run + 1)
        else:
            run = 0
    for f in frozen:
        problems.append(f"死凍 >=0.4s 從 {f/fps:.2f}s 開始 (moving hold 失效?)")
    # 鏡頭內 pop: diff 超過同鏡中位數 6 倍且絕對值 > 8,排除切鏡與其後一幀
    pops = []
    starts = [0] + sorted(c + 1 for c in cut_frames)
    ends_b = sorted(cut_frames) + [n - 1]  # seg 不含切鏡那一幀差異
    shot_motion = []
    for si, (a, b) in enumerate(zip(starts, ends_b)):
        seg = diff[a:b]
        if len(seg) < 5:
            continue
        med = np.median(seg)
        shot_motion.append((si + 1, a / fps, b / fps, float(seg.mean())))
        for j, d in enumerate(seg):
            # 門檻校準 2026-12-26: 字幕 pop/punch-in 實測 8-18,切鏡 >25;
            # 20-25 之間才值得逐幀看 (可能是瞬移,也可能是大表情切換)
            if d > max(20.0, med * 4) and j > 1:
                pops.append((a + j) / fps)
    warns = [f"鏡頭內大跳變在 {t:.2f}s,逐幀確認是 punch/表情還是瞬移" for t in pops[:10]]
    # 僵硬鏡: 平均幀差 < 0.35 的鏡頭 (有 moving hold 的鏡頭實測明顯更高)
    stiff = [s for s in shot_motion if s[3] < 0.35 and s[2] - s[1] > 0.8]
    for si, a, b, m in stiff:
        problems.append(f"第 {si} 鏡 ({a:.1f}-{b:.1f}s) 動作量 {m:.2f} 太低,疑似僵硬")
    print(f"{video}: {n} 幀 @ {fps}fps = {n/fps:.1f}s, 切鏡 {len(cut_frames)} 處")
    print(f"平均幀差 {diff.mean():.2f}, 中位 {np.median(diff):.2f}, "
          f"死凍段 {len(frozen)}, 跳幀疑似 {len(pops)}, 僵硬鏡 {len(stiff)}")
    if shot_motion:
        print("每鏡動作量:", " ".join(f"S{si}:{m:.2f}" for si, _, _, m in shot_motion))
    for p in problems:
        print("FAIL:", p)
    for w in warns:
        print("WARN:", w)
    print(f"RESULT: {'PASS' if not problems else str(len(problems)) + ' problem(s)'}")
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
