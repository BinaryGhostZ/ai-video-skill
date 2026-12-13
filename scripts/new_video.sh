#!/bin/bash
# Start a new video from a style's working example (engine + shots + script), locking Hero Character Identity.
#   bash new_video.sh <style> <short-name> [--dir <parent>] [--character-ref <path>]
#   bash new_video.sh --list                                    the styles
set -eu
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" = "--list" ]; then for d in "$SKILL"/styles/*/; do echo "$(basename "$d")"; done; exit 0; fi
USAGE="usage: new_video.sh <style> <short-name> [--dir <parent>] [--character-ref <path>]   (styles: $(ls "$SKILL/styles" | tr '\n' ' '))"
STYLE="${1:?$USAGE}"; NAME="${2:?$USAGE}"; shift 2
PARENT="$HOME/faceless-shorts"
CHAR_REF=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) PARENT="${2:?}"; shift 2 ;;
    --character-ref) CHAR_REF="${2:?}"; shift 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
SRC="$SKILL/styles/$STYLE/example"
[ -d "$SRC" ] || { echo "no style '$STYLE' ($USAGE)" >&2; exit 2; }
DST="$PARENT/$NAME"
[ -e "$DST" ] && { echo "$DST already exists: pick another name" >&2; exit 2; }
mkdir -p "$PARENT"; cp -R "$SRC" "$DST"; mkdir -p "$DST/renders" "$DST/review" "$DST/assets/raw"
rm -f "$DST/data/narration.wav" "$DST/data/mix.wav"
[ -f "$SKILL/assets/character.json" ] && cp "$SKILL/assets/character.json" "$DST/assets/character.json"
[ -f "$SKILL/assets/fekra_hero_ref.jpg" ] && cp "$SKILL/assets/fekra_hero_ref.jpg" "$DST/assets/fekra_hero_ref.jpg"
[ -f "$SKILL/assets/fekra_hero_3d_ref.jpg" ] && cp "$SKILL/assets/fekra_hero_3d_ref.jpg" "$DST/assets/fekra_hero_3d_ref.jpg"
if [ -n "$CHAR_REF" ] && [ -f "$CHAR_REF" ]; then cp "$CHAR_REF" "$DST/assets/character_ref_custom$(basename "$CHAR_REF" | sed 's/.*\(\.[^.]*\)$/\1/')"; fi
echo "$DST"
echo "style: $STYLE. Locked character profile at $DST/assets/character.json. Read $SKILL/styles/$STYLE/STYLE.md, then rewrite script.json + src/shots.js"
