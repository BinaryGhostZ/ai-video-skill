"""Split illustration assets into background + cutout foreground (RGBA PNG) for 2.5D parallax motion.

Requires `rembg` and `opencv-python-headless` installed in the skill venv:
  scripts/py scripts/layer_split.py <project>
Outputs assets/<stem>_bg.jpg (inpainted background) and assets/<stem>_fg.png (transparent hero/props cutout)
and updates script.json assets with "<k>_bg" and "<k>_fg" keys automatically.
"""
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from rembg import new_session, remove


def split_image(src: Path, session, feather: int = 3, box: str | None = None):
    img = Image.open(src).convert('RGBA')
    fg = remove(img, session=session)
    fg_np = np.array(fg)
    h, w = fg_np.shape[:2]

    # Optional region filter (e.g. isolate only hero on left/center/right so charts/mountains stay on bg)
    if box:
        presets = {'left': (0.0, 0.0, 0.44, 1.0), 'center': (0.24, 0.08, 0.76, 0.98), 'right': (0.56, 0.0, 1.0, 1.0)}
        x0, y0, x1, y1 = presets[box] if box in presets else tuple(map(float, box.split(',')))
        reg = np.zeros((h, w), dtype=np.float32)
        rx0, ry0 = max(0, int(x0 * w)), max(0, int(y0 * h))
        rx1, ry1 = min(w, int(x1 * w)), min(h, int(y1 * h))
        reg[ry0:ry1, rx0:rx1] = 1.0
        reg = cv2.GaussianBlur(reg, (15, 15), 0)
        fg_np[:, :, 3] = (fg_np[:, :, 3].astype(np.float32) * reg).astype(np.uint8)

    alpha = fg_np[:, :, 3]
    if feather > 1:
        k = feather if feather % 2 == 1 else feather + 1
        alpha = cv2.GaussianBlur(alpha, (k, k), 0)
        fg_np[:, :, 3] = alpha

    # Build clean background by inpainting the masked foreground region
    bgr = cv2.cvtColor(np.array(img.convert('RGB')), cv2.COLOR_RGB2BGR)
    mask = (alpha > 8).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
    mask = cv2.dilate(mask, kernel, iterations=4)
    bg_bgr = cv2.inpaint(bgr, mask, 16, cv2.INPAINT_TELEA)

    bg_path = src.with_name(f'{src.stem}_bg.jpg')
    fg_path = src.with_name(f'{src.stem}_fg.png')
    cv2.imwrite(str(bg_path), bg_bgr, [cv2.IMWRITE_JPEG_QUALITY, 94])
    Image.fromarray(fg_np, 'RGBA').save(fg_path, optimize=True)
    return bg_path, fg_path


def main():
    ap = argparse.ArgumentParser(description='Split static scene art into _bg + _fg layers for 2.5D parallax')
    ap.add_argument('project', help='Project directory containing script.json and assets/')
    ap.add_argument('--model', default='u2net', help='rembg model name (default: u2net; try isnet-anime for sharp lineart)')
    ap.add_argument('--keys', help='Comma-separated asset keys to split (default: all primary non-_bg/_fg keys)')
    ap.add_argument('--box', help='Optional region restriction: left | center | right | x0,y0,x1,y1 (keeps background props intact)')
    args = ap.parse_args()

    P = Path(args.project)
    sj = P / 'script.json'
    S = json.loads(sj.read_text(encoding='utf-8'))
    assets = S.get('assets') or {}
    if not assets and (P / 'assets').exists():
        imgs = sorted([p for p in (P / 'assets').iterdir() if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp') and not p.stem.endswith(('_bg', '_fg', '_depth'))])
        assets = {str(i + 1): p.relative_to(P).as_posix() for i, p in enumerate(imgs)}
    if not assets:
        raise SystemExit('No "assets" entries found in script.json or assets/')

    only = {k.strip() for k in args.keys.split(',') if k.strip()} if args.keys else None
    session = new_session(args.model)
    changed = False
    for k, rel in list(assets.items()):
        if k.endswith(('_bg', '_fg', '_depth')):
            continue
        if only and k not in only:
            continue
        src = P / rel
        if not src.exists() or src.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
            continue
        bg_p, fg_p = split_image(src, session, box=args.box)
        assets[f'{k}_bg'] = bg_p.relative_to(P).as_posix()
        assets[f'{k}_fg'] = fg_p.relative_to(P).as_posix()
        changed = True
        print(f'Split [{k}] -> {assets[f"{k}_bg"]} + {assets[f"{k}_fg"]}', flush=True)

    if changed:
        S['assets'] = assets
        sj.write_text(json.dumps(S, indent=2, ensure_ascii=False), encoding='utf-8')
        print('Updated script.json assets with _bg and _fg keys.')


if __name__ == '__main__':
    main()
