# scripts/region.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, math
sys.path.insert(0,'./scripts')
from shapely.geometry import LineString, Point, box as sbox
from shapely.ops import unary_union, polygonize
def geoms(ents, bx, excl, ext=15.0):
    gs=[]
    for e in ents:
        if e.get(8) in excl: continue
        if e['type']=='LINE':
            x1,y1,x2,y2=e[10],e[20],e[11],e[21]; L=math.hypot(x2-x1,y2-y1)
            if L<1e-6: continue
            ux,uy=(x2-x1)/L*ext,(y2-y1)/L*ext
            pts=[(x1-ux,y1-uy),(x2+ux,y2+uy)]
        elif e['type'] in ('ARC','CIRCLE'):
            a0=math.radians(e.get(50,0)); a1=math.radians(e.get(51,360))
            if a1<=a0: a1+=2*math.pi
            pts=[(e[10]+e[40]*math.cos(a0+(a1-a0)*i/16),e[20]+e[40]*math.sin(a0+(a1-a0)*i/16)) for i in range(17)]
        else: continue
        ls=LineString(pts)
        if ls.length<1e-6: continue
        if ls.intersects(bx): gs.append(ls.intersection(bx))
    return gs
def faces(ents,bx,excl,snap=2.0):
    bx=sbox(*bx); gs=geoms(ents,bx,excl)
    u=unary_union(gs)
    return list(polygonize(u))
def face_at(fs,pt):
    P=Point(pt); c=[f for f in fs if f.contains(P)]
    return min(c,key=lambda f:f.area) if c else None
```
