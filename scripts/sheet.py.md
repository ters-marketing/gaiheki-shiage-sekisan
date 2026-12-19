# scripts/sheet.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import sys, numpy as np
sys.path.insert(0,'./scripts')
from dxfparse import load
from jwwtext import jww_texts
SHEETS={'A-6':('in/A-6.dxf','in/A-6.jww'),
        'A-7':('in/A-7.dxf','in/A-7.jww'),
        'A-8':('in/A-8.dxf','in/A-8.jww')}
def sheet(name):
    dxf,jww=SHEETS[name]
    ents=load(dxf); jt=jww_texts(jww)
    dt=[e for e in ents if e['type']=='TEXT']
    assert len(dt)==len(jt),(len(dt),len(jt))
    J=np.array([[t['x'],t['y']] for t in jt]); D=np.array([[e[10],e[20]] for e in dt])
    ax=np.polyfit(J[:,0],D[:,0],1); ay=np.polyfit(J[:,1],D[:,1],1)
    res=np.abs(np.polyval(ax,J[:,0])-D[:,0]).max()
    for e,t in zip(dt,jt):
        e['text']=t['text']; e['x2']=np.polyval(ax,t['x2']); e['y2']=np.polyval(ay,t['y2'])
    return ents, (ax,ay,res)
if __name__=='__main__':
    for n in SHEETS:
        ents,(ax,ay,res)=sheet(n); print(n,len(ents),ax,ay,'maxres',res)
```
