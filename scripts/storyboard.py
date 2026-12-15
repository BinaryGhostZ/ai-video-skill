"""Storyboard-first visuals: plan one picture per beat BEFORE generating any image, so every image is made for the
words it sits under, the light stays consistent inside each act, and nothing is held too long.

  scripts/py scripts/storyboard.py <project> check     timing table: each shot, when it starts, how long it holds,
                                                         the words spoken under it (uses data/lines.json + words.json
                                                         after voice.py/words.py, else estimates). Fails on holds
                                                         > 5 s, uncovered lines, bad references.
  scripts/py scripts/storyboard.py <project> prompts   assets/prompts.md + prompts.json: one ready prompt per image,
                                                         built from the channel style + character.json + the act's
                                                         light + the shot. Generate them IN ORDER, save each to
                                                         assets/raw/<id>.png (or .jpg/.webp).
  scripts/py scripts/storyboard.py <project> assets    raw images -> assets/<id>.jpg (1080x1920, colour-matched to
                                                         the act's first image), crop shots cut from their parent,
                                                         script.json "assets" updated, data/shotlist.json written,
                                                         review/keyframes.jpg contact sheet to LOOK AT before animating.

<project>/storyboard.json:
{
  "style": "3d",                                  channel look, one per channel (Fekra: "3d")
  "grade": 0.5,                                   0..1 how strongly images are colour-matched to their act
  "acts": {                                       2-4 acts; each keeps ONE light so cuts inside an act feel continuous
    "A": {"name": "hook", "light": "cool blue moonlight from a window on the left, dark navy room, soft teal rim light"},
    "B": {"name": "explain", "light": "dark studio, deep navy background, glowing cyan and red anatomy light"},
    "C": {"name": "fix", "light": "warm golden morning sunlight from the right, soft cream bedroom"}
  },
  "shots": [
    {"id": "s01", "line": 0, "act": "A", "type": "hero", "framing": "medium close-up",
     "shows": "the Hero presses both hands to his chest, a faint red glow under his hands", "emotion": "hurt, confused",
     "move": "push"},
    {"id": "s02", "line": 2, "act": "B", "type": "hero", "framing": "close-up on the hand",
     "shows": "the Hero's hand jerks back from a steaming hot mug", "emotion": "sudden pain"},
    {"id": "s03", "line": 2, "word": "القشرة", "act": "B", "type": "macro",
     "shows": "translucent glowing brain, one band in the middle (anterior cingulate) lit bright red"},
    {"id": "s04", "line": 3, "act": "B", "type": "crop", "from": "s02", "crop": {"x": 0.5, "y": 0.3, "zoom": 1.8},
     "move": "drift"},
    {"id": "s05", "line": 8, "act": "C", "type": "graphic", "note": "drawn in code: follow pill + CTA"}
  ]
}
type: hero (the Hero is in it; character refs attached) · macro (no person: an organ, object, place) ·
crop (a closer framing cut from an earlier image, no new generation) · graphic (drawn in code, no image).
A shot starts at its line ("line") or at a word in that line ("word"), and lasts until the next shot.
move (for shots.js): push · pull · drift · pan-left · pan-right · shake · still
"""
import argparse, json, re, sys
from pathlib import Path

HOLD_WARN, HOLD_MAX, HOLD_MIN = 3.5, 5.0, 0.8
W, H = 1080, 1920
TYPES = ('hero', 'macro', 'crop', 'graphic')
MOVES = ('push', 'pull', 'drift', 'pan-left', 'pan-right', 'shake', 'still')
STYLES = {
    '3d': ('Stylized 3D animated feature-film render: soft global illumination, gentle subsurface skin, rounded '
           'appealing shapes, shallow depth of field, clean uncluttered background, rich but controlled colour.'),
    '2d': ('Clean flat 2D vector illustration: bold simple shapes, thin dark outlines, soft cel shading, limited '
           'palette, plain uncluttered background.'),
}
COMPOSITION = ('Vertical 9:16 portrait frame. Main subject in the upper two-thirds of the frame; keep the bottom third '
               'simple and slightly darker because captions go there. Absolutely no text, letters, numbers, labels, '
               'logos, UI or watermark anywhere in the image.')


def norm(w):
    w = re.sub(r'[ً-ٰٟ]', '', w)
    w = w.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ة', 'ه').replace('ى', 'ي')
    return re.sub(r'[^\w]+', '', w.lower())


