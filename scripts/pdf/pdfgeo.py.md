# scripts/pdf/pdfgeo.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import pymupdf as fitz, numpy as np
SHEETS={'D-5':'in/D-5.pdf','D-6':'in/D-6.pdf'}
def T(p): return (p.y, p.x)          # 図面座標: X=pdf y（右向き）, Y=pdf x（上向き）
def bez(p0,p1,p2,p3,n=12):
    t=np.linspace(0,1,n)[:,None]
    P=[np.array([q.y,q.x]) for q in (p0,p1,p2,p3)]
    return list(map(tuple,((1-t)**3*P[0]+3*(1-t)**2*t*P[1]+3*(1-t)*t**2*P[2]+t**3*P[3])))
def load(name):
    p=fitz.open(SHEETS[name])[0]
    segs=[]
    for d in p.get_drawings():
        w=round(d.get('width') or 0,2); col=d.get('color')
        for it in d['items']:
            if it[0]=='l': segs.append(dict(a=T(it[1]),b=T(it[2]),w=w,kind='l'))
            elif it[0]=='c':
                pts=bez(*it[1:5])
                for i in range(len(pts)-1): segs.append(dict(a=pts[i],b=pts[i+1],w=w,kind='c'))
            elif it[0]=='re':
                r=it[1]; c=[T(fitz.Point(r.x0,r.y0)),T(fitz.Point(r.x1,r.y0)),T(fitz.Point(r.x1,r.y1)),T(fitz.Point(r.x0,r.y1))]
                for i in range(4): segs.append(dict(a=c[i],b=c[(i+1)%4],w=w,kind='re'))
    words=[]
    for x0,y0,x1,y1,s,*_ in p.get_text('words'):
        words.append(dict(text=s,x0=y0,x1=y1,y0=x0,y1=x1,cx=(y0+y1)/2,cy=(x0+x1)/2))
    lines=[]
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines',[]):
            s=''.join(sp['text'] for sp in l['spans']); bb=l['bbox']
            lines.append(dict(text=s,x0=bb[1],x1=bb[3],y0=bb[0],y1=bb[2],cx=(bb[1]+bb[3])/2,cy=(bb[0]+bb[2])/2,dir=l['dir']))
    return segs,words,lines
```
