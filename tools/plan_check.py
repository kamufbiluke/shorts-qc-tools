#!/usr/bin/env python3
"""In This Town 製作前檢查器 (2026-12-25 style study).

輸入 plan JSON:
{
  "title": "...",
  "target_seconds": 40,
  "lines": [{"role":"narrator","text":"在這個小鎮…","tag":"calm","gap":0.1,
             "beat":"rule|scale|rollcall|exception|turn|complication|twist|final",
             "keyword":"石頭"}],
  "shots": [{"setting":"室內 走廊","action":"主角走路","face":"surprised",
             "camera":"track","sfx":"ding","seconds":2.0}]
}
節奏基準: ytpuller 20 支熱門片實測 (第一句中位 3.2s 結束、例外中位 17%、
轉折中位 26%、twist 中位 66%) 縮放到我們 30-45s 格式;
bloxdevguides Claude skill 公開流程 (每鏡命名 setting、一鏡一動作、
SFX 放在說完的字之後、-14 LUFS)。
中文旁白速度以每秒約 5.2 字估 (字幕每 ~1s 一組 3-5 字)。
2026-12-26 新增 premise 門檻 (最近一週高互動片共通點,只學方法):
規則要是「看得見的配額/代價」+ 日常觸發 + 5 秒內出現衝突/代價畫面,
不是抽象設定。plan 需含:
  "premise": {"trigger":"日常動作或時間點","meter":"畫面上會變的數字/道具",
              "conflict":"誰跟誰因為規則起衝突"}
shots 可加 "cost":"這一鏡看得見的代價" 與 lines 可加 "who":"角色名"
(callback 同順序檢查)。
"""
import json, sys

CHARS_PER_SEC = 5.2  # 快節奏中文旁白估計; 配音後用真實音檔長度校準

