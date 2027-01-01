#!/bin/bash
# Склейка видеоряда пробного фрагмента: картинки с героем + 3D-рендер.
# bash long/01-suitcase/build/cut.sh <3D-рендер.mp4>   (запускать из корня репозитория)
set -e
R="$1"; D=long/01-suitcase; T=$(mktemp -d)
python3 -I long/build/stills.py $D/frames/s01-checkin.png $T/a.mp4 2.3 '[[0,960,540,1.0],[2.3,1010,470,1.32]]'
python3 -I long/build/stills.py $D/frames/s02-gone.png $T/c.mp4 1.7 '[[0,1480,400,1.55],[0.5,1480,400,1.55],[1.45,900,470,1.28],[1.7,890,470,1.3]]'
mkdir -p $D/render $D/out
ffmpeg -hide_banner -v error -y -i $T/a.mp4 -i "$R" -i $T/c.mp4 -filter_complex \
 "[1:v]trim=start=2.3:end=4.3,setpts=PTS-STARTPTS[b];[1:v]trim=start=6.0,setpts=PTS-STARTPTS[d];[0:v][b][2:v][d]concat=n=4:v=1:a=0,fps=30,format=yuv420p[v]" \
 -map "[v]" -c:v libx264 -crf 15 -preset fast $D/render/fragment.mp4
rm -rf $T
python3 -I long/build/assemble.py $D/build/fragment-ru.json
