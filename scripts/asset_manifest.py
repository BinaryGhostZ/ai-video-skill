"""Build and query <project>/assets/manifest.json for Asset & Prompt Memory.

Tracks each generated scene key, scene classification, character reference lock, source prompt hint,
derived layers (_fg, _bg, _depth, _lp_*), and sha256 so assets can be selectively regenerated or reused.
"""
import argparse
import hashlib
import json
from pathlib import Path

SB_TYPES = {'hero': 'Hero', 'macro': 'Anatomy/Neural Macro', 'crop': 'Crop', 'graphic': 'Infographic'}


def storyboard_info(P: Path):
    """scene types + prompts from storyboard.json / assets/prompts.json (written by storyboard.py)"""
    types, prompts = {}, {}
    sb, pj = P / 'storyboard.json', P / 'assets' / 'prompts.json'
    if sb.exists():
        for sh in json.loads(sb.read_text(encoding='utf-8')).get('shots', []):
            types[sh.get('id')] = SB_TYPES.get(sh.get('type'), 'Hero')
    if pj.exists():
        prompts = {k: v.get('prompt', '') for k, v in json.loads(pj.read_text(encoding='utf-8')).items()}
    return types, prompts


def sha256_short(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description='Generate or update assets/manifest.json for a short project')
    ap.add_argument('project', help='Project directory')
    ap.add_argument('--char-ref', default='assets/fekra_hero_3d_ref.jpg', help='Character identity reference path (match the video style)')
    ap.add_argument('--save-bg', action='store_true', help='Save [Environment] / _bg assets to ~/.faceless-shorts/bg_library for reuse')
    ap.add_argument('--list-bg', action='store_true', help='List reusable script-mood backgrounds in ~/.faceless-shorts/bg_library')
    args = ap.parse_args()

    import os, shutil
    home = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
    bg_lib = home / 'bg_library'
    bg_idx_p = bg_lib / 'index.json'
    if args.list_bg:
        idx = json.loads(bg_idx_p.read_text(encoding='utf-8')) if bg_idx_p.exists() else {}
        print(json.dumps(idx, indent=2, ensure_ascii=False))
        return

    P = Path(args.project).resolve()
    sj = P / 'script.json'
    if not sj.exists():
        raise SystemExit(f'Missing {sj}')
    S = json.loads(sj.read_text(encoding='utf-8'))
    assets = S.get('assets') or {}

    man_path = P / 'assets' / 'manifest.json'
    existing = json.loads(man_path.read_text(encoding='utf-8')) if man_path.exists() else {}
    entries = existing.get('assets', {})

    sb_types, sb_prompts = storyboard_info(P)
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
            'scene_type': sb_types.get(k) or prev.get('scene_type') or ('Hero' if f'{k}_fg' in assets else 'Environment'),
            'bg_mood': prev.get('bg_mood') or ('dark_neural' if 'brain' in p.name or 'spark' in p.name else 'warm_room' if 'calm' in p.name else 'script_driven'),
            'character_ref': prev.get('character_ref') or (args.char_ref if (sb_types.get(k) == 'Hero' or 'hero' in p.name or f'{k}_fg' in assets) else None),
            'prompt_hint': sb_prompts.get(k) or prev.get('prompt_hint', ''),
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

    if args.save_bg:
        bg_lib.mkdir(parents=True, exist_ok=True)
        idx = json.loads(bg_idx_p.read_text(encoding='utf-8')) if bg_idx_p.exists() else {}
        saved = 0
        for k, meta in entries.items():
            bg_rel = (meta.get('derived') or {}).get('bg') or (meta['path'] if meta.get('scene_type') == 'Environment' else None)
            if not bg_rel:
                continue
            src = P / bg_rel
            if src.exists():
                dst_name = f"{P.name}_{k}_{src.name}"
                shutil.copy2(src, bg_lib / dst_name)
                idx[f"{P.name}:{k}"] = {'mood': meta.get('bg_mood', 'script_driven'), 'file': dst_name, 'project': P.name}
                saved += 1
        bg_idx_p.write_text(json.dumps(idx, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'Saved {saved} backgrounds to {bg_lib} (total catalog: {len(idx)}).')


if __name__ == '__main__':
    main()
