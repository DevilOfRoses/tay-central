"""Full check. Run: python3 test.py   (needs Playwright with Chromium). Works on temporary copies, never on your files."""
import html as html_,subprocess,json,re,os,shutil,tempfile,glob,functools,threading,sys
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import unquote,urljoin,urlparse
HERE=os.path.dirname(os.path.abspath(__file__));SHOT=os.environ.get('SHOTS');F=[0,0];AUD=open(HERE+'/audit.js').read()
def chk(n,ok,x=''):F[not ok]+=1;print('PASS' if ok else 'FAIL',n,'' if ok else x)
def copy():
    d=tempfile.mkdtemp()+'/s';shutil.copytree(HERE,d,ignore=shutil.ignore_patterns('dist','z','*.zip','__pycache__','.git'))
    conf(d,live=False,privacy_reviewed=False)  # the tests always start from the staging state, even after launch
    for f in glob.glob(d+'/content/en/*.html'):
        if '"status": "published"' in open(f).read():meta(d,os.path.basename(f)[:-5],status='reviewed',published=None,approved_by=None)
    return d
def build(d,*a):r=subprocess.run([sys.executable,'build.py',*a],cwd=d,capture_output=True,text=True);return r.returncode,r.stdout+r.stderr
def conf(d,**k):c=json.load(open(d+'/config.json'));c.update(k);json.dump(c,open(d+'/config.json','w'))
def art(d,s,m,b='<h2>One</h2><p>Body text.</p>',l='en'):os.makedirs(f'{d}/content/{l}',exist_ok=True);open(f'{d}/content/{l}/{s}.html','w').write('<!--\n'+json.dumps(m)+'\n-->\n'+b)
def meta(d,s,**k):
    p=f'{d}/content/en/{s}.html';t=open(p).read();m=json.loads(t[4:t.index('-->')]);m.update(k);open(p,'w').write('<!--\n'+json.dumps(m)+'\n'+t[t.index('-->'):])
alltext=lambda d:''.join(open(f).read() for f in glob.glob(d+'/dist/**/*.*',recursive=True) if f.endswith(('.html','.xml','.js')))
def shut(w):
    """Closes a browser window only after every request the test is answering has finished. Closing mid-answer printed a CancelledError."""
    w.unroute_all(behavior='wait');w.close()
class Srv(ThreadingHTTPServer):
    """A browser that leaves a page drops its downloads. That is normal, so only other server errors are printed."""
    def handle_error(s,rq,ad):
        if not isinstance(sys.exc_info()[1],(BrokenPipeError,ConnectionResetError)):SERR.append(repr(sys.exc_info()[1]));super().handle_error(rq,ad)
SERR=[]
def serve(d):
    hf=[l.strip().split(': ',1) for l in open(d+'/_headers').read().split('/assets/')[0].splitlines()[1:] if ': ' in l]
    class Q(SimpleHTTPRequestHandler):
        def end_headers(s):
            for a,b in hf:s.send_header(a,b)
            super().end_headers()
        def log_message(s,*a):0
    h=Srv(('localhost',0),functools.partial(Q,directory=d));threading.Thread(target=h.serve_forever,daemon=True).start();return h,f'http://localhost:{h.server_port}/'

print('--- adding, holding and publishing articles')
d=copy();o=build(d);chk('clean build',o[0]==0,o[1]);base=len(re.findall('<loc>',open(d+'/dist/sitemap.xml').read()))
N=dict(title='Temporary test article',description='A test.',topic='living',short='Short answer.',status='draft',sources=[['https://www.mom.gov.sg','MOM']])
art(d,'temp-test',N);o=build(d);chk('new draft builds with no other file changed',o[0]==0,o[1])
chk('draft is out of the website, search, sitemap and related links','temp-test' not in alltext(d) and not os.path.exists(d+'/dist/guides/temp-test'));chk('draft shows in the private preview, labelled','Draft, held back.' in open(d+'/preview.html').read())
art(d,'temp-test',{**N,'status':'reviewed','reviewed':'2026-12-26','reviewed_by':'Test'});o=build(d);chk('a source link alone does not count as a check',o[0]!=0 and 'does not count' in o[1],o[1])
R={**N,'status':'reviewed','reviewed':'2026-12-26','reviewed_by':'Test','checks':[dict(claim='x',result='confirmed',source='https://www.mom.gov.sg')]}
art(d,'temp-test',R);o=build(d);h=open(d+'/dist/guides/temp-test/index.html').read() if o[0]==0 else '';chk('reviewed article builds, with fallback next and related guides',h.count('class="nx"')==1 and 'Also useful' in h,o[1])
chk('new article reaches search and sitemap','temp-test' in open(d+'/dist/sitemap.xml').read() and 'guides/temp-test/' in open(d+'/dist/assets/data.js').read())
for k in('title','topic','short','description'):
    art(d,'temp-test',{**R,k:''});o=build(d);chk(f'missing {k} stops the build',o[0]!=0 and k in o[1],o[1])
art(d,'temp-test',{**R,'status':'published'});o=build(d);chk('publishing by hand without a date or approver is refused',o[0]!=0 and 'approved_by' in o[1],o[1])
art(d,'temp-test',{**R,'reviewed':'2099-01-01'});chk('future dates are refused',build(d)[0]!=0)
os.remove(d+'/content/en/temp-test.html');o=build(d);chk('removing it returns to the original site',o[0]==0 and len(re.findall('<loc>',open(d+'/dist/sitemap.xml').read()))==base and 'temp-test' not in alltext(d))
meta(d,'pr-rejected',status='draft');o=build(d);chk('links to a held article become plain text',o[0]==0 and 'guides/pr-rejected' not in alltext(d),o[1])

print('--- drafts, approval, closures and photos')
# words that must not reach the website while the guide is a draft. Publishing one updates these checks by itself
ONLY={'singapore-citizenship':(),'after-pr-approval':('What to do next',),'cpf-after-pr':('How CPF changes your take-home pay',),'food-spots-december-2026':('HanBroth','Casa Osteria'),'what-to-eat-queenstown-alexandra':('Woksta','Ceylonese','Queenstown and Alexandra'),'what-to-eat-chinatown-hong-lim':('Omu Place','Hong Lim'),'singapore-job-offer':('key employment terms',),'childcare-for-foreign-families':('KCare','Sparkletots'),'mrt-bus-fares-and-commute':('simplygo',),'singapore-know-how':('void deck is','Void deck</th>'),'free-family-weekends':('Jacob Ballas',)}
AM={os.path.basename(f)[:-5]:json.loads(open(f).read().split('<!--')[1].split('-->')[0]) for f in glob.glob(HERE+'/content/en/*.html')};D3=[s for s,m in AM.items() if m['status']=='draft'];HELD_=[s for s in D3 if AM[s].get('hold')];NP=sum(m['status']=='published' for m in AM.values());ON={k:m for k,m in AM.items() if m['status']=='published'};TJ=json.load(open(HERE+'/content/topics.json'));NT=lambda x:sum(m['topic']==x for m in ON.values())
PRT=[k for k,m in ON.items() if m['topic']=='pr'];SVC=[k for k,m in ON.items() if m['topic']=='pr' or m.get('contact')=='service'];INV=[k for k,m in ON.items() if m.get('invite')];NW=sum(k in SVC or bool(TJ[m['topic']].get('pr_line')) for k,m in ON.items());L=tempfile.mkdtemp()+'/s';shutil.copytree(HERE,L,ignore=shutil.ignore_patterns('dist','z','*.zip','__pycache__','.git'));o=build(L);t=alltext(L)
chk('the site as set up today builds with exactly the published guides',o[0]==0 and f'{NP} published, 0 reviewed, {len(D3)} draft' in o[1] and len(os.listdir(L+'/dist/guides'))==NP+1,o[1])
chk('drafts, their titles, stalls, photos and open questions are nowhere in the website',set(D3)<=set(ONLY) and not any('guides/'+x in t for x in D3) and not any(w in t for x in D3 for w in ONLY[x] if not any(w in ONLY[y] for y in ONLY if y not in D3)) and not any(w in t for w in('Draft by Claude','Photo needed','For Marcus to decide')) and ('what-to-eat-chinatown-hong-lim' not in D3 or not glob.glob(L+'/dist/assets/hong-lim*')))
pv=open(L+'/preview.html').read();chk('they are in the private preview, with what must be settled first',all(f'data-view="{x}"' in pv for x in D3) and pv.count('Before this can be published:')==len(HELD_) and pv.count('For Marcus to decide:')==sum(bool(AM[s].get('decide')) for s in D3) and pv.count('Draft by Claude. Not yet read by Marcus')==len(D3))
chk('the private preview file says so in its title and asks search engines to stay away','<title>Private preview: ' in pv and '<meta name="robots" content="noindex,nofollow">' in pv)
UT=lambda q:re.findall(r'data-until="([\d-]+)"',q);d=copy();p_=d+'/content/en/pr-rejected.html';x_=open(p_).read();open(p_,'w').write(x_+'<p>Keep{{until:2099-01-01}} FUTURENOTE{{end}}{{until:2020-01-01}} PASTNOTE{{end}}</p>');o=build(d);t_=open(d+'/dist/guides/pr-rejected/index.html').read();chk('dated notes: shown until their day, dropped afterwards',o[0]==0 and 'FUTURENOTE' in t_ and 'PASTNOTE' not in t_ and UT(t_)==['2099-01-01'],o[1])
meta(d,'pr-rejected',review_due='2026-12-01');o=build(d,'publish','pr-rejected','--approved-by','Tester');chk('a guide past its check date cannot be published',o[0]!=0 and 'due for a fact check' in o[1],o[1])
d=copy();meta(d,'after-pr-approval',status='reviewed',reviewed='2026-12-29',reviewed_by='Test',hold=['An open question']);o=build(d);chk('a draft with open questions cannot move on',o[0]!=0 and 'under "hold"' in o[1],o[1])
d=copy();o=build(d,'publish','ep-vs-pr');chk('publishing without naming who read it is refused',o[0]!=0 and '--approved-by' in o[1],o[1]);build(d,'publish','ep-vs-pr','--approved-by','Real Reader');chk('and records the name given','"approved_by": "Real Reader"' in open(d+'/content/en/ep-vs-pr.html').read())
j=json.load(open(HERE+'/content/journeys.json'));g={x for v in j.values() for q in v['stages'] for x in q['guides']};chk('every guide belongs to a journey',g=={os.path.basename(f)[:-5] for f in glob.glob(HERE+'/content/en/*.html')},g)
B0=json.load(open(HERE+'/content/cpf.json'));exp=[[s-int(min(s,8000)*y+1e-9) for y in(.05,.15,.2)] for s in(5000,6000,8000,10000,12000)];chk('CPF take-home table adds up',all(f'<td>S${n:,}</td>' in pv.split('data-view="cpf-after-pr"')[1].split('</section>')[0] for r_ in exp for n in r_) and exp[1]==[5700,5100,4800] and exp[3]==[9600,8800,8400],exp)
d=copy();c=json.load(open(d+'/content/centres.json'));c['toa-payoh-lorong-8']['closures']=[{'from':'2020-01-01','to':'2020-01-02','why':'cleaning'}];json.dump(c,open(d+'/content/centres.json','w'));build(d);h=open(d+'/dist/guides/what-to-eat-toa-payoh/index.html').read();chk('a closing date that has passed is dropped at the next build','2020' not in h and 'data-none><b>Lorong 8' in h and '15 Mar 2027' in h)
print('--- photo rights, sizes and video')
from PIL import Image as Im
def pj(d,k,**v):q=json.load(open(d+'/content/photos.json'));q[k].update(v);json.dump(q,open(d+'/content/photos.json','w'))
for v,w in((dict(permission=False),'permission'),(dict(licence='All rights reserved'),'Use one of'),(dict(source=''),'source'),(dict(alt=''),'alt'),(dict(taken='2099-01-01'),'real "taken" date')):
    d=copy();pj(d,'west-hall',**v);o=build(d);chk(f'a photo without its rights or details stops the build: {w}',o[0]!=0 and w in o[1] and 'Traceback' not in o[1],o[1])
