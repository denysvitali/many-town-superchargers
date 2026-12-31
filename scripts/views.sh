#!/usr/bin/env bash
set -euo pipefail
shot=$1/target/debug/map-shot
store=$2
dest=$3
mkdir -p "$dest"
"$shot" --maps "$store" --above-ground --at 46.232606,9.040113,2,314,-7 \
 --at 46.232766,9.039893,1.65,133,-9 --at 46.23271,9.039992,34,334,-90 \
 --at 46.232665,9.039768,5.5,72,-9 --at 46.232365,9.04008,1.7,342,-3 \
 --at 46.232395,9.040306,1.5,330,-4 --at 46.23250,9.03926,39,62,-27 \
 --size 1152x648 --out "$dest/view.png"
"$shot" --maps "$store" --above-ground --at 46.232606,9.040113,2,314,-7 \
 --size 960x540 --out "$dest/night.png" --night
"$shot" --maps "$store" --above-ground --at 46.232606,9.040113,2,314,-7 \
 --size 390x844 --out "$dest/phone.png"
# Match SWISSIMAGE 2723-1121 crop (4842,5632), 1000 by 800 at 10 cm.
# LV95 grid north is 1.17 degrees east of true north here. The camera
# covers 80 m vertically on the ground at 40 / tan(1.05 / 2) metres.
"$shot" --maps "$store" --above-ground --at 46.23267055,9.04008994,69.058,1.17,-90 \
 --size 1000x800 --out "$dest/grid.png"
"$shot" --maps "$store" --above-ground --at 46.23271945,9.03996356,1.65,333.6,0 \
 --size 1200x800 --out "$dest/wordmark.png"
"$shot" --maps "$store" --above-ground --at 46.23271945,9.03996356,1.65,333.6,0 \
 --size 1200x800 --out "$dest/illuminated.png" --night
