"""Makes the web sizes of every photo in content/photos.json. Run after adding or changing one:  python3 make_photos.py
Uses the photographer's original from images/photos/originals/ when get_originals.py has fetched it.
Needs Pillow (pip install pillow). The site build itself does not: it only uses the files this makes.

Each photo needs one good JPG in images/photos/. "crop" is optional: [left, top, right, bottom] as fractions, 0 to 1.
Everything is cut to 3:2 so photos line up, and saved without location or camera data."""
import json,os
from PIL import Image,ImageOps
P=json.load(open('content/photos.json',encoding='utf-8'));R=3/2;W=(480,800,1200);os.makedirs('images/web',exist_ok=True);keep=set()
def fit(im,r):
    w,h=im.size
    if w/h>r:n=round(h*r);x=(w-n)//2;return im.crop((x,0,x+n,h))
    n=round(w/r);y=(h-n)//2;return im.crop((0,y,w,y+n))
for k,x in P.items():
    if not x.get('file'):continue
    src=f'images/photos/originals/{k}.jpg'
    im=ImageOps.exif_transpose(Image.open(src if os.path.isfile(src) else x['file'])).convert('RGB');c=x.get('crop')
    if c:im=im.crop([round(v*im.size[i%2]) for i,v in enumerate(c)])
    im=fit(im,R);ws=[w for w in W if w<=im.width] or [im.width]
    if im.width>ws[-1]*1.15 and ws[-1]<1200:ws.append(im.width)
    x['sizes']=ws
    for w in ws:
        s=im.resize((w,round(w/R)),Image.LANCZOS)
        s.save(f'images/web/{k}-{w}.webp',quality=74 if w<=800 else 64,method=6);keep.add(f'{k}-{w}.webp')
        if w==min(ws,key=lambda v:abs(v-800)):s.save(f'images/web/{k}-{w}.jpg',quality=78,optimize=True,progressive=True);keep.add(f'{k}-{w}.jpg');x['fallback']=w
for f in os.listdir('images/web'):
    if f not in keep and not f.startswith('marcus'):os.remove('images/web/'+f)
for f in('marcus','marcus-small'):Image.open(f'images/{f}.jpg').convert('RGB').save(f'images/web/{f}.webp',quality=80,method=6)
json.dump(P,open('content/photos.json','w',encoding='utf-8'),indent=1,ensure_ascii=False);print(len(keep),'files,',sum(os.path.getsize('images/web/'+f) for f in keep)//1024,'KB in all sizes')
