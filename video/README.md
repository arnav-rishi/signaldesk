# How the demo video is made

Everything is scripted so it can be regenerated against the live stack:

1. `scenes.json` holds the narration (one block per scene) and chapter labels.
2. `narrate.py` generates the narration with Gnani.ai TTS (through the app's own cached client) and measures each clip.
3. `record.mjs` drives the real app with Playwright (glowing cursor, click ripples), cues each scene to its narration, and logs
   timestamps for callouts. It records the live pipeline, not mock data.
4. `cards.mjs` renders the hook and end cards with the app's fonts.
5. `build.py` cuts the scenes, adds transitions (including a zoom-in into the end card), chapter labels and callouts (no burned-in subtitles; an `.srt` sidecar is written separately), mixes the
   narration with the Gnani Hindi voice clip, normalises loudness (-16 LUFS) and writes `docs/demo/signaldesk-demo.mp4` plus an `.srt`.

Needs ffmpeg 7+ (the full build) and a running local stack. `work/` holds intermediates and is git-ignored.
