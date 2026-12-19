# scripts/build2.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。 旧形式の集計表。使わない。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
from openpyxl import load_workbook
from copy import copy
from openpyxl.utils import get_column_letter as GL
T=load_workbook('format.xlsx')['集計表']           # 書式の手本
wb=load_workbook('仕上集計表_自動計測.xlsx')
BLD=[('A','事務所棟','A.事務所等'),('B','体育館','B.体育館')]
keep=[f'{p}（{s}面）' for _,_,p in BLD for s in '南北西東']
for ws in list(wb.worksheets):
    if ws.title not in keep: wb.remove(ws)
for ws in list(wb.worksheets):          # シート名の誤記（管理等→管理棟）を修正
    ws.title=ws.title.replace('事務所等','事務所棟')
# 列の定義: (見出し主仕上, 表面処理, 下地, 手本の列, 計算書の仕上名)
COLS=[('ﾓｻﾞｲｸﾀｲﾙ',None,'ｺﾝｸﾘｰﾄ打放面','C','ﾓｻﾞｲｸﾀｲﾙ'),
      ('二丁掛ﾀｲﾙ',None,'ｺﾝｸﾘｰﾄ打放面','D','二丁掛ﾀｲﾙ'),
      ('小口ﾀｲﾙ',None,'ｺﾝｸﾘｰﾄ打放面','E','小口ﾀｲﾙ'),
      ('ﾓﾙﾀﾙ塗り','防水型複層塗材E','ｺﾝｸﾘｰﾄ打放面','S','防水型複層塗材E'),
      ('ｺﾝｸﾘｰﾄ打放面','ﾌｯ素樹脂塗装(FUE)',None,'J','ｺﾝｸﾘｰﾄ打放面 ﾌｯ素樹脂塗装(FUE)'),
      ('ECP','仕上げなし',None,'J','ECP 仕上げなし')]
TAIGAI={'J'}   # 手本で黄色（その他の主要な仕上）の列
S=wb.create_sheet('集計表',0)
_K=object()
def cp(src,dst,value=_K):
    for a in ('font','border','fill','number_format','alignment','protection'): setattr(dst,a,copy(getattr(src,a)))
    dst.value=src.value if value is _K else value
n=len(COLS); cTot=3+n; cBld=4+n; LT,LB=GL(cTot),GL(cBld)
# 見出し 1～6行
for r in range(1,7):
    S.row_dimensions[r].height=T.row_dimensions[r].height
    cp(T.cell(r,1),S.cell(r,1)); cp(T.cell(r,2),S.cell(r,2))
    for j,(m,s,b,tc,_) in enumerate(COLS):
        src=T[f'{tc}{r}']; v={1:None,2:m,3:s,4:b}.get(r)
        cp(src,S.cell(r,3+j),v if r in (2,3,4) else None)
    cp(T[f'AA{r}'],S.cell(r,cTot)); cp(T[f'AB{r}'],S.cell(r,cBld),None)
S.cell(1,3).value='外壁'
first_data=7
# 棟ごとの行
row=7; brows=[]
for code,name,pref in BLD:
    sheetp=pref.replace('事務所等','事務所棟')
    cp(T['A7'],S.cell(row,1),f'（{code}.{name}）'); cp(T['B7'],S.cell(row,2),None)
    for j in range(n): cp(T[f'{COLS[j][3]}7'],S.cell(row,3+j),None)
    cp(T['AA7'],S.cell(row,cTot),f'（{code}.{name}）'); cp(T['AB7'],S.cell(row,cBld),None)
    S.merge_cells(start_row=row,start_column=1,end_row=row,end_column=2); S.merge_cells(start_row=row,start_column=cTot,end_row=row,end_column=cBld)
    hr=row; row+=1; r0=row
    for k,s in enumerate('南北西東'):
        tr=8+k
        S.row_dimensions[row].height=T.row_dimensions[tr].height
        cp(T[f'A{tr}'],S.cell(row,1),f'{s}面外壁'); cp(T[f'B{tr}'],S.cell(row,2),None)
        S.merge_cells(start_row=row,start_column=1,end_row=row,end_column=2)
        ws=wb[f'{sheetp}（{s}面）']
        # 計算書の仕上ごとの行範囲
        groups={}; cur=None
        for r in range(7,ws.max_row):
            a=ws.cell(r,1).value; e=ws.cell(r,5).value
            if a and '合' in str(a) and '計' in str(a): break
            if a: cur=a; groups[cur]=[r,r]
            elif e is not None and cur: groups[cur][1]=r
            elif e is None: cur=None
        for j,c in enumerate(COLS):
            cell=S.cell(row,3+j); cp(T[f'{c[3]}{tr}'],cell,None)
            if c[4] in groups:
                a,b=groups[c[4]]; cell.value=f"=SUM('{ws.title}'!E{a}:E{b})"
        cp(T[f'AA{tr}'],S.cell(row,cTot),f'=SUM(C{row}:{GL(2+n)}{row})')
        cp(T[f'AB{tr}'],S.cell(row,cBld),f'=SUM({LT}{r0}:{LT}{r0+3})' if k==0 else None)
        row+=1
    S.merge_cells(start_row=r0,start_column=cBld,end_row=r0+3,end_column=cBld)
last=row-1
# 合計行（5行目）
for j,c in enumerate(COLS):
    S.cell(5,3+j).value=f'=SUM({GL(3+j)}{first_data}:{GL(3+j)}{last})'
    if c[3] in TAIGAI:
        S.cell(6,3+j).value=None; S.cell(6,3+j).font=copy(T['J5'].font); S.cell(6,3+j).alignment=copy(T['J5'].alignment)
    S.merge_cells(start_row=5,start_column=3+j,end_row=5 if c[3] in TAIGAI else 6,end_column=3+j)
S.cell(5,cTot).value=f'=SUM(C5:{GL(2+n)}5)'
for rng in ['A1:A4','A5:A6']: S.merge_cells(rng)
S.merge_cells(start_row=1,start_column=3,end_row=1,end_column=2+n)
S.merge_cells(start_row=2,start_column=cTot,end_row=4,end_column=cBld); S.merge_cells(start_row=1,start_column=cTot,end_row=1,end_column=cBld)
S.merge_cells(start_row=5,start_column=cTot,end_row=6,end_column=cBld)
# 凡例と注記
lr=last+2
cp(T['A116'],S.cell(lr,1)); cp(T['B116'],S.cell(lr,2))
notes=['※数量は図面（事務所棟: DXF、体育館: PDF）から自動計測した立面の見付面積。各面の計算書シート参照。',
       '※事務所棟の防水型複層塗材Eは下地（ﾓﾙﾀﾙ/打放し）未確認。体育館の小口ﾀｲﾙは図面凡例B（打増 厚15）を写真から判断、要確認。']
for i,t in enumerate(notes): S.cell(lr+1+i,1).value=t
# 列幅・固定
S.column_dimensions['A'].width=T.column_dimensions['A'].width; S.column_dimensions['B'].width=10
for j in range(n): S.column_dimensions[GL(3+j)].width=13
S.column_dimensions[LT].width=12; S.column_dimensions[LB].width=13
S.freeze_panes='C7'
for ws in wb.worksheets[1:]:   # 計算書の注記から「集計表に該当列なし」を外す
    for r in range(7,ws.max_row+1):
        v=ws.cell(r,6).value
        if v and '集計表に該当列なし' in v: ws.cell(r,6).value=v.replace('・集計表に該当列なし','')
wb.save('./out/仕上集計表_記入例_2棟.xlsx'); print([w.title for w in wb.worksheets])
```
