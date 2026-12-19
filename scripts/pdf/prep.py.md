# scripts/pdf/prep.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, math, collections
sys.path.insert(0,'./scripts/pdf')
from pdfgeo import load
VIEWS={('D-5','南側'):(85,92,800,262),('D-5','北側'):(85,352,800,522),
       ('D-6','東側'):(85,92,800,262),('D-6','西側'):(85,352,800,522)}
def L(s): return math.hypot(s['b'][0]-s['a'][0],s['b'][1]-s['a'][1])
def orient(s):
    dx=s['b'][0]-s['a'][0]; dy=s['b'][1]-s['a'][1]
    if abs(dy)<0.05*max(abs(dx),1e-9): return 'h'
    if abs(dx)<0.05*max(abs(dy),1e-9): return 'v'
    return 'd'
def dashed_lines(segs):
    # 同一直線上に短い線分が多数並ぶもの＝破線（通り芯・レベル線）
    g=collections.defaultdict(list)
    for i,s in enumerate(segs):
        o=orient(s)
        if o=='h': g[('h',round(s['a'][1],1))].append(i)
        elif o=='v': g[('v',round(s['a'][0],1))].append(i)
    out=set()
    for k,ix in g.items():
        short=[i for i in ix if L(segs[i])<12]
        if len(short)>=8 and len(short)>=0.6*len(ix): out|=set(ix)
    return out
def split(segs):
    """outline / hatch / leader に分類"""
    dash=dashed_lines(segs)
    outline,hatch,leader=[],[],[]
    # 折れ線（円弧など）の一部になっている短い斜線はハッチではない
    cand=[i for i,s in enumerate(segs) if s['w']==0.48 and s['kind']=='l' and orient(s)=='d' and L(s)<8 and i not in dash]
    import math as _m
    from collections import defaultdict as _dd
    ep=_dd(list)
    for i in cand:
        for p in (segs[i]['a'],segs[i]['b']): ep[(round(p[0],1),round(p[1],1))].append(i)
    def ang(s): return _m.degrees(_m.atan2(s['b'][1]-s['a'][1],s['b'][0]-s['a'][0]))%180
    poly=set()
    for i in cand:
        ok=0
        for p in (segs[i]['a'],segs[i]['b']):
            for j in ep[(round(p[0],1),round(p[1],1))]:
                if j!=i and min(abs(ang(segs[i])-ang(segs[j])),180-abs(ang(segs[i])-ang(segs[j])))<25: ok+=1; break
        if ok==2: poly.add(i)
    for i,s in enumerate(segs):
        if i in dash: continue
        if s['w']==0.72: leader.append(s); continue
        o=orient(s); l=L(s)
        if s['w']==0.48 and o=='d' and s['kind']=='l' and l<8 and i not in poly: hatch.append(s); continue
        outline.append(s)
    return outline,hatch,leader
```
