# scripts/build_sheets.py

仕上集計表と数量計算書の組み立て（書式はひな形から複製）。**必須**。

```python
# -*- coding: utf-8 -*-
"""仕上集計表（集計表＋数量計算書）を、ひな形の書式を複製して組み立てる汎用ビルダー。

SKILL.md 手順7 の仕様どおりに作る:
・集計表は「部位（外壁 → 外部天井 → …）」で列を分け、各部位の中で仕上ごとに列を並べ、部位の右端に小計列
・合計列は小計列だけを足す。棟合計列は棟の全行を結合して合計列の和
・集計表の行は 棟 → 計算書シート → 階 の順（「南面外壁 1階」…「外部天井 1階」…）
・数量計算書は 棟×面（外部天井・外部階段も1枚ずつ）。シートの中は階ごとのブロックと「〔階〕小計」行、
  最後の「合　計」は各階の小計の和
・追加した行・列の書式（font・border・fill・number_format・alignment）、行高、列幅はすべてひな形の対応セルから複製
・集計表の数値はすべて計算書シートへの =SUM 参照（値を直接入れない）

使い方:
    build_sheets.py spec.json 出力.xlsx [ひな形.xlsx]   # Python 3 で実行。ひな形省略時は make_template.py で生成
    （Pythonから） import build_sheets; build_sheets.build(spec_dict, '出力.xlsx')
作ったら必ず xlsx スキルの recalc.py で再計算し、LibreOffice で画像にして書式を目で確かめる。

spec の形（JSON でも Python の dict でも同じ）:
{
  "project": "○○小学校 校舎改修工事",                 # 集計表 A5 に入る（省略可）
  "cols": [                                            # 仕上列。part の順序は PART_ORDER に従って並べ直す
    {"key": "mf", "part": "外壁", "main": "ﾓﾙﾀﾙ塗り", "surface": "防水形複層塗材E",
     "base": "ｺﾝｸﾘｰﾄ打放面", "other": false, "note": null},
    #  other=true → 列を黄色（ひな形の凡例行「 ：その他の主要な仕上」と対応）
    #  note="…"  → 6行目にその文字を入れる（既定は空で5〜6行目を結合）。旧 excluded は other の別名
    ...
  ],
  "buildings": [
    {"code": "A", "name": "事務所棟",
     "sheets": [
       {"face": "南面",                 # シート名「A.事務所棟（南面）」。外部天井なら "外部天井"
        "row_label": "南面外壁",        # 集計表の行名（後ろに階名が付く）。省略時は face
        "target": "外壁仕上（南面）",   # 計算書 E2「集計対象部分」。省略時は 外壁仕上（{face}）
        "floors": [
          {"floor": "1階",
           "groups": [
             {"col": "mf",
              "items": [["外形：41.148×4.000", "=ROUND(41.148*4,2)", "平面A-14 d=-285 X4,786〜45,765"],
                        ["AW-1 開口部欠除：▲3.20㎡×4か所", "=-ROUND(3.2*4,2)", "建具表 内法"]]}
           ]}
        ]}
     ]}
  ],
  "notes": ["【計測方法】…", "【要確認】…"]           # 集計表の凡例行の下に並ぶ（省略可）
}
items の数量は数値か、"=" で始まる数式文字列。数値は小数第2位に丸めて入れる。
"""
import json
import os
import sys
from copy import copy

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, PatternFill, Side
from openpyxl.utils import get_column_letter as CL

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# ひな形は .xlsx を同梱できない配布形態があるため、既定では references/template_spec.json から
# make_template.py で組み立てる。ひな形xlsxが手元にある（ユーザー添付など）ときはそれを優先する。
TEMPLATE = os.path.join(HERE, '..', 'assets', '仕上集計表_ひな形.xlsx')


def open_template(template=None):
    path = template or TEMPLATE
    if os.path.exists(path):
        return load_workbook(path)
    import make_template
    return make_template.build_workbook()
PART_ORDER = ['外壁', '外部天井']          # これ以外の部位はこの後ろに出現順で並ぶ
YELLOW = 'FFFFFF00'
QTY_FMT = '0.00;"▲ "0.00'
BAD_CHARS = set('[]:*?/\\')


# ---------------------------------------------------------------- 書式の複製
def _snap(ws, rows, cols):
    out = {}
    for r in rows:
        for c in cols:
            x = ws.cell(row=r, column=c)
            out[(r, c)] = (copy(x.font), copy(x.border), copy(x.fill), x.number_format,
                           copy(x.alignment), x.value)
    return out


def _put(ws, r, c, value, snap, src):
    """セル (r,c) に value を入れ、書式はひな形の src=(行,列) から複製する。"""
    f, b, fi, nf, al, _ = snap[src]
    x = ws.cell(row=r, column=c)
    x.value = value
    x.font = copy(f); x.border = copy(b); x.fill = copy(fi); x.number_format = nf; x.alignment = copy(al)
    return x


def _with_left(x, style='thin'):
    b = copy(x.border)
    x.border = Border(left=Side(style=style), right=b.right, top=b.top, bottom=b.bottom)


def _yellow(x):
    x.fill = PatternFill('solid', fgColor=YELLOW)


def _qty(v):
    if isinstance(v, str):
        return v
    return round(float(v) + 1e-9, 2)


# ---------------------------------------------------------------- 検査
def validate(spec):
    errs = []
    keys = {c['key'] for c in spec['cols']}
    if len(keys) != len(spec['cols']):
        errs.append('cols の key が重複している')
    used = set()
    for b in spec['buildings']:
        names = set()
        for s in b['sheets']:
            nm = sheet_name(b, s)
            if len(nm) > 31:
                errs.append(f'シート名が31文字を超える: {nm}')
            if BAD_CHARS & set(nm):
                errs.append(f'シート名に使えない文字: {nm}')
            if nm in names:
                errs.append(f'シート名が重複（面はまとめない／分けるなら face を変える）: {nm}')
            names.add(nm)
            for fl in s['floors']:
                for g in fl['groups']:
                    if g['col'] not in keys:
                        errs.append(f"{nm} {fl['floor']}: 未定義の仕上列 {g['col']}")
                    used.add(g['col'])
    unused = [c['key'] for c in spec['cols'] if c['key'] not in used]
    return errs, unused


def sheet_name(b, s):
    return f"{b['code']}.{b['name']}（{s['face']}）"


def ordered_cols(spec):
    """部位の順（外壁 → 外部天井 → その他）に並べ、使わない仕上列は除く。"""
    _, unused = validate(spec)
    cols = [c for c in spec['cols'] if c['key'] not in unused]
    parts = PART_ORDER + [p for p in dict.fromkeys(c['part'] for c in cols) if p not in PART_ORDER]
    parts = [p for p in parts if any(c['part'] == p for c in cols)]
    return [(p, [c for c in cols if c['part'] == p]) for p in parts]


# ---------------------------------------------------------------- 本体
def build(spec, out, template=None):
    errs, unused = validate(spec)
    if errs:
        raise ValueError('spec の誤り:\n  ' + '\n  '.join(errs))
    wb = open_template(template)
    su = wb['集計表']; tp = wb['計算書ひな形']
    # ひな形の列構成を読む: C列〜 が仕上列（1行目に部位名。外壁・外部天井などが並ぶこともある）、
    # 2行目に「合　計」がある列が合計列、その右が棟合計列。
    tot = next(c for c in range(3, su.max_column + 1)
               if str(su.cell(row=2, column=c).value or '').replace(' ', '').replace('\u3000', '') == '合計')
    raw = _snap(su, range(1, 14), range(1, tot + 2))
    part_src = {str(su.cell(row=1, column=c).value).strip(): c for c in range(3, tot)
                if su.cell(row=1, column=c).value}
    # 内部では 1=A 2=B 3=仕上列 4=合計列 5=棟合計列 として扱う
    ssnap = {}
    for (r, c), v in raw.items():
        if c <= 3:
            ssnap[(r, c)] = v
        elif c == tot:
            ssnap[(r, 4)] = v
        elif c == tot + 1:
            ssnap[(r, 5)] = v
    for p_, c in part_src.items():              # 部位ごとの仕上列の書式（あれば）
        for r in range(1, 14):
            ssnap[(r, ('part', p_))] = raw[(r, c)]
    sheights = {r: su.row_dimensions[r].height for r in range(1, 14)}
    swidth = {1: su.column_dimensions['A'].width, 2: su.column_dimensions['B'].width,
              3: su.column_dimensions['C'].width, 4: su.column_dimensions[CL(tot)].width,
              5: su.column_dimensions[CL(tot + 1)].width}
    freeze = su.freeze_panes
    tsnap = _snap(tp, list(range(1, 8)) + [50], range(1, 8))
    tmerges = [m for m in tp.merged_cells.ranges if m.max_row <= 6]
    twidth = {k: v.width for k, v in tp.column_dimensions.items() if v.width}
    theight = {r: tp.row_dimensions[r].height for r in range(1, 8)}
    theight[50] = tp.row_dimensions[50].height

    # ---------- 計算書シート
    refs = {}            # (シート名, 階, 列key) → [(開始行, 終了行), ...]
    for b in spec['buildings']:
        for s in b['sheets']:
            nm = sheet_name(b, s)
            ws = wb.create_sheet(nm)
            for k, v in twidth.items():
                ws.column_dimensions[k].width = v
            for r in range(1, 7):
                for c in range(1, 8):
                    _put(ws, r, c, tsnap[(r, c)][5], tsnap, (r, c))
                if theight.get(r):
                    ws.row_dimensions[r].height = theight[r]
            for m in tmerges:
                ws.merge_cells(str(m))
            ws['A2'] = b['code']; ws['B2'] = b['name']
            ws['E2'] = s.get('target') or f"外壁仕上（{s['face']}）"
            ws['A6'] = f"（{s['face']}）"
            row = 7

            def body(r, a=None, cval=None, e=None, f=None, src=7):
                for c in range(1, 8):
                    _put(ws, r, c, None, tsnap, (src, c))
                if a is not None:
                    ws.cell(row=r, column=1).value = a
                if cval is not None:
                    ws.cell(row=r, column=3).value = cval
                if e is not None:
                    x = ws.cell(row=r, column=5); x.value = e; x.number_format = QTY_FMT
                if f is not None:
                    ws.cell(row=r, column=6).value = f
                # A:B と C:D を行ごとに結合（A列は縮小表示なので、結合しないと仕上名が極小になる）
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
                ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=4)
                if theight.get(src):
                    ws.row_dimensions[r].height = theight[src]

            subtotal_cells = []
            colmap = {c['key']: c for c in spec['cols']}
            for fl in s['floors']:
                body(row, a=f"〔{fl['floor']}〕")
                ws.cell(row=row, column=1).font = copy(tsnap[(50, 1)][0])      # 階見出しは太字
                row += 1
                first = row
                for gi, g in enumerate(fl['groups']):
                    col = colmap[g['col']]
                    label = col['main'] + (f"／{col['surface']}" if col.get('surface') and col['surface'] != '—' else '')
                    start = row
                    for ii, it in enumerate(g['items']):
                        calc, q = it[0], it[1]
                        note = it[2] if len(it) > 2 else None
                        body(row, a=label if ii == 0 else None, cval=calc, e=_qty(q), f=note)
                        row += 1
                    refs.setdefault((nm, fl['floor'], g['col']), []).append((start, row - 1))
                    if gi < len(fl['groups']) - 1:
                        body(row); row += 1                                  # グループ間の空行
                last = row - 1
                # 階の小計（「合　計」行の書式）
                body(row, a=f"〔{fl['floor']}〕小計", src=50)
                x = ws.cell(row=row, column=5)
                x.value = f'=SUM(E{first}:E{last})'; x.number_format = QTY_FMT
                subtotal_cells.append(f'E{row}')
                row += 1
            # 合計（各階の小計の和。SUM(E7:E…) にすると小計を二重に足す）
            body(row, a='合　計', src=50)
            x = ws.cell(row=row, column=5)
            x.value = '=' + '+'.join(subtotal_cells) if subtotal_cells else 0
            x.number_format = QTY_FMT
            ws.freeze_panes = 'A7'
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
            ws.print_title_rows = '1:6'

    # ---------- 集計表
    for m in list(su.merged_cells.ranges):
        su.unmerge_cells(str(m))
    su.delete_rows(1, su.max_row + 5)
    groups = ordered_cols(spec)
    # 列の割付け
    layout = []          # (列番号, 種別, part, col or None)
    c = 3
    for p, cols in groups:
        for col in cols:
            layout.append((c, 'fin', p, col)); c += 1
        layout.append((c, 'sub', p, None)); c += 1
    CT, CB = c, c + 1
    sub_cols = [lc for lc, k, _, _ in layout if k == 'sub']
    part_range = {}
    for lc, k, p, _ in layout:
        a, z = part_range.get(p, (lc, lc)); part_range[p] = (min(a, lc), max(z, lc))

    # 行の割付け
    blocks = []          # (棟, 見出し行, [(行, ラベル, シート名, 階)])
    r = 7
    for b in spec['buildings']:
        head = r; r += 1; rows = []
        for s in b['sheets']:
            lbl = s.get('row_label') or s['face']
            for fl in s['floors']:
                rows.append((r, f"{lbl} {fl['floor']}", sheet_name(b, s), fl['floor'])); r += 1
        blocks.append((b, head, rows))
    LAST = r - 1

    # 見出し 1〜4 行
    for rr in range(1, 5):
        _put(su, rr, 1, ssnap[(rr, 1)][5], ssnap, (rr, 1))
        _put(su, rr, 2, ssnap[(rr, 2)][5], ssnap, (rr, 2))
        su.row_dimensions[rr].height = sheights[rr]
    su.cell(row=1, column=1).value = '仕上'
    def fs(r, p):
        k = (r, ('part', p))
        return k if k in ssnap else (r, 3)

    for lc, k, p, col in layout:
        x = _put(su, 1, lc, p if lc == part_range[p][0] else None, ssnap, fs(1, p))
        if lc == part_range[p][0]:
            _with_left(x)
            x.alignment = Alignment(horizontal='center', vertical='center')
        if k == 'fin':
            _put(su, 2, lc, col['main'], ssnap, fs(2, p))
            _put(su, 3, lc, col.get('surface') if col.get('surface') != '—' else None, ssnap, fs(3, p))
            _put(su, 4, lc, col.get('base') if col.get('base') != '—' else None, ssnap, fs(4, p))
        else:
            _put(su, 2, lc, f'{p}\n小　計', ssnap, fs(2, p))
            for rr in (3, 4):
                _put(su, rr, lc, None, ssnap, fs(rr, p))
            su.merge_cells(start_row=2, start_column=lc, end_row=4, end_column=lc)
            su.cell(row=2, column=lc).alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for rr in range(2, 5):
            a = copy(su.cell(row=rr, column=lc).alignment)
            su.cell(row=rr, column=lc).alignment = Alignment(horizontal='center', vertical='center',
                                                             wrap_text=True, shrink_to_fit=a.shrink_to_fit)
    for rr in range(1, 5):
        _put(su, rr, CT, ssnap[(rr, 4)][5], ssnap, (rr, 4))
        _put(su, rr, CB, None, ssnap, (rr, 5))
    su.merge_cells(start_row=1, start_column=1, end_row=4, end_column=1)
    for p, (a, z) in part_range.items():
        if z > a:
            su.merge_cells(start_row=1, start_column=a, end_row=1, end_column=z)
    su.merge_cells(start_row=1, start_column=CT, end_row=1, end_column=CB)
    su.merge_cells(start_row=2, start_column=CT, end_row=4, end_column=CB)

    # 5〜6 行（合計）
    _put(su, 5, 1, ('\n' + spec['project']) if spec.get('project') else ssnap[(5, 1)][5], ssnap, (5, 1))
    _put(su, 6, 1, None, ssnap, (6, 1))
    _put(su, 5, 2, ssnap[(5, 2)][5], ssnap, (5, 2)); _put(su, 6, 2, None, ssnap, (6, 2))
    su.merge_cells('A5:A6')
    for rr in (5, 6):
        su.row_dimensions[rr].height = sheights[rr]
    for lc, k, p, col in layout:
        L = CL(lc)
        _put(su, 5, lc, f'=SUM({L}8:{L}{LAST})', ssnap, fs(5, p))
        nt = col.get('note') if k == 'fin' else None
        x6 = _put(su, 6, lc, nt, ssnap, fs(6, p))
        if nt:
            x6.alignment = Alignment(horizontal='center', vertical='center')
        else:
            su.merge_cells(start_row=5, start_column=lc, end_row=6, end_column=lc)
    _put(su, 5, CT, '=' + '+'.join(f'{CL(x)}5' for x in sub_cols), ssnap, (5, 4))
    _put(su, 6, CT, None, ssnap, (6, 4)); _put(su, 5, CB, None, ssnap, (5, 5)); _put(su, 6, CB, None, ssnap, (6, 5))
    su.merge_cells(start_row=5, start_column=CT, end_row=6, end_column=CB)

    # 棟ブロック
    def src_row(i, n):
        if i == n - 1:
            return 11                     # 最終行（下端の太線）
        return 8 if i == 0 else 9

    for b, head, rows in blocks:
        title = f"（{b['code']}.{b['name']}）"
        _put(su, head, 1, title, ssnap, (7, 1)); _put(su, head, 2, None, ssnap, (7, 2))
        for lc, k, p, col in layout:
            _put(su, head, lc, None, ssnap, fs(7, p))
        _put(su, head, CT, title, ssnap, (7, 4)); _put(su, head, CB, None, ssnap, (7, 5))
        su.merge_cells(start_row=head, start_column=1, end_row=head, end_column=2)
        su.merge_cells(start_row=head, start_column=CT, end_row=head, end_column=CB)
        su.row_dimensions[head].height = sheights[7]
        n = len(rows)
        for i, (rr, lbl, nm, fl) in enumerate(rows):
            sr = src_row(i, n)
            _put(su, rr, 1, lbl, ssnap, (sr, 1)); _put(su, rr, 2, None, ssnap, (sr, 2))
            su.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=2)
            for lc, k, p, col in layout:
                if k == 'fin':
                    rg = refs.get((nm, fl, col['key']))
                    v = ('=SUM(' + ','.join(f"'{nm}'!E{a}:E{z}" for a, z in rg) + ')') if rg else None
                    _put(su, rr, lc, v, ssnap, fs(sr, p))
                else:
                    a, z = part_range[p]
                    _put(su, rr, lc, f'=SUM({CL(a)}{rr}:{CL(z - 1)}{rr})', ssnap, (sr, 4))
            _put(su, rr, CT, '=' + '+'.join(f'{CL(x)}{rr}' for x in sub_cols), ssnap, (sr, 4))
            _put(su, rr, CB, None, ssnap, (sr if sr != 9 else 9, 5))
            su.row_dimensions[rr].height = sheights[sr]
        r0, r1 = rows[0][0], rows[-1][0]
        su.merge_cells(start_row=r0, start_column=CB, end_row=r1, end_column=CB)
        x = su.cell(row=r0, column=CB)
        x.value = f'=SUM({CL(CT)}{r0}:{CL(CT)}{r1})'
        f, bd, fi, nf, al, _ = ssnap[(8, 5)]
        x.font = copy(f); x.fill = copy(fi); x.number_format = nf
        x.alignment = Alignment(horizontal='center', vertical='center')

    # 「その他の主要な仕上」の列を黄色に（ひな形の凡例行と対応）
    for lc, k, p, col in layout:
        if k == 'fin' and (col.get('other') or col.get('excluded')):
            for rr in range(2, LAST + 1):
                _yellow(su.cell(row=rr, column=lc))

    # 凡例と注記
    lr = LAST + 2
    _put(su, lr, 1, None, ssnap, (13, 1)); _put(su, lr, 2, ssnap[(13, 2)][5], ssnap, (13, 2))
    su.row_dimensions[lr].height = sheights[13]
    for i, t in enumerate(spec.get('notes') or []):
        x = su.cell(row=lr + 2 + i, column=1); x.value = t; x.font = copy(ssnap[(13, 2)][0])

    # 列幅（ひな形の対応列から）
    su.column_dimensions['A'].width = swidth[1]; su.column_dimensions['B'].width = swidth[2]
    for lc, k, p, col in layout:
        su.column_dimensions[CL(lc)].width = swidth[3] if k == 'fin' else swidth[4]
    su.column_dimensions[CL(CT)].width = swidth[4]; su.column_dimensions[CL(CB)].width = swidth[5]
    su.freeze_panes = freeze or 'C7'
    # 列が増えても1ページ幅に収まるように（縦は成り行き）
    su.page_setup.orientation = 'landscape'
    su.sheet_properties.pageSetUpPr.fitToPage = True
    su.page_setup.fitToWidth = 1; su.page_setup.fitToHeight = 0
    su.print_title_rows = '1:6'

    del wb['計算書ひな形']
    wb.move_sheet('集計表', offset=-wb.sheetnames.index('集計表'))
    wb.active = 0
    wb.save(out)
    return dict(sheets=wb.sheetnames, rows=LAST - 7, cols=len(layout), unused=unused)


if __name__ == '__main__':
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    info = build(spec, sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    print(json.dumps(info, ensure_ascii=False, indent=1))
```
