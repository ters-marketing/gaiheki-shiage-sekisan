# scripts/jwwtext.py

[参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。

```python
# -*- coding: utf-8 -*-
# [参考コード] 検証案件で使った一品物。対象範囲・レイヤー名・ファイル名が前提になっており、
# そのままでは動かない。考え方を見るためのもので、図面ごとに書き直して使う。
# 汎用部品は scripts/pdf/geo.py と scripts/sekisan.py を参照。
import struct,re
FONTS=['ＭＳ ゴシック','ＭＳ 明朝','ＭＳ Ｐゴシック','ＭＳ Ｐ明朝']
def read_cstr(d,q):
    if d[q:q+3]==b'\xff\xfe\xff':
        L=d[q+3]; q+=4
        if L==0xff: L=struct.unpack('<H',d[q:q+2])[0]; q+=2
        return d[q:q+2*L].decode('utf-16-le','replace'), q+2*L
    L=d[q]; q+=1
    if L==0xff: L=struct.unpack('<H',d[q:q+2])[0]; q+=2
    return d[q:q+L].decode('cp932','replace'), q+L
def jww_texts(path):
    d=open(path,'rb').read(); res=[]
    pats=[]
    for f in FONTS:
        s=f.encode('cp932'); pats.append(re.escape(bytes([len(s)])+s))
        u=f.encode('utf-16-le'); pats.append(re.escape(b'\xff\xfe\xff'+bytes([len(f)])+u))
    pat=re.compile(b'|'.join(pats))
    for m in pat.finditer(d):
        p=m.start(); font,q=read_cstr(d,p); text,_=read_cstr(d,q)
        x1,y1,x2,y2=struct.unpack('<4d',d[p-68:p-36])
        res.append(dict(text=text,font=font,x=x1,y=y1,x2=x2,y2=y2))
    return res
if __name__=='__main__':
    import sys
    for t in jww_texts(sys.argv[1]): print(f"({t['x']:8.1f},{t['y']:8.1f}) {t['text']}")
```
