# scripts/calc.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import pickle, collections
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
def region_breakdown(faces,K,target,hole_label):
    """target分類の面の外形（穴埋め）と、穴（欠除）を分類別にまとめる"""
    sel=[p for p,c in faces if c==target]
    if not sel: return None
    U=unary_union([p.buffer(0) for p in sel]).buffer(0.01).buffer(-0.01)
    polys=list(getattr(U,'geoms',[U]))
    gross=sum(Polygon(g.exterior).area for g in polys)*K
    net=sum(p.area for p in sel)*K
    tree=STRtree([p for p,c in faces]); labs=[c for p,c in faces]; geo=[p for p,c in faces]
    holes=collections.Counter(); 
    for g in polys:
        for ring in g.interiors:
            H=Polygon(ring); a=H.area*K
            if a<0.1: continue
            acc=collections.Counter()
            for j in tree.query(H):
                j=int(j); inter=geo[j].intersection(H).area
                if inter>0: acc[labs[j]]+=inter
            lab=hole_label(acc.most_common(1)[0][0] if acc else '')
            holes[(lab,round(a,2))]+=1
    listed=sum(a*n for (l,a),n in holes.items())
    resid=round(gross-listed-net,2)
    return dict(gross=round(gross,2),net=round(net,2),holes=holes,resid=resid,npoly=len(polys))
```
