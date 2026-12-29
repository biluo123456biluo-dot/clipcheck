#!/usr/bin/env bash
# Generate a deliberately broken clip + subtitles, then check them.
# Planted problems: landscape canvas for a vertical platform, 15 fps,
# MPEG-4 codec, no faststart, 2s black head, long silence, clipping audio,
# and subtitles that are too fast to read / overlapping.
set -euo pipefail

OUT="${1:-demo-out}"
mkdir -p "$OUT"

ffmpeg -hide_banner -loglevel error -y \
  -f lavfi -i "color=c=black:size=640x360:rate=15:duration=2" \
  -f lavfi -i "testsrc2=size=640x360:rate=15:duration=6" \
  -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=8" \
  -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v];[2:a]volume=enable='between(t,0,4)':volume=0,volume=24dB[a]" \
  -map "[v]" -map "[a]" \
  -c:v mpeg4 -pix_fmt yuv420p -c:a aac -shortest \
  "$OUT/broken.mp4"

cat > "$OUT/broken.srt" <<'SRT'
1
00:00:00,000 --> 00:00:00,500
这是一句非常非常长的字幕观众根本来不及在半秒内看完它

2
00:00:00,400 --> 00:00:03,000
第二句还和第一句重叠了

3
00:00:04,000 --> 00:00:06,000
正常的一句
SRT

echo "Wrote $OUT/broken.mp4 and $OUT/broken.srt"
echo "Now run:"
echo "  clipcheck $OUT/broken.mp4 --platform douyin --subtitles $OUT/broken.srt"
