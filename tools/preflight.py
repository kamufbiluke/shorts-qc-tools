#!/usr/bin/env python3
"""In This Town 渲染前 preflight (2026-12-29 style study)。

研究依據: 快速渲染管線 (Remotion server/bulk 做法) 都在 bundle 前先
preflight 驗證資產與 composition,缺資產要在 1 秒內失敗,不要 bundle+
開瀏覽器 (~30s 啟動成本,2026-12-27 實測) 之後才黑畫面/delayRender 超時。
檢查 claude-way 專案: public/timeline.json 可解析、shots/captions 齊、
public/mix.wav 存在且非空、cast/faces/scenery 資產目錄非空、
src 三檔存在。印出 src+timeline 內容 hash,同一 hash 的 bundle/still
可重用 (content-hash 快取的前提)。
用法: preflight.py <projectDir>
"""
import hashlib, json, os, sys

def main(proj):
    problems, notes = [], []
    pub = os.path.join(proj, "public")
    tl_path = os.path.join(pub, "timeline.json")
    tl = None
    if not os.path.isfile(tl_path):
        problems.append("缺 public/timeline.json")
    else:
        try:
            tl = json.load(open(tl_path, encoding="utf-8"))
        except Exception as e:
            problems.append(f"timeline.json 解析失敗: {e}")
    if tl:
        if not tl.get("shots"):
            problems.append("timeline 沒有 shots")
        if not tl.get("captions"):
            problems.append("timeline 沒有 captions")
        if not tl.get("total"):
            problems.append("timeline 缺 total 秒數")
        else:
            notes.append(f"timeline: {tl['total']:.1f}s, {len(tl.get('shots',[]))} 鏡, {len(tl.get('captions',[]))} 組字幕")
    mix = os.path.join(pub, "mix.wav")
    if not os.path.isfile(mix) or os.path.getsize(mix) == 0:
        problems.append("缺 public/mix.wav 或檔案是空的 (旁白還沒混音?)")
    for d in ("cast", "faces", "scenery"):
        p = os.path.join(pub, d)
        n = sum(len(f) for _, _, f in os.walk(p)) if os.path.isdir(p) else 0
        if n == 0:
            problems.append(f"public/{d}/ 沒有資產 (角色與景物資產還沒準備)")
        else:
            notes.append(f"public/{d}/: {n} 個檔案")
    h = hashlib.sha256()
    for rel in ("src/Blink.jsx", "src/engine.js", "src/shots.js", "public/timeline.json"):
        p = os.path.join(proj, rel)
        if not os.path.isfile(p):
            problems.append(f"缺 {rel}")
        else:
            h.update(open(p, "rb").read())
    notes.append(f"content-hash {h.hexdigest()[:12]} (hash 沒變 = bundle/still 可重用,不要重 bundle)")
    # 2026-12-31 實測: Chrome Headless Shell (102MB) 快取在專案自己的
    # node_modules/.remotion/, 新專案沒有就重下載約 80s。新專案先把
    # 舊專案的 .remotion symlink 過來, 不要每次付下載時間。
    browser_cache = os.path.join(proj, "node_modules/.remotion/chrome-headless-shell")
    if os.path.isdir(browser_cache):
        notes.append("Chrome headless shell 快取存在, 不用重下載")
    else:
        notes.append("WARN: 沒有 Chrome headless shell 快取, 首次渲染會重下載 102MB 約 80s; "
                     "先 symlink 舊專案 node_modules/.remotion 過來")
    for n in notes:
        print("NOTE:", n)
    for p in problems:
        print("FAIL:", p)
    print(f"RESULT: {'PASS' if not problems else str(len(problems)) + ' problem(s)'}")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