d=copy();Im.new('RGB',(1600,1200),'#789').save(d+'/images/photos/front.jpg');pj(d,'lorong-8-front',file='images/photos/front.jpg',alt='Front',caption='The front.',taken='2026-12-20',permission=True);o=build(d);chk('a new photo without web sizes says what to run',o[0]!=0 and 'make_photos.py' in o[1],o[1])
r_=subprocess.run([sys.executable,'make_photos.py'],cwd=d,capture_output=True,text=True);o=build(d);h=open(d+'/dist/guides/what-to-eat-toa-payoh/index.html').read();chk("Marcus's own photo then appears with his name, the month and no licence link",o[0]==0 and 'Photo: Marcus Tay, Dec 2026.' in h and 'lorong-8-front-1200.webp' in h and 'lorong-8-front' not in open(d+'/dist/photo-credits/index.html').read(),(r_.stderr,o[1]))
PJ=json.load(open(L+'/content/photos.json'));cr=open(L+'/dist/photo-credits/index.html').read();im=set(re.findall(r'assets/([a-z-]+)-\d+\.webp',t+cr));chk('every photo on the site is credited, with its original and licence',im and all(E_ in cr for k in im if k in PJ for E_ in(PJ[k]['by'],PJ[k]['licence_url'],html_.escape(PJ[k]['source']))),im)
chk('every credited photo names its photographer near the photo',all('Credits and licences' in x or 'class="cr"' in x or 'images/web' in x or 'photo-credits' in f for f,x in((f,open(f).read()) for f in glob.glob(L+'/dist/**/index.html',recursive=True)) if re.search(r'<source type="image/webp" srcset="[^"]*\d+w',x)))
from PIL import Image as Q_
chk('no location or camera data left in any photo',all(not Q_.open(f).getexif() for f in glob.glob(L+'/dist/assets/*.jpg')+glob.glob(L+'/dist/assets/*.webp')))
d=copy();json.dump({'hello':{'title':'Hello'}},open(d+'/content/videos.json','w'));f=d+'/content/en/hawker-food.html';x=open(f).read();open(f,'w').write(x+'{{video:hello}}');o=build(d);chk('an unfinished video stops the build and never shows an empty box',o[0]!=0 and 'transcript' in o[1],o[1]);chk('dates are records: a later build leaves every one as it was',(lambda x:(open(x+'/build.py','w').write(open(HERE+'/build.py').read().replace("TODAY=datetime.date.today().isoformat()","TODAY='2027-06-01'")),build(x)[0]==0 and all(re.findall(r'"date(?:Published|Modified)": "[^"]+"',open(f).read())==re.findall(r'"date(?:Published|Modified)": "[^"]+"',open(f.replace(x,L)).read()) for f in glob.glob(x+'/dist/guides/*/index.html')) and open(x+'/dist/sitemap.xml').read()==open(L+'/dist/sitemap.xml').read())[1])(shutil.copytree(L,tempfile.mkdtemp()+'/s')))
chk('no video on the site today','class="play"' not in t)
os.makedirs(d+'/video');subprocess.run('ffmpeg -loglevel error -y -f lavfi -i testsrc=s=360x640:d=2 -pix_fmt yuv420p video/hello.mp4 && ffmpeg -loglevel error -y -i video/hello.mp4 -frames:v 1 video/hello.jpg',shell=True,cwd=d);open(d+'/video/hello.vtt','w').write('WEBVTT\n\n00:00.000 --> 00:02.000\nHello.\n')
json.dump({'hello':dict(title='Hello from Marcus',file='video/hello.mp4',poster='video/hello.jpg',captions='video/hello.vtt',transcript=['Hello.'],length='2 seconds',width=360,height=640)},open(d+'/content/videos.json','w'));o=build(d);DV=d;chk('a complete video builds',o[0]==0 and os.path.exists(d+'/dist/assets/hello.mp4'),o[1])
d=copy();Im.new('RGB',(1600,1200),'#a63').save(d+'/images/photos/chey-sua-dish.jpg');pj(d,'chey-sua-dish',file='images/photos/chey-sua-dish.jpg',alt='Plate',caption='Chey Sua, S$5 plate.',taken='2026-12-20',permission=True);subprocess.run([sys.executable,'make_photos.py'],cwd=d,capture_output=True);o=build(d);x=open(d+'/dist/guides/what-to-eat-toa-payoh/index.html').read().split('<section class="stall">')[1];chk('his own dish photo replaces the general one and its label',o[0]==0 and 'chey-sua-dish-' in x and 'Illustrative' not in x and 'assets/carrot-cake' not in x and 'Photo: Marcus Tay' in x,o[1])
d=copy();pj(d,'carrot-cake',illustrative=False);o=build(d);chk('a general photo beside a stall cannot lose its label by accident',o[0]!=0 and 'illustrative' in o[1],o[1])
import io,hashlib,http.server
B_=io.BytesIO();Im.effect_noise((4000,3000),60).convert('RGB').save(B_,'JPEG');B_=B_.getvalue()
class CM(http.server.BaseHTTPRequestHandler):
    lic='CC0'
    def log_message(s,*a):0
    def do_GET(s):
        b=B_ if s.path=='/f.jpg' else json.dumps({'query':{'pages':[{'imageinfo':[{'url':f'http://localhost:{s.server.server_port}/f.jpg','width':4000,'height':3000,'sha1':hashlib.sha1(B_).hexdigest(),'extmetadata':{'LicenseShortName':{'value':CM.lic},'Artist':{'value':'<a href="x">ProjectManhattan</a>.'}}}]}]}}).encode();s.send_response(200);s.end_headers();s.wfile.write(b)
cm=ThreadingHTTPServer(('localhost',0),CM);threading.Thread(target=cm.serve_forever,daemon=True).start();EV=dict(os.environ,COMMONS_API=f'http://localhost:{cm.server_port}/api',PAUSE='0')
d=copy();r_=subprocess.run([sys.executable,'get_originals.py','carrot-cake'],cwd=d,capture_output=True,text=True,env=EV);q=json.load(open(d+'/content/photos.json'))['carrot-cake'];o=build(d);chk('originals: fetched, checked, recorded and used for the web sizes',r_.returncode==0 and open(d+'/images/photos/originals/carrot-cake.jpg','rb').read()==B_ and q['copy'].startswith('Original file, 4000 x 3000') and q['licence']=='CC0' and q['sizes'][-1]==1200 and o[0]==0,(r_.stdout,r_.stderr))
CM.lic='CC BY-NC 4.0';d=copy();r_=subprocess.run([sys.executable,'get_originals.py','carrot-cake'],cwd=d,capture_output=True,text=True,env=EV);chk('originals: a changed licence is refused and the old copy stays',r_.returncode!=0 and 'NOT replaced' in r_.stdout and not os.path.exists(d+'/images/photos/originals/carrot-cake.jpg'),r_.stdout)
print('--- settings and data errors')
for k,v,w in(('whatsapp','+65 9232','digits only'),('base_url','taycentral.com','base_url'),('email','marcus','valid address'),('form_endpoint','http://x.y','https://'),('live','no','true or false'),('whatsap','1','not a setting')):
    d=copy();conf(d,**{k:v});o=build(d);chk(f'wrong "{k}" gives a clear message',o[0]!=0 and w in o[1] and 'Traceback' not in o[1],o[1])
for f,a,b,w in(('config.json','{','{,','not valid JSON'),('budget.json','[1300,','[-5,','amounts'),('content/topics.json','"folder"','"foldr"','needs "folder"'),('content/topics.json','"contact": "browse"','"contact": "brows"','service" or "browse')):
    d=copy();x=open(d+'/'+f).read();open(d+'/'+f,'w').write(x.replace(a,b,1).replace('1300,','-5,',1) if f=='budget.json' else x.replace(a,b,1));o=build(d);chk(f'broken {f} gives a clear message',o[0]!=0 and w in o[1] and 'Traceback' not in o[1],o[1])
d=copy();conf(d,site_name='Another Name');o=build(d);chk('site name lives in one place','Tay Central' not in alltext(d)+open(d+'/preview.html').read(),o[1])
print('--- live settings')
d=copy();conf(d,live=True,base_url='https://example.com');o=build(d);chk('live is refused until setup is complete',o[0]!=0 and all(w in o[1] for w in('base_url','privacy','publish')),o[1])
o=build(d,'publish','ep-vs-pr','--approved-by','Tester');chk('publish command works',o[0]==0,o[1])
conf(d,base_url='https://site.test',privacy_reviewed=True);o=build(d);t=alltext(d)
chk('live build contains only the published article',o[0]==0 and os.listdir(d+'/dist/guides').__len__()==2 and 'guides/pr-rejected' not in t,o[1])
chk('live build drops noindex, opens robots, adds real dates','content=noindex' not in open(d+'/dist/index.html').read() and 'Allow: /' in open(d+'/dist/robots.txt').read() and 'datePublished' in t and 'Private preview' not in t)
chk('canonical addresses use the domain',all(f'rel="canonical" href="https://site.test/{os.path.relpath(os.path.dirname(f),d+"/dist")+"/" if os.path.dirname(f)!=d+"/dist" else ""}"' in open(f).read() for f in glob.glob(d+'/dist/**/index.html',recursive=True)))

