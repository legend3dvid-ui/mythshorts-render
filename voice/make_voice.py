# Makes the voiceover for one video project.  Usage: make_voice.py "<project folder>" [voice letter]
# Reads <project>\script.json and writes everything into <project>\voice\
import os, sys, json, time
import torch, numpy as np, soundfile as sf, librosa, pyloudnorm as pyln
here = os.path.dirname(os.path.abspath(__file__))
proj = os.path.abspath(sys.argv[1]); v = sys.argv[2] if len(sys.argv) > 2 else "B"
out = os.path.join(proj, "voice"); ldir = os.path.join(out, "lines"); os.makedirs(ldir, exist_ok=True)
torch.set_num_threads(os.cpu_count() or 8)
_load = torch.load
torch.load = lambda *a, **k: _load(*a, **{**k, "map_location": "cpu"})
from chatterbox.tts import ChatterboxTTS
print("Loading Chatterbox...", flush=True)
model = ChatterboxTTS.from_pretrained(device="cpu"); sr = model.sr
lines = json.load(open(os.path.join(proj, "script.json"), encoding="utf-8"))
ref = os.path.join(here, "ref_" + v + ".wav")
parts, timing, t = [], [], 0.0
for i, L in enumerate(lines):
    t0 = time.time(); torch.manual_seed(1234 + i)
    wav = model.generate(L["text"], audio_prompt_path=ref, exaggeration=L["ex"], cfg_weight=L["cfg"], temperature=0.8).squeeze().cpu().numpy().astype(np.float32)
    wav, _ = librosa.effects.trim(wav, top_db=40)
    sf.write(os.path.join(ldir, L["id"] + ".wav"), wav, sr)
    d = len(wav) / sr
    timing.append({"id": L["id"], "start": round(t, 3), "end": round(t + d, 3), "text": L["text"]})
    parts += [wav, np.zeros(int(L["gap"] * sr), np.float32)]; t += d + L["gap"]
    print(f"  {L['id']}  {d:4.1f}s  ({time.time()-t0:.0f}s to make)", flush=True)
full = np.concatenate(parts)
meter = pyln.Meter(sr); full = np.clip(pyln.normalize.loudness(full, meter.integrated_loudness(full), -16.0), -0.98, 0.98)
sf.write(os.path.join(out, "vo.wav"), full, sr)
json.dump(timing, open(os.path.join(out, "vo_timing.json"), "w"), indent=1)
print(f"Voice done: {len(full)/sr:.1f}s -> {os.path.join(out, 'vo.wav')}", flush=True)
