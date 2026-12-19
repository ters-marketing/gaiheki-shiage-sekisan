# scripts/pdf/final.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, json, pickle, re, math; sys.path.insert(0,'./scripts/pdf')
from analyze import *
OUT={}
for n in ['D-5','D-6']:
    segs,words,lines=load(n); o,h,l=split(segs)
    alltags=tags_in(lines,l,(0,60,842,600))
    allco=[]
    for c in callouts_in(lines,None,(0,0,842,842)):
        c['tip'],_=callout_tip(c,segs); allco.append(c)
    for (nn,vn),bx in VIEWS.items():
        if nn!=n: continue
        fs=faces_of(o,bx); H=hatch_union(h,bx)
        mids=[Point((q['a'][0]+q['b'][0])/2,(q['a'][1]+q['b'][1])/2) for q in h if bx[0]<=q['a'][0]<=bx[2] and bx[1]<=q['a'][1]<=bx[3]]
        info=classify_faces(fs,H,mids)
        inb=lambda p: p and bx[0]<=p[0]<=bx[2] and bx[1]<=p[1]<=bx[3]
        tags=[t for t in alltags if inb(t['tip'])]; cos=[c for c in allco if inb(c['tip'])]
        regions={}   # name -> set(face idx)
        # J（ECP 変更）と「外壁仕上変更」: 同じ帯の面
        Jset=set()
        for t in tags:
            if t['tag']=='J':
                i=face_at(info,t['tip'])
                if i is not None: Jset|=band_flood(info,i)
        for c in cos:
            if c['title'].startswith('外壁仕上変更'):
                i=face_at(info,c['tip'])
                if i is not None: Jset|=band_flood(info,i)
        # D（フッ素樹脂塗装 FUE）: ハッチなし・細くない面をたどる
        Dset=set()
        seeds=[face_at(info,t['tip']) for t in tags if t['tag']=='D']+[face_at(info,c['tip']) for c in cos if 'ＦＵＥ' in ''.join(c['detail'])]
        seeds=[s for s in seeds if s is not None and not info[s]['hatched']]
        if seeds:
            Dset=flood(info,seeds,lambda x: (not x['hatched']) and (not x['thin']) and x['frame']<0.3)
            for sd in seeds:   # 縦長の帯（ガラリ状）は同じ柱列の面もつなぐ
                x0,_,x1,_=info[sd]['poly'].bounds
                col=lambda x,x0=x0,x1=x1: (not x['hatched']) and x['poly'].bounds[0]>=x0-0.6 and x['poly'].bounds[2]<=x1+0.6
                Dset|=flood(info,[sd],col)
        Bset={i for i,x in enumerate(info) if x['hatched']}-Jset
        area=lambda S: sum(info[i]['poly'].area for i in S)*K
        kas=[]
        for c in cos:
            if '笠木' in c['title']:
                r=kasagi_len2(o,c['tip']); kas.append(dict(tip=c['tip'],span=r,m=(r[1]-r[0])*KMM/1000 if r else None))
        OUT[(n,vn)]=dict(bx=bx,info=info,B=Bset,J=Jset,D=Dset,tags=tags,cos=cos,kas=kas,
                         areas=dict(B=area(Bset),J=area(Jset),D=area(Dset)))
        print(n,vn,{k:round(v,1) for k,v in OUT[(n,vn)]['areas'].items()},'笠木',[round(k['m'],2) if k['m'] else None for k in kas],
              'tags',sorted(set(t['tag'] for t in tags)))
pickle.dump(OUT,open('./out/final.pkl','wb'))
```
