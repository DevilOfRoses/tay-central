"""Full check. Run: python3 test.py   (needs Playwright with Chromium). Works on temporary copies, never on your files."""
import subprocess,json,re,os,shutil,tempfile,glob,functools,threading,sys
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
def serve(d):
    hf=[l.strip().split(': ',1) for l in open(d+'/_headers').read().split('/assets/')[0].splitlines()[1:] if ': ' in l]
    class Q(SimpleHTTPRequestHandler):
        def end_headers(s):
            for a,b in hf:s.send_header(a,b)
            super().end_headers()
        def log_message(s,*a):0
    h=ThreadingHTTPServer(('localhost',0),functools.partial(Q,directory=d));threading.Thread(target=h.serve_forever,daemon=True).start();return h,f'http://localhost:{h.server_port}/'

print('--- adding, holding and publishing articles')
d=copy();o=build(d);chk('clean build',o[0]==0,o[1]);base=len(re.findall('<loc>',open(d+'/dist/sitemap.xml').read()))
N=dict(title='Temporary test article',description='A test.',topic='living',short='Short answer.',status='draft',sources=[['https://www.mom.gov.sg','MOM']])
art(d,'temp-test',N);o=build(d);chk('new draft builds with no other file changed',o[0]==0,o[1])
chk('draft is out of the website, search, sitemap and related links','temp-test' not in alltext(d) and not os.path.exists(d+'/dist/guides/temp-test'));chk('draft shows in the private preview, labelled','Draft. Not fact-checked yet.' in open(d+'/preview.html').read())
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

print('--- settings and data errors')
for k,v,w in(('whatsapp','+65 9232','digits only'),('base_url','taycentral.com','base_url'),('email','marcus','valid address'),('form_endpoint','http://x.y','https://'),('live','no','true or false'),('whatsap','1','not a setting')):
    d=copy();conf(d,**{k:v});o=build(d);chk(f'wrong "{k}" gives a clear message',o[0]!=0 and w in o[1] and 'Traceback' not in o[1],o[1])
for f,a,b,w in(('config.json','{','{,','not valid JSON'),('budget.json','[1300,','[-5,','amounts'),('content/topics.json','"folder"','"foldr"','needs "folder"')):
    d=copy();x=open(d+'/'+f).read();open(d+'/'+f,'w').write(x.replace(a,b,1).replace('1300,','-5,',1) if f=='budget.json' else x.replace(a,b,1));o=build(d);chk(f'broken {f} gives a clear message',o[0]!=0 and w in o[1] and 'Traceback' not in o[1],o[1])
d=copy();conf(d,site_name='Another Name');o=build(d);chk('site name lives in one place','Tay Central' not in alltext(d)+open(d+'/preview.html').read(),o[1])
print('--- live settings')
d=copy();conf(d,live=True,base_url='https://example.com');o=build(d);chk('live is refused until setup is complete',o[0]!=0 and all(w in o[1] for w in('base_url','privacy','publish')),o[1])
o=build(d,'publish','ep-vs-pr');chk('publish command works',o[0]==0,o[1])
conf(d,base_url='https://site.test',privacy_reviewed=True);o=build(d);t=alltext(d)
chk('live build contains only the published article',o[0]==0 and os.listdir(d+'/dist/guides').__len__()==2 and 'guides/pr-rejected' not in t,o[1])
chk('live build drops noindex, opens robots, adds real dates','content=noindex' not in open(d+'/dist/index.html').read() and 'Allow: /' in open(d+'/dist/robots.txt').read() and 'datePublished' in t and 'Private preview' not in t)
chk('canonical addresses use the domain',all(f'rel="canonical" href="https://site.test/{os.path.relpath(os.path.dirname(f),d+"/dist")+"/" if os.path.dirname(f)!=d+"/dist" else ""}"' in open(f).read() for f in glob.glob(d+'/dist/**/index.html',recursive=True)))

