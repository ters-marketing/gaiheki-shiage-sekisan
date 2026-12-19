# scripts/dxfparse.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
# Minimal R12 DXF parser (jw-cad output), Shift-JIS aware
import math
def load(path):
    raw = open(path,'rb').read().decode('cp932', errors='replace').replace('\r','').split('\n')
    pairs = [(raw[i].strip(), raw[i+1]) for i in range(0, len(raw)-1, 2)]
    ents=[]; in_ent=False; cur=None
    for code,val in pairs:
        if code=='0':
            if cur: ents.append(cur); cur=None
            if val=='SECTION': continue
            if val=='ENDSEC': in_ent=False; continue
            if in_ent: cur={'type':val}
        elif code=='2' and val=='ENTITIES' and cur is None: in_ent=True
        elif cur is not None:
            k=int(code)
            if k in (10,20,11,21,40,50,51,41): cur[k]=float(val)
            elif k in (62,72,73): cur[k]=int(val)
            else: cur[k]=val
    return ents
```
