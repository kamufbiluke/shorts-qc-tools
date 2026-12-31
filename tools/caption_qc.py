#!/usr/bin/env python3
"""In This Town 字幕 QC (2026-12-29 style study): 靜音優先檢查。

研究依據: Shorts 大量靜音觀看,字幕是主要視覺拉力;逐字/逐組跟讀
(word-by-word highlight) 比整句靜態字幕留得住人;第一幀就要有字幕;
閱讀速度有上限,太快跟不上;名字/數字最容易錯,要逐組校對。
輸入 timeline.json (captions: [{text,start,end,keyword}])。
檢查: 第一組 <=0.15s 出現 (靜音滑到的人第一幀就懂)、每組 2-6 字、
每組 >=0.4s、閱讀速度 <=7.5 字/秒、組間空檔 <=0.5s (靜音死空氣)、
不重疊、覆蓋率 >=85%、keyword 假高亮風險 (keyword 是整句的,
若某組只有 keyword 的單字出現但整詞不在,舊渲染會把不相干的字塗黃;
2026-12-29 Blink.jsx 已改成只塗整詞出現的位置,這裡仍列出提醒校對)。
用法: caption_qc.py timeline.json
"""
import json, sys, statistics

def check(tl):
    caps = tl.get("captions", [])
    total = tl.get("total", 0)
    problems, notes = [], []
    if not caps:
        return ["timeline 沒有 captions"], notes
    if caps[0]["start"] > 0.15:
        problems.append(f"第一組字幕 {caps[0]['start']:.2f}s 才出現,靜音觀眾第一幀看不懂 (要 <=0.15s)")
    durs = [c["end"] - c["start"] for c in caps]
    cps = [len(c["text"]) / d if d > 0 else 99 for c, d in zip(caps, durs)]
    for i, c in enumerate(caps):
        if not (2 <= len(c["text"]) <= 6):
            problems.append(f"第 {i+1} 組 {len(c['text'])} 字「{c['text']}」,建議 2-6 字一組")
        if durs[i] < 0.4:
            problems.append(f"第 {i+1} 組「{c['text']}」只顯示 {durs[i]:.2f}s,來不及讀 (>=0.4s)")
        if cps[i] > 7.5:
            problems.append(f"第 {i+1} 組「{c['text']}」閱讀速度 {cps[i]:.1f} 字/秒太快 (上限約 7.5)")
        if i and c["start"] < caps[i-1]["end"]:
            problems.append(f"第 {i+1} 組跟上一組時間重疊")
        if i and c["start"] - caps[i-1]["end"] > 0.5:
            problems.append(f"第 {i}→{i+1} 組之間 {c['start']-caps[i-1]['end']:.2f}s 沒字幕,靜音觀眾死空氣 (<=0.5s)")
    if total:
        cov = sum(durs) / total
        notes.append(f"字幕覆蓋率 {cov:.0%},共 {len(caps)} 組,中位 {statistics.median(durs):.2f}s/組,中位閱讀 {statistics.median(cps):.1f} 字/秒")
        if cov < 0.85:
            problems.append(f"字幕覆蓋率只有 {cov:.0%},靜音觀眾有 {1-cov:.0%} 時間沒字可跟 (>=85%)")
    # keyword 校對: 整詞在組內才塗黃;只有單字撞到 = 假高亮風險/校對提醒
    kw_in = sum(1 for c in caps if c.get("keyword") and c["keyword"] in c["text"])
    false_risk = [c["text"] for c in caps if c.get("keyword") and c["keyword"] not in c["text"]
                  and any(ch in c["text"] for ch in c["keyword"])]
    notes.append(f"keyword 整詞出現在 {kw_in}/{len(caps)} 組 (其餘組不塗黃,靠逐字追蹤拉力)")
    if false_risk:
        notes.append(f"keyword 單字撞字 {len(false_risk)} 組 {false_risk[:5]}…:渲染只能塗整詞位置,不可逐字比對塗黃")
    return problems, notes

if __name__ == "__main__":
    tl = json.load(open(sys.argv[1], encoding="utf-8"))
    problems, notes = check(tl)
    for n in notes:
        print("NOTE:", n)
    for p in problems:
        print("FAIL:", p)
    print(f"RESULT: {'PASS' if not problems else str(len(problems)) + ' problem(s)'}")
    sys.exit(1 if problems else 0)
