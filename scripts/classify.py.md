# scripts/classify.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, json, re, collections
sys.path.insert(0,'./scripts')
from sheet import sheet; from region import faces; from views import VIEWS
from pipeline import only, GEOM, K, openings_of, thin, hatch_layers
from leaders import find_leaders, best_leader, FIN
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
MAIN={('A-6','南側(改修後)'):(111900,152800),('A-7','北側(改修後)'):(111850,152700),
      ('A-8','西側(改修後)'):(118800,131100),('A-8','東側(改修後)'):(137800,152200)}
from shapely.geometry import LineString
def hatch_regions(ents,bx,HL,buf=70):
    g=collections.defaultdict(list)
    for e in ents:
        if e.get(8) in HL and e['type']=='LINE' and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]:
            g[e[8]].append(LineString([(e[10],e[20]),(e[11],e[21])]).buffer(buf,cap_style=2))
    return {L:unary_union(v) for L,v in g.items()}
def xboxes(ents,bx,tol=40):
    # 対角線が2本交差する矩形（×印）＝開口とみなす
    ds=[e for e in ents if e['type']=='LINE' and e[8] in GEOM and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]
        and abs(e[11]-e[10])>300 and abs(e[21]-e[20])>300]
    out=[]
    for i,a in enumerate(ds):
        ax0,ax1=sorted((a[10],a[11])); ay0,ay1=sorted((a[20],a[21]))
        sa=(a[21]-a[20])*(a[11]-a[10])>0
        for b in ds[i+1:]:
            sb=(b[21]-b[20])*(b[11]-b[10])>0
            if sa==sb: continue
            bx0,bx1=sorted((b[10],b[11])); by0,by1=sorted((b[20],b[21]))
            if max(abs(ax0-bx0),abs(ax1-bx1),abs(ay0-by0),abs(ay1-by1))<tol:
                P=box(ax0,ay0,ax1,ay1)
                if 0.2<P.area*K<20 and not any(P.equals_exact(o,50) for o in out): out.append(P)
    return out
def classify_view(n,vn):
    ents,_=sheet(n); bx=VIEWS[n][vn]; x0,x1=MAIN[(n,vn)]
    fs=[f for f in faces(only(ents,GEOM),bx,set()) if f.area*K<2000]
    ops=openings_of(ents,bx,fs)+xboxes(ents,bx)
    HL=hatch_layers(ents,bx); hp=hatch_regions(ents,bx,HL)
    # callouts -> which hatch layer the finish text points at
    texts=[e for e in ents if e['type']=='TEXT' and FIN.search(e['text']) and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]]
    tips=[]
    for t,ch in find_leaders(ents,texts):
        bl=best_leader(t,ch)
        if bl: tips.append((t['text'],Point(bl[1][-1])))
    res=[]
    for f in fs:
        rp=f.representative_point()
        if not (x0<=rp.x<=x1): continue
        cls='塗装面'; hl=None
        if any(o.buffer(5).contains(rp) for o in ops): cls='建具'
        else:
            best=0
            for L,R in hp.items():
                c=f.intersection(R).area/f.area if f.area>0 else 0
                if c>=0.6 and c>best: best=c; hl=L
            if hl: cls='模様:'+hl
        res.append(dict(poly=f,cls=cls))
    # name the hatch classes from callouts whose tip lies in that class
    names={}
    for txt,P in tips:
        for r in res:
            if r['cls'].startswith('模様:') and r['poly'].buffer(30).contains(P):
                names.setdefault(r['cls'],collections.Counter())[txt]+=1
    # 防水形複層塗材Ｅの引き出し線が指す模様＝改修（塗装）範囲を示す模様 → 塗装面に統合
    paint_h=set()  # 斜線ハッチはブレース（写真で確認）。引き出し線による塗装面への統合はしない
    for r in res:
        if r['cls'] in paint_h: r['cls']='塗装面'; r['via']='改修部分の模様'
    return ents,bx,(x0,x1),res,ops,HL,names,tips
if __name__=='__main__':
    for (n,vn) in MAIN:
        ents,bx,xr,res,ops,HL,names,tips=classify_view(n,vn)
        agg=collections.Counter()
        for r in res: agg[r['cls']]+=r['poly'].area*K
        print(n,vn,'hatch',HL,{k:round(v,1) for k,v in agg.items()}); print('   names',{k:dict(v) for k,v in names.items()})
```
