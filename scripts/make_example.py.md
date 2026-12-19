# scripts/make_example.py

記入例（架空の2棟）のxlsxを `example_spec.json` から再生成する。書式の確認用。

```python
# -*- coding: utf-8 -*-
"""仕上集計表_記入例_2棟.xlsx（出力先は引数、省略時はカレント）と scripts/example_spec.json を作る（架空の2棟）。
棟名・寸法・建具はすべて例示用の架空のもの。build_sheets.py の入力の書き方の見本を兼ねる。

    scripts/make_example.py [出力.xlsx]   # Python 3 で実行
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_sheets  # noqa: E402


def F(expr):
    return '=ROUND(' + expr + ',2)'


def D(a, n=1):
    return f'=-ROUND({a}*{n},2)' if n > 1 else f'=-{a}'


def M(code, w, h, d, n=1, sides=3, note=''):
    """開口部の見込（抱き）の行。sides=3: 上＋左右（下は水切）、4: 全周（吹抜・開放部）。"""
    run = f'{w}+{h}*2' if sides == 3 else f'{w}*2+{h}*2'
    txt = f'（{w:.3f}＋{h:.3f}×2）' if sides == 3 else f'（{w:.3f}×2＋{h:.3f}×2）'
    cnt = f'×{n}か所' if n > 1 else ''
    return [f'{code} 見込：{txt}×{d:.3f}{cnt}', F(f'({run})*{d}*{n}'), note]


def PI(L, h, note=''):
    return [f'パラペット内側：{L:.3f}×{h:.3f}', F(f'{L}*{h}'), note]


def PT(L, w, note=''):
    return [f'パラペット天端（笠木）：{L:.3f}×{w:.3f}', F(f'{L}*{w}'), note]


MK = '矩計A-08 サッシ外面〜仕上面120、下辺は水切のため3辺'
PN = '防水立上り上端 RFL+400〜天端（矩計A-08）'


COLS = [
    dict(key='mf', part='外壁', main='ﾓﾙﾀﾙ塗り', surface='防水型複層塗材E', base='ｺﾝｸﾘｰﾄ打放面', other=False),
    dict(key='nt', part='外壁', main='二丁掛ﾀｲﾙ', surface='—', base='ｺﾝｸﾘｰﾄ打放面', other=False),
    dict(key='uf', part='外壁', main='ｺﾝｸﾘｰﾄ打放面', surface='防水型複層塗材E', base='—', other=True),
    dict(key='ecp', part='外壁', main='ECP', surface='仕上げなし', base='—', other=True),
    dict(key='ku', part='外部天井', main='ｹｲｶﾙ板', surface='EP', base='LGS下地', other=True),
    dict(key='ut', part='外部天井', main='ｺﾝｸﾘｰﾄ打放面', surface='外装薄塗材E', base='—', other=True),
]

# ---------------- A.事務所棟（RC3F。1階だけ東に低層部 6.0m が付く。南面1階はタイル）
H1, H2, H3, HP = 3.8, 3.5, 3.5, 1.0
A = []
A.append(dict(face='南面', row_label='南面外壁', floors=[
    dict(floor='1階', groups=[
        dict(col='nt', items=[
            ['外形 主棟：30.000×3.800', F('30*3.8'), '平面A-03 d=0 X0〜30,000'],
            ['AW-1 開口部欠除：▲3.24㎡×6か所', D(3.24, 6), '建具表 内法1,800×1,800'],
            ['SD-1 開口部欠除：▲4.20㎡', D(4.2), '内法2,000×2,100'],
            M('AW-1', 1.8, 1.8, 0.12, 6, note=MK),
            M('SD-1', 2.0, 2.1, 0.12, note='下辺は床のため3辺'),
            ['微小部・端数調整', 0, '換気口（0.04㎡×6）は0.5㎡以下のため欠除せず']]),
        dict(col='mf', items=[
            ['外形 低層部：6.000×3.800', F('6*3.8'), '平面A-03 d=0 X30,000〜36,000（1階のみ）'],
            ['AW-2 開口部欠除：▲2.16㎡×2か所', D(2.16, 2), '内法1,200×1,800'],
            M('AW-2', 1.2, 1.8, 0.12, 2, note=MK)])]),
    dict(floor='2階', groups=[dict(col='mf', items=[
        ['外形：30.000×3.500', F('30*3.5'), '平面A-04 d=0 X0〜30,000'],
        ['外形 低層部パラペット：6.000×0.600', F('6*0.6'), '2FL〜低層部天端'],
        ['AW-1 開口部欠除：▲3.24㎡×6か所', D(3.24, 6), ''],
        M('AW-1', 1.8, 1.8, 0.12, 6, note=MK),
        PI(5.8, 0.4, '低層部屋根 防水立上り上端〜天端'), PT(5.8, 0.2, 'コンクリート天端 塗材仕上')])]),
    dict(floor='3階', groups=[dict(col='mf', items=[
        ['外形：30.000×3.500', F('30*3.5'), '平面A-05 2階と同形'],
        ['AW-1 開口部欠除：▲3.24㎡×6か所', D(3.24, 6), ''],
        M('AW-1', 1.8, 1.8, 0.12, 6, note=MK)])]),
    dict(floor='パラペット', groups=[dict(col='uf', items=[
        ['外形：30.000×1.000', F('30*1.0'), 'RFL〜天端'],
        PI(29.6, 0.6, PN), PT(29.6, 0.2, 'コンクリート天端 塗材仕上（左官笠木 糸幅200 L=29.6m）')])])]))
A.append(dict(face='北面', row_label='北面外壁', floors=[
    dict(floor='1階', groups=[dict(col='mf', items=[
        ['外形：36.000×3.800', F('36*3.8'), '平面A-03 d=12,000 X0〜36,000'],
        ['AW-3 開口部欠除：▲1.62㎡×8か所', D(1.62, 8), '内法900×1,800'],
        ['SD-2 開口部欠除：▲1.89㎡', D(1.89), '内法900×2,100'],
        M('AW-3', 0.9, 1.8, 0.12, 8, note=MK),
        M('SD-2', 0.9, 2.1, 0.12, note='下辺は床のため3辺')])]),
    dict(floor='2階', groups=[dict(col='mf', items=[
        ['外形：30.000×3.500', F('30*3.5'), ''],
        ['外形 低層部パラペット：6.000×0.600', F('6*0.6'), ''],
        ['AW-3 開口部欠除：▲1.62㎡×8か所', D(1.62, 8), ''],
        M('AW-3', 0.9, 1.8, 0.12, 8, note=MK),
        PI(5.8, 0.4, '低層部屋根'), PT(5.8, 0.2, '')])]),
    dict(floor='3階', groups=[dict(col='mf', items=[
        ['外形：30.000×3.500', F('30*3.5'), ''],
        ['AW-3 開口部欠除：▲1.62㎡×8か所', D(1.62, 8), ''],
        M('AW-3', 0.9, 1.8, 0.12, 8, note=MK)])]),
    dict(floor='パラペット', groups=[dict(col='uf', items=[
        ['外形：30.000×1.000', F('30*1.0'), ''],
        PI(29.6, 0.6, PN), PT(29.6, 0.2, '')])])]))
A.append(dict(face='東面', row_label='東面外壁', floors=[
    dict(floor='1階', groups=[dict(col='mf', items=[
        ['外形 低層部東壁：12.000×3.800', F('12*3.8'), '平面A-03 X=36,000（1階は低層部の壁が東面）'],
        ['AW-2 開口部欠除：▲2.16㎡×2か所', D(2.16, 2), ''],
        M('AW-2', 1.2, 1.8, 0.12, 2, note=MK)])]),
    dict(floor='2階', groups=[dict(col='mf', items=[
        ['外形 主棟東壁（低層部天端より上）：12.000×2.900', F('12*2.9'), '平面A-04 X=30,000、低層部天端 2FL+600〜3FL'],
        ['外形 低層部パラペット東端：12.000×0.600', F('12*0.6'), 'X=36,000'],
        PI(11.6, 0.4, '低層部屋根'), PT(11.6, 0.2, '')])]),
    dict(floor='3階', groups=[dict(col='mf', items=[
        ['外形：12.000×3.500', F('12*3.5'), '']])]),
    dict(floor='パラペット', groups=[dict(col='uf', items=[
        ['外形：12.000×1.000', F('12*1.0'), ''],
        PI(11.6, 0.6, PN), PT(11.6, 0.2, '')])])]))
A.append(dict(face='西面', row_label='西面外壁', floors=[
    dict(floor=f, groups=[dict(col='mf' if f != 'パラペット' else 'uf', items=[
        [f'外形：12.000×{h:.3f}', F(f'12*{h}'), '平面 X=0']]
        + ([PI(11.6, 0.6, PN), PT(11.6, 0.2, '')] if f == 'パラペット' else []))])
    for f, h in (('1階', H1), ('2階', H2), ('3階', H3), ('パラペット', HP))]))
A.append(dict(face='外部天井', row_label='外部天井', target='外部天井仕上', floors=[
    dict(floor='1階', groups=[dict(col='ku', items=[
        ['玄関庇 上裏：3.600×1.800', F('3.6*1.8'), '天井伏図A-07']])]),
    dict(floor='3階', groups=[dict(col='ut', items=[
        ['軒裏（南）：30.000×0.900', F('30*0.9'), '平面A-05 3階壁とパラペットの差900'],
        ['軒裏（北）：30.000×0.900', F('30*0.9'), '']])])]))

# ---------------- B.体育館（S造。腰壁RC、上部ECP）
B = []
for face, L, op in (('南面', 36.0, ('AW-11', 2.88, 6, 2.4, 1.2, 0.1, 6)),
                    ('北面', 36.0, ('AW-11', 2.88, 6, 2.4, 1.2, 0.1, 6)),
                    ('東面', 24.0, ('SD-11', 5.0, 1, 2.0, 2.5, 0.1, 1)),
                    ('西面', 24.0, ('SD-11', 5.0, 1, 2.0, 2.5, 0.1, 1))):
    B.append(dict(face=face, row_label=f'{face}外壁', floors=[
        dict(floor='1階', groups=[dict(col='mf', items=[
            [f'外形 腰壁：{L:.3f}×2.000', F(f'{L}*2.0'), '平面A-11 GL〜腰壁天端']])]),
        dict(floor='2階', groups=[dict(col='ecp', items=[
            [f'外形 上部：{L:.3f}×6.500', F(f'{L}*6.5'), '腰壁天端〜RFL'],
            [f'{op[0]} 開口部欠除：▲{op[1]:.2f}㎡×{op[2]}か所' if op[2] > 1 else f'{op[0]} 開口部欠除：▲{op[1]:.2f}㎡',
             D(op[1], op[2]), '建具表 内法'],
            M(op[0], *op[3:], note='ECP 見込（下辺は水切）')])])]))

SPEC = dict(
    project='記入例（架空）',
    cols=COLS,
    buildings=[dict(code='A', name='事務所棟', sheets=A), dict(code='B', name='体育館', sheets=B)],
    notes=[
        '【記入例】棟名・寸法・建具はすべて架空。書式と組み方の見本。',
        '【階の区切り】1階＝GL〜2FL、2階＝2FL〜3FL、3階＝3FL〜RFL、パラペット＝RFL〜天端。',
        '【面の範囲】各階平面図の外壁面の通り芯座標から決定（A.事務所棟は1階だけ東に低層部 6.0m）。',
        '【数量基準】公共建築数量積算基準（令和5年改定）。開口部は建具の内法で控除、1か所0.5㎡以下は欠除しない。',
        '【見込・パラペット】開口部の見込（抱き）は見込幅0.12m（体育館0.10m）で上＋左右の3辺。パラペットは内側（防水立上り上端〜天端）と天端（笠木）を各面のパラペットの行に計上。',
        '【要確認】①低層部パラペットの天端高さ（2FL+600）は矩計図で要確認',
    ])

if __name__ == '__main__':
    json.dump(SPEC, open(os.path.join(HERE, 'example_spec.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    out = sys.argv[1] if len(sys.argv) > 1 else '仕上集計表_記入例_2棟.xlsx'
    print(build_sheets.build(SPEC, out))
```
