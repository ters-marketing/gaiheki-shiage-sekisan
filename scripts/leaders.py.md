# scripts/leaders.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, math, re
sys.path.insert(0,'./scripts')
from sheet import sheet
FIN=re.compile(r'(複層塗材|刷毛引き|タイル|塗装|シール|パネル)')
def tbox(e):
    h=e.get(40,300); x1,y1=e[10],e[20]; x2,y2=e['x2'],e['y2']
    return (min(x1,x2)-150, min(y1,y2)-150, max(x1,x2)+150, max(y1,y2)+h+150)
def dbox(p,b):
    dx=max(b[0]-p[0],0,p[0]-b[2]); dy=max(b[1]-p[1],0,p[1]-b[3]); return math.hypot(dx,dy)
def find_leaders(ents, texts=None, near=450, tol=8):
    lines=[e for e in ents if e['type']=='LINE']
    out=[]
    for t in texts or [e for e in ents if e['type']=='TEXT' and FIN.search(e['text'])]:
        b=tbox(t)
        starts=[]
        for l in lines:
            p=(l[10],l[20]); q=(l[11],l[21]); dp,dq=dbox(p,b),dbox(q,b)
            L=math.hypot(q[0]-p[0],q[1]-p[1])
            if min(dp,dq)<near and max(dp,dq)>near+100 and L>200:
                # skip box edges: both endpoints near box handled by max>near
                starts.append((l,(p,q) if dp<dq else (q,p)))
        chains=[]
        for l,(a,c) in starts:
            used={id(l)}; path=[a,c]; cur=c
            while True:
                nxt=None
                for m in lines:
                    if id(m) in used or m.get(8)!=l.get(8): continue
                    for u,v in (((m[10],m[20]),(m[11],m[21])),((m[11],m[21]),(m[10],m[20]))):
                        if math.hypot(u[0]-cur[0],u[1]-cur[1])<tol and dbox(v,b)>dbox(cur,b): nxt=(m,v);break
                    if nxt: break
                if not nxt: break
                used.add(id(nxt[0])); cur=nxt[1]; path.append(cur)
            chains.append((l.get(8),path))
        out.append((t,chains))
    return out
if __name__=='__main__':
    ents,_=sheet(sys.argv[1])
    for t,ch in find_leaders(ents):
        print(t['text'], [(L,[(round(x),round(y)) for x,y in p]) for L,p in ch])

def is_diag(a,b):
    ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))%90
    return 3<ang<87
def best_leader(t, chains):
    b=tbox(t); c=[(L,p) for L,p in chains if any(is_diag(p[i],p[i+1]) for i in range(len(p)-1))]
    if not c: return None
    return min(c,key=lambda lp:dbox(lp[1][0],b))
```