d=copy();o=build(d,'publish','all','--approved-by','Tester');o=build(d);chk('publish all works, and leaves drafts alone',f'{NP} published, 0 reviewed, {len(D3)} draft' in o[1],o[1])
R_=[s for s in D3 if s not in HELD_]
for s in R_:o=build(d,'publish',s,'--approved-by','Tester')
o=build(d);q=subprocess.run([sys.executable,'seo_check.py'],cwd=d,capture_output=True,text=True).stdout;chk('rehearsal: every draft marked ready can be published once someone approves it, and the search check stays clean',f'{NP+len(R_)} published, 0 reviewed, {len(HELD_)} draft' in o[1] and ' 0 problems' in q,o[1]+q)
if R_:d=copy();meta(d,R_[0],hold=['An open question']);o=build(d,'publish',R_[0],'--approved-by','Tester');chk('a held draft cannot be published, even by name',o[0]!=0 and 'is "held"' in o[1],o[1])
d=copy();build(d);stage=open(d+'/dist/privacy/index.html').read();d=copy();conf(d,email='me@mine.test');build(d);t=open(d+'/dist/privacy/index.html').read();chk('company email notice shows only with the company email','Residency Partners account' not in t and 'Residency Partners account' in stage)
print('--- photo and translation')
d=copy();from PIL import Image;Image.new('RGB',(400,400),'#789').save(d+'/images/me.jpg');conf(d,photo='images/me.jpg',photo_small='',languages=['en','zh'])
Z={**R,'title':'测试','short':'测试。','topic':'pr'};art(d,'ep-vs-pr',Z,'<h2>一</h2><p>测试 <a href="@bring-family">x</a></p>','zh');o=build(d);chk('photo is copied and Chinese page builds',o[0]==0 and os.path.exists(d+'/dist/assets/me.jpg') and os.path.exists(d+'/dist/zh/guides/ep-vs-pr/index.html'),o[1])
bad=[]
for f in glob.glob(d+'/dist/**/index.html',recursive=True):
    for s in re.findall(r'(?:src|href)="((?!https?:|mailto:|#|data:)[^"]+)"',open(f).read()):
        q=os.path.normpath(os.path.join(os.path.dirname(f),re.split('[#?]',s)[0]))
        if not(os.path.isfile(q) or os.path.isfile(q+'/index.html')):bad.append((f[len(d):],s))
chk('every image and link resolves from nested pages',not bad,bad[:3]);chk('both languages are cross-linked','hreflang="zh"' in open(d+'/dist/guides/ep-vs-pr/index.html').read());conf(d,photo='images/none.jpg');chk('a missing photo stops the build',build(d)[0]!=0)

