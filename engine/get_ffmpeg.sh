#!/bin/bash
# installs ffmpeg on a GitHub machine; package mirrors sometimes hang, so: short tries, then a ready-made copy from pip
command -v ffmpeg >/dev/null && exit 0
for i in 1 2; do sudo timeout -k 5 120 bash -c 'apt-get update -qq && apt-get install -y -qq ffmpeg > /dev/null' && command -v ffmpeg && exit 0; echo "ffmpeg try $i failed"; done
timeout 180 pip install -q imageio-ffmpeg && sudo ln -sf "$(python3 -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" /usr/local/bin/ffmpeg && ffmpeg -version | head -1
