# scripts/pipeline.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, re, json, math
sys.path.insert(0,'./scripts')
from sheet import sheet; from region import faces; from views import VIEWS
from leaders import find_leaders, best_leader, FIN
from shapely.geometry import Point, Polygon, box, LineString
from shapely.ops import unary_union, polygonize
GEOM_EXCL_ALL=None
GEOM={'_e-f_','_e-c_'}; OPEN={'_e-c_'}
K=2.25/1e6   # DXF単位^2 -> ㎡ (補正係数1.5の2乗)
def only(ents,layers): return [e for e in ents if e.get(8) in layers or e['type']=='TEXT']
def face_near(fs,pt,r=60):
    best=None
    for dx,dy in [(0,0),(r,0),(-r,0),(0,r),(0,-r),(r,r),(-r,-r),(r,-r),(-r,r)]:
        P=Point(pt[0]+dx,pt[1]+dy); c=[f for f in fs if f.contains(P)]
        if c:
            f=min(c,key=lambda f:f.area)
            if best is None or f.area>best.area: best=f
        if best is not None and (dx,dy)==(0,0): return best,0
    return best,1
def openings_of(ents,bx,fs=None):
    from shapely.geometry import MultiLineString
    ec=[LineString([(e[10],e[20]),(e[11],e[21])]) for e in ents if e.get(8) in OPEN and e['type']=='LINE' and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]]
    ecU=unary_union(ec) if ec else None
    res=[]
    if fs is not None:
        for f in fs:
            for h in f.interiors:
                H=Polygon(h); a=H.area*K
                if 0.2<a<80 and ecU is not None and H.buffer(-5).intersects(ecU): res.append(H)
    fs2=faces(only(ents,OPEN),bx,set())
    U=unary_union([Polygon(f.exterior) for f in fs2])
    for g in getattr(U,'geoms',[U]):
        P=Polygon(g.exterior); a=P.area*K
        if 0.2<a<80 and not any(P.intersects(H.buffer(-5)) for H in res): res.append(P)
    # keep maximal
    res=[r for r in res if not any(o is not r and o.area>r.area and o.buffer(5).contains(r) for o in res)]
    return res
def hatch_layers(ents,bx):
    import collections
    st=collections.defaultdict(collections.Counter)
    for e in ents:
        if e['type']!='LINE' or not(bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]): continue
        dx,dy=e[11]-e[10],e[21]-e[20]
        o='h' if abs(dy)<1 else 'v' if abs(dx)<1 else ('d+' if dx*dy>0 else 'd-')
        st[e[8]][o]+=1
    res=set()
    for L,c in st.items():
        n=sum(c.values()); top=c.most_common(1)[0][1]
        if L not in GEOM and n>=40 and (top/n>=0.85 or (c['d+']+c['d-'])/n>=0.85): res.add(L)
    return res
def thin(f): return 2*f.area/f.length<60
def adjacency(fs):
    from shapely.strtree import STRtree
    tree=STRtree(fs); adj={i:set() for i in range(len(fs))}
    for i,f in enumerate(fs):
        for j in tree.query(f.buffer(1)):
            j=int(j)
            if j<=i: continue
            if f.boundary.intersection(fs[j].boundary).length>20: adj[i].add(j); adj[j].add(i)
    return adj
