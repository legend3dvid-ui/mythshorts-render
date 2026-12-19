# Transcribes every audio/video file in to_transcribe\ into transcripts\ (skips ones already done).
# Or: transcribe.py <file>  -> writes <file name>_words.json / .txt next to that file.
import os, sys, json, glob
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from faster_whisper import WhisperModel
import subprocess, numpy as np
def load_audio(path):
    # Decode with ffmpeg (avoids a PyAV version clash) -> 16 kHz mono float32
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
here = os.path.dirname(os.path.abspath(__file__))
src, out = os.path.join(here, "to_transcribe"), os.path.join(here, "transcripts")
exts = (".mp3", ".wav", ".m4a", ".mp4", ".webm", ".ogg", ".flac", ".aac")
if len(sys.argv) > 1:
    todo = [os.path.abspath(sys.argv[1])]; out = os.path.dirname(todo[0])
else:
    files = [f for f in sorted(glob.glob(os.path.join(src, "*"))) if f.lower().endswith(exts)]
    todo = [f for f in files if not os.path.exists(os.path.join(out, os.path.splitext(os.path.basename(f))[0] + ".txt"))]
if not todo:
    print("Nothing new to transcribe."); sys.exit(0)
print("Loading speech model (first run downloads about 500 MB)...", flush=True)
model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
for f in todo:
    name = os.path.splitext(os.path.basename(f))[0] + ("_words" if len(sys.argv) > 1 else "")
    os.makedirs(out, exist_ok=True)
    print("Transcribing", name, "...", flush=True)
    segs, info = model.transcribe(load_audio(f), word_timestamps=True, vad_filter=False, beam_size=5)
    data, lines = [], []
    for s in segs:
        words = [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word, "prob": round(w.probability, 3)} for w in s.words]
        data.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(), "words": words})
        lines.append(f"[{s.start:6.2f} - {s.end:6.2f}] {s.text.strip()}")
        print(lines[-1], flush=True)
    with open(os.path.join(out, name + ".txt"), "w", encoding="utf-8") as fh: fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as fh: json.dump(data, fh, ensure_ascii=False, indent=1)
    print("Saved", os.path.join(out, name + ".txt"), flush=True)
print("All done.")
