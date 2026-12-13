"""Generate smooth 16-bit depth maps for 3D Three.js Depth-Displacement parallax using Depth Anything V2 on GPU.

Called inside venv-eg (CUDA torch + transformers):
  C:/Users/Jason/.faceless-shorts/venv-eg/Scripts/python.exe scripts/depth_map.py <project>
"""
import argparse, json
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageFilter
from transformers import AutoImageProcessor, AutoModelForDepthEstimation


def main():
    ap = argparse.ArgumentParser(description='Generate smooth 16-bit depth maps for Three.js 3D displacement')
    ap.add_argument('project', help='Project directory with assets/')
    ap.add_argument('--model', default='depth-anything/Depth-Anything-V2-Small-hf')
    args = ap.parse_args()

    P = Path(args.project)
    assets_dir = P / 'assets'
    if not assets_dir.exists():
        raise SystemExit(f'Missing assets directory: {assets_dir}')

    imgs = sorted([p for p in assets_dir.iterdir()
                   if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')
                   and not p.stem.endswith(('_depth', '_bg', '_fg')) and '_lp_' not in p.stem])
    if not imgs:
        raise SystemExit('No scene images found in assets/')

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    proc = AutoImageProcessor.from_pretrained(args.model)
    mod = AutoModelForDepthEstimation.from_pretrained(args.model).to(device).eval()

    sj = P / 'script.json'
    S = json.loads(sj.read_text(encoding='utf-8')) if sj.exists() else {}
    asset_map = S.get('assets') or {}

    for src in imgs:
        im = Image.open(src).convert('RGB')
        inp = proc(images=im, return_tensors='pt').to(device)
        with torch.no_grad():
            pred = mod(**inp).predicted_depth
        pred = torch.nn.functional.interpolate(
            pred.unsqueeze(1), size=(im.height, im.width), mode='bicubic', align_corners=False
        ).squeeze().cpu().numpy()

        # Normalize to 0..255 smooth 8-bit PNG (gentle blur prevents steep geometry spikes on thin hair/edges)
        lo, hi = float(pred.min()), float(pred.max())
        norm = ((pred - lo) / max(1e-6, hi - lo) * 255.0).clip(0, 255).astype(np.uint8)
        depth_im = Image.fromarray(norm, mode='L').filter(ImageFilter.GaussianBlur(radius=4.5))
        out_p = src.with_name(f'{src.stem}_depth.png')
        depth_im.save(out_p)
        print(f'Depth [{src.name}] -> {out_p.name} ({device})', flush=True)

        # Register depth asset key automatically if color image is registered in script.json
        rel_src = src.relative_to(P).as_posix()
        rel_depth = out_p.relative_to(P).as_posix()
        for k, v in list(asset_map.items()):
            if v == rel_src:
                asset_map[f'{k}_depth'] = rel_depth

    if asset_map and sj.exists():
        S['assets'] = asset_map
        sj.write_text(json.dumps(S, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
