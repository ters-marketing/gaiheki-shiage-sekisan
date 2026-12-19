# scripts/make_template.py

`references/template_spec.json` から空のひな形xlsxを生成する。`build_sheets.py` が自動で呼ぶ。

```python
# -*- coding: utf-8 -*-
"""仕上集計表_ひな形.xlsx を references/template_spec.json から再生成する。

プラグインディレクトリ（Verified organization以外）は .xlsx を同梱できないため、
ひな形はJSON仕様で持ち、必要なときにこのコードで組み立てる。
使い方:
    make_template.py 出力.xlsx [template_spec.json]   # Python 3 で実行
    （Pythonから） import make_template; wb = make_template.build_workbook()
"""
import json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.styles.colors import Color
from openpyxl.worksheet.properties import PageSetupProperties

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, '..', 'references', 'template_spec.json')


def _color(d):
    if not d:
        return None
    t = d['type']
    kw = {t: d[t]}
    if d.get('tint'):
        kw['tint'] = d['tint']
    return Color(**kw)


def _side(d):
    return Side() if not d else Side(style=d['style'], color=_color(d.get('color')))


def _apply(cell, st):
    f = st['font']
    cell.font = Font(name=f['name'], sz=f['sz'], b=f['b'], i=f['i'], u=f['u'], color=_color(f['color']),
                     family=f['family'], scheme=f['scheme'], charset=f['charset'])
    if st['fill']:
        fl = st['fill']
        cell.fill = PatternFill(patternType=fl['pt'], fgColor=_color(fl['fg']), bgColor=_color(fl['bg']))
    b = st['border']
    cell.border = Border(left=_side(b['left']), right=_side(b['right']), top=_side(b['top']), bottom=_side(b['bottom']))
    a = st['align']
    cell.alignment = Alignment(horizontal=a['h'], vertical=a['v'], wrap_text=a['wrap'],
                               shrink_to_fit=a['shrink'], indent=a['indent'] or 0, text_rotation=a['rot'] or 0)
    cell.number_format = st['nf']


def build_workbook(spec_path=None):
    spec = json.load(open(spec_path or SPEC, encoding='utf-8'))
    wb = Workbook()
    wb.remove(wb.active)
    # ブック既定フォント（書式を持たないセルに効く）を原本に合わせる
    df = spec.get('default_font')
    if df:
        from openpyxl.utils.indexed_list import IndexedList
        base = Font(name=df['name'], sz=df['sz'], family=df['family'], charset=df['charset'], scheme=df['scheme'],
                    color=_color(df.get('color')))
        wb._fonts = IndexedList([base])
        wb._named_styles['Normal'].font = base
    for s in spec['sheets']:
        ws = wb.create_sheet(s['title'])
        for r, c, v, si in s['cells']:
            cell = ws.cell(r, c)
            _apply(cell, spec['styles'][si])
            if v is not None:
                cell.value = v
        for m in s['merges']:
            ws.merge_cells(m)
        for d in s['cols']:
            from openpyxl.utils import get_column_letter as GL
            for ci in range(d['min'], d['max'] + 1):
                ws.column_dimensions[GL(ci)].width = d['width']
                if d.get('hidden'):
                    ws.column_dimensions[GL(ci)].hidden = True
        for r, h in s['rows'].items():
            ws.row_dimensions[int(r)].height = h
        if s['freeze']:
            ws.freeze_panes = s['freeze']
        if s['tab']:
            ws.sheet_properties.tabColor = s['tab']
        if s['orientation']:
            ws.page_setup.orientation = s['orientation']
        if s['paper']:
            ws.page_setup.paperSize = s['paper']
        if s['print_area']:
            ws.print_area = s['print_area'].split('!')[-1].replace('$', '')
        if s['fit'][2]:
            ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
            ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = s['fit'][0], s['fit'][1]
    return wb


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '仕上集計表_ひな形.xlsx'
    build_workbook(sys.argv[2] if len(sys.argv) > 2 else None).save(out)
    print('saved', out)
```
