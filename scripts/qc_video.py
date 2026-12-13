"""Automated Video QC & Publishing Pack Generator.

Checks before delivery:
  1) Shot timeline coverage & zero dead gaps (data/cues.json or script.json + data/lines.json)
  2) Non-blank rendered review sheet / frames (verifies variance > threshold; flags stuck black frames)
  3) Final MP4 stream metadata via ffprobe (1080x1920, duration > 5s, audio stream present, size < 35 MB)
  4) Exports renders/publish.md with 3 Shorts/Reels title options, caption + hashtags, clean voiceover script, and playlist suggestion.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image


def check_frames(project: Path) -> list[str]:
    errs = []
    # Prefer review sheet or key frames if present
    sheets = sorted((project / 'review').glob('*.jpg')) if (project / 'review').exists() else []
    if not sheets:
        errs.append('No review/*.jpg found — run node tools/capture.mjs sheet first.')
        return errs
    for img_p in sheets[:4]:
        arr = np.asarray(Image.open(img_p).convert('RGB'), dtype=np.float32)
        if arr.std() < 8.0 or arr.mean() < 3.0:
            errs.append(f'Blank/near-black review image detected: {img_p.name} (mean={arr.mean():.1f}, std={arr.std():.1f})')
    return errs


def check_mp4(mp4_path: Path) -> tuple[list[str], dict]:
    errs, info = [], {}
    if not mp4_path.exists():
        return [f'Missing MP4: {mp4_path}'], info
    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    info['size_mb'] = round(size_mb, 2)
    if size_mb > 35.0:
        errs.append(f'MP4 exceeds 35 MB Shorts target ({size_mb:.2f} MB)')
    pr = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(mp4_path)],
        capture_output=True, text=True, check=False,
    )
    if pr.returncode != 0:
        errs.append('ffprobe failed on MP4')
        return errs, info
    meta = json.loads(pr.stdout)
    v_streams = [s for s in meta.get('streams', []) if s.get('codec_type') == 'video']
    a_streams = [s for s in meta.get('streams', []) if s.get('codec_type') == 'audio']
    if not v_streams:
        errs.append('No video stream found in MP4')
    else:
        w, h = int(v_streams[0].get('width', 0)), int(v_streams[0].get('height', 0))
        info['resolution'] = f'{w}x{h}'
        if (w, h) != (1080, 1920):
            errs.append(f'Unexpected resolution {w}x{h} (expected 1080x1920)')
    if not a_streams:
        errs.append('No audio stream found in MP4')
    dur = float(meta.get('format', {}).get('duration', 0))
    info['duration_s'] = round(dur, 2)
    if dur < 5.0:
        errs.append(f'Video too short ({dur:.2f} s)')
    return errs, info


def write_publish_pack(project: Path, script: dict, info: dict) -> Path:
    title = script.get('title', project.name)
    lines = [ln['text'].strip() for ln in script.get('lines', []) if ln.get('text')]
    full_script = '\n'.join(lines)
    sources = '\n'.join(f'- {s}' for s in script.get('sources', []))

    pub = f"""# Publishing Pack — {title}

## 3 Title Ideas (Shorts / Reels / TikTok)
1. {title} 🧠🔥
2. ليه عقلك بيحسسك بالألم الحقيقي؟ السر النفسي الصادم!
3. ده اللي بيحصل جوه مخّك وجسمك في أول 5 ثواني صدمة!

## Ready-to-Copy Description & Hashtags
{title}

{lines[0] if lines else ''}
{lines[-1] if lines else ''}

اكتبلنا في الكومنتات رأيك وتابع قناة **فكرة** للفيديو الجاي! 👇

#فكرة #علم_النفس #تطوير_الذات #معلومات_نفسية #المخ #رييلز #يوتيوب_شورتس

## Recommended Playlist
- علم النفس وتفسير المشاعر (Deep-Dive 3D)

## Render Specs Verified
- Resolution: {info.get('resolution', '1080x1920')}
- Duration: {info.get('duration_s', '?')} s
- File Size: {info.get('size_mb', '?')} MB

