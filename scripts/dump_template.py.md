# scripts/dump_template.py

ひな形xlsxを `template_spec.json` に変換する（自社書式への差し替え用）。

```python
# -*- coding: utf-8 -*-
"""ひな形の .xlsx を template_spec.json（make_template.py の入力）に書き出す。

自社の書式に差し替えたいときや、ひな形の見た目を変えたときに使う:
    dump_template.py 自社ひな形.xlsx ../references/template_spec.json   # Python 3 で実行
シート名は「集計表」と「計算書ひな形」にしておくこと（build_sheets.py がこの2枚を読む）。
"""
import json
import sys
from openpyxl import load_workbook


def col(c):
    if c is None:
        return None
    d = {'type': c.type}
    d[c.type] = getattr(c, c.type)
    if c.tint:
        d['tint'] = c.tint
    return d


def side(s):
    return None if s is None or s.style is None else {'style': s.style, 'color': col(s.color)}


def dump(src):
    wb = load_workbook(src)
    styles, index = [], {}

    def sid(c):
        f, fl, b, a = c.font, c.fill, c.border, c.alignment
        d = {
            'font': {'name': f.name, 'sz': f.sz, 'b': f.b, 'i': f.i, 'u': f.u, 'color': col(f.color),
                     'family': f.family, 'scheme': f.scheme, 'charset': f.charset},
            'fill': {'pt': fl.patternType, 'fg': col(fl.fgColor), 'bg': col(fl.bgColor)} if fl.patternType else None,
            'border': {k: side(getattr(b, k)) for k in ('left', 'right', 'top', 'bottom')},
            'align': {'h': a.horizontal, 'v': a.vertical, 'wrap': a.wrap_text, 'shrink': a.shrink_to_fit,
                      'indent': a.indent, 'rot': a.text_rotation},
            'nf': c.number_format}
        k = json.dumps(d, sort_keys=True, ensure_ascii=False)
        if k not in index:
            index[k] = len(styles)
            styles.append(d)
        return index[k]

    f0 = wb._fonts[0]
    out = {'default_font': {'name': f0.name, 'sz': f0.sz, 'family': f0.family, 'charset': f0.charset,
                            'scheme': f0.scheme, 'color': col(f0.color)}, 'sheets': []}
    for ws in wb.worksheets:
        fit_on = ws.sheet_properties.pageSetUpPr.fitToPage if ws.sheet_properties.pageSetUpPr else None
        s = {'title': ws.title, 'freeze': ws.freeze_panes, 'merges': [str(m) for m in ws.merged_cells.ranges],
             'cols': [{'min': d.min, 'max': d.max, 'width': d.width, 'hidden': d.hidden}
                      for d in ws.column_dimensions.values() if d.width],
             'rows': {str(k): v.height for k, v in ws.row_dimensions.items() if v.height},
             'tab': ws.sheet_properties.tabColor.rgb if ws.sheet_properties.tabColor else None,
             'orientation': ws.page_setup.orientation, 'paper': ws.page_setup.paperSize,
             'print_area': ws.print_area,
             'fit': [ws.page_setup.fitToWidth, ws.page_setup.fitToHeight, fit_on],
             'cells': []}
        for row in ws.iter_rows():
            for c in row:
                if c.has_style or c.value is not None:
                    s['cells'].append([c.row, c.column, c.value, sid(c)])
        out['sheets'].append(s)
    out['styles'] = styles
    return out


if __name__ == '__main__':
    spec = dump(sys.argv[1])
    json.dump(spec, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('saved', sys.argv[2], 'sheets', [s['title'] for s in spec['sheets']])
```
