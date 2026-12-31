# Shorts QC Tools

Quality-check tools for short vertical videos (YouTube Shorts / Reels style),
built while producing a daily animated Shorts series. Instead of eyeballing
every render, these scripts measure the things viewers actually notice:
pacing, captions, sound, motion smoothness, safe zones, and first-frame
packaging.

## Tools

| Tool | What it checks |
|---|---|
| `tools/plan_check.py` | Pre-production plan: rule sentence timing, beat placement (exception / twist), visible-cost shots, callback order, loop ending, SFX cue map, title/first-frame/first-line packaging alignment, enforcement ladder |
| `tools/preflight.py` | Assets and inputs exist before rendering starts |
| `tools/frame_sheet.py` | Midpoint contact sheet of every shot for a fast visual pass |
| `tools/motion_qc.py` | Dead freezes, black frames, stiff shots, in-shot jumps |
| `tools/loop_qc.py` | First/last frame seam, head/tail silence, loudness jump for auto-replay |
| `tools/safezone_qc.py` | Captions/title/badges vs. the Shorts mobile UI overlay |
| `tools/caption_qc.py` | First caption timing, reading speed, coverage |
| `tools/audio_qc.py` | Dead air gaps and loudness around -14 LUFS |
| `tools/final_qc.py` | Resolution, fps, bitrate, first-frame brightness/saturation/sharpness, cover thumbnail |

## Quick start

```sh
python3 tools/plan_check.py examples/example-plan.json
```

The example plan passes. Break a rule on purpose (move the twist earlier,
remove the SFX cues) and the checker tells you exactly what to fix.

Most tools need only Python 3. The video-measuring ones shell out to
`ffmpeg`/`ffprobe`.

## Why

Short-form retention is decided in the first seconds and lost in small
places: a caption under the UI, a silent gap, a first frame that does not
match the title. These checks turn those lessons into gates that run in
seconds, before and after every render.

## License

MIT
