"""What viewers actually did with a published video, mapped back onto its shots, so the next storyboard learns from it.
Read-only access to your own channel (YouTube Analytics API + Data API).

One-time setup (~5 min):
  1. console.cloud.google.com → new project → enable "YouTube Analytics API" and "YouTube Data API v3".
  2. APIs & Services → OAuth consent screen (External, add yourself as a test user) → Credentials →
     Create credentials → OAuth client ID → Desktop app → download JSON → save as ~/.faceless-shorts/client_secret.json
  3. scripts/py -m pip install google-auth-oauthlib requests
  The first run opens a browser sign-in; the token is kept in ~/.faceless-shorts/youtube_token.json.

  scripts/py scripts/analytics.py --list                     your latest uploads (id · date · title)
  scripts/py scripts/analytics.py <project> --video <id>     link a project to its upload (saved in script.json) + report
  scripts/py scripts/analytics.py <project>                  refresh the report (renders/analytics.md)
  scripts/py scripts/analytics.py --report                   every analysed video side by side: which hooks hold

Retention numbers are YouTube's audienceWatchRatio: the share of viewers still watching at that point. On Shorts it
can go above 1 (replays, loops). A steep drop during a shot = that picture/line lost people.
"""
import argparse, json, os, sys
from datetime import date
from pathlib import Path

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
SECRET, TOKEN, LOG = HOME / 'client_secret.json', HOME / 'youtube_token.json', HOME / 'analytics_log.json'
SCOPES = ['https://www.googleapis.com/auth/yt-analytics.readonly', 'https://www.googleapis.com/auth/youtube.readonly']
YTA, YTD = 'https://youtubeanalytics.googleapis.com/v2/reports', 'https://www.googleapis.com/youtube/v3'


def session():
    try:
        from google.auth.transport.requests import AuthorizedSession, Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        raise SystemExit('missing: scripts/py -m pip install google-auth-oauthlib requests')
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and not creds.valid and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not SECRET.exists():
            raise SystemExit(f'No {SECRET}: see the setup steps at the top of this file.')
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding='utf-8')
    return AuthorizedSession(creds)


def get(s, url, **params):
    r = s.get(url, params=params)
    if r.status_code != 200:
        raise RuntimeError(f'{r.status_code}: {r.text[:300]}')
    return r.json()


def rows(s, video, start, metrics, dimensions=None):
    p = dict(ids='channel==MINE', startDate=start, endDate=date.today().isoformat(), metrics=metrics,
             filters=f'video=={video}')
    if dimensions:
        p['dimensions'] = dimensions
    j = get(s, YTA, **p)
    names = [h['name'] for h in j.get('columnHeaders', [])]
    return [dict(zip(names, r)) for r in j.get('rows', [])]


