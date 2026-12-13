"""Build and query <project>/assets/manifest.json for Asset & Prompt Memory.

Tracks each generated scene key, scene classification, character reference lock, source prompt hint,
derived layers (_fg, _bg, _depth, _lp_*), and sha256 so assets can be selectively regenerated or reused.
"""
import argparse
import hashlib
import json
from pathlib import Path

SCENE_TYPES = {
    '1': 'Hero',
    '2': 'Anatomy/Neural Macro',
    '2_hero': 'Hero+Anatomy Overlay',
    '3': 'Anatomy/Neural Macro',
    '4': 'Anatomy/Neural Macro',
    '4_hero': 'Hero+Anatomy Overlay',
    '5': 'Hero',
}


def sha256_short(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description='Generate or update assets/manifest.json for a short project')
    ap.add_argument('project', help='Project directory')
    ap.add_argument('--char-ref', default='assets/fekra_hero_ref.jpg', help='Character identity reference path')
    args = ap.parse_args()

    P = Path(args.project).resolve()
    sj = P / 'script.json'
    if not sj.exists():
        raise SystemExit(f'Missing {sj}')
    S = json.loads(sj.read_text(encoding='utf-8'))
    assets = S.get('assets') or {}

    man_path = P / 'assets' / 'manifest.json'
    existing = json.loads(man_path.read_text(encoding='utf-8')) if man_path.exists() else {}
    entries = existing.get('assets', {})

    primaries = [k for k in assets if not any(x in k for x in ('_fg', '_bg', '_depth', '_lp_'))]
    for k in primaries:
        rel = assets[k]
        p = P / rel
        if not p.exists():
            continue
        prev = entries.get(k, {})
        lp_frames = sorted(ak for ak in assets if ak.startswith(f'{k}_lp_'))
        entries[k] = {
            'path': rel,
            'sha256': sha256_short(p),
            'scene_type': prev.get('scene_type') or SCENE_TYPES.get(k, 'Hero' if f'{k}_fg' in assets else 'Environment'),
            'bg_mood': prev.get('bg_mood') or ('dark_neural' if 'brain' in p.name or 'spark' in p.name else 'warm_room' if 'calm' in p.name else 'script_driven'),
            'character_ref': prev.get('character_ref') or (args.char_ref if ('hero' in p.name or f'{k}_fg' in assets) else None),
            'prompt_hint': prev.get('prompt_hint', ''),
            'derived': {
                'fg': assets.get(f'{k}_fg'),
                'bg': assets.get(f'{k}_bg'),
                'depth': assets.get(f'{k}_depth'),
                'liveportrait_frames': len(lp_frames),
            },
        }

    manifest = {
        'project': P.name,
        'title': S.get('title', P.name),
        'character_ref': args.char_ref,
        'voice': S.get('voice', 'eg-chatterbox'),
        'variable_backgrounds': True,
        'bg_library': '~/.faceless-shorts/bg_library/',
        'assets': entries,
    }
    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Updated {man_path} ({len(entries)} primary scenes tracked).')


if __name__ == '__main__':
    main()
