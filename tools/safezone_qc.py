#!/usr/bin/env python3
"""YouTube Shorts 手機安全區 QC (2026-12-28 style study).
Shorts UI 蓋在影片上: 頂部狀態/搜尋 ~12%, 底部頻道列+標題+音訊 ~24%,
右側按鈕欄 x>85% 且 y>50%, 左緣 ~4.4%. 文字/徽章/標題必須躲開,
字幕中心 <=70% 高度 (參考片 75-79% 在 Shorts 會被蓋).
用法: safezone_qc.py layout.json [--draw still.png out.png]
layout: {"canvas":[720,1280],"boxes":[{"name":"caption","x":..,"y":..,"w":..,"h":..}]}
x,y = 左上角. exit 1 = 有框進危險區.
"""
import json, sys
def check(layout):
    W,H = layout.get("canvas",[720,1280]); sx,sy = W/720, H/1280
    fails=[]
    for b in layout["boxes"]:
        x,y,w,h = b["x"]/sx, b["y"]/sy, b["w"]/sx, b["h"]/sy
        n=b["name"]
        if y < 154: fails.append(f"{n}: top {y:.0f} < 154 (頂部 UI 12%)")
        if y+h > 973: fails.append(f"{n}: bottom {y+h:.0f} > 973 (底部頻道/標題 24%)")
        if x < 32: fails.append(f"{n}: left {x:.0f} < 32")
        if x+w > 612 and y+h > 640: fails.append(f"{n}: right {x+w:.0f} > 612 且在下半 (右側按鈕欄)")
        if "caption" in n and y+h/2 > 896: fails.append(f"{n}: centre {y+h/2:.0f} > 896 (字幕中心須 <=70%)")
    return fails
def draw(still,out):
    from PIL import Image, ImageDraw
    im=Image.open(still).convert("RGB"); W,H=im.size; d=ImageDraw.Draw(im,"RGBA")
    for (x0,y0,x1,y1) in [(0,0,W,H*0.12),(0,H*0.76,W,H),(W*0.85,H*0.5,W,H),(0,0,W*0.044,H)]:
        d.rectangle([x0,y0,x1,y1],fill=(255,0,0,90),outline=(255,0,0),width=3)
    d.line([0,H*0.70,W,H*0.70],fill=(255,255,0),width=3)
    im.save(out); print("drew",out)
if __name__=="__main__":
    layout=json.load(open(sys.argv[1])); fails=check(layout)
    for f in fails: print("FAIL",f)
    print("PASS safezone" if not fails else f"{len(fails)} safezone fails")
    if "--draw" in sys.argv:
        i=sys.argv.index("--draw"); draw(sys.argv[i+1],sys.argv[i+2])
    sys.exit(1 if fails else 0)