def load(P):
    sb_p = P / 'storyboard.json'
    if not sb_p.exists():
        raise SystemExit(f'No {sb_p}. Write it first (see the top of this file).')
    SB = json.loads(sb_p.read_text(encoding='utf-8'))
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    return SB, S


def timing(P, S):
    """line windows + words: real ones after voice.py/words.py, else estimated (~13 spoken chars/s)."""
    lp, wp = P / 'data/lines.json', P / 'data/words.json'
    if lp.exists():
        L = json.loads(lp.read_text(encoding='utf-8'))
        words = json.loads(wp.read_text(encoding='utf-8')) if wp.exists() else []
        return L['lines'], words, float(L['duration']), False
    lines, words, t = [], [], 0.25
    for i, ln in enumerate(S['lines']):
        toks = ln['text'].split()
        d = max(1.0, len(ln['text']) / 13.0)
        c = t
        for w in toks:
            wd = d * (len(w) + 1) / (len(ln['text']) + len(toks))
            words.append({'w': w, 'line': i, 's': round(c, 3), 'e': round(c + wd, 3)})
            c += wd
        lines.append({'i': i, 'text': ln['text'], 'start': round(t, 3), 'end': round(t + d, 3)})
        t += d + float(ln.get('gap', S.get('gap', 0.12)))
    return lines, words, t + 0.3, True


def plan(SB, S, P):
    """-> shots with at/end/hold/said, plus (errors, warnings)"""
    lines, words, dur, est = timing(P, S)
    errs, warns, seen = [], [], {}
    acts = SB.get('acts', {})
    shots = [dict(s) for s in SB.get('shots', [])]
    for k, sh in enumerate(shots):
        sid = sh.get('id') or f's{k + 1:02d}'
        sh['id'] = sid
        if sid in seen:
            errs.append(f'{sid}: duplicate id')
        seen[sid] = sh
        if sh.get('type') not in TYPES:
            errs.append(f'{sid}: type must be one of {TYPES}')
        if sh.get('act') not in acts:
            errs.append(f'{sid}: act "{sh.get("act")}" is not in "acts"')
        if sh.get('move', 'drift') not in MOVES:
            errs.append(f'{sid}: move must be one of {MOVES}')
        li = sh.get('line')
        if not isinstance(li, int) or not 0 <= li < len(lines):
            errs.append(f'{sid}: "line" must be a line index 0..{len(lines) - 1}')
            sh['at'] = 0.0
            continue
        sh['at'] = 0.0 if li == 0 and not sh.get('word') else round(max(0.0, lines[li]['start'] - 0.08), 3)
        if sh.get('word'):
            hit = [w for w in words if w['line'] == li and norm(w['w']).startswith(norm(sh['word']))]
            if hit:
                sh['at'] = round(max(0.0, hit[0]['s'] - 0.08), 3)
            else:
                errs.append(f'{sid}: word "{sh["word"]}" not found in line {li}')
        if sh['type'] in ('hero', 'macro') and not sh.get('shows'):
            errs.append(f'{sid}: a generated shot needs "shows" (what is in the picture)')
        if sh['type'] == 'crop':
            par = seen.get(sh.get('from'))
            if not par or par is sh or par.get('type') not in ('hero', 'macro'):
                errs.append(f'{sid}: "from" must name an EARLIER hero/macro shot')
    for a, b in zip(shots, shots[1:]):
        if b['at'] < a['at']:
            errs.append(f'{b["id"]}: starts before {a["id"]} (shots must be in time order)')
    for k, sh in enumerate(shots):
        sh['end'] = round(shots[k + 1]['at'] if k + 1 < len(shots) else dur, 3)
        sh['hold'] = round(sh['end'] - sh['at'], 2)
        sh['said'] = ' '.join(w['w'] for w in words if sh['at'] <= w['s'] < sh['end'])
        moving = sh.get('move', 'drift') != 'still'
        if sh['hold'] > HOLD_MAX:
            errs.append(f'{sh["id"]}: held {sh["hold"]} s (max {HOLD_MAX}): split it, add a crop or a word-timed shot')
        elif sh['hold'] > HOLD_WARN + (0.5 if moving else 0):
            warns.append(f'{sh["id"]}: held {sh["hold"]} s: a new picture every 2-3.5 s keeps viewers')
        if sh['hold'] < HOLD_MIN:
            warns.append(f'{sh["id"]}: only {sh["hold"]} s on screen: too short to read')
    if shots and shots[0]['at'] > 0.01:
        errs.append('the first shot must start at 0 (line 0, no "word"): the first frame is the hook')
    covered = {s['line'] for s in shots if isinstance(s.get('line'), int)}
    for ln in lines:
        if ln['i'] not in covered and not any(s['at'] <= ln['start'] < s['end'] and s['end'] - ln['start'] > 0.3
                                               for s in shots):
            warns.append(f'line {ln["i"]} has no shot of its own')
    changes = sum(1 for a, b in zip(shots, shots[1:]) if a.get('act') != b.get('act'))
    if changes > len(acts) + 1:
        warns.append(f'{changes} act changes for {len(acts)} acts: jumping between lights looks like separate videos')
    if est:
        warns.append('timing is ESTIMATED (no data/lines.json yet): re-run check after voice.py + words.py')
    return shots, errs, warns


