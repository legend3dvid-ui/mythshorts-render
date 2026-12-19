# mythshorts-render

Renders the channel's 3D Shorts on GitHub's machines, one shot per machine, in parallel.

To render a video: **Actions → Render video → Run workflow**, type the folder name inside `videos/` (for example `Biggest Eaters`), and run.
When it finishes, the finished video and thumbnail are on the run's page under **Artifacts → finished-video**.

- `engine/` – the renderer (`render5.c`), the compositor (`make5.py`), helpers and fonts
- `videos/<name>/` – one folder per video: `story_eat.py` (the shots), `mix.wav` (audio), `voice/vo_words.json` (caption timing)