def uploads(s, n=25):
    ch = get(s, f'{YTD}/channels', part='contentDetails', mine='true')
    pl = ch['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    items = get(s, f'{YTD}/playlistItems', part='snippet,contentDetails', playlistId=pl, maxResults=n)['items']
    return [(i['contentDetails']['videoId'], i['contentDetails'].get('videoPublishedAt', '')[:10], i['snippet']['title'])
            for i in items]


def watch_at(curve, x):
    """linear interpolation of audienceWatchRatio at elapsed ratio x"""
    if not curve:
        return None
    if x <= curve[0][0]:
        return curve[0][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / max(1e-9, x1 - x0)
    return curve[-1][1]


def units(P, S):
    """the shots (data/shotlist.json) or, without a storyboard, the lines"""
    sl, lj = P / 'data/shotlist.json', P / 'data/lines.json'
    dur = json.loads(lj.read_text(encoding='utf-8'))['duration'] if lj.exists() else None
    if sl.exists():
        return [(s['id'], s['at'], s['end'], s.get('said', '')) for s in json.loads(sl.read_text(encoding='utf-8'))], dur
    if lj.exists():
        L = json.loads(lj.read_text(encoding='utf-8'))['lines']
        return [(f'L{ln["i"]}', ln['start'], (L[k + 1]['start'] if k + 1 < len(L) else dur), ln['text'])
                for k, ln in enumerate(L)], dur
    return [], dur


def analyse(P, s, video):
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    meta = get(s, f'{YTD}/videos', part='snippet,contentDetails', id=video)['items']
    if not meta:
        raise SystemExit(f'video {video} not found on your channel')
    published = meta[0]['snippet']['publishedAt'][:10]
    stats = {}
    for metrics in ('views,engagedViews,averageViewDuration,averageViewPercentage', 'likes,comments,shares,subscribersGained'):
        try:
            r = rows(s, video, published, metrics)
            stats.update(r[0] if r else {})
        except RuntimeError as e:
            print(f'[WARN] {metrics}: {e}')
    curve = [(float(r['elapsedVideoTimeRatio']), float(r['audienceWatchRatio']), float(r.get('relativeRetentionPerformance') or 0))
             for r in rows(s, video, published, 'audienceWatchRatio,relativeRetentionPerformance', 'elapsedVideoTimeRatio')]
    curve.sort()
    xy = [(x, y) for x, y, _ in curve]
    us, dur = units(P, S)
    dur = dur or float(stats.get('averageViewDuration', 0)) / max(0.01, float(stats.get('averageViewPercentage', 100)) / 100)
    shots = []
    for sid, a, b, said in us:
        wa, wb = watch_at(xy, a / dur), watch_at(xy, min(b, dur) / dur)
        if wa is None:
            continue
        shots.append({'id': sid, 'at': round(a, 2), 'end': round(b, 2), 'watch_start': round(wa, 3), 'watch_end': round(wb, 3),
                      'drop_per_s': round((wa - wb) / max(0.3, b - a), 3), 'said': said})
    hook = {'line0': S['lines'][0]['text'] if S.get('lines') else '', 'watch_at_3s': round(watch_at(xy, 3 / dur), 3) if xy else None}
    worst = sorted(shots, key=lambda x: -x['drop_per_s'])[:3]
    rel = round(sum(r for _, _, r in curve) / len(curve), 3) if curve else None
    rec = {'video': video, 'project': P.name, 'title': meta[0]['snippet']['title'], 'published': published,
           'duration': round(dur, 1), 'stats': stats, 'relative_retention': rel, 'hook': hook, 'shots': shots,
           'storyboard': (P / 'data/shotlist.json').exists(), 'updated': date.today().isoformat()}
    (P / 'data').mkdir(exist_ok=True)
    (P / 'data/retention.json').write_text(json.dumps({'curve': curve, **rec}, indent=1, ensure_ascii=False), encoding='utf-8')
    log = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else {}
    log[video] = {k: v for k, v in rec.items() if k != 'shots'} | {'worst': worst}
    LOG.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding='utf-8')

    st = stats
    md = [f'# {rec["title"]}', f'{video} · published {published} · {rec["duration"]} s', '',
          f'- Views: {st.get("views", "?")} (engaged: {st.get("engagedViews", "?")})',
          f'- Average watched: {st.get("averageViewPercentage", "?")}% ({st.get("averageViewDuration", "?")} s)',
          f'- Still watching at 3 s: {hook["watch_at_3s"]}  ← the hook score',
          f'- Retention vs similar-length videos: {rel} (0.5 = median)',
          f'- Likes {st.get("likes", "?")} · comments {st.get("comments", "?")} · shares {st.get("shares", "?")} · '
          f'subscribers +{st.get("subscribersGained", "?")}', '',
          '## Where people left (biggest drop per second)']
    md += [f'- **{w["id"]}** {w["at"]}–{w["end"]} s: {w["watch_start"]} → {w["watch_end"]} · «{w["said"]}»' for w in worst]
    md += ['', '## Every shot', '| shot | time | watching | drop/s | words |', '|---|---|---|---|---|']
    md += [f'| {x["id"]} | {x["at"]}–{x["end"]} | {x["watch_start"]}→{x["watch_end"]} | {x["drop_per_s"]} | {x["said"][:50]} |'
           for x in shots]
    (P / 'renders').mkdir(exist_ok=True)
    (P / 'renders/analytics.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('\n'.join(md[:9]) + '\n' + '\n'.join(md[9:9 + len(worst) + 1]))
    print(f'\n-> {P / "renders/analytics.md"} · log: {LOG}')


def report():
    if not LOG.exists():
        raise SystemExit('Nothing analysed yet: run analytics.py <project> first.')
    log = sorted(json.loads(LOG.read_text(encoding='utf-8')).values(),
                 key=lambda r: -float(r['stats'].get('averageViewPercentage') or 0))
    print(f'{"avg %":>6} {"@3s":>5} {"views":>7} {"dur":>5} sb  hook (line 0)')
    for r in log:
        st = r['stats']
        print(f'{float(st.get("averageViewPercentage") or 0):6.1f} {r["hook"]["watch_at_3s"] or 0:5.2f} '
              f'{int(st.get("views") or 0):7d} {r["duration"]:5.1f} {"y " if r.get("storyboard") else "n "}  {r["hook"]["line0"][:60]}')
    print('\nUse the top rows as the model for the next hook; look at each video\'s "worst" shots before the next storyboard.')


def main():
    ap = argparse.ArgumentParser(description='Retention per shot for a published video (see the top of this file)')
    ap.add_argument('project', nargs='?')
    ap.add_argument('--video', help='YouTube video id of this project (saved into script.json "publish.youtube_id")')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--report', action='store_true')
    a = ap.parse_args()
    if a.report:
        return report()
    s = session()
    if a.list:
        for vid, d, t in uploads(s):
            print(f'{vid}  {d}  {t}')
        return
    if not a.project:
        ap.error('give a project folder (or --list / --report)')
    P = Path(a.project)
    sj = P / 'script.json'
    S = json.loads(sj.read_text(encoding='utf-8'))
    video = a.video or (S.get('publish') or {}).get('youtube_id')
    if not video:
        raise SystemExit('Which upload is this? run with --video <id> (see --list)')
    if a.video:
        S.setdefault('publish', {})['youtube_id'] = a.video
        sj.write_text(json.dumps(S, indent=2, ensure_ascii=False), encoding='utf-8')
    analyse(P, s, video)


if __name__ == '__main__':
    sys.exit(main())