def cmd_check(P, SB, S):
    shots, errs, warns = plan(SB, S, P)
    print(f'{"shot":5} {"act":3} {"type":7} {"at":>6} {"hold":>5}  words under it  |  picture')
    for sh in shots:
        pic = sh.get('shows') or (f'crop of {sh.get("from")}' if sh.get('type') == 'crop' else sh.get('note', ''))
        flag = '!' if sh['hold'] > HOLD_WARN else ' '
        print(f'{sh["id"]:5} {sh.get("act", "?"):3} {sh.get("type", "?"):7} {sh["at"]:6.2f} {sh["hold"]:5.2f}{flag} '
              f'{sh["said"][:60]}  |  {pic[:70]}')
    n = len(shots)
    total = shots[-1]['end'] if shots else 0
    print(f'\n{n} shots in {total:.1f} s = one every {total / max(1, n):.1f} s')
    for w in warns:
        print('[WARN]', w)
    for e in errs:
        print('[FAIL]', e)
    if errs:
        sys.exit(2)
    print('[OK] storyboard')
    return shots


def character_block(P):
    for p in (P / 'assets/character.json', Path(__file__).resolve().parent.parent / 'assets/character.json'):
        if p.exists():
            c = json.loads(p.read_text(encoding='utf-8'))
            i = c.get('identity', {})
            if any(str(v).startswith('<') for v in i.values()):
                print(f'[WARN] {p}: fill in the Hero "identity" (it still has <placeholders>)')
            return (f'The Hero (exactly as in the reference images, same face, proportions and colours): {i.get("age", "")}, '
                    f'{i.get("hair", "")}, {i.get("face", "")}, wearing {i.get("clothing", "")}.'), c
    return 'The Hero exactly as in the reference images.', {}


