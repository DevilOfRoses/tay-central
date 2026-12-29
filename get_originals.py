"""Replaces browser-captured photos with the photographers' original files. Run on a computer with normal internet:

  python3 get_originals.py          download every original, check its licence, then make the web sizes
  python3 get_originals.py KEY      the same for one photo

For each photo that has a "source" page on Wikimedia Commons it asks Commons for the file and its details, stops if the
licence or photographer no longer matches content/photos.json, checks the download is complete, and saves it untouched in
images/photos/originals/ (not kept in GitHub, because the files are large). Nothing else in photos.json changes except "copy"."""
import hashlib,html,json,os,re,subprocess,sys,time,urllib.parse,urllib.request
API=os.environ.get('COMMONS_API','https://commons.wikimedia.org/w/api.php');PAUSE=float(os.environ.get('PAUSE','3'));OUT='images/photos/originals'
UA={'User-Agent':'TayCentralSite/1.0 (https://taycentral.com/contact/)'}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60) as r:return r.read()
P=json.load(open('content/photos.json',encoding='utf-8'));os.makedirs(OUT,exist_ok=True);bad=0
keys=sys.argv[1:] or [k for k,x in P.items() if x.get('source')]
for k in keys:
    x=P[k];name=urllib.parse.unquote(x['source'].split('/wiki/',1)[1])
    try:
        q=json.loads(get(API+'?'+urllib.parse.urlencode(dict(action='query',format='json',formatversion=2,prop='imageinfo',iiprop='url|size|sha1|extmetadata',iiextmetadatafilter='LicenseShortName|Artist',titles=name))))
        i=q['query']['pages'][0]['imageinfo'][0];m=i['extmetadata'];lic=m['LicenseShortName']['value'];by=html.unescape(re.sub('<[^>]+>','',m['Artist']['value'])).strip().rstrip('.')
        if lic!=x['licence'] or by!=x['by']:raise ValueError(f'Commons now says "{by}, {lic}", but photos.json says "{x["by"]}, {x["licence"]}". Check the page by hand')
        d=get(i['url'])
        if hashlib.sha1(d).hexdigest()!=i['sha1']:raise ValueError('the download is incomplete. Run it again')
        open(f'{OUT}/{k}.jpg','wb').write(d);x['copy']=f'Original file, {i["width"]} x {i["height"]}, sha1 {i["sha1"]}';print(f'{k}: {i["width"]} x {i["height"]}, {lic}')
    except Exception as e:bad+=1;print(f'{k}: NOT replaced. {e}')
    time.sleep(PAUSE)
json.dump(P,open('content/photos.json','w',encoding='utf-8'),indent=1,ensure_ascii=False)
print(f'{len(keys)-bad} replaced, {bad} not.');subprocess.run([sys.executable,'make_photos.py'],check=True);sys.exit(bool(bad))
