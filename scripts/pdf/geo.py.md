# scripts/pdf/geo.py

PDF立面図の汎用処理。**必須**。

```python
# -*- coding: utf-8 -*-
"""CAD出力PDF（ベクトル）から立面を拾うための汎用部品。

pdfgeo.py は検証案件専用（ファイル名と90°回転が固定）だったので、こちらは
・図面の回転を文字の dir から自動判定
・縮尺を記載寸法から逆算（2方向で検証）
・線幅別の線分、共線マージ、ポリゴン化、建具枠（薄いリング）検出
を図面に依存せず行う。使い方は末尾の __main__ を参照。

    pip install pymupdf shapely
"""
import collections
import pymupdf


# ---------------------------------------------------------------- 読み込み
def load(path, page=0, rotate=None):
    """戻り値 (segs, texts, rot)
    segs : [(x0,y0,x1,y1,width), ...]  曲線は折れ線、矩形は4辺に展開
    texts: [{'text','x0','y0','x1','y1','dir'}, ...]
    rot  : 'none' | 'ccw'  図面座標への変換が必要かどうか（自動判定）
    座標は常に「図面として見たときの右方向＝+x、下方向＝+y」に揃えて返す。
    """
    p = pymupdf.open(path)[page]
    texts = []
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            s = ''.join(sp['text'] for sp in l['spans'])
            if s.strip():
                bb = l['bbox']
                texts.append(dict(text=s, x0=bb[0], y0=bb[1], x1=bb[2], y1=bb[3], dir=l['dir']))
    if rotate is None:
        # 本文の過半が dir=(0,±1) なら図面が90°回っている
        n_rot = sum(1 for t in texts if abs(t['dir'][0]) < .5)
        rotate = 'ccw' if texts and n_rot > len(texts) / 2 else 'none'
    segs = []
    def add(ax, ay, bx, by, w):
        segs.append((ax, ay, bx, by, round(w or 0, 3)))
    for d in p.get_drawings():
        w = d.get('width') or 0
        for it in d['items']:
            if it[0] == 'l':
                add(it[1].x, it[1].y, it[2].x, it[2].y, w)
            elif it[0] == 'c':
                q = [it[1], it[2], it[3], it[4]]
                prev = q[0]
                for k in range(1, 13):
                    t = k / 12.0
                    x = ((1-t)**3*q[0].x + 3*(1-t)**2*t*q[1].x + 3*(1-t)*t*t*q[2].x + t**3*q[3].x)
                    y = ((1-t)**3*q[0].y + 3*(1-t)**2*t*q[1].y + 3*(1-t)*t*t*q[2].y + t**3*q[3].y)
                    add(prev.x, prev.y, x, y, w); prev = pymupdf.Point(x, y)
            elif it[0] == 're':
                r = it[1]
                c = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]
                for k in range(4):
                    add(*c[k], *c[(k+1) % 4], w)
    if rotate == 'ccw':                      # 図面X=pdf y / 図面Y(下)= -pdf x
        segs = [(a[1], -a[0], a[3], -a[2], a[4]) for a in segs]
        for t in texts:
            t['x0'], t['y0'], t['x1'], t['y1'] = t['y0'], -t['x1'], t['y1'], -t['x0']
    return segs, texts, rotate


def widths(segs):
    """線幅ごとの本数。役割（外形・ハッチ・通り芯・寸法線）の見当をつける。"""
    return collections.Counter(s[4] for s in segs)


def clip(segs, bbox):
    x0, y0, x1, y1 = bbox
    return [s for s in segs
            if min(s[0], s[2]) >= x0 and max(s[0], s[2]) <= x1
            and min(s[1], s[3]) >= y0 and max(s[1], s[3]) <= y1]


# ------------------------------------------------------------ 共線マージ
def merge_axis(segs, axis='h', tol=0.03, gap=0.06):
    """同一直線上の線分をつなぐ。axis='h' は水平線を y ごと、'v' は垂直線を x ごと。
    戻り値 {座標: [[始,終], ...]}"""
    out = collections.defaultdict(list)
    for x0, y0, x1, y1, w in segs:
        if axis == 'h' and abs(y0 - y1) < tol:
            out[round(y0, 2)].append([min(x0, x1), max(x0, x1)])
        elif axis == 'v' and abs(x0 - x1) < tol:
            out[round(x0, 2)].append([min(y0, y1), max(y0, y1)])
    res = {}
    for k in sorted(out):
        v = sorted(out[k]); m = []
        for a, b in v:
            if m and a <= m[-1][1] + gap:
                m[-1][1] = max(m[-1][1], b)
            else:
                m.append([a, b])
        res[k] = m
    return res


def longest(segs, axis='h'):
    """最長の連続線を (座標, 始, 終, 長さ) で返す。外形線や寸法線を拾うのに使う。"""
    best = None
    for k, runs in merge_axis(segs, axis).items():
        for a, b in runs:
            if best is None or b - a > best[3]:
                best = (k, a, b, b - a)
    return best


# ---------------------------------------------------------------- 縮尺
def scale(pt_len, mm):
    """記載寸法 mm がPDF上 pt_len pt のときの mm/pt。"""
    return mm / float(pt_len)


def check_scale(pairs, tol=0.01):
    """pairs: [(pt_len, mm), ...] を2つ以上入れて縮尺の一致を確認する。
    戻り値 (平均mm/pt, 最大相対差)。tol を超えたら図面の読み違いを疑う。"""
    vals = [scale(p, m) for p, m in pairs]
    avg = sum(vals) / len(vals)
    dev = max(abs(v - avg) / avg for v in vals)
    return avg, dev


def area_factor(sx_mm_per_pt, sy_mm_per_pt=None):
    """pt^2 → ㎡ の係数。縦横で縮尺が僅かに違うときは両方渡す。"""
    sy = sy_mm_per_pt if sy_mm_per_pt else sx_mm_per_pt
    return sx_mm_per_pt * sy / 1e6


# -------------------------------------------------------------- 面の生成
def faces(segs, bbox=None, width=None, ext=0.15):
    """線分を少し延長して polygonize する。width を指定すると外形線だけを使う。"""
    from shapely.geometry import LineString
    from shapely.ops import unary_union, polygonize
    use = clip(segs, bbox) if bbox else segs
    if width is not None:
        ws = width if isinstance(width, (list, tuple, set)) else [width]
        use = [s for s in use if s[4] in ws]
    L = []
    for ax, ay, bx, by, w in use:
        dx, dy = bx - ax, by - ay
        n = (dx*dx + dy*dy) ** .5
        if n < 1e-9:
            continue
        ux, uy = dx/n*ext, dy/n*ext
        L.append(LineString([(ax-ux, ay-uy), (bx+ux, by+uy)]))
    return list(polygonize(unary_union(L)))


def frame_rings(polys, min_bbox=6, max_bbox=420, min_side=1.2, max_side=26, fill=0.45):
    """建具枠のような「薄いリング」の面を拾い、内側を埋めた多角形で返す。
    max_bbox を小さくしておかないと外壁そのものを拾ってしまうので、
    対象図面の建具サイズ(pt)に合わせて調整する。"""
    from shapely.geometry import Polygon, MultiPolygon
    from shapely.ops import unary_union
    cand = []
    for p in polys:
        b = p.bounds; w, h = b[2]-b[0], b[3]-b[1]
        if w < min_side or h < min_side or w > max_side or h > max_side:
            continue
        bb = w * h
        if bb < min_bbox or bb > max_bbox:
            continue
        if p.area / bb < fill:
            cand.append(p)
    if not cand:
        return []
    u = unary_union(cand)
    gs = list(u.geoms) if isinstance(u, MultiPolygon) else [u]
    return [Polygon(g.exterior) for g in gs if Polygon(g.exterior).area >= min_bbox]


def outline_box(segs, bbox, width=None, min_len=50):
    """bbox 内の外形の矩形範囲 (x0,y0,x1,y1) を返す。

    分割された線分を共線マージしてから、min_len 以上の「垂直の連続線」を
    外形の縦エッジとみなし、その x の最小最大と y の最小最大を外形とする。
    （水平線を混ぜると軒先や階の線を拾ってしまうので使わない）"""
    use = clip(segs, bbox)
    if width is not None:
        ws = width if isinstance(width, (list, tuple, set)) else [width]
        use = [s for s in use if s[4] in ws]
    V = merge_axis(use, 'v')
    xs, ys = [], []
    for x, runs in V.items():
        for a, b in runs:
            if b - a >= min_len:
                xs.append(x); ys += [a, b]
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def outline_area(segs, bbox, sx, sy, width=None, min_len=50):
    """外形の見付面積（㎡）と寸法(mm)。戻り値 (面積, 幅mm, 高さmm, bbox)。"""
    b = outline_box(segs, bbox, width, min_len)
    if not b:
        return None
    w = (b[2] - b[0]) * sx; h = (b[3] - b[1]) * sy
    return (round(w * h / 1e6, 2), round(w), round(h), b)


# ------------------------------------------------------------------ 確認図
def plot(segs, bbox, png, fills=None, width=(0.48, 0.72), figsize=(26, 7), dpi=130):
    """範囲判定の確認図。fills=[(shapelyポリゴン, 色), ...]"""
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    ws = width if isinstance(width, (list, tuple, set)) else [width]
    L = [((s[0], s[1]), (s[2], s[3])) for s in clip(segs, bbox) if s[4] in ws]
    fig, ax = plt.subplots(figsize=figsize)
    for poly, col in (fills or []):
        for g in (poly.geoms if hasattr(poly, 'geoms') else [poly]):
            xs, ys = g.exterior.xy
            ax.fill(xs, ys, color=col, alpha=.5, ec=col, lw=.6, zorder=1)
    ax.add_collection(LineCollection(L, colors='k', linewidths=.35, zorder=4))
    ax.set_xlim(bbox[0], bbox[2]); ax.set_ylim(bbox[3], bbox[1])
    ax.set_aspect('equal'); ax.axis('off')
    plt.tight_layout(); plt.savefig(png, dpi=dpi); plt.close()
    return png


def clip_rect(page, box):
    """`get_pixmap(clip=...)` に渡す矩形へ変換する。

    page.rotation が0でないPDFでは座標系が2つある:
      ・get_text() / get_drawings() が返すのは **回転前**（MediaBox）の座標
      ・get_pixmap(clip=...) / page.rect が使うのは **回転後**（表示）の座標
    同じ数値をそのまま clip に渡すと切り出す場所がずれるので、必ずここを通す。

        box : (x0, y0, x1, y1) 回転前の座標（load() や get_drawings() と同じ系）
        戻り : pymupdf.Rect（回転後）

    逆向き（回転後 → 回転前）は page.derotation_matrix を使う。
    """
    import pymupdf
    return pymupdf.Rect(pymupdf.Rect(*box) * page.rotation_matrix).normalize()


if __name__ == '__main__':
    import sys
    segs, texts, rot = load(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    print('rotate =', rot, ' segs =', len(segs), ' texts =', len(texts))
    print('線幅:', widths(segs).most_common(6))
    print('最長の水平線:', longest(segs, 'h'))
    print('最長の垂直線:', longest(segs, 'v'))
```
