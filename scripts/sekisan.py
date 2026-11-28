# -*- coding: utf-8 -*-
"""公共建築数量積算基準（令和5年改定）の計測・計算ルールをコードにしたもの。
条文は assets/公共建築数量積算基準_仕上抜粋.md を参照。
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


def check_missing(parts_picked):
    """拾った区分名の集合を渡すと、落としやすい区分を警告として返す。"""
    warn = []
    for part, items in BELONGS.items():
        if part not in parts_picked:
            warn.append(f'{part} が未計上（{"・".join(items)}）')
    return warn


if __name__ == '__main__':
    ops = [('AW-1', 2.975, 32), ('AW-2', 0.738, 32), ('AW-3', 0.420, 32)]
    tot, taken, skipped = deduct_openings(ops)
    print('控除合計', tot)
    for t in taken:   print('  控除 ', t)
    for s in skipped: print('  不控除', s)
    for v in (2003.42, 1582.04, 421.0, 91.74, 49.23, 35.0, 99.96):
        print(f'  {v} -> 設計数量 {qty(v)} / 内訳書 {fmt_bom(v)}')
