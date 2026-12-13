"""Sharpen small generated images on the GPU before they become 1080x1920 frames (Real-ESRGAN x4plus, BSD-3,
loaded with spandrel). Runs in venv-eg (CUDA torch):  pip install spandrel  (once)

  $PY scripts/upscale.py <project>                 every image in assets/raw/ narrower than it needs to be
  $PY scripts/upscale.py <project> s01 s06         only these shot ids / file stems

How wide an image needs to be: 1080 px, or 1080 x zoom when storyboard.json cuts a closer crop shot from it (a 1.8x
crop needs a 1944 px wide source to stay sharp). The original moves to assets/raw/orig/; the sharpened one is saved
as assets/raw/<stem>.png. Weights (~64 MB) download once to ~/.faceless-shorts/models/.
"""
import argparse, json, os, shutil, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
MODEL_URL = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth'
EXTS = ('.png', '.jpg', '.jpeg', '.webp')


def needed_widths(P):
    need = {}
    sb = P / 'storyboard.json'
    if sb.exists():
        for sh in json.loads(sb.read_text(encoding='utf-8')).get('shots', []):
            need[sh.get('id')] = max(need.get(sh.get('id'), 1080), 1080)
            if sh.get('type') == 'crop':
                z = float(sh.get('crop', {}).get('zoom', 1.6))
                need[sh['from']] = max(need.get(sh['from'], 1080), int(1080 * z))
    return need


def load_model(device):
    try:
        from spandrel import ModelLoader
    except ImportError:
        raise SystemExit('spandrel missing: run  <venv-eg python> -m pip install spandrel')
    wp = HOME / 'models' / 'RealESRGAN_x4plus.pth'
    if not wp.exists():
        wp.parent.mkdir(parents=True, exist_ok=True)
        print('downloading Real-ESRGAN x4plus (once, ~64 MB)...', flush=True)
        urllib.request.urlretrieve(MODEL_URL, wp.with_suffix('.part'))
        wp.with_suffix('.part').rename(wp)
    m = ModelLoader(device=device).load_from_file(str(wp))
    m.eval()
    if device == 'cuda' and m.supports_half:
        m.half()
    return m


def upscale(model, img, tile=512, pad=24):
    """tiled x4 so a 16 GB card (or the CPU) never runs out of memory; tiles overlap by `pad` px"""
    import torch
    x = torch.from_numpy(np.asarray(img, dtype=np.float32) / 255.0).permute(2, 0, 1)[None]
    dt = next(model.model.parameters()).dtype
    dev = next(model.model.parameters()).device
    s = model.scale
    _, _, h, w = x.shape
    out = torch.zeros((1, 3, h * s, w * s))
    with torch.no_grad():
        for y0 in range(0, h, tile):
            for x0 in range(0, w, tile):
                ya, xa = max(0, y0 - pad), max(0, x0 - pad)
                yb, xb = min(h, y0 + tile + pad), min(w, x0 + tile + pad)
                o = model(x[:, :, ya:yb, xa:xb].to(dev, dt)).float().cpu()
                oy, ox = (y0 - ya) * s, (x0 - xa) * s
                th, tw = (min(y0 + tile, h) - y0) * s, (min(x0 + tile, w) - x0) * s
                out[:, :, y0 * s:y0 * s + th, x0 * s:x0 * s + tw] = o[:, :, oy:oy + th, ox:ox + tw]
    arr = (out[0].permute(1, 2, 0).clamp(0, 1).numpy() * 255.0).round().astype(np.uint8)
    return Image.fromarray(arr)


def main():
    ap = argparse.ArgumentParser(description='GPU upscale of assets/raw images that are too small')
    ap.add_argument('project')
    ap.add_argument('only', nargs='*', help='shot ids / stems (default: all that need it)')
    ap.add_argument('--tile', type=int, default=512)
    a = ap.parse_args()
    P = Path(a.project)
    raw = P / 'assets' / 'raw'
    files = [p for p in sorted(raw.glob('*')) if p.suffix.lower() in EXTS and (not a.only or p.stem in a.only)]
    need = needed_widths(P)
    todo = []
    for p in files:
        with Image.open(p) as im:
            target = need.get(p.stem, 1080)
            if im.width < target:
                todo.append((p, target, im.size))
    if not todo:
        print('nothing to upscale: every raw image is already wide enough')
        return
    import torch
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = load_model(device)
    (raw / 'orig').mkdir(exist_ok=True)
    for p, target, size in todo:
        img = Image.open(p).convert('RGB')
        big = upscale(model, img, a.tile)
        big = big.resize((target, round(target * img.height / img.width)), Image.LANCZOS)
        shutil.move(str(p), raw / 'orig' / p.name)
        big.save(raw / f'{p.stem}.png')
        print(f'{p.name}: {size[0]}x{size[1]} -> {big.width}x{big.height} ({device})', flush=True)
        if device == 'cuda':
            torch.cuda.empty_cache()


if __name__ == '__main__':
    main()
