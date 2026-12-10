"""Generate the narration with Gnani.ai TTS (through the project's own cached client) and measure each clip."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))
from app.explain import tts  # noqa: E402

FFPROBE = sys.argv[1]
scenes = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))["scenes"]
out = {}
for s in scenes:
    audio = tts.synthesize(s["text"], "en")
    p = ROOT / "work" / "audio" / f"{s['id']}.mp3"
    p.write_bytes(audio)
    dur = float(subprocess.check_output([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode().strip())
    out[s["id"]] = round(dur, 2)
    print(f"{s['id']:<10} {dur:5.1f}s  {len(s['text'].split())} words")
(ROOT / "work" / "durations.json").write_text(json.dumps(out), encoding="utf-8")
print("total narration:", round(sum(out.values()), 1), "s")
