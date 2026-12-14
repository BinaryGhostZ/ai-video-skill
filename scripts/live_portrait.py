"""Animate Hero portrait facial expressions, natural eye blinks, head motion & breathing locally via LivePortrait on GPU.

Called inside venv-eg (CUDA PyTorch + KwaiVGI/LivePortrait cloned at ~/.faceless-shorts/liveportrait):
  C:/Users/Jason/.faceless-shorts/venv-eg/Scripts/python.exe scripts/live_portrait.py <project> --specs 1:pain,5:calm

Outputs RGBA WebP sequence assets/<stem>_lp_00.webp .. and registers <k>_lp_00.. keys in script.json.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

LP_ROOT = Path.home() / '.faceless-shorts' / 'liveportrait'


def setup_lp():
    if not (LP_ROOT / 'src' / 'live_portrait_wrapper.py').exists():
        raise SystemExit(f'LivePortrait not found at {LP_ROOT}. Clone KwaiVGI/LivePortrait there first.')
    if str(LP_ROOT) not in sys.path:
        sys.path.insert(0, str(LP_ROOT))

    from src.config.crop_config import CropConfig
    from src.config.inference_config import InferenceConfig
    from src.live_portrait_wrapper import LivePortraitWrapper
    from src.utils.camera import get_rotation_matrix
    from src.utils.crop import paste_back, prepare_paste_back
    from src.utils.cropper import Cropper
    from src.utils.io import load_image_rgb

    inf_cfg = InferenceConfig(flag_force_cpu=False, flag_use_half_precision=True)
    crop_cfg = CropConfig(flag_force_cpu=True)
    cropper = Cropper(crop_cfg=crop_cfg)
    wrapper = LivePortraitWrapper(inference_cfg=inf_cfg)
    return wrapper, cropper, inf_cfg, crop_cfg, {
        'get_rotation_matrix': get_rotation_matrix,
        'prepare_paste_back': prepare_paste_back,
        'paste_back': paste_back,
        'load_image_rgb': load_image_rgb,
    }


def motion_curve(u: float, mood: str):
    """Return procedural smooth animation curves for u in [0, 1): pitch, yaw, roll (deg), blink [0..1], lip [0..1]."""
    tau = 2.0 * math.pi * u
    # Single clean realistic blink around u = 0.42 (duration ~14% of loop)
    blink = math.exp(-((u - 0.42) / 0.055) ** 2)
    # Secondary quick micro-blink near end on calm look
    if mood == 'calm':
        blink = max(blink, 0.85 * math.exp(-((u - 0.86) / 0.05) ** 2))

    if mood == 'pain':
        pitch = 1.3 * math.sin(tau) - 0.9 * math.exp(-((u - 0.25) / 0.18) ** 2)
        yaw = 2.0 * math.sin(tau)
        roll = 1.1 * math.cos(tau)
        lip = 0.0
    elif mood == 'calm':
        pitch = 1.0 * math.sin(tau * 2.0)
        yaw = 2.0 * math.sin(tau)
        roll = 0.9 * math.sin(tau - 0.6)
        lip = 0.0
    else:
        pitch = 1.1 * math.sin(tau)
        yaw = 1.8 * math.sin(tau)
        roll = 0.8 * math.cos(tau)
        lip = 0.0

    return pitch, yaw, roll, blink, lip


def animate_portrait(wrapper, cropper, inf_cfg, crop_cfg, fn, src_path: Path, fg_path: Path | None, mood: str, n_frames: int):
    img_rgb = fn['load_image_rgb'](str(src_path))
    crop_info = cropper.crop_source_image(img_rgb, crop_cfg)
    if crop_info is None:
        raise RuntimeError(f'No face detected in {src_path}')

    source_lmk = crop_info['lmk_crop']
    img_crop_256 = crop_info['img_crop_256x256']
    I_s = wrapper.prepare_source(img_crop_256)
    x_s_info = wrapper.get_kp_info(I_s)
    x_c_s = x_s_info['kp']
    f_s = wrapper.extract_feature_3d(I_s)
    x_s = wrapper.transform_keypoint(x_s_info)

    # Precompute closed-eye delta anchored cleanly to source character geometry (preserve exact cartoon/Pixar mouth)
    comb_eye_closed = wrapper.calc_combined_eye_ratio([[0.04]], source_lmk)
    eye_closed_delta = wrapper.retarget_eye(x_s, comb_eye_closed)

    mask_ori_float = fn['prepare_paste_back'](
        inf_cfg.mask_crop, crop_info['M_c2o'], dsize=(img_rgb.shape[1], img_rgb.shape[0])
    )
    # Isolate animated LivePortrait blend strictly to upper face (forehead, eyebrows, eyelids, upper nose)
    # so the artist's crisp drawn teeth, mouth, smile, chin, and collar remain 100% distortion-free.
    ys = np.where(mask_ori_float[:, :, 0] > 0.1)[0]
    if len(ys) > 10:
        y0, y1 = int(ys.min()), int(ys.max())
        cut_a = y0 + 0.50 * (y1 - y0)
        cut_b = y0 + 0.62 * (y1 - y0)
        yy = np.arange(mask_ori_float.shape[0], dtype=np.float32)[:, None, None]
        taper = np.clip((cut_b - yy) / max(1.0, cut_b - cut_a), 0.0, 1.0)
        taper = taper * taper * (3.0 - 2.0 * taper)  # smoothstep feather
        mask_ori_float = mask_ori_float * taper
        # ...and only the inner face across: LivePortrait re-renders at 512 px and smears thin edges, so ears,
        # temples and side hair stay the original pixels (they were the "broken ears" in close-ups).
        xs = np.where(mask_ori_float[:, :, 0] > 0.1)[1]
        if len(xs) > 10:
            x0, x1 = int(xs.min()), int(xs.max())
            w = max(1.0, x1 - x0)
            xx = np.arange(mask_ori_float.shape[1], dtype=np.float32)[None, :, None]
            side = np.minimum(xx - (x0 + 0.20 * w), (x1 - 0.20 * w) - xx) / (0.08 * w)
            side = np.clip(side, 0.0, 1.0)
            mask_ori_float = mask_ori_float * (side * side * (3.0 - 2.0 * side))
            top = np.clip((yy - (y0 + 0.12 * (y1 - y0))) / max(1.0, 0.08 * (y1 - y0)), 0.0, 1.0)
            mask_ori_float = mask_ori_float * (top * top * (3.0 - 2.0 * top))   # hairline stays original too
    # Feather mask softly for stylized 2D/3D art paste-back
    fg_alpha = None
    base_rgb = img_rgb
    if fg_path and fg_path.exists():
        fg_im = Image.open(fg_path).convert('RGBA')
        if fg_im.size != (img_rgb.shape[1], img_rgb.shape[0]):
            fg_im = fg_im.resize((img_rgb.shape[1], img_rgb.shape[0]), Image.Resampling.LANCZOS)
        fg_arr = np.array(fg_im)
        base_rgb = fg_arr[:, :, :3].copy()
        fg_alpha = fg_arr[:, :, 3]

    out_paths = []
    for i in range(n_frames):
        u = i / float(n_frames)
        _dpitch, _dyaw, _droll, blink, _lip = motion_curve(u, mood)

        # Keep head orientation locked to source frame so upper-face mask aligns pixel-seamlessly;
        # Three.js True-3D Camera Rig handles all 3D head parallax & motion in full 1080p.
        R_new = fn['get_rotation_matrix'](
            x_s_info['pitch'],
            x_s_info['yaw'],
            x_s_info['roll'],
        )
        exp_new = x_s_info['exp'].clone()
        if mood == 'pain':
            exp_new[:, 1:3, 1] -= 0.0055 * (0.5 + 0.5 * math.sin(2.0 * math.pi * u))
        elif mood == 'calm':
            exp_new[:, 1:3, 1] += 0.0030 * math.sin(2.0 * math.pi * u)

        x_d = x_s_info['scale'] * (x_c_s @ R_new + exp_new) + x_s_info['t']
        x_d[..., 2].fill_(0)
        if blink > 0.01:
            x_d = x_d + eye_closed_delta * float(blink)

        x_d = wrapper.stitching(x_s, x_d)
        out = wrapper.warp_decode(f_s, x_s, x_d)
        I_p = wrapper.parse_output(out['out'])[0]

        pasted = fn['paste_back'](I_p, crop_info['M_c2o'], base_rgb, mask_ori_float)
        out_p = src_path.with_name(f'{src_path.stem}_lp_{i:02d}.webp')
        if fg_alpha is not None:
            rgba = np.dstack([pasted, fg_alpha])
            Image.fromarray(rgba, 'RGBA').save(out_p, 'WEBP', quality=90, method=4)
        else:
            Image.fromarray(pasted, 'RGB').save(out_p, 'WEBP', quality=90, method=4)
        out_paths.append(out_p)

    return out_paths


def main():
    ap = argparse.ArgumentParser(description='Animate Hero face frames with LivePortrait on GPU')
    ap.add_argument('project', help='Project directory with script.json and assets/')
    ap.add_argument('--specs', default='1:pain,5:calm', help='Comma-separated key:mood pairs (pain|calm|neutral)')
    ap.add_argument('--frames', type=int, default=28, help='Loop frame count per portrait (default 28 @ ~10fps loop)')
    args = ap.parse_args()

    P = Path(args.project)
    sj = P / 'script.json'
    S = json.loads(sj.read_text(encoding='utf-8'))
    assets = S.get('assets') or {}

    wrapper, cropper, inf_cfg, crop_cfg, fn = setup_lp()
    for item in [x.strip() for x in args.specs.split(',') if x.strip()]:
        key, mood = (item.split(':', 1) + ['neutral'])[:2]
        if key not in assets:
            print(f'Skip {key}: not in script.json assets')
            continue
        src_p = P / assets[key]
        fg_p = (P / assets[f'{key}_fg']) if f'{key}_fg' in assets else None
        out_paths = animate_portrait(wrapper, cropper, inf_cfg, crop_cfg, fn, src_p, fg_p, mood, args.frames)
        for idx, op in enumerate(out_paths):
            assets[f'{key}_lp_{idx:02d}'] = op.relative_to(P).as_posix()
        print(f'LivePortrait [{key}:{mood}] -> {len(out_paths)} frames ({out_paths[0].name}..{out_paths[-1].name})', flush=True)

    S['assets'] = assets
    sj.write_text(json.dumps(S, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