def cmd_prompts(P, SB, S):
    shots, errs, _ = plan(SB, S, P)
    if errs:
        for e in errs:
            print('[FAIL]', e)
        sys.exit(2)
    hero, char = character_block(P)
    style = SB.get('style', '3d')
    refs_hero = [char.get('reference_images', {}).get(style)] if char else []
    sheet = char.get('reference_images', {}).get(f'{style}_sheet') if char else None
    refs_hero = [r for r in refs_hero + [sheet] if r]
    out, md = {}, [f'# Image prompts: {S.get("title", P.name)}\n',
                   'Generate IN ORDER, one image per prompt, vertical 9:16 at the highest resolution offered. '
                   'Attach the listed reference images. Save each as `assets/raw/<id>.png`.',
                   'After the FIRST image of each act looks right, attach it too (as the act reference) for the rest '
                   'of that act, so light and colour stay the same.\n']
    if style == '3d' and not sheet:
        md.append('> No character sheet yet (`reference_images.3d_sheet` in character.json). Make it once: '
                  '"Character turnaround sheet of the Hero from the reference: front, three-quarter left, '
                  'three-quarter right, back, and a close-up of the face; neutral grey background, even studio light, '
                  'same render style, no text." Save as assets/fekra_hero_3d_sheet.jpg and add it to character.json.\n')
    act_anchor = {}
    for sh in shots:
        if sh['type'] not in ('hero', 'macro'):
            continue
        act = SB['acts'][sh['act']]
        parts = [STYLES.get(style, STYLES['3d'])]
        if sh['type'] == 'hero':
            parts.append(hero)
            if sh.get('emotion'):
                parts.append(f'Expression and body language: {sh["emotion"]}.')
            parts.append('No other people unless written in this prompt.')
        parts += [f'Shot: {sh.get("framing", "medium shot" if sh["type"] == "hero" else "close-up, shallow depth of field")}. {sh["shows"]}.', f'Lighting and colour: {act["light"]}.',
                  COMPOSITION]
        anchor = act_anchor.setdefault(sh['act'], sh['id'])
        refs = (refs_hero if sh['type'] == 'hero' else []) + \
               ([f'assets/raw/{anchor}.* (act {sh["act"]} light/colour reference)'] if anchor != sh['id'] else [])
        prompt = ' '.join(p.strip() for p in parts)
        out[sh['id']] = {'prompt': prompt, 'refs': refs, 'save_as': f'assets/raw/{sh["id"]}.png', 'act': sh['act'],
                         'line': sh['line'], 'said': sh['said']}
        md += [f'## {sh["id"]} · act {sh["act"]} · line {sh["line"]} · {sh["hold"]} s',
               f'Under: «{sh["said"]}»', f'Refs: {", ".join(refs) or "none"}', '```', prompt, '```', '']
    (P / 'assets').mkdir(exist_ok=True)
    (P / 'assets/raw').mkdir(exist_ok=True)
    (P / 'assets/prompts.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
    (P / 'assets/prompts.md').write_text('\n'.join(md), encoding='utf-8')
    print(f'{len(out)} prompts -> {P / "assets/prompts.md"} (save images to assets/raw/<id>.png)')


def find_raw(P, sid):
    for ext in ('png', 'jpg', 'jpeg', 'webp'):
        p = P / 'assets/raw' / f'{sid}.{ext}'
        if p.exists():
            return p
    return None


def cover(img, w=W, h=H):
    """centre-crop to w:h then resize; returns (image, scale used)"""
    from PIL import Image
    r = img.width / img.height
    if r > w / h:
        nw = int(img.height * w / h)
        img = img.crop(((img.width - nw) // 2, 0, (img.width - nw) // 2 + nw, img.height))
    else:
        nh = int(img.width * h / w)
        img = img.crop((0, (img.height - nh) // 2, img.width, (img.height - nh) // 2 + nh))
    return img.resize((w, h), Image.LANCZOS), w / img.width


def grade_to(img, ref, strength):
    """move img's LAB mean/std toward ref's (Reinhard colour transfer), blended by strength"""
    import cv2, numpy as np
    a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2LAB).astype(np.float32)
    b = cv2.cvtColor(np.asarray(ref), cv2.COLOR_RGB2LAB).astype(np.float32)
    am, asd = a.reshape(-1, 3).mean(0), a.reshape(-1, 3).std(0) + 1e-3
    bm, bsd = b.reshape(-1, 3).mean(0), b.reshape(-1, 3).std(0) + 1e-3
    t = (a - am) * (bsd / asd) + bm
    out = np.clip(a + (t - a) * strength, 0, 255).astype(np.uint8)
    from PIL import Image
    return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_LAB2RGB))


def cmd_assets(P, SB, S):
    from PIL import Image, ImageDraw
    shots, errs, warns = plan(SB, S, P)
    if errs:
        for e in errs:
            print('[FAIL]', e)
        sys.exit(2)
    strength = float(SB.get('grade', 0.5))
    missing, final, anchors, notes = [], {}, {}, {}
    for sh in shots:
        sid = sh['id']
        if sh['type'] in ('hero', 'macro'):
            rp = find_raw(P, sid)
            if not rp:
                missing.append(sid)
                continue
            im = Image.open(rp).convert('RGB')
            r = im.width / im.height
            if r > 0.75:
                errs.append(f'{sid}: raw image is {im.width}x{im.height} (landscape/square). Regenerate it vertical '
                            '9:16: a wide image in a tall video leaves half the screen empty.')
                continue
            if abs(r - W / H) > 0.03:
                notes[sid] = f'{im.width}x{im.height}: edges cropped to 9:16'
            img, sc = cover(im)
            if sc > 1.15:
                warns.append(f'{sid}: raw is {im.width}x{im.height}, enlarged x{sc:.2f} (soft): run upscale.py first')
            if sh['act'] in anchors:
                img = grade_to(img, anchors[sh['act']], strength)
            else:
                anchors[sh['act']] = img
            final[sid] = img
        elif sh['type'] == 'crop':
            par = next(s for s in shots if s['id'] == sh['from'])
            rp = find_raw(P, par['id'])
            if not rp:
                missing.append(f'{sid} (needs {par["id"]})')
                continue
            raw = Image.open(rp).convert('RGB')        # crop from the raw pixels (sharper than the 1080 frame)
            bw, bh = (raw.width, round(raw.width * H / W)) if raw.width / raw.height <= W / H else (round(raw.height * W / H), raw.height)
            base, _ = cover(raw, bw, bh)
            c = sh.get('crop', {})
            z = max(1.0, float(c.get('zoom', 1.6)))
            cw, ch = base.width / z, base.height / z
            x0 = min(max(0, float(c.get('x', 0.5)) * base.width - cw / 2), base.width - cw)
            y0 = min(max(0, float(c.get('y', 0.4)) * base.height - ch / 2), base.height - ch)
            crop = base.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
            sc = W / crop.width
            if sc > 1.6:
                warns.append(f'{sid}: crop enlarged x{sc:.2f} from {par["id"]}: upscale {par["id"]} or zoom less')
            img = crop.resize((W, H), Image.LANCZOS)
            if sh['act'] in anchors:
                img = grade_to(img, anchors[sh['act']], strength)
            final[sid] = img
    if missing:
        print('Missing raw images (assets/raw/<id>.png): ' + ', '.join(missing))
        if not final:
            sys.exit(2)
    for sid, img in final.items():
        img.save(P / 'assets' / f'{sid}.jpg', quality=92)
    amap = S.setdefault('assets', {})
    for sid in final:
        amap[sid] = f'assets/{sid}.jpg'
    (P / 'script.json').write_text(json.dumps(S, indent=2, ensure_ascii=False), encoding='utf-8')
    sl = [{k: sh.get(k) for k in ('id', 'act', 'type', 'line', 'move', 'at', 'end', 'hold', 'said')} |
          {'asset': f'assets/{sh["id"]}.jpg' if sh['id'] in final else None, 'move': sh.get('move', 'drift')}
          for sh in shots]
    (P / 'data').mkdir(exist_ok=True)
    (P / 'data/shotlist.json').write_text(json.dumps(sl, indent=1, ensure_ascii=False), encoding='utf-8')

    # contact sheet: one row per act, in time order, warnings in red
    tw, th = 216, 384
    rows = {}
    for sh in shots:
        rows.setdefault(sh['act'], []).append(sh)
    cols = max(len(v) for v in rows.values())
    sheet = Image.new('RGB', (cols * (tw + 8) + 8, len(rows) * (th + 52) + 8), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    for r, (act, row) in enumerate(rows.items()):
        for c, sh in enumerate(row):
            x, y = 8 + c * (tw + 8), 8 + r * (th + 52)
            if sh['id'] in final:
                sheet.paste(final[sh['id']].resize((tw, th)), (x, y + 44))
                k = tw / W              # YouTube Shorts UI zones (top 150, bottom 350, right 150 px at 1080x1920)
                for box in ((x, y + 44, x + tw, y + 44 + 150 * k),
                            (x, y + 44 + th - 350 * k, x + tw, y + 44 + th),
                            (x + tw - 150 * k, y + 44, x + tw, y + 44 + th)):
                    d.rectangle(box, outline=(255, 70, 70), width=1)
            else:
                d.rectangle((x, y + 44, x + tw, y + 44 + th), outline=(90, 90, 90))
                d.text((x + 8, y + 60), sh['type'], fill=(160, 160, 160))
            bad = sh['hold'] > HOLD_WARN or sh['id'] in notes
            d.text((x, y + 2), f'{sh["id"]} act {act} L{sh["line"]}', fill=(255, 255, 255))
            d.text((x, y + 20), f'{sh["at"]:.1f}s +{sh["hold"]:.1f}s', fill=(255, 90, 90) if bad else (150, 220, 150))
    (P / 'review').mkdir(exist_ok=True)
    sheet.save(P / 'review/keyframes.jpg', quality=88)
    for sid, n in notes.items():
        print(f'[NOTE] {sid}: {n}')
    for w in warns:
        print('[WARN]', w)
    for e in errs:
        print('[FAIL]', e)
    print(f'{len(final)} images -> assets/<id>.jpg · data/shotlist.json · LOOK AT review/keyframes.jpg '
          '(one row per act: same light along a row, the Hero identical everywhere; red boxes = YouTube UI, '
          'keep faces and key objects out of them)')
    if errs:
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description='Storyboard-first visuals (see the top of this file)')
    ap.add_argument('project')
    ap.add_argument('cmd', choices=('check', 'prompts', 'assets'))
    a = ap.parse_args()
    P = Path(a.project)
    SB, S = load(P)
    {'check': cmd_check, 'prompts': cmd_prompts, 'assets': cmd_assets}[a.cmd](P, SB, S)


if __name__ == '__main__':
    main()
