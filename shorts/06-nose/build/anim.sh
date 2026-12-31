#!/bin/sh
# Оживлённое начало (Higgsfield, 480p, 4 с, 2 кредита): замедляем в 1,3 раза (капля падает к концу первой фразы,
# наезд спокойнее), растягиваем до 1080×1920. Голос не трогается — это только картинка.
# Запуск из папки выпуска: sh build/anim.sh clips/hook-480p.mp4 clips/hook-anim.mp4
ffmpeg -hide_banner -loglevel error -y -i "$1" -an \
  -vf "setpts=1.3*PTS,minterpolate=fps=24:mi_mode=blend,scale=-2:1920:flags=lanczos,crop=1080:1920,unsharp=lx=7:ly=7:la=0.5,setsar=1" \
  -c:v libx264 -preset slow -crf 10 -pix_fmt yuv420p "$2"
