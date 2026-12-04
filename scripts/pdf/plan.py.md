# scripts/pdf/plan.py

各階平面図（CAD出力PDF）の汎用処理。**必須**。

```python
# -*- coding: utf-8 -*-
"""CAD出力PDF（ベクトル）の各階平面図から、外周の壁線と建具記号を通り芯座標で読む汎用部品。

SKILL.md 手順2（各階平面図による外周形状と壁長さ）と手順6（開口の面×階への割付け）用。
・通り芯記号の文字から原点と縮尺を求める（ページごとに取り直す。図の配置は階ごとにずれる）
・太線だけを通り芯座標に変換し、同一直線上の線分を小さい許容でつなぐ
・面ごとの壁の延長を一覧にする
・建具記号（AW-1 等。記号と番号が別の文字になっていても組にする）を座標に直し、面×階に割り付ける
・範囲判定の画像を描く

座標系: X＝桁行方向（右が＋）、d＝梁間方向（図面の上が＋）。単位 mm。

    pip install pymupdf matplotlib
使い方は末尾の __main__ を参照。
"""
import collections
import itertools
import re
import unicodedata

import pymupdf


def _norm(s):
    return unicodedata.normalize('NFKC', s).strip()


def spans(page):
    """ページ内の文字 [(text(NFKC), cx, cy, size), ...]。丸囲み数字も NFKC で 1,2,... になる。"""
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                t = _norm(s['text'])
                if t:
                    x0, y0, x1, y1 = s['bbox']
                    out.append((t, (x0 + x1) / 2, (y0 + y1) / 2, s['size']))
    return out


# ---------------------------------------------------------------- 原点と縮尺
def _fit(pairs):
    """[(pt, mm)] → (a, b, 最大残差mm)  mm = a*pt + b"""
    n = len(pairs)
    sx = sum(p for p, _ in pairs); sy = sum(m for _, m in pairs)
    sxx = sum(p * p for p, _ in pairs); sxy = sum(p * m for p, m in pairs)
    a = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    b = (sy - a * sx) / n
    return a, b, max(abs(a * p + b - m) for p, m in pairs)


def _robust(cands, tol_mm):
    """cands: {label: (mm, [pt候補...])}。通り芯記号は両端に出るほか、表題欄などにも同じ文字がある。
    2ラベルの組で直線を仮定し、最も多くのラベルが残差 tol_mm 以内に乗る組合せを採る。"""
    labels = [k for k, (_, pts) in cands.items() if pts]
    best = None
    for la, lb in itertools.combinations(labels, 2):
        ma, pa_ = cands[la]; mb, pb_ = cands[lb]
        for pa in set(round(p, 1) for p in pa_):
            for pb in set(round(p, 1) for p in pb_):
                if abs(pa - pb) < 1e-6:
                    continue
                a = (mb - ma) / (pb - pa); b = ma - a * pa
                used = []
                for k in labels:
                    m, pts = cands[k]
                    p = min(pts, key=lambda q: abs(a * q + b - m))
                    if abs(a * p + b - m) <= tol_mm:
                        used.append((p, m, k))
                if best is None or len(used) > len(best):
                    best = used
    if not best or len(best) < 2:
        raise ValueError('通り芯記号が2つ以上見つからない。ラベルの表記（全角・丸囲み）と grid の指定を確認する')
    a, b, res = _fit([(p, m) for p, m, _ in best])
    return a, b, res, sorted(k for _, _, k in best)


def calibrate(page, xgrid, ygrid, tol_mm=150, size_range=(3, 30)):
    """通り芯記号の文字位置から 図面pt→通り芯座標mm の一次変換を求める。
    xgrid: {'1': 0, '9': 8000, ...}   桁行方向の通り芯（左→右）とその座標（mm）
    ygrid: {'A': 0, 'B': 7500, ...}   梁間方向の通り芯とその座標（上が＋）
    戻り値 dict(ax,bx,ay,by,res_x,res_y,used_x,used_y,scale_x,scale_y)
      X = ax*x + bx,  d = ay*y + by   （PDFは下向きが＋なので ay は負になる）
    縮尺表記は信用せず、必ず scale_x と scale_y が一致する（差1%未満）ことを確かめる。"""
    sp = [s for s in spans(page) if size_range[0] <= s[3] <= size_range[1]]
    cx = {k: (v, [s[1] for s in sp if s[0] == _norm(k)]) for k, v in xgrid.items()}
    cy = {k: (v, [s[2] for s in sp if s[0] == _norm(k)]) for k, v in ygrid.items()}
    ax, bx, rx, ux = _robust(cx, tol_mm)
    ay, by, ry, uy = _robust(cy, tol_mm)
    return dict(ax=ax, bx=bx, ay=ay, by=by, res_x=rx, res_y=ry, used_x=ux, used_y=uy,
                scale_x=abs(ax), scale_y=abs(ay))


def check(cal, tol=0.01):
    """縦横の縮尺が一致しているか。(一致したか, 相対差)"""
    dev = abs(cal['scale_x'] - cal['scale_y']) / max(cal['scale_x'], cal['scale_y'])
    return dev < tol, dev


def from_origin(ox, oy, mm_per_pt):
    """原点（通り芯交点のpt座標）と縮尺が分かっているときの変換。"""
    return dict(ax=mm_per_pt, bx=-ox * mm_per_pt, ay=-mm_per_pt, by=oy * mm_per_pt,
                res_x=0, res_y=0, used_x=[], used_y=[], scale_x=mm_per_pt, scale_y=mm_per_pt)


def to_mm(cal, x, y):
    return cal['ax'] * x + cal['bx'], cal['ay'] * y + cal['by']


def to_pt(cal, X, d):
    return (X - cal['bx']) / cal['ax'], (d - cal['by']) / cal['ay']


# ---------------------------------------------------------------- 壁線
def walls(page, cal, box=None, min_width=0.4, tol=3, min_len=300, axis_eps=0.06):
    """太線（線幅 min_width 以上）の水平・垂直線を通り芯座標に直し、同一直線上をつなぐ。
    box: (X0, X1, d0, d1) mm で対象範囲を絞る（隣棟を外す）。
    tol: つなぐ隙間の許容（mm）。大きくすると別の壁が1本に見えるので 2〜3mm にとどめる。
    戻り値 {'H': [(d, X始, X終, 長さ)], 'V': [(X, d始, d終, 長さ)]}  長さ min_len 以上のみ。
    壁の内外2本の線が両方出る。外壁面は外側の線を採る（犬走りの縁など壁でない線に注意）。"""
    H = collections.defaultdict(list); V = collections.defaultdict(list)
    for pa in page.get_drawings():
        if (pa.get('width') or 0) < min_width:
            continue
        for it in pa['items']:
            if it[0] == 'l':
                ls = [(it[1], it[2])]
            elif it[0] == 're':
                r = it[1]
                c = [pymupdf.Point(r.x0, r.y0), pymupdf.Point(r.x1, r.y0),
                     pymupdf.Point(r.x1, r.y1), pymupdf.Point(r.x0, r.y1)]
                ls = [(c[k], c[(k + 1) % 4]) for k in range(4)]
            else:
                continue
            for a, b in ls:
                Xa, da = to_mm(cal, a.x, a.y); Xb, db = to_mm(cal, b.x, b.y)
                if box and not all(box[0] <= X <= box[1] and box[2] <= d <= box[3]
                                   for X, d in ((Xa, da), (Xb, db))):
                    continue
                if abs(a.y - b.y) < axis_eps and abs(a.x - b.x) > axis_eps:
                    H[round((da + db) / 2)].append((round(min(Xa, Xb)), round(max(Xa, Xb))))
                elif abs(a.x - b.x) < axis_eps and abs(a.y - b.y) > axis_eps:
                    V[round((Xa + Xb) / 2)].append((round(min(da, db)), round(max(da, db))))

    def merge(dct):
        # 座標が1〜2mmずれた同じ壁線もまとめる
        keys = sorted(dct)
        groups = []
        for k in keys:
            if groups and k - groups[-1][-1] <= 2:
                groups[-1].append(k)
            else:
                groups.append([k])
        out = []
        for g in groups:
            sp = sorted(s for k in g for s in dct[k])
            c = round(sum(g) / len(g))
            cur = list(sp[0])
            for s, e in sp[1:]:
                if s <= cur[1] + tol:
                    cur[1] = max(cur[1], e)
                else:
                    out.append((c, cur[0], cur[1], cur[1] - cur[0])); cur = [s, e]
            out.append((c, cur[0], cur[1], cur[1] - cur[0]))
        return [o for o in out if o[3] >= min_len]
    return {'H': merge(H), 'V': merge(V)}


def outer(w, side, span=None, skip=(), min_piece=100):
    """外周の各区間で最も外側にある壁線を拾う（面ごとの壁延長の下書き）。
    side: 'S'（d最小側）'N'（d最大側）'W'（X最小側）'E'（X最大側）
    span: 区間を絞る (始, 終) mm。
    skip: 壁でないと分かった線の座標（犬走りの縁・庇先端など）を除く（±5mm）。例 skip=(-1199,)
    min_piece: これより短い小区間は捨てる（線の端の食い違いで出る数十mmの切れ端）。
    戻り値 [(座標, 始, 終, 長さ)]。必ず図と立面で確かめ、壁でない線（犬走り・植栽・隣棟）を除くこと。"""
    lines = [l for l in (w['H'] if side in 'SN' else w['V']) if all(abs(l[0] - k) > 5 for k in skip)]
    if span:
        lines = [l for l in lines if l[2] > span[0] and l[1] < span[1]]
    # 区間の端点で切って、各小区間ごとに最も外側の線を選ぶ
    cuts = sorted(set([l[1] for l in lines] + [l[2] for l in lines]))
    pick = []
    for a, b in zip(cuts, cuts[1:]):
        m = (a + b) / 2
        cand = [l for l in lines if l[1] <= m <= l[2]]
        if not cand:
            continue
        l = min(cand, key=lambda q: q[0]) if side in 'SW' else max(cand, key=lambda q: q[0])
        if pick and pick[-1][0] == l[0] and pick[-1][2] == a:
            pick[-1] = (l[0], pick[-1][1], b, b - pick[-1][1])
        else:
            pick.append((l[0], a, b, b - a))
    if span:
        pick = [(c, max(s, span[0]), min(e, span[1]), min(e, span[1]) - max(s, span[0])) for c, s, e, _ in pick]
    return [q for q in pick if q[3] >= min_piece]


def print_walls(w, min_len=500):
    print('--- 垂直線（X 一定）')
    for c, s, e, L in sorted(w['V']):
        if L >= min_len:
            print(f'  X={c:8d}  d={s:8d}〜{e:8d}  L={L:7d}')
    print('--- 水平線（d 一定）')
    for c, s, e, L in sorted(w['H']):
        if L >= min_len:
            print(f'  d={c:8d}  X={s:8d}〜{e:8d}  L={L:7d}')


# ---------------------------------------------------------------- 建具記号
def marks(page, cal, prefixes=('AW', 'SD', 'SG', 'AD', 'SS', 'SW', 'WW'), dx=4.0, dy=8.0, box=None):
    """建具記号を通り芯座標で返す [(記号, X, d)]。
    「AW-1」と1つの文字の場合と、「AW」と番号「1」が上下に別の文字になっている場合の両方を拾う
    （番号は記号の真下 dx pt 以内・dy pt 以内の、いちばん近いもの）。
    記号は壁の外側に置かれるので、位置で面を判定できる（assign）。引出線の先で確かめること。"""
    sp = spans(page)
    pre = '|'.join(prefixes)
    out = []
    one = re.compile(rf'^({pre})[-‐－ー]?([0-9]+[A-Za-z]?)$')
    for t, x, y, _ in sp:
        m = one.match(t)
        if m:
            out.append((f'{m.group(1)}-{m.group(2)}', x, y))
        elif t in prefixes:
            best = None
            for t2, x2, y2, _ in sp:
                if abs(x2 - x) < dx and 0 < y2 - y < dy and re.match(r'^[0-9]+[A-Za-z]?$', t2):
                    if best is None or y2 < best[2]:
                        best = (t2, x2, y2)
            if best:
                out.append((f'{t}-{best[0]}', x, y))
    res = []
    for n, x, y in out:
        X, d = to_mm(cal, x, y)
        if box and not (box[0] <= X <= box[1] and box[2] <= d <= box[3]):
            continue
        res.append((n, round(X), round(d)))
    return sorted(res, key=lambda r: (r[1], r[2]))


def assign(mk, rules):
    """記号を面に割り付ける。rules: [(面名, X0, X1, d0, d1), ...]（上から順に判定）。
    例: [('南面', 0, 54000, -9000, -200), ('北面', 0, 54000, 9000, 18000), ...]
    戻り値 ({面名: [(記号, X, d)]}, 割り付かなかった記号)。割り付かないものは必ず目で確認する。"""
    out = collections.defaultdict(list); left = []
    for n, X, d in mk:
        for face, x0, x1, d0, d1 in rules:
            if x0 <= X <= x1 and d0 <= d <= d1:
                out[face].append((n, X, d)); break
        else:
            left.append((n, X, d))
    return dict(out), left


def count(assigned):
    """{面: {記号: か所数}}"""
    return {f: dict(collections.Counter(n for n, _, _ in v)) for f, v in assigned.items()}


# ---------------------------------------------------------------- 範囲判定の画像
def plot(w, png, faces=None, marks_=None, title='', figsize=(16, 9), dpi=130):
    """壁線（灰）に、面ごとの採用範囲 faces={'南面': [(座標,始,終,長さ)], ...} を色分けで重ねる。
    文字は ASCII にする（環境によって日本語フォントがない）。面名は S/N/E/W 等に置き換えて渡す。"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=figsize)
    for c, s, e, _ in w['H']:
        ax.plot([s, e], [c, c], color='0.75', lw=0.6)
    for c, s, e, _ in w['V']:
        ax.plot([c, c], [s, e], color='0.75', lw=0.6)
    colors = ['tab:blue', 'tab:red', 'tab:green', 'tab:orange', 'tab:purple', 'tab:brown']
    for i, (name, runs) in enumerate((faces or {}).items()):
        col = colors[i % len(colors)]
        for c, s, e, L in runs:
            if name.upper().startswith(('S', 'N')) or name in ('南面', '北面'):
                ax.plot([s, e], [c, c], color=col, lw=3)
                ax.text((s + e) / 2, c, f'{name} {L}', color=col, fontsize=7, ha='center', va='bottom')
            else:
                ax.plot([c, c], [s, e], color=col, lw=3)
                ax.text(c, (s + e) / 2, f'{name} {L}', color=col, fontsize=7, rotation=90, va='center')
    for n, X, d in marks_ or []:
        ax.plot(X, d, 'k.', ms=3); ax.text(X, d, n, fontsize=5)
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('d (mm)'); ax.set_title(title)
    ax.grid(True, lw=0.3)
    fig.tight_layout(); fig.savefig(png, dpi=dpi); plt.close(fig)


if __name__ == '__main__':
    # 例: python plan.py 図面.pdf 15 "1:0,9:8000,10:16400,11:24800" "A:0,B:7500" -2000 56000 -3000 13000
    import sys
    path, pno = sys.argv[1], int(sys.argv[2])
    xg = {k: float(v) for k, v in (s.split(':') for s in sys.argv[3].split(','))}
    yg = {k: float(v) for k, v in (s.split(':') for s in sys.argv[4].split(','))}
    box = tuple(float(v) for v in sys.argv[5:9]) if len(sys.argv) >= 9 else None
    page = pymupdf.open(path)[pno - 1]
    cal = calibrate(page, xg, yg)
    ok, dev = check(cal)
    print(f"縮尺 X {cal['scale_x']:.3f} / d {cal['scale_y']:.3f} mm/pt  差 {dev*100:.2f}%  {'OK' if ok else '★不一致'}"
          f"  残差 {cal['res_x']:.0f}/{cal['res_y']:.0f}mm  使用 {cal['used_x']} {cal['used_y']}")
    w = walls(page, cal, box=box)
    print_walls(w)
    for side in 'SNEW':
        print(side, outer(w, side))
    print(marks(page, cal, box=box))
```
