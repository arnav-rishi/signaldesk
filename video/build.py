"""Assemble the demo: hook cards + screen scenes + end card, xfade transitions, chapter labels, callouts, burned-in captions,
Gnani narration and the Gnani Hindi voice clip, mixed and encoded to docs/demo/signaldesk-demo.mp4.
Usage: python build.py <ffmpeg.exe> <ffprobe.exe>"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W = ROOT / "work"
FF, FP = sys.argv[1], sys.argv[2]
T = 0.5            # transition length (s)
FPS = 30
DELTA = 0.15       # video starts slightly before the recorder's clock
SCENES = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))["scenes"]
TEXT = {s["id"]: s["text"] for s in SCENES}
CHAPTER = {s["id"]: s["chapter"] for s in SCENES}
D = json.loads((W / "durations.json").read_text())
M = json.loads((W / "marks.json").read_text())


def run(*a):
    r = subprocess.run([str(x) for x in a], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode:
        print(r.stderr.decode(errors="replace")[-1800:])
        raise SystemExit(f"ffmpeg failed ({r.returncode})")


def dur(p: Path) -> float:
    return float(subprocess.check_output([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode().strip())


VF = f"scale=1920:1080:flags=lanczos,fps={FPS},format=yuv420p,setsar=1"
seg = W / "seg"; seg.mkdir(exist_ok=True)
plan = []  # (name, file, length)


def card(name: str, png: str, length: float):
    """Title cards are perfectly STILL (no push-in: zoompan rounds to whole pixels and visibly shakes). Motion comes from the
    transitions between segments instead."""
    out = seg / f"{name}.mp4"
    run(FF, "-y", "-loop", "1", "-i", f"cards/{png}.png", "-vf", f"scale=1920:1080:flags=lanczos,format=yuv420p,setsar=1",
        "-t", f"{length:.3f}", "-r", FPS, "-c:v", "libx264", "-crf", "14", "-preset", "fast", f"seg/{name}.mp4")
    plan.append((name, out, dur(out)))


def screen(name: str):
    s = M["scenes"][name]
    src = "raw/screen.webm"
    if name == "guide" and (W / "rawg" / "guide.webm").exists():  # dedicated recording of the Sigi scene
        g = json.loads((W / "marks_guide.json").read_text())
        s = {"start": g["start"], "end": g["end"]}
        src = "rawg/guide.webm"
        M["callouts"] = [c for c in M["callouts"] if c["scene"] != "guide"] + [{**c, "t": c["t"] - g["start"]} for c in g["callouts"]]
    a, b = s["start"] + DELTA, s["end"] + DELTA
    out = seg / f"{name}.mp4"
    run(FF, "-y", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src, "-vf", VF, "-an",
        "-r", FPS, "-c:v", "libx264", "-crf", "14", "-preset", "fast", f"seg/{name}.mp4")
    plan.append((name, out, dur(out)))


# ---- segments
HOOK = D["hook"] + 0.8
a = 3.4
card("hook1", "hook1", a)
card("hook2", "hook2", HOOK - a + T)
for name in ["desk", "poison", "fake", "real", "debate", "portfolio", "hindi", "guide"]:
    screen(name)
card("end", "end", D["end"] + 1.0)

# ---- timeline (final start time of every segment)
starts, t = {}, 0.0
for i, (name, _, L) in enumerate(plan):
    starts[name] = t
    t += L - (T if i < len(plan) - 1 else 0)
TOTAL = t
print(f"final length {TOTAL:.1f}s")
TRANS = ["fadeblack", "circleopen", "smoothleft", "wipeleft", "smoothleft", "smoothup", "wipeup", "dissolve", "smoothleft", "zoomin"]

# ---- video chain with xfade
inputs, chain, last, acc = [], [], "[0:v]", plan[0][2]
for i, (_, f, _) in enumerate(plan):
    inputs += ["-i", str(f)]
for k in range(1, len(plan)):
    off = acc - T
    out = f"[v{k}]"
    chain.append(f"{last}[{k}:v]xfade=transition={TRANS[(k - 1) % len(TRANS)]}:duration={T}:offset={off:.3f}{out}")
    last, acc = out, acc + plan[k][2] - T
(W / "chain.txt").write_text(";".join(chain), encoding="utf-8")
run(FF, "-y", *inputs, "-/filter_complex", "chain.txt", "-map", last, "-r", FPS, "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "joined.mp4")


# ---- captions (ASS): chapter labels, callouts, narration subtitles
def ts(x: float) -> str:
    x = max(x, 0)
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def chunks(text: str, maxw: int = 10):
    out = []
    for sent in re.findall(r"[^.!?:]+[.!?:]?", text):
        words = sent.split()
        i = 0
        while i < len(words):
            n = min(maxw, len(words) - i)
            if 0 < len(words) - i - n < 3:  # avoid a 1-2 word orphan chunk
                n = len(words) - i
            out.append(" ".join(words[i : i + n])); i += n
    return [c for c in out if c.strip()]


narr_start = {"hook": 0.4, **{n: starts[n] + 0.45 for n in D if n not in ("hook", "end")}, "end": starts["end"] + 0.5}
ev = []
for sid, text in TEXT.items():
    cs = chunks(text)
    total = sum(len(c) for c in cs)
    t0, acc2 = narr_start[sid], 0
    for c in cs:
        a2 = t0 + D[sid] * acc2 / total
        acc2 += len(c)
        b2 = t0 + D[sid] * acc2 / total
        ev.append(("Cap", a2, b2 + 0.05, c.replace("R B I", "RBI").replace("Gnani A I", "Gnani.ai").replace("Tier one", "Tier 1")))
for sid, label in CHAPTER.items():
    if label and sid in starts:
        ev.append(("Chap", starts[sid] + 0.7, starts[sid] + 3.9, label))
for c in M["callouts"]:
    st = starts[c["scene"]] + c["t"]
    ev.append(("Call", st, st + c["dur"], c["text"]))
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,Segoe UI Semibold,44,&H00FFFFFF,&H000000FF,&HB0000000,&HB0000000,0,0,0,0,100,100,0,0,3,14,0,2,160,160,64,1
Style: Chap,Segoe UI Semibold,30,&H0099D334,&H000000FF,&HD0000000,&HD0000000,0,0,0,0,100,100,3,0,3,12,0,3,60,60,200,1
Style: Call,Segoe UI Semibold,38,&H00FFFFFF,&H000000FF,&HE0996B1F,&HE0996B1F,0,0,0,0,100,100,0,0,3,14,0,1,60,60,190,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
lines = [f"Dialogue: 0,{ts(a)},{ts(b)},{st},,0,0,0,,{{\\fad(220,220)}}{txt}" for st, a, b, txt in ev if st != "Cap"]  # no burned-in subtitles
(W / "captions.ass").write_text(HEAD + "\n".join(lines) + "\n", encoding="utf-8")

# ---- SRT next to the video (accessibility, and for platforms that take a caption file)
def srt_ts(x: float) -> str:
    x = max(x, 0)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x % 1 * 1000):03d}"


caps = sorted((e for e in ev if e[0] == "Cap"), key=lambda e: e[1])
(ROOT.parent / "docs" / "demo").mkdir(parents=True, exist_ok=True)
(ROOT.parent / "docs" / "demo" / "signaldesk-demo.srt").write_text(
    "\n".join(f"{i}\n{srt_ts(a)} --> {srt_ts(b)}\n{txt}\n" for i, (_, a, b, txt) in enumerate(caps, 1)), encoding="utf-8")

# ---- audio: narration + Hindi voice clip, positioned on the final timeline
tracks = []  # (file, delay_s, extra filter)
for sid in D:
    tracks.append((W / "audio" / f"{sid}.mp3", narr_start[sid], ""))
hs = M["scenes"]["hindi"]
play = starts["hindi"] + (M["hindiPlay"] - hs["start"]) - 0.1
tracks.append((W / "audio" / "hindi_voice.mp3", play, "atrim=0:9.4,afade=t=out:st=8.2:d=1.2,volume=1.15"))
ain, af = [], []
for i, (f, d, extra) in enumerate(tracks):
    ain += ["-i", str(f)]
    af.append(f"[{i + 1}:a]{extra + ',' if extra else ''}aresample=44100,adelay={int(d * 1000)}|{int(d * 1000)}[a{i}]")
mix = "".join(f"[a{i}]" for i in range(len(tracks)))
af.append(f"{mix}amix=inputs={len(tracks)}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000,aformat=channel_layouts=stereo,afade=t=in:st=0:d=0.4,afade=t=out:st={TOTAL - 1.2:.2f}:d=1.2[aout]")
(W / "audio.txt").write_text(";".join(af), encoding="utf-8")

# ---- final: burn captions, mux audio, encode
out = ROOT.parent / "docs" / "demo" / "signaldesk-demo.mp4"
out.parent.mkdir(parents=True, exist_ok=True)
run(FF, "-y", "-i", "joined.mp4", *ain, "-/filter_complex", "audio.txt", "-vf", "ass=captions.ass", "-map", "0:v", "-map", "[aout]",
    "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-r", FPS, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-t", f"{TOTAL:.3f}", str(out))
print("wrote", out, f"{out.stat().st_size / 1e6:.1f} MB", f"{dur(out):.1f}s")