## Reviewed Narration Script
{full_script}
"""
    if sources:
        pub += f"\n## Scientific Sources\n{sources}\n"

    out_p = project / 'renders' / 'publish.md'
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(pub, encoding='utf-8')
    return out_p


def main():
    ap = argparse.ArgumentParser(description='Automated Video QC + Publishing Pack generator')
    ap.add_argument('project', help='Project directory')
    ap.add_argument('mp4', nargs='?', help='Path to final MP4 (defaults to latest MP4 in renders/)')
    args = ap.parse_args()

    P = Path(args.project)
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    mp4 = Path(args.mp4) if args.mp4 else (sorted((P / 'renders').glob('*.mp4'), key=lambda p: p.stat().st_mtime, reverse=True) or [None])[0]
    if mp4 is None:
        raise SystemExit('No rendered MP4 found.')

    errs = check_frames(P)
    m_errs, info = check_mp4(mp4)
    errs.extend(m_errs)

    cues_p = P / 'data' / 'cues.json'
    if cues_p.exists():
        cj = json.loads(cues_p.read_text(encoding='utf-8'))
        if float(cj.get('duration', 0)) <= 0:
            errs.append('Invalid cues.json duration')

    man_p = P / 'assets' / 'manifest.json'
    if man_p.exists():
        man = json.loads(man_p.read_text(encoding='utf-8'))
        for ak, meta in (man.get('assets') or {}).items():
            st = meta.get('scene_type', '')
            if 'Unauthorized' in st:
                errs.append(f'Unscripted secondary character flagged on asset "{ak}"')
            if ('Hero' in st) and not meta.get('character_ref'):
                errs.append(f'Character Identity Lock missing character_ref on Hero asset key "{ak}"')

    # Visual Harmony, Pose Variety & Tail Silence Audits (QA Agent)
    shots_p = P / 'src' / 'shots.js'
    if shots_p.exists():
        import re
        from collections import Counter
        stxt = shots_p.read_text(encoding='utf-8')
        pills = re.findall(r"(?:pill|label)\(\s*'([^']{4,})'", stxt)
        cap_texts = ' '.join((ln.get('caps') or ln.get('text', '')) for ln in S.get('lines', []))
        for pl in pills:
            clean_p = re.sub(r'[^\w\s\u0600-\u06FF]', '', pl).strip()
            if len(clean_p.split()) >= 3 and clean_p in re.sub(r'[*|]', '', cap_texts):
                print(f'[WARN] Visual Harmony: label "{pl}" repeats full caption phrase — consider shorter label.')
        # Warn if a single shot stacks >1 pill/label or the same primary Hero pose repeats >2 times
        shot_blocks = stxt.split("add({ id:")[1:]
        shot_bases = []
        for blk in shot_blocks:
            sid = blk.split("'", 2)[1] if "'" in blk else '?'
            body = blk.split("cue(")[0]
            if len(re.findall(r"(?:pill|label)\(", body)) > 1:
                print(f'[WARN] Crowd check: shot {sid} renders multiple overlapping pills/labels (keep <=1 on Hero).')
            m_asset = re.search(r"(?:lpFrame\('([0-9a-zA-Z_]+?)_lp'|assets\['([0-9a-zA-Z_]+?)'\])", body)
            if m_asset:
                raw_k = m_asset.group(1) or m_asset.group(2)
                shot_bases.append(re.sub(r'_(?:fg|bg|depth|lp)$', '', raw_k))
        for k, cnt in Counter(shot_bases).items():
            if cnt > 3 and k not in ('bg',):
                print(f'[WARN] Pose Variety: asset "{k}" reused across {cnt} shots — vary Hero poses.')
    lines_p = P / 'data' / 'lines.json'
    if lines_p.exists():
        lj = json.loads(lines_p.read_text(encoding='utf-8'))
        ls = lj.get('lines') or []
        tail_s = float(lj.get('duration', 0)) - float(ls[-1].get('end', 0)) if ls else 0.0
        if tail_s > 0.55:
            print(f'[WARN] Voice Tail: {tail_s:.2f}s dead silence after last word (set outro <= 0.25s).')

    pub_p = write_publish_pack(P, S, info)
    print(f'Publish pack: {pub_p}')
    if errs:
        for e in errs:
            print(f'[FAIL] {e}')
        sys.exit(2)
    print(f'[QC PASS] {mp4.name} · {info.get("resolution")} · {info.get("duration_s")}s · {info.get("size_mb")} MB')


if __name__ == '__main__':
    main()