def run(n):
    ents,_=sheet(n); out=[]
    for vn,bx in VIEWS[n].items():
        fs=faces(only(ents,GEOM),bx,set())
        fs=[f for f in fs if f.area*K<2000]
        ops=openings_of(ents,bx,fs)
        texts=[e for e in ents if e['type']=='TEXT' and FIN.search(e['text']) and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]]
        items=[]
        for t,ch in find_leaders(ents,texts):
            item=dict(sheet=n,view=vn,text=t['text'],txt=(t[10],t[20]))
            bl=best_leader(t,ch)
            if not bl: item.update(status='候補なし',reason='引き出し線を特定できない'); items.append(item); continue
            tip=bl[1][-1]; item['leader']=bl[1]; item['tip']=tip
            kind=t['text'].split('：')[0].split('　')[0]; item['kind']=kind
            op=[o for o in ops if o.buffer(30).contains(Point(tip))]
            if op and kind!='外壁':
                o=min(op,key=lambda o:o.area)
                item.update(status='候補',mode='opening',reg=o,nudged=0); items.append(item); continue
            f,nudged=face_near(fs,tip)
            if f is None: item.update(status='候補なし',reason='引き出し線の先が閉領域にない'); items.append(item); continue
            item.update(status='候補',mode='flood' if kind=='外壁' else 'face',face=fs.index(f),reg=Polygon(f.exterior),nudged=nudged)
            items.append(item)
        # flood fill for 外壁 (same text merged)
        adj=None
        block=set()
        HL=hatch_layers(ents,bx)
        hm=[Point((e[10]+e[11])/2,(e[20]+e[21])/2) for e in ents if e.get(8) in HL and e['type']=='LINE' and bx[0]<e[10]<bx[2] and bx[1]<e[20]<bx[3]]
        from shapely.strtree import STRtree
        htree=STRtree(hm) if hm else None
        for i,f in enumerate(fs):
            if htree is not None and sum(1 for j in htree.query(f) if f.contains(hm[int(j)]))>=3: block.add(i)
            rp=f.representative_point()
            if any(o.contains(rp) for o in ops) or thin(f): block.add(i)
            if any(it.get('mode')=='face' and it['reg'].contains(rp) for it in items): block.add(i)
        groups={}
        for it in items:
            if it.get('mode')=='flood': groups.setdefault(it['text'],[]).append(it)
        for txt,its in groups.items():
            if adj is None: adj=adjacency(fs)
            seeds=[it['face'] for it in its]
            print('  hatch layers',vn,HL,file=sys.stderr)
            xs=[(fs[i].bounds[0],fs[i].bounds[2]) for i in seeds]
            def colok(i):
                a,_,b,_=fs[i].bounds; w=max(b-a,1)
                ov=max(min(b,x1)-max(a,x0) for x0,x1 in xs)
                return ov>=0.5*w
            seen=set(); stack=list(seeds)
            while stack:
                i=stack.pop()
                if i in seen or (i not in seeds and i in block): continue
                seen.add(i); stack+=list(adj[i])
            R=unary_union([fs[i] for i in seen])
            for k,it in enumerate(its):
                it['reg']=R; it['group']=len(its); it['primary']=(k==0)
        for it in items:
            if it['status']!='候補': out.append(it); continue
            R=it['reg']
            Rf=unary_union([Polygon(g.exterior) for g in getattr(R,'geoms',[R])])
            if it['mode']=='opening':
                ded=[]; gross=R.area*K
            else:
                ded=[o for o in ops if Rf.contains(o.representative_point()) and o.area<Rf.area*0.9]
                gross=Rf.area*K
            dsum=sum(o.intersection(Rf).area for o in ded)*K
            net=gross-dsum
            conf='高'
            if it['nudged'] or gross<0.05: conf='要確認'
            elif it['mode']=='flood': conf='中'
            it.update(gross=gross,openings=[o.area*K for o in ded],ded=dsum,net=net,conf=conf,
                      poly=[list(g.exterior.coords) for g in getattr(Rf,'geoms',[Rf])],
                      opolys=[list(o.exterior.coords) for o in ded])
            it.pop('reg',None)
            out.append(it)
    return out
if __name__=='__main__':
    allres=[]
    for n in ['A-6','A-7','A-8']:
        r=run(n); allres+=r
        for it in r:
            if it['status']=='候補':
                if it.get('primary') is False: continue
                print(n,it['view'],f"{it['text'][:24]:26}",it['mode'],it.get('group',''),f"総{it['gross']:8.2f} 開口{len(it['openings']):2}件 -{it['ded']:6.2f} 正味{it['net']:8.2f} 確度{it['conf']}")
            else: print(n,it['view'],f"{it['text'][:24]:26}",it['status'],it['reason'])
    json.dump(allres,open('./out/candidates.json','w'),ensure_ascii=False,default=float)
```
