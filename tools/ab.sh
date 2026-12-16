#!/usr/bin/env bash
# ab.sh <nom> : original en haut, remaster en bas, meme instant ou presque
P=/s/Git/lego-potc-remaster; D=$P/tools/dev.sh; C=$P/captures
bash $D cmd off; sleep 1; bash $D shot $1_0 1600; bash $D cmd on; sleep 1; bash $D shot $1_1 1600
ffmpeg -v error -y -i $C/$1_0.jpg -i $C/$1_1.jpg -filter_complex "[0]scale=1280:-1[a];[1]scale=1280:-1[b];[a][b]vstack" -q:v 3 $C/$1_ab.jpg
