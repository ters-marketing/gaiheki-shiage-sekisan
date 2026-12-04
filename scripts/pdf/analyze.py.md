# scripts/pdf/analyze.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, math, collections, json, re
sys.path.insert(0,'./scripts/pdf')
from pdfgeo import load; from prep import *
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union, polygonize
from shapely.strtree import STRtree
KMM=98.0; K=(KMM/1000)**2   # pt -> mm, pt² -> ㎡
def faces_of(outline,bx,ext=0.15):
    B=box(*bx); ls=[]
    for s in outline:
        (x1,y1),(x2,y2)=s['a'],s['b']; l=math.hypot(x2-x1,y2-y1)
        if l<1e-6: continue
        ux,uy=(x2-x1)/l*ext,(y2-y1)/l*ext
        g=LineString([(x1-ux,y1-uy),(x2+ux,y2+uy)])
        if g.intersects(B): ls.append(g.intersection(B))
    return [f for f in polygonize(unary_union(ls)) if f.area>0.05]
def chain_tip(segs,start,tol=0.6,maxsteps=20):
    """start点から繋がる線分をたどり、最も遠い端点を返す"""
    tree=STRtree([LineString([s['a'],s['b']]) for s in segs]); cur=start; used=set(); path=[start]
    for _ in range(maxsteps):
        best=None
        for j in tree.query(Point(cur).buffer(tol)):
            j=int(j)
            if j in used: continue
            s=segs[j]
            for u,v in ((s['a'],s['b']),(s['b'],s['a'])):
                if math.dist(u,cur)<tol and math.dist(v,start)>math.dist(cur,start)+0.3: best=(j,v); break
            if best: break
        if not best: break
        used.add(best[0]); cur=best[1]; path.append(cur)
    return cur,path
def tags_in(lines,leader,bx):
    out=[]
    for l in lines:
        t=l['text'].strip()
        if re.fullmatch(r'[A-J]',t) and bx[0]<l['cx']<bx[2] and bx[1]<l['cy']<bx[3]:
            c=(l['cx'],l['cy'])
            # 円の外周付近から出る引出線を探す
            best=None
            for s in leader:
                if s['kind']!='l': continue
                for u,v in ((s['a'],s['b']),(s['b'],s['a'])):
                    d=math.dist(u,c)
                    if 2.0<d<4.5 and math.dist(v,c)>d+1:
                        if best is None or d<best[0]: best=(d,u)
            tip=None; path=None
            if best:
                tip,path=chain_tip([s for s in leader if s['kind']=='l'],best[1])
            out.append(dict(tag=t,c=c,tip=tip,path=path))
    return out
def callouts_in(lines,thick,bx,pad=60):
    out=[]
    for l in lines:
        if not (bx[0]-pad<l['cx']<bx[2]+pad and bx[1]-pad<l['cy']<bx[3]+pad): continue
        if re.search(r'(外壁仕上|笠木)',l['text']):
            # 説明行をまとめる（同じ箱の中の後続行）
            out.append(dict(title=l['text'].replace('　',' ').strip(),x0=l['x0'],x1=l['x1'],cy=l['cy'],line=l))
    for c in out:
        sub=[l['text'].replace('　',' ').strip() for l in lines if abs(l['x0']-c['x0'])<30 and 0<c['cy']-l['cy']<14 and ('原設計' in l['text'] or '変更設計' in l['text'] or '製造所' in l['text'])]
        c['detail']=sub
    return out

def callout_tip(c,segs):
    th=[s for s in segs if s['w']>=1.2 and s['kind']=='l']
    bb=box(c['line']['x0']-6,c['line']['y0']-14,c['line']['x1']+6,c['line']['y1']+6)
    comp=[s for s in th if LineString([s['a'],s['b']]).distance(bb)<1.0]
    if not comp: return None,[]
    # 成長
    pts=lambda s:(s['a'],s['b'])
    grown=list(comp); changed=True
    while changed:
        changed=False
        for s in th:
            if s in grown: continue
            if any(math.dist(p,q)<0.6 for p in pts(s) for g in grown for q in pts(g)):
                grown.append(s); changed=True
            if len(grown)>40: break
    cen=(c['line']['cx'],c['line']['cy'])
    allp=[p for s in grown for p in pts(s)]
    deg=lambda p: sum(1 for q in allp if math.dist(p,q)<0.6)
    ends=[p for p in allp if deg(p)==1 and not bb.buffer(1).contains(Point(p))]
    if not ends: return None,grown
    tip=max(ends,key=lambda p:math.dist(p,cen))
    return tip,grown
def hatch_union(hatch,bx,buf=2.6):
    B=box(*bx)
    return unary_union([LineString([s['a'],s['b']]).buffer(buf) for s in hatch if B.contains(Point(s['a']))])
