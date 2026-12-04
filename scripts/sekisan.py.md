# scripts/sekisan.py

積算基準の判定（0.5㎡欠除判定、端数処理、外部仕上の区分と帰属、見込・パラペット・シール長さ）。**必須**。

```python
# -*- coding: utf-8 -*-
"""公共建築数量積算基準（令和5年改定）の計測・計算ルールをコードにしたもの。
条文は references/公共建築数量積算基準_仕上抜粋.md を参照。
特記仕様書の「適用基準等」で別基準（県の実務要覧等）が指定されているときはそちらが優先する。
"""

# --- 第5編第2章第2節2 欠除のしきい値（㎡） -------------------------------
DEDUCT_MIN = 0.50          # 開口部・取合・器具類・附合物。1か所これ以下は欠除しない
DEDUCT_MIN_STONE = 0.10    # 石材のみ（材種特則(4)）
TRIM_MAX = 0.05            # 幅木・回縁・ボーダー等で高さ又は幅がこれ以下は欠除しない（m）
RELIEF_MAX = 0.05          # 凹凸がこれ以下なら見付面積（m）
MARGIN_MAX = 0.05          # 仕上代がこれを超えるときは主仕上表面の寸法で計測（m）

# --- 第5編第2章第1節2(2) 外部仕上の区分 ----------------------------------
EXTERIOR_PARTS = ['屋根（屋上）', '外部床', '外壁', '外部開口部',
                  '外部天井', 'ピロティ', 'バルコニー', '外部階段', '外部雑']

# 立面の見付だけでは落ちる、各区分に属するもの（拾い漏れチェック用）
BELONGS = {
    '外壁':   ['独立柱', '壁付柱', '壁付梁', '開口部周囲の見込（抱き）',
               'パラペット笠木', '手すり笠木'],
    '外部天井': ['軒裏', 'バルコニー上裏', '階段上げ裏', 'ピロティ天井',
                 '天井付梁', '下がり天井の側面'],
    '外部階段': ['側壁', '奥壁', '手摺壁', '上げ裏', '階段室床', '巾木・溝'],
    '屋根（屋上）': ['立上り部'],
    '外部床': ['床段違いの側面', '階段蹴上げ'],
}


def deductible(area_m2, material='一般'):
    """1か所あたり area_m2 の開口・取合・器具が欠除の対象になるか。"""
    lim = DEDUCT_MIN_STONE if material == '石材' else DEDUCT_MIN
    return area_m2 > lim


def deduct_openings(openings, material='一般'):
    """openings: [(名称, 1か所面積㎡, か所数), ...]
    戻り値: (控除合計㎡, 控除した明細, 控除しなかった明細)
    第5編第2章第2節2(1)1）ただし書きにより0.5㎡以下は控除しない。"""
    taken, skipped, total = [], [], 0.0
    for name, a, n in openings:
        if deductible(a, material):
            total += a * n
            taken.append((name, a, n, round(a * n, 2)))
        else:
            skipped.append((name, a, n, f'1か所{a}㎡≦{DEDUCT_MIN_STONE if material=="石材" else DEDUCT_MIN}㎡のため控除せず'))
    return round(total, 2), taken, skipped


def qty(v):
    """第1編総則2(6) 計測・計算の数量。四捨五入、小数点以下第2位。"""
    return round(float(v) + 1e-12, 2)


def bom_qty(v):
    """第1編総則2(7) 工事費内訳書の数量。小数点第2位を四捨五入して第1位、100以上は整数。"""
    v = round(float(v) + 1e-12, 1)
    return float(int(round(v))) if abs(v) >= 100 else v


def fmt_bom(v):
    """内訳書表記の文字列。100以上は整数、未満は小数第1位。"""
    v = bom_qty(v)
    return f'{int(v):,}' if abs(v) >= 100 else f'{v:.1f}'


def seal_length(fittings):
    """建具等の開口部シーリング（材種特則(3)5）。
    fittings: [(符号, 内法周長m, 数量), ...] → 合計m。建具表の周長列をそのまま使う。"""
    return qty(sum(p * n for _, p, n in fittings))


def surface_qty(main_qty):
    """表面処理（塗装・吹付）および仕上下地（高圧水洗・下地調整等）の数量。
    第5編第2章第2節1(5)・材種特則(8)3)(12)1) により主仕上の数量による。"""
    return qty(main_qty)


def reveal_area(w, h, depth, n=1, sill=True):
    """開口部周囲の見込（抱き）の面積㎡。外壁に属する（第5編第2章第1節2(2)）。
    w, h: 建具の内法寸法 m／depth: 見込幅 m（外壁仕上面〜サッシ枠の外面。矩計図・建具詳細図で読む）
    n: か所数
    sill=True: 下辺に金属水切・窓台（仕上なし）がある → 上辺＋左右の3辺（w＋2h）
    sill=False: 下辺も同じ仕上（建具のない吹抜・開放部など）→ 4辺（2w＋2h）
    見込幅0.05m以下でその壁と同一主仕上のものは計測しない（材種特則(8)左官材）→ 0 を返す。"""
    if depth <= TRIM_MAX:
        return 0.0
    run = (w + 2 * h) if sill else (2 * w + 2 * h)
    return qty(run * depth * n)


def parapet_areas(length, inner_h, top_w, metal_coping=False):
    """パラペットの内側面と天端（笠木）の面積㎡。どちらも外壁に属する（パラペット笠木は外壁）。
    length: 内周の延長 m（各階平面図・屋根伏図の内側の線で取る）
    inner_h: 内側の外壁仕上の高さ m＝天端 −（屋上防水の立上り上端／押え金物）。
             防水立上りの部分は屋根（屋上）の立上りなので外壁に入れない（矩計図で読む）
    top_w: 天端の幅 m（コンクリート天端を塗材で仕上げる場合）
    metal_coping=True: アルミ等の金属笠木 → 天端は面積に入れず、笠木は延長mで別に拾う
    左官の笠木は材種特則(8)で「糸幅ごとの延べ長さ」でも計る。仕上塗材の数量としては天端の面積を入れ、
    延べ長さと糸幅を備考に書く。
    戻り値 (内側面㎡, 天端㎡, 金属笠木m)"""
    inner = qty(length * inner_h)
    if metal_coping:
        return inner, 0.0, qty(length)
    return inner, qty(length * top_w), 0.0


def check_missing(parts_picked):
    """拾った区分名の集合を渡すと、落としやすい区分を警告として返す。"""
    warn = []
    for part, items in BELONGS.items():
        if part not in parts_picked:
            warn.append(f'{part} が未計上（{"・".join(items)}）')
    return warn


if __name__ == '__main__':
    print('見込 AW-1A 7.365×2.050 見込0.15 ×2か所', reveal_area(7.365, 2.050, 0.15, 2))
    print('パラペット 内周103m 内側1.0m 天端0.2m', parapet_areas(103, 1.0, 0.2))
    ops = [('AW-1', 2.975, 32), ('AW-2', 0.738, 32), ('AW-3', 0.420, 32)]
    tot, taken, skipped = deduct_openings(ops)
    print('控除合計', tot)
    for t in taken:   print('  控除 ', t)
    for s in skipped: print('  不控除', s)
    for v in (2003.42, 1582.04, 421.0, 91.74, 49.23, 35.0, 99.96):
        print(f'  {v} -> 設計数量 {qty(v)} / 内訳書 {fmt_bom(v)}')
```
