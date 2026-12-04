# scripts/blank.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
from openpyxl import load_workbook
from copy import copy
from openpyxl.utils import get_column_letter as GL
wb=load_workbook('format.xlsx'); T=wb['集計表']
calc_src='B.体育館（南面）'
for ws in list(wb.worksheets):
    if ws.title not in ('集計表',calc_src): wb.remove(ws)
# --- 計算書ひな形
C=wb[calc_src]; C.title='計算書ひな形'
tot=None
for r in range(7,C.max_row+1):
    v=C.cell(r,1).value
    if v and '合' in str(v) and '計' in str(v): tot=r
for m in list(C.merged_cells.ranges):
    if m.min_row>=7 and m.max_row<tot: C.unmerge_cells(str(m))
for r in range(1,C.max_row+1):
    for c in range(1,9):
        cell=C.cell(r,c)
        if (r,c) in [(1,1),(1,2),(1,5),(5,1),(5,3),(5,5),(5,6),(tot,1)]: continue
        if r==tot and c==5: cell.value=f'=SUM(E7:E{tot-1})'; continue
        if not isinstance(cell,type(C.cell(1,1))) : continue
        try: cell.value=None
        except AttributeError: pass
# --- 集計表（仕上列1列・棟ブロック1つの空ひな形）
S=wb.create_sheet('集計表_new',0)
_K=object()
def cp(src,dst,value=_K):
    for a in ('font','border','fill','number_format','alignment','protection'): setattr(dst,a,copy(getattr(src,a)))
    dst.value=src.value if value is _K else value
for r in range(1,7):
    S.row_dimensions[r].height=T.row_dimensions[r].height
    cp(T.cell(r,1),S.cell(r,1)); cp(T.cell(r,2),S.cell(r,2))
    cp(T[f'D{r}'],S.cell(r,3),None)          # 仕上列（名前は空）
    cp(T[f'AA{r}'],S.cell(r,4)); cp(T[f'AB{r}'],S.cell(r,5),None)
S['C1']='外壁'; S['C5']='=SUM(C7:C11)'; S['D5']='=SUM(C5:C5)'
for rng in ['A1:A4','A5:A6','D1:E1','D2:E4','D5:E6','C5:C6']: S.merge_cells(rng)
row=7
cp(T['A7'],S.cell(7,1),'（符号.棟名）'); cp(T['B7'],S.cell(7,2),None); cp(T['D7'],S.cell(7,3),None)
cp(T['AA7'],S.cell(7,4),'（符号.棟名）'); cp(T['AB7'],S.cell(7,5),None)
S.merge_cells('A7:B7'); S.merge_cells('D7:E7')
for k,s in enumerate('南北西東'):
    r=8+k; tr=8+k
    cp(T[f'A{tr}'],S.cell(r,1),f'{s}面外壁'); cp(T[f'B{tr}'],S.cell(r,2),None); S.merge_cells(f'A{r}:B{r}')
    cp(T[f'D{tr}'],S.cell(r,3),None); cp(T[f'AA{tr}'],S.cell(r,4),f'=SUM(C{r}:C{r})')
    cp(T[f'AB{tr}'],S.cell(r,5),'=SUM(D8:D11)' if k==0 else None)
S.merge_cells('E8:E11')
cp(T['A116'],S['A13']); cp(T['B116'],S['B13'])
S.column_dimensions['A'].width=T.column_dimensions['A'].width; S.column_dimensions['B'].width=10
S.column_dimensions['C'].width=13; S.column_dimensions['D'].width=12; S.column_dimensions['E'].width=13
S.freeze_panes='C7'
wb.remove(T); S.title='集計表'
wb.save('./out/仕上集計表_ひな形.xlsx')
```