def classify_faces(fs,H,mids=None):
    out=[]
    mt=STRtree(mids) if mids else None
    for f in fs:
        cov=f.intersection(H).area/f.area
        if mt is not None and cov>=0.5:
            if not any(f.contains(mids[int(j)]) for j in mt.query(f)): cov=0.0   # 面の中にハッチ線が1本もない（窓など）
        thin=2*f.area/f.length<1.2
        out.append(dict(poly=f,hatched=cov>=0.5,cov=cov,thin=thin))
    tree=STRtree([x['poly'] for x in out])
    for x in out:
        b=x['poly'].boundary; tot=b.length; sh=0
        for j in tree.query(x['poly'].buffer(0.3)):
            y=out[int(j)]
            if y is x or not y['thin']: continue
            sh+=b.intersection(y['poly'].boundary.buffer(0.15)).length
        x['frame']=sh/tot if tot else 0      # 周囲が細い枠に囲まれている割合（ガラス面の目安）
    return out
def face_at(info,pt):
    P=Point(pt); c=[i for i,x in enumerate(info) if x['poly'].buffer(0.3).contains(P)]
    return min(c,key=lambda i:info[i]['poly'].area) if c else None
def flood(info,seeds,cond):
    tree=STRtree([x['poly'] for x in info]); seen=set(); st=list(seeds)
    while st:
        i=st.pop()
        if i in seen: continue
        seen.add(i)
        for j in tree.query(info[i]['poly'].buffer(0.3)):
            j=int(j)
            if j in seen or not cond(info[j]): continue
            if info[i]['poly'].boundary.intersection(info[j]['poly'].boundary.buffer(0.15)).length>1.0: st.append(j)
    return seen
def kasagi_len(outline,tip,ytol=2.5,gap=1.0):
    hs=[s for s in outline if orient(s)=='h' and abs(s['a'][1]-tip[1])<ytol]
    if not hs: return None
    # 先端に最も近い高さの線
    y=min(hs,key=lambda s:abs(s['a'][1]-tip[1]))['a'][1]
    iv=sorted((min(s['a'][0],s['b'][0]),max(s['a'][0],s['b'][0])) for s in hs if abs(s['a'][1]-y)<0.3)
    merged=[]
    for a,b in iv:
        if merged and a<=merged[-1][1]+gap: merged[-1][1]=max(merged[-1][1],b)
        else: merged.append([a,b])
    for a,b in merged:
        if a-1<=tip[0]<=b+1: return (a,b,y)
    return None

def stroke_types(hatch,bx):
    """各ハッチ線分を ×（交差） / ^（端点で接する） に分類"""
    B=box(*bx); hs=[s for s in hatch if B.contains(Point(s['a']))]
    G=[LineString([s['a'],s['b']]) for s in hs]; tree=STRtree(G)
    typ=[]
    for i,g in enumerate(G):
        t='?'
        for j in tree.query(g.buffer(0.2)):
            j=int(j)
            if j==i: continue
            inter=g.intersection(G[j])
            if inter.is_empty: 
                if g.distance(G[j])<0.25: 
                    # 端点どうしが近い→ ^
                    ea=[Point(p) for p in g.coords]; eb=[Point(p) for p in G[j].coords]
                    if min(a.distance(b) for a in ea for b in eb)<0.3: t='^'
                continue
            p=inter if inter.geom_type=='Point' else inter.centroid
            ends=[Point(q) for q in g.coords]+[Point(q) for q in G[j].coords]
            if min(p.distance(e) for e in ends)>0.5: t='x'; break
            else: t='^'
        typ.append(t)
    return hs,typ

def band_flood(info,seed,tol=0.6):
    """同じ帯（上下端が同じ）の面を横につないだ範囲"""
    f0=info[seed]['poly']; _,y0,_,y1=f0.bounds
    cond=lambda x: abs(x['poly'].bounds[1]-y0)<tol and abs(x['poly'].bounds[3]-y1)<tol
    return flood(info,[seed],cond)
def kasagi_len2(outline,tip,ytol=4.0,gap=1.0):
    hs=[s for s in outline if orient(s)=='h' and abs(s['a'][1]-tip[1])<ytol and math.dist(s['a'],s['b'])>2]
    best=None
    ys=sorted(set(round(s['a'][1],1) for s in hs),key=lambda y:abs(y-tip[1]))
    for y in ys:
        iv=sorted((min(s['a'][0],s['b'][0]),max(s['a'][0],s['b'][0])) for s in hs if abs(s['a'][1]-y)<0.3)
        merged=[]
        for a,b in iv:
            if merged and a<=merged[-1][1]+gap: merged[-1][1]=max(merged[-1][1],b)
            else: merged.append([a,b])
        for a,b in merged:
            if a-1.5<=tip[0]<=b+1.5 and b-a>20: return (a,b,y)
    return None
```