def check(plan):
    problems, notes = [], []
    lines = plan.get("lines", [])
    shots = plan.get("shots", [])
    target = plan.get("target_seconds", 40)
    if not (30 <= target <= 45):
        problems.append(f"目標片長 {target}s 不在 30-45s (Claude 參考片 26s; 長片手機小檔必然糊)")
    # timeline from text length + gaps (real audio lengths replace this after TTS)
    t, timeline = 0.0, []
    for ln in lines:
        dur = max(0.6, len(ln["text"]) / CHARS_PER_SEC)
        timeline.append((ln.get("beat", "?"), t, t + dur, ln["text"]))
        t += dur + ln.get("gap", 0.08)
    total = t
    notes.append(f"估計旁白總長 {total:.1f}s / 目標 {target}s")
    if total > target * 1.15:
        problems.append(f"旁白估計 {total:.1f}s 超過目標 {target}s 的 15%, 先砍字再配音")
    beats = {}
    for beat, t0, t1, text in timeline:
        beats.setdefault(beat, (t0, t1, text))
    if "rule" in beats:
        end = beats["rule"][1]
        if end > 3.6:
            problems.append(f"規則句 {end:.1f}s 才講完 (熱門片中位 3.2s, 上限約 3.6s), 砍字或加快")
        if not beats["rule"][2].startswith("在這個小鎮"):
            notes.append("規則句不是「在這個小鎮」開頭 (20 支熱門片 17 支是)")
    else:
        problems.append("缺 beat=rule 的第一句")
    for beat, lo, hi, label in [("exception", 0.08, 0.30, "主角例外"),
                                ("turn", 0.20, 0.55, "轉折"),
                                ("twist", 0.55, 0.85, "twist")]:
        if beat in beats and total > 0:
            frac = beats[beat][0] / total
            if not (lo <= frac <= hi):
                problems.append(f"{label} 在 {frac:.0%} 處, 建議 {lo:.0%}-{hi:.0%}")
        elif beat != "turn":
            problems.append(f"缺 beat={beat} ({label})")
    if "final" in beats:
        txt = beats["final"][2]
        if len(txt) > 12:
            problems.append(f"最後一句 {len(txt)} 字太長, 建議 <=12 字 deadpan 收尾, 之後不加道德/CTA")
    else:
        notes.append("沒有標 beat=final; 確認最後一句是短收尾且後面沒東西")
    for ln in lines:
        if len(ln["text"]) > 22:
            problems.append(f"一句太長 ({len(ln['text'])} 字): {ln['text'][:18]}… 拆成兩句")
    # shots
    if shots:
        stotal = sum(s.get("seconds", 2.0) for s in shots)
        notes.append(f"{len(shots)} 鏡, 分鏡總長 {stotal:.1f}s, 平均 {stotal/len(shots):.1f}s/鏡")
        if total > 0 and abs(stotal - total) / total > 0.2:
            problems.append(f"分鏡總長 {stotal:.1f}s 跟旁白估計 {total:.1f}s 差超過 20%, 鏡頭會跟不上聲音")
        for i, s in enumerate(shots, 1):
            if not s.get("setting"):
                problems.append(f"第 {i} 鏡沒命名 setting (沒寫場景, 建景會漂移)")
            if not s.get("action"):
                problems.append(f"第 {i} 鏡沒寫 action (一鏡一動作)")
            if not s.get("face"):
                problems.append(f"第 {i} 鏡沒寫 face 表情 (每鏡表情跟劇情換)")
            sec = s.get("seconds", 2.0)
            if sec > 2.6:
                problems.append(f"第 {i} 鏡 {sec}s 太長 (建議 0.5-2.5s, 約 1-2s 切一鏡)")
        cams = [s.get("camera", "") for s in shots]
        for i in range(2, len(cams)):
            if cams[i] and cams[i] == cams[i-1] == cams[i-2]:
                problems.append(f"第 {i-1}-{i+1} 鏡連續同運鏡 {cams[i]}, 換鏡位")
                break
    else:
        problems.append("沒有 shots 分鏡表")
    # --- premise 門檻 (2026-12-26) ---
    prem = plan.get("premise", {})
    if not prem.get("trigger"):
        problems.append("premise 缺 trigger: 規則要由日常動作/時間點觸發 (說話/眨眼/下午三點),不是抽象設定")
    if not prem.get("meter"):
        problems.append("premise 缺 meter: 代價要看得見會變 (頭上數字/徽章/道具增減),每 beat 至少變一次")
    if not prem.get("conflict"):
        problems.append("premise 缺 conflict: 誰跟誰因為規則起衝突?只有設定沒有衝突留不住人")
    # 2026-12-29: 近期高互動片第一幀常有數字對比招牌 (1 NIGHT 0 RULES /
    # 人口 100 從不變), 招牌數字全程不變、最後一鏡才變 = twist 視覺化。
    if not prem.get("sign"):
        notes.append("premise 沒寫 sign: 考慮第一幀數字對比招牌 (配額 vs 0 / 人口數),全程不變、twist 才變")
    # 5 秒內要有看得見的代價畫面 (shots 累計時間內出現 cost)
    if shots:
        acc, first_cost = 0.0, None
        for sh in shots:
            acc += sh.get("seconds", 2.0)
            if sh.get("cost") and first_cost is None:
                first_cost = acc
        if first_cost is None:
            problems.append("沒有任何一鏡標 cost (看得見的代價);規則只用講的,畫面沒演示")
        elif first_cost > 5.5:
            problems.append(f"第一個代價畫面 {first_cost:.1f}s 才出現,建議 5.5s 內 (衝突要早)")
        cost_shots = sum(1 for sh in shots if sh.get("cost"))
        notes.append(f"有 cost 的鏡頭 {cost_shots}/{len(shots)}")
        if cost_shots < max(3, len(shots) // 4):
            problems.append(f"只有 {cost_shots} 鏡有看得見的代價,建議至少 {max(3, len(shots)//4)} 鏡 (roll call 每人一 gag 都要演示代價)")
    # callback 同順序: rollcall 的 who 順序 vs complication 的 who
    roll = [ln["who"] for ln in lines if ln.get("beat") == "rollcall" and ln.get("who")]
    comp = [ln["who"] for ln in lines if ln.get("beat") == "complication" and ln.get("who")]
    if roll and comp:
        expect = [w for w in roll if w in comp]
        if comp != expect:
            problems.append(f"callback 順序 {comp} 跟 roll call {roll} 不一致,同順序回來觀眾才跟得上")
        else:
            notes.append(f"callback 同順序 OK: {comp}")
    # --- 系列身分 + loop 回扣 (2026-12-27) ---
    # 近期高互動片共通點: 固定敘述者身分 (旅人/守時人/具名主角) + 有名字的小鎮,
    # 不是每支都「在這個小鎮」無名開場。固定主角再給一個身分與鎮名。
    if not plan.get("town"):
        problems.append("plan 缺 town: 給小鎮一個名字 (招牌/標題用),系列感來自具名小鎮")
    if not plan.get("narrator_role"):
        problems.append("plan 缺 narrator_role: 主角在這支的身分 (新搬來的/守夜人/記錄員...),開場一句帶出")
    # loop: 最後一鏡回開場場景,或 plan.loop 明說最後一句怎麼接回第一句。
    # 誠實校準: Claude 參考片視覺接縫也是硬切 (loop_qc x40),loop 靠敘事回扣+無死空氣,
    # 不要求首尾幀相同;但要有回扣,不能只是結束。
    loop = plan.get("loop", {})
    if shots and shots[0].get("setting") and shots[-1].get("setting") == shots[0].get("setting"):
        notes.append(f"loop 回扣 OK: 首尾同場景 {shots[0]['setting']}")
    elif loop.get("returns_to"):
        notes.append(f"loop 回扣 OK: {loop['returns_to']}")
    else:
        problems.append("沒有 loop 回扣: 最後一鏡回開場場景,或 plan.loop.returns_to 寫最後一句怎麼接回第一句 (Shorts 自動重播,結尾要接得回開頭)")
    # --- 音效 cue 圖 (2026-12-30) ---
    # 高留存 Shorts 音效設計: 開場 0s pop 停滑、2.5-4s hook 落點一擊、
    # 每 1.8-3.2s 一個微 cue、相鄰 cue 不重複同一音效、最後一鏡 loop
    # bridge (riser 切在最後一幀接回開場 pop, 不要 fade-out)。
    # shots 的 sfx 欄位就是 cue 圖; 沒標 = 靜音鏡頭, 間隔太久會死空氣。
    if shots:
        acc, cues = 0.0, []  # (鏡頭起始秒, sfx, 鏡號)
        for i, sh in enumerate(shots, 1):
            if sh.get("sfx"):
                cues.append((acc, sh["sfx"], i))
            acc += sh.get("seconds", 2.0)
        if not cues:
            problems.append("沒有任何鏡頭標 sfx: 音效 cue 圖是空的 (開場 pop/hook 落點/loop bridge 都要先規劃)")
        else:
            if cues[0][0] > 0.01:
                problems.append(f"第一個 sfx cue 在 {cues[0][0]:.1f}s 才出現, 開場第一鏡就要有 pop 停滑")
            if not any(2.0 <= t <= 4.5 for t, _, _ in cues):
                problems.append("2.0-4.5s 沒有 sfx cue: hook 落點 (規則講完那一擊) 要有音效標記")
            prev_t, prev_name = cues[0][0], cues[0][1]
            for t, name, i in cues[1:]:
                if t - prev_t > 3.4:
                    problems.append(f"sfx cue 空檔 {prev_t:.1f}-{t:.1f}s ({t-prev_t:.1f}s): 每 1.8-3.2s 要有微 cue, 死空氣會滑走")
                if name == prev_name:
                    problems.append(f"第 {i} 鏡 sfx 跟上一個 cue 同音效 ({name}): 相鄰不重複, 換材質 (pop/whoosh/ding/typing 輪替)")
                prev_t, prev_name = t, name
            if not shots[-1].get("sfx"):
                problems.append("最後一鏡沒標 sfx: 結尾要 loop bridge cue (riser 切在最後一幀), 不要 fade-out 死空氣")
            notes.append(f"sfx cue {len(cues)} 個 / {len(shots)} 鏡")
    # --- 包裝對齊 + 執法階梯 (2026-12-31) ---
    # Shorts 第一幀就是封面/縮圖, 標題、第一幀大字、第一句旁白必須是
    # 同一個承諾, 不然點進來/滑到的人覺得被騙, 前 2 秒就滑走。
    # plan 需含 "packaging": {"promise_keyword":"石頭",
    #   "first_frame_text":"說沒事=頭上多石頭"} (<=14 字, 小尺寸讀得懂)
    pkg = plan.get("packaging", {})
    kw = pkg.get("promise_keyword", "")
    title = plan.get("title", "")
    if not kw:
        problems.append("plan 缺 packaging.promise_keyword: 標題/第一幀/第一句要共用一個承諾關鍵字")
    else:
        if kw not in title:
            problems.append(f"標題「{title}」沒有承諾關鍵字「{kw}」")
        if lines and kw not in lines[0]["text"]:
            problems.append(f"第一句旁白沒有承諾關鍵字「{kw}」: 開場要兌現標題")
        fft = pkg.get("first_frame_text", "")
        if not fft:
            problems.append("packaging 缺 first_frame_text: 第一幀大字 (封面) 要先寫好")
        else:
            if kw not in fft:
                problems.append(f"第一幀大字「{fft}」沒有承諾關鍵字「{kw}」")
            if len(fft) > 14:
                problems.append(f"第一幀大字 {len(fft)} 字太長 (<=14, 縮圖小尺寸要讀得懂)")
    if title and len(title) > 30:
        notes.append(f"標題 {len(title)} 字偏長, 搜尋/建議列會被截斷")
    # 近期片規則常寫成「法律 + 執法者 + 懲罰階梯」(違規被罰/三振消失/
    # 市長從沒人見過這類形狀; 只學形狀不抄故事)。有執法者就要有階梯:
    # shots 標 "strike":1/2/3, 至少 2 級遞增, 觀眾才數得下去。
    if prem.get("enforcer"):
        strikes = [s["strike"] for s in shots if s.get("strike")]
        if len(strikes) < 2:
            problems.append(f"premise 有 enforcer「{prem['enforcer']}」但只有 {len(strikes)} 鏡標 strike: 懲罰階梯至少 2 級 (shots 加 strike:1/2/3)")
        elif strikes != sorted(strikes):
            problems.append(f"strike 順序 {strikes} 不是遞增: 懲罰階梯要一級比一級重")
        else:
            notes.append(f"執法階梯 OK: {prem['enforcer']} strike {strikes}")
    else:
        notes.append("premise 沒寫 enforcer: 考慮給規則一個執法者/懲罰階梯 (違規計次), 衝突會自己升級")
    return problems, notes, timeline

if __name__ == "__main__":
    plan = json.load(open(sys.argv[1], encoding="utf-8"))
    problems, notes, timeline = check(plan)
    for beat, t0, t1, text in timeline:
        print(f"{t0:5.1f}-{t1:5.1f}s [{beat}] {text}")
    print("---")
    for n in notes:
        print("NOTE:", n)
    for p in problems:
        print("FAIL:", p)
    print(f"RESULT: {'PASS' if not problems else str(len(problems)) + ' problem(s)'}")
    sys.exit(1 if problems else 0)
