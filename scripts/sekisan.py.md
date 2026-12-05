# scripts/sekisan.py

積算基準の判定（基本寸法の取り方、0.5㎡/0.5m の欠除判定、端数処理、凹凸・仕上代、外部仕上の区分と帰属、見込・パラペット・笠木・シール長さ）。**必須**。

```python
# -*- coding: utf-8 -*-
"""公共建築数量積算基準（令和5年改定）の計測・計算ルールをコードにしたもの。
条文は references/公共建築数量積算基準_仕上抜粋.md を参照。
拾いの判断基準（寸法の取り方・落としやすいもの）は references/建築積算_仕上計測の原則.md。
特記仕様書の「適用基準等」で別基準（県の実務要覧等）が指定されているときはそちらが優先する。
"""

from decimal import Decimal, ROUND_HALF_UP

# --- 第5編第2章第2節2 欠除のしきい値 -------------------------------------
DEDUCT_MIN = 0.50          # 開口部・取合・器具類・附合物（㎡）。1か所これ以下は欠除しない
DEDUCT_MIN_STONE = 0.10    # 石材のみ（㎡、材種特則(4)）
TRIM_MAX = 0.05            # 幅木・回縁・ボーダー等で高さ又は幅がこれ以下は欠除しない（m）
TRIM_OPENING_MAX = 0.50    # 附合物の、開口部による欠除。幅がこれ以下は欠除しない（m）
RELIEF_MAX = 0.05          # 凹凸がこれ以下なら見付面積（m）
MARGIN_MAX = 0.05          # 仕上代がこれを超えるときは主仕上表面の寸法で計測（m）

# --- 第5編第2章第1節2(2) 外部仕上の区分 ----------------------------------
EXTERIOR_PARTS = ['屋根（屋上）', '外部床', '外壁', '外部開口部',
                  '外部天井', 'ピロティ', 'バルコニー', '外部階段', '外部雑']

# 立面の見付だけでは落ちる、各区分に属するもの（拾い漏れチェック用）
BELONGS = {
    '外壁':   ['独立柱', '壁付柱', '壁付梁', '開口部周囲の見込（抱き）',
               'パラペット笠木', '手すり笠木', '根回り（幅木・腰）',
               '庇の小口', '階段のささら面', '打継目地', '伸縮目地'],
    '外部天井': ['軒裏', 'バルコニー上裏', '階段上げ裏', 'ピロティ天井',
                 'ポーチ・車寄せの天井', '庇の見上げ面',
                 '天井付梁', '下がり天井の側面'],
    '外部階段': ['側壁', '奥壁', '手摺壁', '上げ裏', '階段室床', '巾木・溝'],
    '屋根（屋上）': ['立上り部', 'パラペット立上りの防水', '伸縮目地', '吊環'],
    '外部床': ['床段違いの側面', '階段蹴上げ', '庇の上面'],
    '外部雑': ['ルーフドレン', '縦樋・横樋', 'エキスパンションジョイント',
               '建物銘板', '手すり', '面格子', '避難器具', 'タラップ',
               'マンホールカバー'],
}


# =========================================================================
# 端数処理（第1編総則2(6)(7)）
# =========================================================================
def _half_up(v, nd=0):
    """四捨五入。Python 標準の round() は偶数丸めなので使わない。
    表示上の値（repr）で判定するので 2.675→2.68、100.5→101 となる。"""
    q = Decimal(1).scaleb(-nd)
    return float(Decimal(repr(float(v))).quantize(q, rounding=ROUND_HALF_UP))


def qty(v):
    """第1編総則2(6) 計測・計算の数量。四捨五入、小数点以下第2位。"""
    return _half_up(v, 2)


def bom_qty(v):
    """第1編総則2(7) 工事費内訳書の数量。
    小数点以下第2位を四捨五入して第1位とし、100以上のものは
    さらに小数点以下第1位を四捨五入して整数とする。"""
    v1 = _half_up(v, 1)
    return _half_up(v1, 0) if abs(v1) >= 100 else v1


def fmt_bom(v):
    """内訳書表記の文字列。100以上は整数、未満は小数第1位。"""
    v = bom_qty(v)
    return f'{int(v):,}' if abs(v) >= 100 else f'{v:.1f}'


# =========================================================================
# 基本寸法の取り方（references/建築積算_仕上計測の原則.md §3）
# =========================================================================
def wall_length(center_to_center, t_left, t_right=None, finish_each_side=0.0):
    """外壁の計測長さ m。

    **壁芯（通り芯）間の寸法をそのまま使わない。** 外壁仕上の長さは
    外壁躯体の外面から外面までの寸法。通り芯間の総寸法に、両端の
    「通り芯から躯体外面まで」を足す。
      例 通り芯間18.00、両端とも芯から外面まで0.075 → 18.00+0.075×2 = 18.15

    center_to_center : 通り芯間（壁芯間）の寸法 m（図示の総寸法）
    t_left, t_right  : 両端の、通り芯から躯体外面までの寸法 m。
                       躯体厚の1/2とは限らない（芯ずれがある）。
                       矩計図・平面詳細図で読む。t_right 省略で左右同寸。
    finish_each_side : 仕上代が0.05mを超える等で主仕上表面から測るときの
                       片側加算 m（measure_from_surface() が True のとき）
    """
    if t_right is None:
        t_right = t_left
    return qty(center_to_center + t_left + t_right + 2 * finish_each_side)


def base_course_height(h_design, on_soil=False, embed=0.10):
    """根回り（幅木・腰）の高さ m。
    直接土に接する場合は、地盤線の乱れで仕上が見苦しくならないよう
    0.1m ののみ込みを加える。犬走り等に接する場合はその天端から。
      例 設計0.45 で直接土に接する → 0.45+0.10 = 0.55"""
    return qty(h_design + (embed if on_soil else 0.0))


def measure_from_surface(margin_m, material='一般'):
    """主仕上の表面の寸法で計測するか（True）／躯体表面の寸法か（False）。
    一般：仕上代が0.05mを超えるとき主仕上表面（第5編第2章第2節2(1)3）。
    石材：仕上代0.05m以下でも主仕上表面の寸法で計測する（材種特則(4)）。"""
    if material == '石材':
        return True
    return margin_m > MARGIN_MAX


# =========================================================================
# 欠除（第5編第2章第2節2）
# =========================================================================
def deductible(area_m2, material='一般'):
    """1か所あたり area_m2 の開口・取合・器具・附合物が欠除の対象になるか。
    計測・計算の過程は小数第2位なので、丸めた値で判定する。"""
    lim = DEDUCT_MIN_STONE if material == '石材' else DEDUCT_MIN
    return qty(area_m2) > lim


def deduct_areas(items, material='一般', kind='開口部'):
    """面積による欠除の共通処理。開口部・各部分の取合・器具類・附合物に使う。
    items: [(名称, 1か所面積㎡, か所数), ...]
    戻り値: (控除合計㎡, 控除した明細, 控除しなかった明細)"""
    lim = DEDUCT_MIN_STONE if material == '石材' else DEDUCT_MIN
    taken, skipped, total = [], [], 0.0
    for name, a, n in items:
        if deductible(a, material):
            total += a * n
            taken.append((name, a, n, qty(a * n)))
        else:
            skipped.append((name, a, n,
                            f'{kind}：1か所{a}㎡≦{lim}㎡のため控除せず'))
    return qty(total), taken, skipped


def deduct_openings(openings, material='一般'):
    """開口部（建具類等）による欠除。第5編第2章第2節2(1)1）ただし書き。"""
    return deduct_areas(openings, material, kind='開口部')


def trim_run(total_run, openings, material='一般'):
    """幅木・回り縁・ボーダー等（附合物）の正味の延べ長さ m。

    附合物の数量は主仕上の設計寸法による（第5編第2章第2節2(4)）。
    **開口部による欠除は、幅が0.5m以下のときはないものとみなす。**
    面積の0.5㎡とは別のルール。判定するのは開口の「幅」。

    total_run : その面の附合物の全長 m
    openings  : [(名称, 開口の幅 m, か所数), ...]
    戻り値    : (正味の延べ長さ m, 控除した明細, 控除しなかった明細)"""
    taken, skipped, cut = [], [], 0.0
    for name, w, n in openings:
        if qty(w) > TRIM_OPENING_MAX:
            cut += w * n
            taken.append((name, w, n, qty(w * n)))
        else:
            skipped.append((name, w, n,
                            f'幅{w}m≦{TRIM_OPENING_MAX}mのため控除せず'))
    return qty(total_run - cut), taken, skipped


# =========================================================================
# 凹凸のある仕上（第5編第2章第2節2(3)）
# =========================================================================
def relief_measure(relief_h, formed=False):
    """凹凸のある仕上を見付面積で測るか、糸尺（展開）で測るか。
    relief_h : 凹凸の高さ又は深さ m
    formed   : True＝折板・波型鉄板・波形スレート等の成型材。
               0.05mを超えても設計寸法による見付面積で測る。
    戻り値   : '見付面積' | '糸尺'
    ※塗装等の表面仕上の数量は、この判定にかかわらず糸幅を考慮する
      （材種特則(12)2)）。surface_qty() を使う。"""
    if formed or qty(relief_h) <= RELIEF_MAX:
        return '見付面積'
    return '糸尺'


# =========================================================================
# 表面処理・仕上下地（第5編第2章第2節1(5)、材種特則(8)3)(12)1)2)）
# =========================================================================
def surface_qty(main_qty, relief_runs=()):
    """表面処理（塗装・吹付）および仕上下地（高圧水洗・下地調整等）の数量。

    原則は主仕上の数量による。ただし塗装・吹付材では、凹凸部と役物類は
    主仕上表面の糸幅による面積、又は糸幅ごとの延べ長さによる（材種特則(12)2)）。

    main_qty    : 平場の主仕上の数量 ㎡
    relief_runs : [(名称, 延べ長さ m, 糸幅 m), ...] 凹凸部・役物類
    戻り値      : (平場㎡, 糸幅による面積㎡, 明細)"""
    detail = [(name, run, w, qty(run * w)) for name, run, w in relief_runs]
    extra = qty(sum(d[3] for d in detail))
    return qty(main_qty), extra, detail


# =========================================================================
# 開口部周囲の見込（抱き）
# =========================================================================
def reveal_area(w, h, depth, n=1, sill=True, same_finish=True):
    """開口部周囲の見込（抱き）の面積㎡。外壁に属する（第5編第2章第1節2(2)）。

    w, h  : 建具の内法寸法 m／depth: 見込幅 m（外壁仕上面〜サッシ枠の外面。
            矩計図・建具詳細図で読む）
    n     : か所数
    sill=True : 下辺に金属水切・窓台（仕上なし）がある → 上辺＋左右の3辺（w＋2h）
    sill=False: 下辺も同じ仕上（建具のない吹抜・開放部など）→ 4辺（2w＋2h）
    same_finish : その見込がその壁と同一主仕上か。
            材種特則(8)で計測の対象外になるのは
            **幅0.05m以下 かつ 同一主仕上** の2条件を満たすときだけ。
            見込だけ別仕上なら0.05m以下でも拾う。"""
    if depth <= TRIM_MAX and same_finish:
        return 0.0
    run = (w + 2 * h) if sill else (2 * w + 2 * h)
    return qty(run * depth * n)


# =========================================================================
# パラペット・笠木
# =========================================================================
def coping_center_run(inner_run, wall_t, coping_offset=0.0):
    """笠木1辺の中心線長さ m。笠木は部材の中心線で計測する。

    inner_run     : その辺のパラペット内法長さ m
    wall_t        : パラペット躯体の厚さ m
    coping_offset : 笠木の中心が躯体中心より外にずれる寸法 m（通常0）
    中心線は内法面の両端から半壁厚ずつ外へ出るので inner + wall_t。"""
    return qty(inner_run + wall_t + 2 * coping_offset)


def coping_length(runs, corners=()):
    """既製品笠木の計上。

    runs    : 各辺の中心線長さ m のリスト（coping_center_run で求める）
    corners : [(形状, か所数, 役物の片腕の外寸 m, 中心までの寸法 m), ...]
              例 L字で外寸500＋500・中心まで150 → ('L', 4, 0.50, 0.15)
              コーナー役物は長さ物と重複させず別途か所で計上し、直物からは
              中心寸法基準で (外寸 − 中心まで) × 腕の数 を減ずる（金属材(3)②）。
              役物の外寸はメーカーにより異なるのでカタログで確認する。
    戻り値  : (直物の延べ長さ m, [(形状, か所数), ...], 減じた長さ m)"""
    cut = 0.0
    counts = []
    for shape, n, arm, to_center in corners:
        arms = 3 if str(shape).upper().startswith('T') else 2
        cut += (arm - to_center) * arms * n
        counts.append((shape, n))
    return qty(sum(runs) - cut), counts, qty(cut)


def parapet_areas(length, inner_h, top_w, metal_coping=False,
                  wall_t=None, coping_offset=0.0):
    """パラペットの内側面と天端（笠木）。どちらも外壁に属する。

    length  : 内周の延長 m（各階平面図・屋根伏図の内側の線で取る）
    inner_h : 内側の外壁仕上の高さ m＝天端 −（屋上防水の立上り上端／押え金物）。
              防水立上りの部分は屋根（屋上）の立上りなので外壁に入れない（矩計図）
    top_w   : 天端の幅 m（コンクリート天端を塗材で仕上げる場合）
    metal_coping=True : アルミ等の金属笠木 → 天端は面積に入れず、笠木を延長mで拾う。
              このとき **wall_t（パラペット躯体の厚さ）が必須**。笠木は部材の
              中心線で測るので、内周長をそのまま使うと短く出る。
    左官の笠木は材種特則(8)で「糸幅ごとの延べ長さ」でも計る。仕上塗材の数量としては
    天端の面積を入れ、延べ長さと糸幅を備考に書く。
    戻り値 (内側面㎡, 天端㎡, 金属笠木m)"""
    inner = qty(length * inner_h)
    if metal_coping:
        if wall_t is None:
            raise ValueError(
                '金属笠木は部材の中心線で計測する。wall_t（パラペット躯体の厚さ m）を渡すこと。'
                ' 内周長をそのまま笠木長さにすると壁厚ぶん短く出る。')
        return inner, 0.0, coping_center_run(length, wall_t, coping_offset)
    return inner, qty(length * top_w), 0.0


# =========================================================================
# シーリング（材種特則(3)5）
# =========================================================================
def seal_length(fittings):
    """建具等の開口部シーリング。
    fittings: [(符号, 内法周長m, 数量), ...] → 合計m。建具表の周長列をそのまま使う。"""
    return qty(sum(p * n for _, p, n in fittings))


# =========================================================================
# 拾い漏れチェック
# =========================================================================
def check_missing(parts_picked):
    """拾った区分名の集合を渡すと、落としやすい区分を警告として返す。"""
    warn = []
    for part, items in BELONGS.items():
        if part not in parts_picked:
            warn.append(f'{part} が未計上（{"・".join(items)}）')
    return warn


if __name__ == '__main__':
    print('外壁長さ 通り芯間18.00 芯→外面0.075', wall_length(18.00, 0.075))
    print('根回り 設計0.45 直接土に接する', base_course_height(0.45, on_soil=True))
    print('見込 AW-1A 7.365×2.050 見込0.15 ×2か所', reveal_area(7.365, 2.050, 0.15, 2))
    print('見込 0.04m 別仕上', reveal_area(2.0, 1.5, 0.04, same_finish=False))
    print('仕上代0.03 一般/石材', measure_from_surface(0.03), measure_from_surface(0.03, '石材'))
    print('凹凸0.08 一般/折板', relief_measure(0.08), relief_measure(0.08, formed=True))
    print('パラペット 内周103m 内側1.0m 壁厚0.30 金属笠木', parapet_areas(103, 1.0, 0.2, True, wall_t=0.30))
    print('笠木 中心線17.90+12.40 を2辺ずつ L字4か所', coping_length([17.90, 17.90, 12.40, 12.40],
                                                        [('L', 4, 0.50, 0.15)]))
    ops = [('AW-1', 2.975, 32), ('AW-2', 0.738, 32), ('AW-3', 0.420, 32)]
    tot, taken, skipped = deduct_openings(ops)
    print('控除合計', tot)
    for t in taken:   print('  控除 ', t)
    for s in skipped: print('  不控除', s)
    net, tk, sk = trim_run(72.60, [('出入口', 1.80, 2), ('小窓', 0.40, 6)])
    print('幅木 正味', net)
    for s in sk: print('  不控除', s)
    print('塗装', surface_qty(180.23, [('出隅役物', 24.70, 0.10)]))
    for v in (2003.42, 1582.04, 421.0, 91.74, 49.23, 35.0, 99.96, 100.46, 102.5, 250.5):
        print(f'  {v} -> 設計数量 {qty(v)} / 内訳書 {fmt_bom(v)}')
```