from playwright.sync_api import sync_playwright
d=copy();o=build(d);h,U=serve(d+'/dist')
HDR=[l.strip().split(': ',1) for l in open(d+'/dist/_headers').read().split('/assets/')[0].splitlines()[1:] if ': ' in l]
chk('security headers are written, with noindex while not live',{'Content-Security-Policy','X-Robots-Tag'}<=dict(HDR).keys())
with sync_playwright() as p:
    b=p.chromium.launch();c=b.new_context(viewport={'width':1200,'height':800});c.route('**/*',lambda r:r.continue_() if 'localhost' in r.request.url or r.request.url.startswith(('file','data')) else r.abort());pg=c.new_page();er=[];pg.on('pageerror',lambda e:er.append(str(e)) if 'ViewTransition opt-in disabled' not in str(e) else 0)  # Chromium reports this when a test leaves a page mid-fade; no page script is involved
    pg.on('console',lambda m:er.append(m.text) if m.type=='error' and 'ERR_FAILED' not in m.text and 'status of' not in m.text else 0)
    shot=lambda n,full=True:SHOT and pg.screenshot(path=f'{SHOT}/{n}.png',full_page=full)
    print('--- website pages');seen=set();todo=[U];bad=[];T={};noc=[];an=[];wal=[]
    while todo:
        u=todo.pop()
        if u in seen:continue
        seen.add(u);r=pg.goto(u)
        if r.status!=200:bad.append(u);continue
        x=pg.content();T.setdefault(pg.title(),[]).append(u)
        if not all(k in x for k in('rel="canonical"','name="description"','og:title','og:image','noindex')) or pg.locator('h1').count()!=1:noc.append(u)
        ids=set(pg.eval_on_selector_all('[id]','e=>e.map(x=>x.id)'))
        for a in pg.eval_on_selector_all('a[href]','e=>e.map(x=>x.href)'):
            if a.startswith(U):
                if '#' in a and a.split('#')[0]==u and a.split('#')[1] not in ids:an.append(a)
                todo.append(a.split('#')[0])
            if 'wa.me' in a:wal.append((u,a))
    chk(f'all {len(seen)} pages open',not bad,bad);chk('anchors',not an,an);chk('unique titles',all(len(x)==1 for x in T.values()));chk('canonical, description, sharing tags, noindex, one h1',not noc,noc)
    sm=set(re.findall('<loc>(.*?)</loc>',open(d+'/dist/sitemap.xml').read()));chk('sitemap equals the pages',sm=={u.replace(U,'https://taycentral.com/') for u in seen});chk('staging robots lets crawlers read the noindex, and names no sitemap','Allow: /' in open(d+'/dist/robots.txt').read() and 'Disallow' not in open(d+'/dist/robots.txt').read() and 'Sitemap' not in open(d+'/dist/robots.txt').read())
    chk('WhatsApp number on every link',wal and all(a.startswith('https://wa.me/6592328361?text=') for _,a in wal));gm={u:{unquote(a) for v,a in wal if v==u} for u in seen if '/guides/' in u and u!=U+'guides/'};chk('each guide with an invitation has its own single opening message',all(len(x)<=1 for x in gm.values()) and sum(map(len,gm.values()))==NW and len({tuple(x) for u,x in gm.items() if u.split('/')[-2] in SVC})==len(SVC),{u:len(x) for u,x in gm.items()})
    vis=[]
    for u in seen:
        pg.goto(u)
        if '92328361' in re.sub(r'\D','',pg.inner_text('body')):vis.append(u)
    chk('WhatsApp number is never shown as text',not vis,vis)
    pg.goto(U);chk('homepage: browsing first, contact second, three journeys',pg.locator('.hero .btn').all_inner_texts()[0]=='Explore Singapore guides' and 'Discuss my PR options' in pg.locator('.hero .btn').nth(1).inner_text() and pg.locator('.ways .way').count()==3 and pg.locator('.ways a.plate').count()==3);home=pg.inner_text('.sums')
    pg.fill('#s-top','rent');pg.keyboard.press('ArrowDown');a1=pg.evaluate('document.activeElement.closest(".hits")!=null');pg.keyboard.press('Escape');chk('search works by keyboard and announces results',a1 and pg.evaluate('document.activeElement.id')=='s-top' and not pg.locator('header .hits').is_visible() and 'found' in pg.text_content('header .search .sr'))
    pg.goto(U);pg.keyboard.press('Tab');chk('first Tab reaches "Skip to content"',pg.evaluate('document.activeElement.className')=='skip');pg.fill('#s-top','zzz');chk('search, nothing found','No guide on that' in pg.inner_text('header .hits'));pg.fill('#s-top','school');pg.click('header .hits a >> nth=0');chk('search opens a guide','/guides/' in pg.url)
    pg.goto(U+'guides/');n=lambda:pg.inner_text('#g-n');r=[n()];pg.check('#gt-pr',force=True);r.append(n());pg.fill('#g-q','reject');r.append(n());pg.fill('#g-q','xyz');r.append(n());chk('category and word filters',(r[0],r[1],r[2])==(f'{NP} guides',f'{NT("pr")} guides','1 guide') and r[3] not in r[:3],r)
    pg.goto(U+'guides/pr-rejected/');chk('checked box opens and lists sources',pg.locator('.chk ul').is_visible()==False and (pg.click('.chk summary'),pg.locator('.chk li a').count()>3)[1] and pg.locator('.chk ul').is_visible())
    pg.goto(U+'guides/salary-needed/');six=pg.locator('article table >> nth=0').locator('tr',has_text='S$6,000').inner_text();shot('salary')
    for u,q in((U,'.me img'),(U+'about/','.me img'),(U+'guides/pr-rejected/','.face img')):
        pg.goto(u);pg.locator(q).scroll_into_view_if_needed();pg.wait_for_timeout(150);chk(f'photo loads on {u[len(U):] or "home"}, with a description',pg.evaluate(f"(e=>e.naturalWidth>0&&!!e.alt)(document.querySelector('{q}'))"))
    print('--- calculator');pg.goto(U+'guides/singapore-monthly-budget/');shot('calc');B=json.load(open(d+'/budget.json'));got=[]
    for i in range(3):pg.check(f'#bh-{i}',force=True);got.append(pg.inner_text('#bt').replace(' each month',''))
    pg.goto(U+'guides/is-6000-enough/');tab=pg.inner_text('article table >> nth=0');chk('homepage, article tables and calculator agree',all(g in home and g in tab and g in six for g in got),(got,home));shot('article')
    pg.goto(U+'guides/singapore-monthly-budget/')
    def py(m):
        z=max(0,m*12-1000);t=pr=0
        for u,rt in B['tax_bands']:
            u=u or 1e15;t+=max(0,min(z,u)-pr)*rt;pr=u
        return t/12
    ok=[]
    for s in(0,1500,6000,11500,30000,90000):pg.fill('#b-sal',str(s));ok.append(pg.inner_text('#b-tax')=='S$'+f'{int(py(s)+.5):,}')
    chk('tax matches the same source at six salaries',all(ok),ok);pg.fill('#bl-0','-5');chk('negative cost treated as zero','NaN' not in pg.inner_text('#bt'));pg.click('#b-reset');chk('assumptions shown',all(w in pg.inner_text('article') for w in('Tax residency','CPF','one income','isn\'t included')))
    pg.fill('#b-sal','7777');pg.goto(U);pg.goto(U+'guides/singapore-monthly-budget/');chk('calculator keeps your numbers in the same tab',pg.input_value('#b-sal')=='7777');pg.click('#b-reset')
    pg.fill('#b-sal','');z=pg.inner_text('#bt');pg.fill('#b-sal','99999999999');y=pg.inner_text('#bt');chk('empty and huge salaries are handled','short' in z and 'left' in y and 'NaN' not in z+y+pg.inner_text('#b-tax') and 'Infinity' not in y,(z,y));pg.click('#b-reset')
    print('--- checklist');pg.goto(U+'pr-document-checklist/');chk('nothing chosen at the start',pg.locator('#f input:checked').count()==0 and pg.locator('.doc').count()==0 and 'will appear here' in pg.inner_text('#res'));shot('check0')
    pg.check('#pass-ep',force=True);chk('no guidance from part answers',pg.locator('.doc').count()==0 and 'to go' in pg.inner_text('#res'));pg.check('#past-re',force=True);chk('follow-up question appears',pg.locator('#q-when').is_visible())
    pg.check('#when-ns',force=True);pg.check('#work-em',force=True);pg.check('#job-lt',force=True);pg.check('#fam-all',force=True);chk('still waits for the last answer',pg.locator('.doc').count()==0);pg.check('#son-ns',force=True);x=pg.inner_text('#res');chk('not sure gives a next step, not a verdict','Find your rejection letter' in x and 'National Service' in x and 'not a decision on whether you qualify' in x);shot('check1')
    pg.check('#past-no',force=True);chk('message leaves the answers out until you add them','Pass:' not in pg.inner_text('#msg') and 'Pass' not in unquote(pg.get_attribute('#go-wa','href')) and 'go through my situation' in pg.inner_text('#msg') and 'your own case' not in pg.inner_text('#msg') and pg.locator('.beyond li').count()>=1);pg.check('#inc');chk('ticking the box adds them, to the link as well','Pass: Employment Pass' in pg.inner_text('#msg') and 'Pass: Employment Pass' in unquote(pg.get_attribute('#go-wa','href')));chk('hidden answers are dropped','Rejection letter' not in pg.inner_text('#msg'))
    allt=pg.evaluate("""()=>{const O={pass:['ep','sp','dp','ot','ns'],past:['no','re','pe','ns'],when:['in','out','ns'],work:['em','se','no','ns'],job:['lt','ge'],fam:['me','sp','all','kid','ns'],son:['no','yes','ns']};let out='',n=0,miss=0;const c=(k,v)=>{const e=document.getElementById(k+'-'+v);if(!document.getElementById('q-'+k).hidden){e.checked=true;e.dispatchEvent(new Event('change',{bubbles:true}))}};
      for(const a of O.pass)for(const b of O.past)for(const w of b==='re'?O.when:['ns'])for(const k of O.work)for(const f of O.fam)for(const s of(f==='all'||f==='kid')?O.son:['no']){c('pass',a);c('past',b);c('when',w);c('work',k);c('job','ge');c('fam',f);c('son',s);const t=document.getElementById('res').textContent;n++;if(!document.querySelector('.doc'))miss++;if(/undefined|NaN/.test(t)||/you (are|'re) eligible|you qualify for|you should appeal|will be approved|you can appeal/i.test(t))out+=[a,b,w,k,f,s]+'; '}return[n,miss,out]}""");chk(f'all {allt[0]} answer combinations: complete, no eligibility or appeal verdict',allt[1]==0 and not allt[2],allt)
    c.grant_permissions(['clipboard-read','clipboard-write'],origin=U[:-1]);pg.click('#copy');pg.wait_for_timeout(100);chk('copy message works',pg.inner_text('#copy')=='Copied' and pg.evaluate('navigator.clipboard.readText()').strip()==pg.inner_text('#msg').strip())
    pg.reload();chk('checklist answers survive a refresh',pg.locator('#f input:checked').count()>=4)
    pg.click('#f-reset');chk('start again clears it',pg.locator('#f input:checked').count()==0)
    print('--- contact');pg.goto(U+'contact/');shot('contact');pg.click('#e-go');chk('empty form shows four errors, linked to their fields, focus on the first',sum(x.is_visible() for x in pg.query_selector_all('.er'))==4 and pg.evaluate("document.activeElement.id=='e-name'&&[...document.querySelectorAll('[aria-invalid=true]')].every(e=>document.getElementById(e.getAttribute('aria-describedby')))"));pg.fill('#e-name','T');chk('an error clears once fixed',not pg.locator('#x-name').is_visible())
    pg.evaluate("window.M='';HTMLAnchorElement.prototype.click=function(){window.M=this.href}")
    def fill(w='a@b.co',m='Email'):pg.select_option('#e-method',m);pg.fill('#e-name','Test');pg.fill('#e-detail',w);pg.select_option('#e-topic','PR application');pg.check('#e-consent');pg.click('#e-go')
    fill('bad');chk('bad email caught',pg.locator('#x-detail').is_visible());fill('12','WhatsApp');chk('bad phone caught',pg.locator('#x-detail').is_visible())
    fill();chk('email route says it is not sent',pg.inner_text('#enq-out').startswith('Not sent yet') and 'mailto:marcus.tay@singaporeresidency.com' in pg.evaluate('M') and pg.locator('#enq-copy').is_visible(),pg.inner_text('#enq-out'))
    pg.click('#enq-cp');pg.wait_for_timeout(100);ok1=pg.inner_text('#enq-cp')=='Copied';pg.evaluate("()=>{navigator.clipboard.writeText=()=>Promise.reject()}");pg.click('#enq-cp');pg.wait_for_timeout(100);chk('copy enquiry works, with a fallback when blocked',ok1 and 'Selected' in pg.inner_text('#enq-cp') and 'Topic: PR application' in pg.input_value('#enq-text'))
    chk('contact details are not stored','a@b.co' not in str(pg.evaluate('JSON.stringify(sessionStorage)+JSON.stringify(localStorage)')))
    d2=copy();conf(d2,form_endpoint='https://form.test/x');build(d2);h2,U2=serve(d2+'/dist')
    for st,want in((200,'has accepted'),(500,'NOT sent'),(0,'NOT sent')):
        st!=200 and c.unroute('https://form.test/**');c.route('https://form.test/**',(lambda s:lambda r:r.fulfill(status=s,body='{}',headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*'}) if s else r.abort())(st));pg.goto(U2+'contact/');fill();pg.wait_for_timeout(300);chk(f'form service answer {st or "offline"}: {want}',want in pg.inner_text('#enq-out'),pg.inner_text('#enq-out'))
    chk('failed enquiry keeps what was typed',pg.input_value('#e-name')=='Test' and pg.input_value('#e-detail')=='a@b.co' and pg.is_enabled('#e-go'))
    HELD=[];c.unroute('https://form.test/**');c.route('https://form.test/**',lambda r:HELD.append(r));pg.goto(U2+'contact/');fill();chk('sending state shows and blocks a second click',pg.inner_text('#e-go')=='Sending\u2026' and pg.is_disabled('#e-go'))
    # the request above is left waiting on purpose, to see the button while it sends. End it here, or it is cancelled when the browser shuts and prints a CancelledError
    [r.abort() for r in HELD];c.unroute('https://form.test/**');pg.wait_for_timeout(150)
    pg.goto(U2+'contact/');pg.evaluate("document.getElementById('e-site').value='spam'");fill();chk('hidden trap field stops bots, never claims success','was not sent' in pg.inner_text('#enq-out'))
    nj=b.new_context(java_script_enabled=False);np=nj.new_page();np.goto(U+'contact/');n1=np.inner_text('main');np.goto(U+'pr-document-checklist/');n2=np.inner_text('main');np.goto(U+'guides/pr-rejected/');chk('without JavaScript: guides read, tools explain themselves','needs JavaScript' in n1 and 'needs JavaScript' in n2 and 'ICA' in np.inner_text('article'))
    print('--- accessibility and layout, every page at seven sizes');bad={}
    for w,hh in((320,700),(360,740),(390,844),(768,1024),(1024,768),(1280,800),(1440,900)):
        pg.set_viewport_size({'width':w,'height':hh})
        for u in seen:
            pg.goto(u)
            for x in pg.evaluate(AUD):bad.setdefault(x,(w,u))
    chk('contrast, labels, heading order, tap size, overflow, cut-off menus',not bad,list(bad.items())[:5])
    for w in(901,1280,1440):
        pg.set_viewport_size({'width':w,'height':900});pg.goto(U);chk(f'full menu fits at {w}px',pg.evaluate("[...document.querySelectorAll('#menu a')].every(a=>(a.closest('.more')||a.offsetHeight)&&a.getBoundingClientRect().right<=innerWidth-16)&&!document.querySelector('.mb').offsetHeight"))
    for w in(768,900):
        pg.set_viewport_size({'width':w,'height':900});pg.goto(U);pg.click('.mb');n=pg.locator('#menu a');chk(f'tablet menu at {w}px shows every link',n.count()==13 and all(n.nth(i).is_visible() for i in range(13)));w==768 and shot('t-menu',False);pg.keyboard.press('Escape');pg.wait_for_timeout(300);chk(f'Escape closes it and returns focus at {w}px',not pg.locator('#menu').is_visible() and pg.evaluate('document.activeElement.className')=='mb')
    pg.goto(U);shot('t-home');print('--- phone');pg.set_viewport_size({'width':390,'height':800});W=[]
    for u in seen:
        pg.goto(u)
        if pg.evaluate('document.documentElement.scrollWidth')>390:W.append(u)
    chk('no page scrolls sideways',not W,W);pg.goto(U);chk('budget amounts stay inside the box on small phones',all((pg.set_viewport_size({'width':w,'height':800}),pg.evaluate("[...document.querySelectorAll('.sums .l b')].every(e=>e.getBoundingClientRect().right<=e.parentElement.getBoundingClientRect().right+1)"))[1] for w in(320,360,390)));shot('m-home');shot('m-top',False);chk('menu starts closed',not pg.locator('#menu').is_visible());pg.click('.mb');chk('menu opens',pg.locator('#menu').is_visible() and pg.get_attribute('.mb','aria-expanded')=='true');shot('m-menu',False);pg.click('#menu a[href*=family]');chk('menu link works','family-education' in pg.url and not pg.locator('#menu').is_visible())
    pg.goto(U+'guides/is-6000-enough/');shot('m-article');pg.goto(U+'contact/');chk('no floating button on contact',pg.locator('.mob').count()==0);shot('m-contact');pg.goto(U+'pr-document-checklist/');shot('m-check')
    print('--- motion, reading and failure cases')
    pg.set_viewport_size({'width':1280,'height':900});pg.goto(U);pg.evaluate('document.fonts.ready');chk('both fonts load from this site, nothing from Google',pg.evaluate("[...document.fonts].filter(f=>/Fira Sans|Gelasio/.test(f.family)&&f.status==='loaded').length>=3") and 'googleapis' not in alltext(d)+open(d+'/dist/_headers').read())
    pg.fill('#h-sal','9000');w1=pg.inner_text('.sums .b >> nth=2');pg.goto(U+'guides/singapore-monthly-budget/');pg.check('#bh-2',force=True);chk('homepage salary box agrees with the calculator, and carries over',pg.input_value('#b-sal')=='9000' and pg.inner_text('#bt').replace(' each month','') in w1,(w1,pg.inner_text('#bt')))
    pg.evaluate("sessionStorage.clear()")
    pg.goto(U+'pr-document-checklist/')
    for q in('pass-ep','past-no','work-em','job-ge','fam-me'):pg.check('#'+q,force=True)
    pg.focus('#d-pp');pg.evaluate("window.N=document.getElementById('d-pp')");pg.keyboard.press('Space');chk('ticking a document keeps the list and the focus in place',pg.evaluate("document.activeElement===N&&N.isConnected&&N.checked") and '1 of' in pg.inner_text('#d-n'));pg.evaluate("sessionStorage.clear()")
    anim=[];LAY={'width','height','top','left','right','bottom','margin','padding','max-height','all'}
    for u in('','guides/pr-rejected/','guides/','contact/','pr-document-checklist/'):
        pg.goto(U+u);anim+=[x for x in pg.evaluate("[...new Set([...document.querySelectorAll('*')].flatMap(e=>{const c=getComputedStyle(e);return c.transitionDuration.split(',').some(x=>parseFloat(x))?c.transitionProperty.split(', '):[]}))]") if x in LAY]
    chk('no transition moves the layout',not anim,anim)
    shift={}
    for w in(390,1280):
        for u in('','guides/pr-rejected/','guides/singapore-monthly-budget/','pr-document-checklist/','contact/','guides/'):
            q=b.new_page(viewport={'width':w,'height':844});q.add_init_script("window.CLS=0;new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.CLS+=e.value}).observe({type:'layout-shift',buffered:true})");q.goto(U+u);q.wait_for_timeout(400);v=q.evaluate('CLS');q.close()
            if v>.05:shift[(w,u)]=round(v,3)
    chk('pages do not jump while loading',not shift,shift)
    rm=b.new_context(reduced_motion='reduce',viewport={'width':390,'height':800});rp=rm.new_page();rp.goto(U);chk('reduced motion switches every transition and animation off',rp.evaluate("[...document.querySelectorAll('*')].every(e=>{const c=getComputedStyle(e);return c.transitionProperty==='none'&&c.animationName==='none'})"));rp.click('.mb');chk('menu still works with reduced motion',rp.locator('#menu a').first.is_visible());rm.close()
    bl=b.new_context(viewport={'width':390,'height':800});bp=bl.new_page();bp.route('**/*.js*',lambda r:r.abort());bp.goto(U);bp.click('.mb');chk('if the script fails to load, Menu leads to the footer links',bp.url.endswith('#site-links') and bp.locator('footer nav a').count()>=10 and bp.locator('.sums').is_visible());bp.fill('#s-top','rent');bp.press('#s-top','Enter');bp.wait_for_load_state();chk('and search opens the list of guides',bp.url.split('?')[0]==U+'guides/' and bp.locator('.r').count()==NP);bp.goto(U+'guides/pr-rejected/');chk('and articles are fully visible',bp.evaluate("[...document.querySelectorAll('article *')].every(e=>getComputedStyle(e).opacity==='1')"));bl.close()
    lab={'pr-rejected':'Discuss my previous application','singapore-pr-application':'Discuss my first PR application','s-pass-pr':'Discuss my PR options','applying-with-family':"Discuss my family's application",'national-service-for-sons':"Discuss my family's application",'ep-vs-pr':'Discuss whether PR suits me','singapore-citizenship':'Discuss my citizenship plans'};pg.set_viewport_size({'width':1280,'height':900})
    chk('buttons match the article, on the page and on the phone bar',all((pg.goto(U+f'guides/{k}/'),v in pg.inner_text('.who .btn') and v in pg.text_content('.mob a'))[1] for k,v in lab.items()))
    pg.goto(U+'guides/what-to-eat-toa-payoh/');S={k:s for k,s in json.load(open(d+'/content/stalls.json')).items() if 'Toa Payoh' in s['centre'] and k!='hokkien-fried-prawn-mee'};x=pg.inner_text('article');chk('every stall shows unit, price, hours, diet, map, sources and check date',pg.locator('.stall').count()==6 and all(s['unit'] in x and s['price'] in x and s['hours'] in x and s['diet'] in x for s in S.values()) and pg.locator('.stall a[href*="google.com/maps"]').count()==6 and x.count('Checked 29 Dec 2026')==6)
    chk('general dish photos are labelled in the agreed words, and still credited',pg.locator('.dishpic').count()==3 and pg.locator('.dishpic .tag').all_inner_texts()==['Illustrative dish photo\u2014not from this stall.']*3 and pg.locator('.dishpic .cr').count()==3 and pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.dishpic .tag')).fontSize)")>=15)
    chk('food guides carry no sales button and no phone bar',pg.locator('.mob').count()==0 and pg.locator('article .btn').count()==1 and 'Explore this neighbourhood' in pg.inner_text('article .btn') and 'consultancy' not in x)
    pg.goto(U+'how-marcus-can-help/');x=pg.inner_text('main');chk('help page states who is paid, that you can apply yourself, and no guarantee',all(w in x for w in('directly with ICA','More about me and SRP','No consultant can guarantee','payment are with SRP','fee depends on your circumstances','paid service','terms before you engage SRP')) and not re.search(r'S\$2,500|S\$4,800|success rate|\d+%',x))
    pg.goto(U+'about/');chk('the commission is stated once, on the About page','commission' in pg.inner_text('main') and "how I'm paid" not in alltext(d))
    pg.add_init_script("window.EV=[];window.plausible=(n,o)=>EV.push([n,o.props])");pg.goto(U+'guides/pr-rejected/');pg.evaluate("document.querySelector('.who .btn').addEventListener('click',e=>e.preventDefault());document.querySelector('.who .btn').click()");e1=pg.evaluate('EV');pg.goto(U+'guides/singapore-monthly-budget/');pg.fill('#b-sal','7654');pg.fill('#b-sal','7655');e2=pg.evaluate('EV')
    chk('tracking records the page, place and tool once, never what was typed',len(e1)==1 and e1[0][0]=='whatsapp_click' and e1[0][1]['page']=='/guides/pr-rejected/' and e1[0][1]['place']=='end of guide' and len(e2)==1 and e2[0][0]=='tool_used' and e2[0][1]['tool']=='budget calculator',(e1,e2));pg.evaluate('sessionStorage.clear()')
    for f,a0,b0,w in(('content/stalls.json','"unit": "#02-30"','"unit": ""','needs unit'),('content/stalls.json','"checked": "2026-12-29"','"checked": "2099-01-01"','in the future')):
        d3=copy();y=open(d3+'/'+f).read();open(d3+'/'+f,'w').write(y.replace(a0,b0,1));o3=build(d3);chk(f'a stall that {w.replace("needs unit","has no unit number").replace("in the future","has a future date")} stops the build',o3[0]!=0 and w in o3[1],o3[1])
    pg.set_viewport_size({'width':390,'height':844});sc=[]
    for u in seen:
        if '/guides/' not in u:continue
        pg.goto(u);r=pg.evaluate("[...document.querySelectorAll('article table')].filter(t=>t.scrollWidth>358&&!t.closest('.scroll')).length+[...document.querySelectorAll('.scroll')].filter(s=>s.tabIndex!==0||!s.nextElementSibling.matches('.swipe')||getComputedStyle(s.nextElementSibling).display==='none').length+[...document.querySelectorAll('article table')].filter(t=>parseFloat(getComputedStyle(t).fontSize)<15).length+[...document.querySelectorAll('article table')].filter(t=>!t.caption).length")
        if r:sc.append(u)
    chk('phone tables: 15px or larger, captioned, and any wide one says it scrolls and takes the keyboard',not sc,sc)
    pg.goto(U+'guides/salary-needed/');pg.focus('.scroll');pg.keyboard.press('ArrowRight');pg.keyboard.press('ArrowRight');pg.wait_for_timeout(250);chk('arrow keys scroll a wide table',pg.evaluate("document.querySelector('.scroll').scrollLeft")>0)
    pg.goto(U+'guides/pr-rejected/');a0=pg.locator('.mob a').is_visible();pg.evaluate('scrollTo(0,1500)');pg.wait_for_timeout(400);a1=pg.locator('.mob a').is_visible();pg.locator('.who .btn').scroll_into_view_if_needed();pg.wait_for_timeout(400);chk('phone WhatsApp button waits, appears, then steps aside for the one in the page',(a0,a1,pg.locator('.mob a').is_visible())==(False,True,False),(a0,a1))
    print('--- website to WhatsApp')
    PRG=tuple(SVC);bad=[]
    for u in sorted(x for x in seen if '/guides/' in x and x!=U+'guides/'):
        k=u.split('/')[-2];pg.goto(u);food=k not in PRG+('national-service-for-sons',);o=pg.evaluate("(()=>{const y=s=>{const e=document.querySelector('article '+s);return e?e.getBoundingClientRect().top:-1};return [y('.body'),y('.who'),y('.src'),y('.nx'),y('.inv'),document.querySelectorAll('.side').length]})()")
        if (not food and not o[0]<o[1]<o[2]<o[3]) or (food and not o[3]<o[1]) or (k in INV)!=(0<o[4]<o[0]) or (k in INV)!=(o[5]==1):bad.append((k,o))
    chk('contact box comes before sources and related guides; only guides with an invitation line add it at the top and the side box',not bad,bad)
    al=pg.evaluate;J="(()=>[...document.querySelectorAll('main [data-ev=whatsapp_click],.mob a')].filter(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width&&r.bottom>0&&r.top<innerHeight&&c.visibility!=='hidden'}).map(e=>e.dataset.place))()";dbl=[];sn=set()
    for w,hh in((390,844),(1280,800)):
        pg.set_viewport_size({'width':w,'height':hh})
        for u in [f'guides/{k}/' for k in PRG]+['how-marcus-can-help/']:
            pg.goto(U+u);H_=al('document.documentElement.scrollHeight')
            for y in range(0,H_,600):
                al(f'scrollTo(0,{y})');pg.wait_for_timeout(330);v=al(J);sn|={(w,u,x) for x in v}
                if len(v)>1 and any(x in('phone button','beside guide','service page side') for x in v):dbl.append((w,u,y,v))
    chk('the phone bar and the side box never show next to another WhatsApp link',not dbl,dbl[:4])
    chk('phone bar works on the service page and the PR guides; side box on wide screens',all((390,u,'phone button') in sn for u in [f'guides/{k}/' for k in PRG]+['how-marcus-can-help/']) and all((1280,f'guides/{k}/','beside guide') in sn for k in INV) and (1280,'how-marcus-can-help/','service page side') in sn and not any(x[0]==390 and x[2] in('beside guide','service page side') for x in sn),sn)
    pg.set_viewport_size({'width':1280,'height':900});pg.goto(U+'how-marcus-can-help/');h2=pg.locator('main h2').all_inner_texts();chk('service page order: who, preparation, consultation, roles, engagement, fees, questions, limits, invitation',h2==['Who I help',"What you'll gain from your free consultation",'Why speak with Marcus?','How it works',"My role and SRP's role",'Fees','Frequently asked questions','Good to know','Tell me where things stand'] and pg.locator('main .btn').first.bounding_box()['y']<700,h2)
    chk('the consultation is described as free and first only, with no reply time promised',set(re.findall(r'(?:the |your )?(?:first )?consultation is free|unlimited[^.<]{0,20}consult',re.sub('<[^>]+>','',alltext(d)),re.I))<={'initial consultation is free','consultation is free'} and not re.search(r'complimentary|unlimited consult|within \d+ (hours|minutes)|reply (today|within)',alltext(d).replace('between two buses, within 45 minutes','').replace('on foot within 15 minutes',''),re.I))
    chk('contact prompts ask for one thing, not a list of personal details',not [k for k,m in ((os.path.basename(f)[:-5],json.loads(open(f).read()[4:open(f).read().index('-->')])) for f in glob.glob(d+'/content/en/*.html')) if m.get('ask_prompt') and len(m['ask_prompt'])>140])
    AR=[open(HERE+'/content/en/'+x+'.html').read().split('-->')[1] for x in('applying-with-family','singapore-pr-application')]+[open(HERE+'/site.js').read().replace('\\u2019',"'")]
    chk('draft stage and after submission are told apart in the family guide, application guide and checklist',all(re.search(r"can't add a person",x) and re.search(r'[Ee]ligible applicants (can|add)|lets eligible applicants add',x) and re.search(r'[Ss]ubmit',x) for x in AR))
    tr=open(HERE+'/content/en/mrt-bus-fares-and-commute.html').read().split('-->')[1];chk('monthly pass: who can apply comes before any sum',0<tr.index('Only Singapore citizens and PRs')<tr.index('S$118.80'))
    bad=[]
    for k in SVC:
        pg.goto(U+f'guides/{k}/');y=pg.evaluate("(()=>{const y=s=>{const e=document.querySelector('article '+s);return e?e.getBoundingClientRect().top:-1};return [y('.inv'),y('.talk'),y('.who'),y('.src'),document.querySelectorAll('.talk').length]})()")
        if y[4]!=1 or not 0<y[0]<y[1]<y[2]<y[3] or 'No documents needed' not in pg.inner_text('.who'):bad.append((k,y))
    chk('every PR guide invites early, at one decision point and before the sources, and says no documents are needed',not bad,bad)
    x=alltext(d);old=[w for w in("Rather do it yourself","What nobody can do for you","I answer what I can","SRP's descriptions, not mine","Weigh what I say","You can ignore it","You can ignore this","waiting for its own sake adds little","you probably don't have anything new","I can't tell you which choice","Don't rely on a consultant") if w in x];chk('defensive wording is gone from every page',not old,old)
    chk('the role line is on the homepage, About and service pages',all('Associate Director | Singapore Residency Partners' in open(d+'/dist/'+f).read() for f in('index.html','about/index.html','how-marcus-can-help/index.html')))
    x=open(d+'/dist/about/index.html').read();chk('About: work first, career later, commission and independence still disclosed',x.index('What we can talk through')<x.index('father of four</h2>')<x.index('Before SRP')<x.index('How the guides are checked') and all(w in x for w in('may earn a commission','self-employed',"isn't a government or SRP website")))
    x=open(d+'/dist/how-marcus-can-help/index.html').read();chk('service page: needs and value come before fees, limits and applying alone',x.index('First applications')<x.index('What you&#x27;ll gain' if 'What you&#x27;ll gain' in x else "What you'll gain")<x.index('Why speak with Marcus')<x.index('<h2>Fees</h2>')<x.index('No consultant can guarantee')<x.index('>apply directly with ICA</a>'))
    x=' '.join(open(d+f'/dist/guides/{k}/index.html').read() for k in SVC);chk('National Service: liable, sponsored sons and the exemption are stated with their conditions','sons must serve' not in x and 'He will be liable' not in x and x.count('administratively exempted')>=3 and 'citizens or PRs before' in x)
    pg.set_viewport_size({'width':390,'height':844});pg.goto(U+'how-marcus-can-help/');ds=pg.locator('.faq details');n=ds.count();op=[]
    chk('service page: details start closed, while fees, limits, roles and disclosures stay in view',n>=8 and pg.locator('.faq details[open]').count()==0 and all(w in pg.inner_text('main') for w in('not refundable','self-employed','payment are with SRP',"doesn't endorse any consultancy",'apply directly with ICA','initial consultation is free','own Singpass')))
    for i in range(n):
        ds.nth(i).locator('summary').focus();pg.keyboard.press('Enter');op.append(ds.nth(i).evaluate('e=>e.open&&e.lastElementChild.offsetHeight>0'))
    chk('phone: the photo in Why speak with Marcus keeps its full shape',pg.evaluate("(()=>{const r=document.querySelector('.why img').getBoundingClientRect();return r.height/r.width>1.2})()"))
    pg.wait_for_timeout(300);x=pg.inner_text('main');chk('every expandable section opens from the keyboard, nothing spills sideways, and the fee questions are all there',all(op) and not pg.evaluate('document.documentElement.scrollWidth>innerWidth') and all(w in x for w in('including GST','who is covered','refund terms','an appeal or a new application is included')))
    PR_=re.sub(r'\s+',' ',html_.unescape(re.sub('<[^>]+>','',alltext(d))));bad=[w for w in('Review my previous application','go through what you submitted','go through the old one','We can compare each application','reading the old application','Compare your last application with your situation') if w in PR_]
    chk('nothing promises a review of the old application, and the approved sentence is on the service page and the guide',not bad and all('We discuss your previous application, your current circumstances and any developments since your last submission to identify what may deserve further attention.' in html_.unescape(open(d+'/dist/'+p_).read()) for p_ in('how-marcus-can-help/index.html','guides/pr-rejected/index.html')),bad)
    chk('SRP service details are left for the conversation',not any(w in alltext(d) for w in('Depending on the package','cover letter where useful','Who does what','unlimited consult','free appeal')))
    chk('someone rejected two years ago is never offered an appeal','plan an appeal' not in alltext(d) and 'within 12 months of the date on your rejection letter' in x)
    pg.set_viewport_size({'width':1280,'height':900});pg.goto(U+'pr-citizenship/');w2=pg.eval_on_selector_all('.two-ways a[data-ev]','e=>e.map(x=>[x.innerText,decodeURIComponent(x.href)])');chk('PR & citizenship page: separate options for applicants and for PRs',len(w2)==2 and 'PR options' in w2[0][0] and 'thinking about Singapore PR' in w2[0][1] and 'citizenship plans' in w2[1][0] and "I'm a PR thinking about citizenship" in w2[1][1],w2)
    bad=[]
    for f in glob.glob(d+'/dist/**/*.html',recursive=True):
        for z in re.findall(r'https://wa\.me/([^"]*)',open(f).read()):
            q_=unquote(z.split('?text=')[1]) if '?text=' in z else ''
            if not z.startswith('6592328361?text=') or not q_.startswith('Hi Marcus, ') or len(q_)>140 or '\n' in q_ or '(' in q_:bad.append((f[-40:],q_))
    chk('every prefilled message goes to the right number, is one short paragraph and names no article',not bad,bad[:4])
    x=alltext(d);old=[w for w in("doesn't publish its prices","Say this is you","What gets done","made up","Take it home","If this is you") if w in re.sub('<[^>]+>','',' '.join(open(d+'/dist/'+p_).read() for p_ in ['how-marcus-can-help/index.html','about/index.html','contact/index.html','pr-citizenship/index.html']+[f'guides/{k}/index.html' for k in SVC]))];chk('casual and distrustful wording is gone from the PR pages',not old,old)
    FL='Free initial consultation · No obligation · No documents needed to start';bad=[];pg.set_viewport_size({'width':390,'height':844})
    for k in list(SVC):
        pg.goto(U+f'guides/{k}/');y=pg.evaluate("(()=>{const e=document.querySelector('.inv small');return e?[e.textContent,e.getBoundingClientRect().bottom]:['',9999]})()")
        if y[0]!=FL or y[1]>844 or pg.evaluate('t=>document.querySelector("main").textContent.split(t).length-1',FL)>2:bad.append((k,y))
    chk('phone: every PR guide shows the free consultation on the first screen, and only once more at the end',not bad,bad)
    bad=[]
    for p_ in('','pr-citizenship/','how-marcus-can-help/','contact/','about/'):
        pg.goto(U+p_);y=pg.evaluate("Math.min(...[...document.querySelectorAll('main small,main .note,main p')].filter(e=>/Free initial consultation/i.test(e.textContent)&&e.offsetHeight).map(e=>e.getBoundingClientRect().bottom))")
        if y>(1000 if p_ else 844):bad.append((p_,y))
    chk('phone: home, PR & citizenship, How I can help, Contact and About show it near the top',not bad,bad)
    pg.set_viewport_size({'width':1280,'height':900})
    x=[(f,json.loads(open(f).read()[4:open(f).read().index('-->')])) for f in glob.glob(d+'/content/en/*.html')];bad=[os.path.basename(f) for f,m in x if m.get('question') and not m['question'].startswith('I found you through Tay Central. ')]
    chk('every guide message says it came through the site',not bad,bad)
    lk=lambda k:open(d+f'/dist/guides/{k}/index.html').read();chk('everyday guides lead on to the right PR guide, and food guides stay free of PR links',all(g in lk(k).split('<article')[1] for k,g in(('salary-needed','cpf-after-pr'),('singapore-monthly-budget','cpf-after-pr'),('rent-hdb-foreigner','ep-vs-pr'),('ep-vs-s-pass','ep-vs-pr'),('bring-family','ep-vs-pr'),('local-vs-international-school','ep-vs-pr'))) and not any('wa.me' in lk(k).split('<article')[1].split('</article>')[0] for k in('hawker-food','what-to-eat-toa-payoh','what-to-eat-chinatown-hong-lim','food-spots-december-2026','what-to-eat-queenstown-alexandra')))
    print('--- navigation and what is offered')
    NV=['PR & citizenship','Living here','Local Finds','Tools','Moving here','How I can help'];pg.set_viewport_size({'width':1280,'height':900});pg.goto(U);chk('main menu in the agreed order, All guides beside search and in the footer',pg.locator('#menu>a').all_inner_texts()==NV and pg.locator('.sec a').is_visible() and pg.locator('footer a',has_text='All guides').count()==1)
    chk('homepage sections: PR, living, Local Finds, each with its own photo',[x.lower() for x in pg.locator('.ways a.plate').all_inner_texts()]==['pr & citizenship','living in singapore','local finds'] and [x.split('/')[-1].split('-')[0] for x in pg.eval_on_selector_all('.way img','e=>e.map(x=>x.getAttribute("src"))')]==['dragon','bus','kaya'] and 'hawker-food' in pg.locator('.way-food').inner_html() and 'hawker-food' not in pg.locator('.way-live').inner_html() and pg.locator('.ways a[href*="moving-to"]').count()==0)
    pv_=open(d+'/preview.html').read().split('class="band ways"')[1].split('class="band lead"')[0];chk('no draft is featured on the homepage, in the website or the preview',not any(x in pv_ for x in D3) and pv_.count('class="way way-')==3)
    cur={'guides/ep-vs-pr/':'PR & citizenship','guides/seeing-a-doctor/':'Living here','guides/what-to-eat-toa-payoh/':'Local Finds','local-finds/':'Local Finds','tools/':'Tools','pr-document-checklist/':'Tools','guides/bring-family/':'Moving here','how-marcus-can-help/':'How I can help','guides/':'All guides'};bad=[]
    for w in(1280,901,390):
        pg.set_viewport_size({'width':w,'height':900})
        for u,n in cur.items():
            pg.goto(U+u);c_=pg.locator('header [aria-current]').all_text_contents()
            if set(c_)!={n}:bad.append((w,u,c_))
        if pg.evaluate("[...document.querySelectorAll('#menu>a')].some((a,i,l)=>innerWidth>900&&i&&a.getBoundingClientRect().left<l[i-1].getBoundingClientRect().right)"):bad.append((w,'overlap'))
    chk('one menu item is marked on every kind of page, and items never overlap',not bad,bad);pg.goto(U);pg.click('.mb');chk('phone menu: same order, then All guides',pg.locator('#menu>a').all_inner_texts()==NV and pg.locator('#menu .more a').first.inner_text()=='All guides' and pg.locator('#menu a.svc').is_visible())
    BAD=re.compile(r"discuss your (move|budget|job)|help you (move|find)|what to sort out first\?|before you sign a lease|ask about (your (job|first month)|choosing|life here|settling|getting set up|budgeting|bringing|costs)|look at your numbers|second pair of eyes|send me your salary|relocation (service|package from me)|viewings?\b.{0,30}\bI\b|property (service|agent)|coming soon",re.I);hit=[];wrong=[];PRM=re.compile(r'\bPR\b|citizenship',re.I)
    for u in seen:
        pg.goto(u);x=pg.inner_text('body')
        for m_ in BAD.finditer(x):
            if not('/singapore-pr-application/' in u or '/how-marcus-can-help/' in u or '/mrt-bus-fares-and-commute/' in u and m_[0]=='before you sign a lease'):hit.append((u[len(U):],m_[0]))
        for a in pg.eval_on_selector_all('a[href*="wa.me"]','e=>e.map(x=>[x.href,x.className,x.dataset.place,x.dataset.subject])'):
            if not PRM.search(unquote(a[0])):wrong.append((u[len(U):],a[2]))
            if '/guides/' in u and u!=U+'guides/' and u.split('/')[-2] not in PRG+('national-service-for-sons',) and(a[1]!='plain-link' or a[2]!='PR line'):wrong.append((u[len(U):],a[1:]))
    chk('no offer to help with moving, renting, budgets or property anywhere',not hit,hit[:6]);chk('every WhatsApp message is about PR or citizenship, and other guides have one text link at most',not wrong,wrong[:6])
    h2,U2=serve(L+'/dist');pg.goto(U2+'guides/');it=pg.locator('#recent li').count();bad=[]
    for a in pg.eval_on_selector_all('#recent li','e=>e.map(x=>[x.querySelector("a").href,x.querySelector("span").textContent])'):
        s_=a[0].rstrip('/').split('/')[-1];m_=json.loads(open(HERE+f'/content/en/{s_}.html').read().split('-->')[0][4:])
        if not m_.get('update_note') or not m_['updated']>m_['published'] or str(int(m_['updated'][8:]))+' ' not in a[1]:bad.append(s_)
    pg.fill('#g-q','rent');hid=pg.locator('#recent').is_hidden();pg.fill('#g-q','');chk('recently updated: up to three guides, each with a recorded change after it was published; hidden while filtering',1<=it<=3 and not bad and hid and pg.locator('#recent').is_visible(),(it,bad,hid));h2.shutdown()
    chk('an update note without a real update date is refused, and overdue checks are flagged',(lambda x:(meta(x,'ep-vs-pr',update_note='x',updated=None),build(x)[0]!=0,meta(x,'ep-vs-pr',updated='2026-12-29',review_due='2026-12-01'),'OVERDUE since 2026-12-01' in build(x,'check')[1]))(copy())[1::2]==(True,True))
    n=[];
    for u in('guides/hawker-food/','guides/what-to-eat-toa-payoh/','local-finds/','guides/seeing-a-doctor/','everyday-life/','tools/','guides/'):
        pg.goto(U+u);pg.locator('a[href*="wa.me"]').count() and n.append(u)
    chk('food, daily life, tools and the guide list carry no invitation',not n,n)
    print('--- journeys, buttons and messages')
    pg.set_viewport_size({'width':1280,'height':900});MM={os.path.basename(f)[:-5]:json.loads(open(f).read()[4:open(f).read().index('-->')]) for f in glob.glob(d+'/content/en/*.html')};MM={k:v for k,v in MM.items() if v['status']!='draft'};bad=[]
    svc={k:m for k,m in MM.items() if m['topic']=='pr' or m.get('contact')=='service'}
    for k,m in svc.items():
        pg.goto(U+f'guides/{k}/');w=pg.locator('.who [data-ev=whatsapp_click]');h=unquote(w.get_attribute('href'))
        if w.count()!=1 or m['question'] not in h or not h.split('text=')[1].startswith('Hi Marcus, ') or len(h.split('text=')[1])>230 or m['title'] in h or '(' in h.split('text=')[1] or not m.get('scope') or m['cta'] not in w.inner_text():bad.append(k)
    chk('every PR guide: own button, own question, named in the message, says who it is for',len(MM)==NP and len(svc)==len(SVC)>=6 and not bad,bad)
    chk('no contact button promises or hurries',not re.search(r'guarantee|today only|limited|hurry|free quote|apply now',' '.join(m.get('cta','')+m.get('ask_heading','')+m.get('ask_prompt','') for m in MM.values()),re.I))
    pg.goto(U+'guides/singapore-monthly-budget/');pg.fill('#b-sal','7654');pg.fill('#bl-0','4321');h=''.join(unquote(x) for x in pg.eval_on_selector_all('a[href*="wa.me"]','e=>e.map(x=>x.href)'));chk('numbers typed in the calculator never enter a message','7654' not in h and '4321' not in h)
    tr=pg.evaluate("[...document.querySelectorAll('#bs i')].map(e=>{const m=e.style.transform.match(/translateX\\(([\\d.]+)%\\) scaleX\\(([\\d.]+)\\)/);return [m[1]/100,+m[2]]})");chk('calculator bar: parts follow on and match the figures',abs(tr[0][1]-4321/7654)<.002 and abs(tr[1][0]-tr[0][1])<.002 and abs(tr[2][0]-tr[1][0]-tr[1][1])<.002,tr);pg.click('#b-reset')
    hid=[]
    for w in(390,1280):
        pg.set_viewport_size({'width':w,'height':700});pg.evaluate('scrollTo(0,0)');pg.focus('#b-sal')
        for i in range(8):
            v=pg.evaluate("(()=>{const e=document.activeElement.getBoundingClientRect(),s=document.querySelector('.sum').getBoundingClientRect();return [document.activeElement.id,e.bottom<=s.top+1||e.top>=s.bottom-1]})()");v[1] or hid.append((w,v[0]));pg.keyboard.press('Tab')
    chk('the result bar never covers the box you are typing in',not hid,hid);pg.set_viewport_size({'width':390,'height':844});pg.evaluate("document.querySelector('.bud').scrollIntoView()");pg.wait_for_timeout(400);chk('no WhatsApp button over the calculator on a phone',not pg.locator('.mob a').is_visible())
    pg.set_viewport_size({'width':1280,'height':900});nof=[]
    for u in('','moving-to-singapore/','tools/','pr-document-checklist/','contact/'):
        pg.goto(U+u);pg.keyboard.press('Tab')
        for i in range(45):
            pg.keyboard.press('Tab');v=pg.evaluate("(()=>{const e=document.activeElement;if(e===document.body)return 0;const c=getComputedStyle(e),s=e.nextElementSibling&&e.type==='radio'?getComputedStyle(e.nextElementSibling):c;return parseFloat(s.outlineWidth)>=2&&s.outlineStyle!=='none'?0:(e.id||e.textContent.slice(0,30))})()");v and nof.append((u,v))
    chk('every stop on the Tab key shows a focus outline',not nof,nof[:4])
    ck=b.new_context(viewport={'width':1200,'height':900});cp=ck.new_page();cp.clock.install(time='2027-01-13T02:00:00Z');cp.goto(U+'guides/what-to-eat-toa-payoh/');x=cp.inner_text('.shut');chk('a closing date that passes between builds hides itself','11 and 12' not in x and '15 Mar 2027' in x and 'no later closing dates' in x,x);ck.close()
    print('--- pictures, checklist and video in the browser')
    pg.set_viewport_size({'width':390,'height':844});pg.goto(U);y_=pg.evaluate("document.querySelector('#h-sal').getBoundingClientRect().top+scrollY");hid=[a for a in pg.eval_on_selector_all('.way li.x a','e=>e.map(x=>x.href)')];vis_=pg.locator('.way li:visible').count();more=pg.eval_on_selector_all('.way li.all a','e=>e.map(x=>x.href)');rch=set()
    for a in more:pg.goto(a);rch|=set(pg.eval_on_selector_all('main a','e=>e.map(x=>x.href)'))
    chk('phone homepage: two links a journey, salary box within two and a half screens, and every folded guide one tap away',vis_==6 and y_<2110 and len(hid)==5+max(0,min(3,NT('food'))-2) and set(hid)<=rch,(vis_,y_,set(hid)-rch))
    pg.set_viewport_size({'width':390,'height':844});bad=[];late=[];heavy=[]
    for u in('','guides/what-to-eat-toa-payoh/','guides/hawker-food/','guides/choosing-a-neighbourhood/','photo-credits/','living-in-singapore/'):
        got=[];fn=lambda r:got.append(r.url) if r.resource_type=='image' else 0;pg.on('request',fn);pg.goto(U+u);pg.wait_for_timeout(200);first=len(got)
        z=pg.evaluate("[...document.querySelectorAll('picture img')].filter(i=>!i.hasAttribute('alt')||!i.getAttribute('width')||!i.getAttribute('height')).length");z and bad.append(u)
        if u!='photo-credits/' and pg.evaluate("[...document.querySelectorAll('picture img')].some(i=>i.loading!=='lazy'&&i.getBoundingClientRect().top>innerHeight)"):late.append((u,first))
        pg.evaluate("(async()=>{for(let y=0;y<document.body.scrollHeight;y+=500){scrollTo(0,y);await new Promise(r=>setTimeout(r,40))}})()");pg.wait_for_timeout(300);n=pg.evaluate("[...document.querySelectorAll('picture img')].filter(i=>!i.naturalWidth).length");n and bad.append((u,n));heavy+=[x for x in got if '-1200.' in x or x.endswith('.jpg') and 'marcus' not in x];pg.remove_listener('request',fn)
    chk('photos: all load, all have dimensions and an alt attribute',not bad,bad);chk('photos lower down wait until you scroll',not late,late);chk('phones get WebP, never the largest size',not heavy,heavy)
    pg.goto(U+'guides/what-to-eat-toa-payoh/');chk('only the first photo on the page is hurried',pg.locator('img[fetchpriority=high]').count()==1);pg.goto(U);chk('none on the homepage, where the opening screen is a drawing',pg.locator('img[fetchpriority=high]').count()==0)
    chk('home photos beside a named link are marked decorative',pg.evaluate("[...document.querySelectorAll('.way img,.r img')].every(i=>i.alt==='')"))
    pg.goto(U+'guides/bring-family/');b0=pg.locator('.ticks input');b0.nth(0).check();b0.nth(3).check();pg.reload();chk('moving checklist counts, and remembers in this tab',b0.nth(3).is_checked() and pg.inner_text('.ticks [role=status]')==f'2 of {b0.count()} done.');pg.evaluate('sessionStorage.clear()')
    pg.goto(U+'guides/singapore-monthly-budget/');BJ=json.load(open(d+'/budget.json'));y=pg.inner_text('.bb');wd=pg.eval_on_selector_all('.bb tbody tr:first-child .bar','e=>e.map(x=>x.offsetWidth)');rent=[h_['amounts'][0] for h_ in BJ['households']];chk('budget chart shows the calculator figures, with bars in proportion',all(f'S${a:,}' in y for h_ in BJ['households'] for a in h_['amounts'] if a) and abs(wd[0]/wd[2]-rent[0]/rent[2])<.02 and abs(wd[1]/wd[2]-rent[1]/rent[2])<.02,(wd,rent))
    hv,UV=serve(DV+'/dist');rq=[];vp=b.new_page();vp.on('request',lambda r:rq.append(r.url));vp.goto(UV+'guides/hawker-food/');vp.locator('.play').scroll_into_view_if_needed();vp.wait_for_timeout(300);v0=any(x.endswith(('.mp4','.vtt')) for x in rq);vp.click('.play');vp.wait_for_timeout(500);chk('video: nothing loads before the press, then it plays with captions and controls',not v0 and vp.evaluate("(v=>v.controls&&!v.autoplay&&v.textTracks.length===1&&v===document.activeElement)(document.querySelector('.vid video'))") and any(x.endswith('.mp4') for x in rq) and vp.locator('.vid details').count()==1,(v0,rq[-4:]));vp.close()
    print('--- visitor statistics, with a stand-in for Plausible')
    PLS='https://plausible.io/js/pa-Test_123.js';d5=copy();chk('statistics off: nothing from Plausible anywhere','plausible.io' not in alltext(d5)+open(d5+'/dist/_headers').read()+open(d5+'/dist/assets/data.js').read()) if build(d5)[0]==0 else 0
    for k,w in(({'plausible_domain':'taycentral.com'},'plausible_script'),({'plausible_script':PLS},'plausible_domain must be exactly'),({'plausible_domain':'taycentral.com','plausible_script':'https://plausible.io/js/pa-XXXXX.js'},'example XXXXX'),({'plausible_domain':'taycentral.com','plausible_script':'https://evil.example/pa-1.js'},'your own Plausible snippet'),({'search_console':'<meta name="google-site-verification" content="abc">'},'only the code'),({'netlify_host':'taycentral.com'},'netlify_host')):
        dd=copy();conf(dd,**k);o=build(dd);chk(f'half-finished setting is refused: {w}',o[0]!=0 and w in o[1],o[1])
    d6=copy();build(d6,'publish','all','--approved-by','Tester');conf(d6,live=True,privacy_reviewed=True,plausible_domain='taycentral.com',plausible_script=PLS,search_console='Abc_123-abc_123-abc_123');o=build(d6);H6=open(d6+'/dist/_headers').read();csp=re.search('Content-Security-Policy: (.*)',H6)[1]
    chk('statistics on: policy allows only that script and that address',o[0]==0 and "script-src 'self' "+PLS+';' in csp and "connect-src 'self' https://plausible.io/api/event;" in csp and 'unsafe-inline' not in csp.split('script-src')[1].split(';')[0],csp)
    pv=re.sub('<[^>]+>',' ',open(d6+'/dist/privacy/index.html').read());chk('privacy notice describes it only when on','uses Plausible' in pv and 'So does Plausible' in pv and "doesn't currently use analytics" not in pv and "doesn't currently use analytics" in re.sub('<[^>]+>',' ',open(d5+'/dist/privacy/index.html').read()))
    chk('Search Console code is on the homepage','name="google-site-verification" content="Abc_123-abc_123-abc_123"' in open(d6+'/dist/index.html').read())
    FAKE="(()=>{const p=window.plausible,q=p.q||[],o=p.o;const send=(n,x)=>fetch('https://plausible.io/api/event',{method:'POST',body:JSON.stringify({n,u:location.href,p:(x&&x.props)||{}})});window.plausible=(n,x)=>send(n,x);if(o)send('pageview');q.forEach(a=>send(a[0],a[1]))})()"
    import mimetypes
    def world(host,scripts=True):
        w=b.new_context(viewport={'width':1200,'height':900});ev=[];hits=[];errs=[]
        def go(r):
            u=r.request.url
            if u.startswith('https://plausible.io/'):
                hits.append(u)
                if u==PLS:return r.fulfill(status=200,content_type='application/javascript',body=FAKE) if scripts else r.abort()
                if r.request.method=='POST':ev.append(json.loads(r.request.post_data))
                return r.fulfill(status=202,body='ok',headers={'Access-Control-Allow-Origin':'*'})
            if '://'+host+'/' not in u:return r.abort()
            f=u.split(host,1)[1].split('?')[0].split('#')[0].lstrip('/');f=d6+'/dist/'+f+('index.html' if f=='' or f.endswith('/') else '');st=200
            if not os.path.isfile(f):f=d6+'/dist/404.html';st=404
            r.fulfill(status=st,content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream',body=open(f,'rb').read(),headers={'Content-Security-Policy':csp})
        w.route('**/*',go);g=w.new_page();g.on('console',lambda m:errs.append(m.text) if 'Content Security' in m.text else 0);g.on('pageerror',lambda e:errs.append(str(e)) if 'ViewTransition opt-in disabled' not in str(e) else 0);return w,g,ev,hits,errs
    W0='https://taycentral.com/';w,g,ev,hits,errs=world('taycentral.com');stop_="addEventListener('click',e=>{if(e.target.closest('[data-ev],a[href^=mailto]'))e.preventDefault()},true);HTMLAnchorElement.prototype.click=()=>{}"
    g.add_init_script(stop_);g.goto(W0+'guides/salary-needed/?q=my+name+is+Tan&utm_source=x');g.wait_for_timeout(150);chk('a page visit is counted under the real security policy',[e['n'] for e in ev]==['pageview'] and not errs,(ev,errs))
    g.goto(W0+'guides/pr-rejected/');g.wait_for_timeout(100);ev.clear();g.locator('.who .btn').click();g.wait_for_timeout(150)
    chk('WhatsApp click carries page, landing page, article and button place',len(ev)==1 and ev[0]['n']=='whatsapp_click' and ev[0]['p']=={'page':'/guides/pr-rejected/','landing':'/guides/salary-needed/','article':'pr-rejected','place':'end of guide','subject':'PR or citizenship'},ev)
    g.goto(W0+'how-marcus-can-help/');g.wait_for_timeout(100);ev.clear();g.locator('.paths .plain-link').first.click(button='middle');g.wait_for_timeout(150);chk('from the help page it still names the last guide read, and a middle click counts',len(ev)==1 and ev[0]['p']['article']=='pr-rejected' and ev[0]['p']['page']=='/how-marcus-can-help/',ev)
    g.goto(W0+'guides/pr-rejected/');g.wait_for_timeout(100);ev.clear();g.evaluate("addEventListener('click',e=>e.preventDefault(),true)");g.locator('.talk a[href*=how-marcus]').click();g.locator('.talk [data-ev]').click();g.locator('.who a[href*=how-marcus]').click();g.wait_for_timeout(200)
    chk('service page clicks and the decision-point button are counted by where they were',[(e['n'],e['p']['place']) for e in ev]==[('service_page_click','decision point'),('whatsapp_click','decision point'),('service_page_click','end of guide')],ev)
    g.goto(W0+'how-marcus-can-help/');g.wait_for_timeout(100);ev.clear();g.locator('.acts .btn').first.click();g.wait_for_timeout(150);chk('a consultation button counts as a tap and as a consultation tap, never as an enquiry',[e['n'] for e in ev]==['whatsapp_click','consultation_click'],ev)
    g.goto(W0+'pr-document-checklist/');g.wait_for_timeout(100);ev.clear()
    for q in('pass-ep','past-re','when-in','work-em','job-ge','fam-me'):g.check('#'+q,force=True)
    g.check('#past-no',force=True);g.check('#past-re',force=True);g.check('#when-in',force=True);g.locator('#go-wa').click();g.wait_for_timeout(200)
    chk('checklist: finished once, then its own WhatsApp tap, with no answers in either',[e['n'] for e in ev]==['checklist_completed','whatsapp_click','checklist_whatsapp_click'] and all(e['p']['place']=='PR checklist' and set(e['p'])<={'page','landing','article','place','subject'} for e in ev) and not re.search('Employment|Within|payslip',json.dumps(ev)),ev)
    g.goto(W0+'guides/singapore-monthly-budget/');g.wait_for_timeout(100);ev.clear();g.fill('#b-sal','7654');g.fill('#bl-0','4321');g.goto(W0+'contact/');g.fill('#e-name','Tan Secret');g.select_option('#e-method','Email');g.fill('#e-detail','secret@example.com');g.select_option('#e-topic','PR rejected before');g.fill('#e-message','private words');g.check('#e-consent');g.click('#e-go');g.wait_for_timeout(200);raw=json.dumps(ev)
    chk('tool use and a prepared email are counted once each',[e['n'] for e in ev if e['n']!='pageview']==['tool_used','enquiry_prepared'] and ev[-1]['p']['topic']=='PR rejected before' and ev[-1]['p']['landing']=='/guides/salary-needed/',ev);chk('nothing typed is ever sent',not re.search('Tan|secret|private|7654|4321',raw),raw)
    chk('only fixed fields are sent',all(set(e['p'])<={'page','landing','article','place','tool','topic','subject'} for e in ev));hits.clear();g.goto(W0+'nope/tan-ah-kow/');g.wait_for_timeout(150);chk('mistyped addresses are not sent',not hits,hits);shut(w)
    w,g,ev,hits,errs=world('deploy-preview-7--tay-central.netlify.app');g.goto('https://deploy-preview-7--tay-central.netlify.app/guides/pr-rejected/');g.wait_for_timeout(200);chk('previews and copies load and count nothing',not hits and g.evaluate("typeof window.plausible")=='undefined',hits);shut(w)
    w,g,ev,hits,errs=world('taycentral.com',False);g.goto(W0);g.locator('.hero .btn').first.click();g.wait_for_load_state();chk('the site works when Plausible is blocked',g.url==W0+'guides/' and g.locator('.r').count()==NP and not errs,errs);shut(w)
    print('--- search')
    S=lambda x:subprocess.run([sys.executable,'seo_check.py'],cwd=x,capture_output=True,text=True)
    s1,s2=S(d6),S(d5);chk('every production page passes the search check',s1.returncode==0,s1.stdout);chk('and every staging page, which stays hidden',s2.returncode==0,s2.stdout)
    rd=open(d6+'/dist/_redirects').read();chk('the netlify.app copy redirects to the domain; staging has no redirects','https://tay-central.netlify.app/* https://taycentral.com/:splat 301!' in rd and not os.path.exists(d5+'/dist/_redirects'))
    import tomllib
    nt=tomllib.load(open(d6+'/netlify.toml','rb'));subprocess.run(['sh','-c',nt['context']['deploy-preview']['command']],cwd=d5+'/..' if 0 else d6);hh=open(d6+'/dist/_headers').read();chk('preview builds add noindex, production does not',hh.rstrip().endswith('/*\n  X-Robots-Tag: noindex') and 'X-Robots-Tag' not in H6 and nt['build']['command']=='',hh[-80:])
    print('--- private preview');pg.set_viewport_size({'width':1200,'height':800});pg.goto(f'file://{d}/preview.html');shot('home')
    V=set(pg.eval_on_selector_all('[data-view]','e=>e.map(x=>x.dataset.view)'));ids=pg.eval_on_selector_all('[id]','e=>e.map(x=>x.id)');L=set(pg.eval_on_selector_all('a[href^="#"]','e=>e.map(x=>x.getAttribute("href").slice(1))'));chk('links',not(L-V-set(ids)),L-V-set(ids));chk('unique ids',len(ids)==len(set(ids)))
    pg.evaluate("location.hash='pr-rejected'");pg.wait_for_timeout(100);pg.click('[data-view=pr-rejected] aside a >> nth=2');pg.wait_for_timeout(100);chk('on-this-page links',pg.evaluate('scrollY')>200)
    chk('no script errors',not er,er);chk('no errors from the test server',not SERR,SERR);b.close()
print(f'\n{F[0]} passed, {F[1]} failed. Skipped, needs you or a live site: real email and WhatsApp delivery, a screen reader, iPhone and Safari.');sys.exit(bool(F[1]))