d=copy();o=build(d,'publish','all');o=build(d);chk('publish all works','22 published' in o[1],o[1])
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
    b=p.chromium.launch();c=b.new_context(viewport={'width':1200,'height':800});c.route('**/*',lambda r:r.continue_() if 'localhost' in r.request.url or r.request.url.startswith(('file','data')) else r.abort());pg=c.new_page();er=[];pg.on('pageerror',lambda e:er.append(str(e)));pg.on('console',lambda m:er.append(m.text) if m.type=='error' and 'ERR_FAILED' not in m.text and 'status of' not in m.text else 0)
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
    sm=set(re.findall('<loc>(.*?)</loc>',open(d+'/dist/sitemap.xml').read()));chk('sitemap equals the pages',sm=={u.replace(U,'https://taycentral.com/') for u in seen});chk('robots blocks search while not live','Disallow: /' in open(d+'/dist/robots.txt').read())
    chk('WhatsApp number on every link',wal and all(a.startswith('https://wa.me/6592328361?text=') for _,a in wal));gm={u:{unquote(a) for v,a in wal if v==u} for u in seen if '/guides/' in u and u!=U+'guides/'};chk('each guide has its own single opening message',all(len(x)==1 for x in gm.values()) and len({tuple(x) for x in gm.values()})==len(gm))
    vis=[]
    for u in seen:
        pg.goto(u)
        if '92328361' in re.sub(r'\D','',pg.inner_text('body')):vis.append(u)
    chk('WhatsApp number is never shown as text',not vis,vis)
    pg.goto(U);chk('homepage actions','See all 22 guides' in pg.inner_text('.hero') and 'Ask Marcus on WhatsApp' in pg.inner_text('.hero'));home=pg.inner_text('.sums')
    pg.fill('#s-hero','rent');pg.keyboard.press('ArrowDown');a1=pg.evaluate('document.activeElement.closest(".hits")!=null');pg.keyboard.press('Escape');chk('search works by keyboard and announces results',a1 and pg.evaluate('document.activeElement.id')=='s-hero' and not pg.locator('.hero .hits').is_visible() and 'found' in pg.text_content('.hero .search .sr'))
    pg.goto(U);pg.keyboard.press('Tab');chk('first Tab reaches "Skip to content"',pg.evaluate('document.activeElement.className')=='skip');pg.fill('#s-hero','zzz');chk('search, nothing found','No guide on that' in pg.inner_text('.hero .hits'));pg.fill('#s-hero','school');pg.click('.hero .hits a >> nth=0');chk('search opens a guide','/guides/' in pg.url)
    pg.goto(U+'guides/');n=lambda:pg.inner_text('#g-n');r=[n()];pg.check('#gt-pr',force=True);r.append(n());pg.fill('#g-q','reject');r.append(n());pg.fill('#g-q','xyz');r.append(n());chk('category and word filters',(r[0],r[1],r[2])==('22 guides','5 guides','1 guide') and r[3] not in r[:3],r)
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
    pg.check('#past-no',force=True);chk('hidden answers are dropped','Rejection letter' not in pg.inner_text('#msg'))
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
    c.unroute('https://form.test/**');c.route('https://form.test/**',lambda r:0);pg.goto(U2+'contact/');fill();chk('sending state shows and blocks a second click',pg.inner_text('#e-go')=='Sending\u2026' and pg.is_disabled('#e-go'))
    pg.goto(U2+'contact/');pg.evaluate("document.getElementById('e-site').value='spam'");fill();chk('hidden trap field stops bots, never claims success','was not sent' in pg.inner_text('#enq-out'))
    nj=b.new_context(java_script_enabled=False);np=nj.new_page();np.goto(U+'contact/');n1=np.inner_text('main');np.goto(U+'pr-document-checklist/');n2=np.inner_text('main');np.goto(U+'guides/pr-rejected/');chk('without JavaScript: guides read, tools explain themselves','needs JavaScript' in n1 and 'needs JavaScript' in n2 and 'ICA' in np.inner_text('article'))
    print('--- accessibility and layout, every page at five sizes');bad={}
    for w,hh in((320,700),(390,844),(768,1024),(1024,768),(1280,800)):
        pg.set_viewport_size({'width':w,'height':hh})
        for u in seen:
            pg.goto(u)
            for x in pg.evaluate(AUD):bad.setdefault(x,(w,u))
    chk('contrast, labels, heading order, tap size, overflow, cut-off menus',not bad,list(bad.items())[:5])
    for w in(1181,1280):
        pg.set_viewport_size({'width':w,'height':900});pg.goto(U);chk(f'full menu fits at {w}px',pg.evaluate("[...document.querySelectorAll('#menu a')].every(a=>a.offsetHeight&&a.getBoundingClientRect().right<=innerWidth-16)&&!document.querySelector('.mb').offsetHeight"))
    for w in(768,1180):
        pg.set_viewport_size({'width':w,'height':900});pg.goto(U);pg.click('.mb');n=pg.locator('#menu a');chk(f'tablet menu at {w}px shows every link',n.count()==10 and all(n.nth(i).is_visible() for i in range(10)));w==768 and shot('t-menu',False);pg.keyboard.press('Escape');pg.wait_for_timeout(300);chk(f'Escape closes it and returns focus at {w}px',not pg.locator('#menu').is_visible() and pg.evaluate('document.activeElement.className')=='mb')
    pg.goto(U);shot('t-home');print('--- phone');pg.set_viewport_size({'width':390,'height':800});W=[]
    for u in seen:
        pg.goto(u)
        if pg.evaluate('document.documentElement.scrollWidth')>390:W.append(u)
    chk('no page scrolls sideways',not W,W);pg.goto(U);chk('budget amounts stay inside the box on small phones',all((pg.set_viewport_size({'width':w,'height':800}),pg.evaluate("[...document.querySelectorAll('.sums .l b')].every(e=>e.getBoundingClientRect().right<=e.parentElement.getBoundingClientRect().right+1)"))[1] for w in(320,360,390)));shot('m-home');shot('m-top',False);chk('menu starts closed',not pg.locator('#menu').is_visible());pg.click('.mb');chk('menu opens',pg.locator('#menu').is_visible() and pg.get_attribute('.mb','aria-expanded')=='true');shot('m-menu',False);pg.click('#menu a[data-nav=family]');chk('menu link works','family-education' in pg.url and not pg.locator('#menu').is_visible())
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
    bl=b.new_context(viewport={'width':390,'height':800});bp=bl.new_page();bp.route('**/*.js*',lambda r:r.abort());bp.goto(U);bp.click('.mb');chk('if the script fails to load, Menu leads to the footer links',bp.url.endswith('#site-links') and bp.locator('footer nav a').count()>=10 and bp.locator('.sums').is_visible());bp.fill('#s-hero','rent');bp.press('#s-hero','Enter');bp.wait_for_load_state();chk('and search opens the list of guides',bp.url.split('?')[0]==U+'guides/' and bp.locator('.r').count()==22);bp.goto(U+'guides/pr-rejected/');chk('and articles are fully visible',bp.evaluate("[...document.querySelectorAll('article *')].every(e=>getComputedStyle(e).opacity==='1')"));bl.close()
    lab={'pr-rejected':'Discuss your next application','singapore-pr-application':'Ask about preparing your application','applying-with-family':"Discuss your family's plans"};pg.set_viewport_size({'width':1280,'height':900})
    chk('buttons match the article, on the page and on the phone bar',all((pg.goto(U+f'guides/{k}/'),v in pg.inner_text('.who .btn') and v in pg.text_content('.mob a'))[1] for k,v in lab.items()))
    pg.goto(U+'guides/what-to-eat-toa-payoh/');S=json.load(open(d+'/content/stalls.json'));x=pg.inner_text('article');chk('every stall shows unit, price, hours, diet, map, sources and check date',pg.locator('.stall').count()==6 and all(s['unit'] in x and s['price'] in x and s['hours'] in x and s['diet'] in x for s in S.values()) and pg.locator('.stall a[href*="google.com/maps"]').count()==6 and x.count('Checked 29 Dec 2026')==6)
    chk('food guides carry no sales button and no phone bar',pg.locator('.mob').count()==0 and pg.locator('article .btn').count()==1 and 'Explore this neighbourhood' in pg.inner_text('article .btn') and 'consultancy' not in x)
    pg.goto(U+'how-marcus-can-help/');x=pg.inner_text('main');chk('help page states who is paid, that you can apply yourself, and no guarantee',all(w in x for w in('directly with ICA','More about me and SRP','No consultant can guarantee','own Singpass','refund terms')) and not re.search(r'S\$2,500|S\$4,800|success rate|\d+%',x))
    pg.goto(U+'about/');chk('the commission is stated once, on the About page','commission' in pg.inner_text('main') and "how I'm paid" not in alltext(d))
    pg.add_init_script("window.EV=[];window.plausible=(n,o)=>EV.push([n,o.props])");pg.goto(U+'guides/pr-rejected/');pg.evaluate("document.querySelector('.who .btn').addEventListener('click',e=>e.preventDefault());document.querySelector('.who .btn').click()");e1=pg.evaluate('EV');pg.goto(U+'guides/singapore-monthly-budget/');pg.fill('#b-sal','7654');pg.fill('#b-sal','7655');e2=pg.evaluate('EV')
    chk('tracking records the page, place and tool once, never what was typed',e1==[['whatsapp_click',{'page':'/guides/pr-rejected/','place':'end of guide'}]] and e2==[['tool_used',{'tool':'budget calculator'}]],(e1,e2));pg.evaluate('sessionStorage.clear()')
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
    print('--- private preview');pg.set_viewport_size({'width':1200,'height':800});pg.goto(f'file://{d}/preview.html');shot('home')
    V=set(pg.eval_on_selector_all('[data-view]','e=>e.map(x=>x.dataset.view)'));ids=pg.eval_on_selector_all('[id]','e=>e.map(x=>x.id)');L=set(pg.eval_on_selector_all('a[href^="#"]','e=>e.map(x=>x.getAttribute("href").slice(1))'));chk('links',not(L-V-set(ids)),L-V-set(ids));chk('unique ids',len(ids)==len(set(ids)))
    pg.evaluate("location.hash='pr-rejected'");pg.wait_for_timeout(100);pg.click('[data-view=pr-rejected] aside a >> nth=2');pg.wait_for_timeout(100);chk('on-this-page links',pg.evaluate('scrollY')>200)
    chk('no script errors',not er,er);b.close()
print(f'\n{F[0]} passed, {F[1]} failed. Skipped, needs you or a live site: real email and WhatsApp delivery, a screen reader, iPhone and Safari.');sys.exit(bool(F[1]))
