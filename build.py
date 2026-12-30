"""Website builder.

  python3 build.py                 build dist/ (the website) and preview.html (private preview)
  python3 build.py check           check every article's details and list what is missing
  python3 build.py publish SLUG --approved-by "Name"   mark one checked article as published, dated today
  python3 build.py publish all --approved-by "Name"    the same for every checked article

The name must be the person who has read the article. The build never fills it in for you.

Article states (in each file in content/en/):
  draft      being written. Private preview only.
  reviewed   facts checked and recorded in "checks". Preview and staging build only.
  published  you have read it and chosen to publish. The only state included when "live" is true.
"""
import json,re,glob,os,shutil,html,sys,base64,mimetypes,datetime,hashlib
from urllib.parse import quote
def stop(x):raise SystemExit('Build stopped: '+x)
def data(f):
    try:return json.load(open(f,encoding='utf-8'))
    except FileNotFoundError:stop(f'{f} is missing')
    except ValueError as e:stop(f'{f} is not valid JSON: {e}')
E=html.escape;TODAY=datetime.date.today().isoformat()
# ---------- settings ----------
DEF=dict(site_name='',byline='',base_url='https://example.com',live=False,whatsapp='',email='',form_endpoint='',plausible_domain='',plausible_script='',netlify_host='',photo='',photo_small='',search_console='',privacy_reviewed=False,languages=['en'],home_features=['pr','live','food'])
C={**DEF,**data('config.json')}
def settings():
    p=[f'"{k}" is not a setting. Check the spelling' for k in C if k not in DEF]
    for k,v in DEF.items():
        if type(C[k])!=type(v):p.append(f'"{k}" must be {dict(str="text in quotes",bool="true or false",list="a list")[type(v).__name__]}')
    if p:return p
    if not C['site_name']:p.append('"site_name" is empty')
    if not re.fullmatch(r'https://[a-z0-9.-]+\.[a-z]{2,}/?',C['base_url']):p.append('"base_url" must look like https://yourdomain.com')
    if C['whatsapp'] and not re.fullmatch(r'\d{8,15}',C['whatsapp']):p.append('"whatsapp" must be digits only, with the country code, such as 6591234567')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',C['email']):p.append('"email" is not a valid address')
    if C['form_endpoint'] and not C['form_endpoint'].startswith('https://'):p.append('"form_endpoint" must start with https://')
    if 'en' not in C['languages']:p.append('"languages" must include "en"')
    return p
def budget_ok(B):
    try:
        n=len(B['lines']);b=B['tax_bands'];tops=[x[0] for x in b]
        assert tops[-1] is None and tops[:-1]==sorted(tops[:-1]),'"tax_bands" must go from low to high and end with null'
        for h in B['households']:
            assert len(h['amounts'])==n and all(isinstance(a,(int,float)) and a>=0 for a in h['amounts']),f'"{h["label"]}" needs {n} amounts, none below zero'
        return []
    except KeyError as e:return [f'{e} is missing']
    except AssertionError as e:return [str(e)]
BUD=data('budget.json');TP=data('content/topics.json');JO=data('content/journeys.json');CPF=data('content/cpf.json');PH=data('content/photos.json');CE=data('content/centres.json');VI=data('content/videos.json');CL=data('content/checklists.json')
oops=['config.json: '+x for x in settings()]+['budget.json: '+x for x in budget_ok(BUD)]+[f'content/topics.json: "{k}" needs "{f}"' for k,v in TP.items() for f in('name','nav','folder','description','contact')+(('ask_heading','ask_prompt','cta','question') if v.get('contact')=='service' else ('browse',)) if not v.get(f)]+[f'content/topics.json: "{k}" needs a "journey" from content/journeys.json' for k,v in TP.items() if v.get('journey') not in JO]+[f'content/journeys.json: "{k}" needs "{f}"' for k,v in JO.items() for f in('name','nav','line','stages','contact')+(('ask_heading','ask_prompt','cta','question') if v.get('contact')=='service' else ('browse',)) if not v.get(f)]
oops+=[f'{f}: "{k}" has "contact": "{v["contact"]}". Use "service" or "browse"' for f,X in(('content/topics.json',TP),('content/journeys.json',JO)) for k,v in X.items() if v.get('contact') not in('service','browse',None)]
oops+=[f'config.json: "home_features" lists "{k}", which needs a "home" list, a "line" and an "image" in journeys.json or topics.json' for k in C['home_features'] if not all((JO.get(k) or TP.get(k) or {}).get(x) for x in('home','line','image'))]
if oops:stop('\n  '+'\n  '.join(oops))
SITE=C['site_name']
D=lambda s:f"{int(s[8:])} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(s[5:7])-1]} {s[:4]}"
TOP={k:(v['name'],v['folder'],v['description']) for k,v in TP.items()}
ASK={k:(v.get('ask_heading',''),v.get('ask_prompt','')) for k,v in TP.items()}
NAV=[('pr',JO['pr']['nav']),('live',JO['live']['nav']),('food',TP['food']['nav']),('tools','Tools'),('move',JO['move']['nav']),('help','How I can help')]
MORE=[('guides','All guides')]+[(k,v['name']) for k,v in TP.items() if k not in JO and k!='food']+[('about','About Marcus'),('contact','Contact')]
FIXED={'home','guides','about','contact','help','privacy','checklist','tools','credits'}|set(TOP)|set(JO)

# ---------- articles ----------
def read(lang):
    out={}
    for f in sorted(glob.glob(f'content/{lang}/*.html')):
        s=os.path.basename(f)[:-5];t=open(f,encoding='utf-8').read()
        try:m=json.loads(t[t.index('<!--')+4:t.index('-->')])
        except ValueError as e:stop(f'{f}: the details at the top are not valid ({e})')
        m['body']=t[t.index('-->')+3:].strip();m.setdefault('keywords','');m.setdefault('sources',[]);m.setdefault('checks',[]);m.setdefault('related',[]);m.setdefault('order',9999);m.setdefault('featured',0);m['file']=f;out[s]=m
    return dict(sorted(out.items(),key=lambda x:(x[1]['order'],x[1].get('title',''))))
isdate=lambda x:bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}',x or ''))
def problems(s,m,every):
    p=[]
    for k in('title','description','topic','short','status'):
        if not m.get(k):p.append(f'"{k}" is missing')
    if s in FIXED or not re.fullmatch(r'[a-z0-9-]+',s):p.append('the file name must use lower-case letters, numbers and hyphens, and not match a main page')
    if m.get('topic') and m['topic'] not in TOP:p.append(f'"topic" must be one of {", ".join(TOP)}')
    st=m.get('status')
    if m.get('hold') and st!='draft':p.append(f'it still has {len(m["hold"])} open question(s) under "hold". Settle them and remove "hold" first')
    if st not in('draft','reviewed','published'):p.append('"status" must be draft, reviewed or published')
    if m.get('read_next') and not m['read_next'].get('guide'):p.append('"read_next" needs a "guide"')
    for r in m['related']+([m['read_next']['guide']] if (m.get('read_next') or {}).get('guide') else []):
        if r not in every:p.append(f'it points to "{r}", which does not exist')
    if st in('reviewed','published'):
        if not isdate(m.get('reviewed')) or m['reviewed']>TODAY:p.append('"reviewed" needs a real date, not in the future')
        if not m.get('reviewed_by'):p.append('"reviewed_by" is missing')
        if not m['sources']:p.append('it has no sources')
        if not m['checks']:p.append('"checks" is empty. A source link alone does not count as a fact check')
        for c in m['checks']:
            if c.get('result') not in('confirmed','market data','estimate'):p.append(f'unresolved check: {c.get("claim","?")}')
            elif c['result']!='estimate' and not c.get('source'):p.append(f'check without a source: {c["claim"]}')
    if m.get('updated') and (not isdate(m['updated']) or m['updated']>TODAY):p.append('"updated" needs a real date, not in the future')
    if m.get('review_due') and not isdate(m['review_due']):p.append('"review_due" needs a real date')
    if m.get('update_note') and not m.get('updated'):p.append('"update_note" needs the real "updated" date of that change')
    if st=='published':
        if not isdate(m.get('published')) or m['published']>TODAY:p.append('"published" needs a real date. Use the publish command')
        if not m.get('approved_by'):p.append('"approved_by" is missing. Use the publish command')
    elif m.get('published'):p.append('it has a published date but is not marked published')
    return p
LANGS=C.get('languages',['en']);ALLA={l:read(l) for l in LANGS};A=ALLA['en']
bad=[f'{m["file"]}: {x}' for l in LANGS for s,m in ALLA[l].items() for x in problems(s,m,A)]+[f'content/journeys.json: "{k}" points to "{g}", which does not exist' for k,v in JO.items() for g in v.get('home',[])+[g for q in v['stages'] for g in q['guides']] if g not in A]+[f'content/topics.json: "{k}" points to "{g}", which does not exist' for k,v in TP.items() for g in v.get('home',[]) if g not in A]
# a draft is held while a question that affects its advice is open. It is ready when only the owner's reading is left
state=lambda m:m['status'] if m['status']!='draft' else 'held' if m.get('hold') or not m.get('checks') or not isdate(m.get('reviewed')) else 'ready'
cmd=sys.argv[1] if len(sys.argv)>1 else 'build'
if cmd=='check':
    for s,m in A.items():
        n=m.get('review_due');print(f'{state(m):10}{s:42}'+(('OVERDUE since ' if n<=TODAY else 'check again by ')+n if n else 'no check date set'))
    print('\n'.join(bad) or 'No problems found.');sys.exit(bool(bad))
if bad:stop('\n  '+'\n  '.join(bad))
# "review_due" is a reminder for you. It changes no date on the site
for s,m in A.items():
    if (m.get('review_due') or '9')<=TODAY:print(f'Reminder: {s} was due for a fact check on {m["review_due"]}. Check it, then update "reviewed" and "review_due" yourself.')
if cmd=='publish':
    who=sys.argv[4].strip() if len(sys.argv)==5 and sys.argv[3]=='--approved-by' else ''
    if not who:stop('say who has read it: python3 build.py publish SLUG --approved-by "Name"   (or "all" in place of SLUG)')
    pick=[s for s in A if A[s]['status']=='reviewed'] if sys.argv[2]=='all' else [sys.argv[2]]
    for s in pick:
        if s not in A:stop(f'no article called {s}')
        if state(A[s]) not in('reviewed','ready'):stop(f'{s} is "{state(A[s])}". Only an article that is ready or reviewed can be published')
        if (A[s].get('review_due') or '9')<=TODAY:stop(f'{s} was due for a fact check on {A[s]["review_due"]}. Check it again and update "reviewed" and "review_due" before publishing')
        t=open(A[s]['file'],encoding='utf-8').read();i=t.index('<!--')+4;j=t.index('-->');m=json.loads(t[i:j]);m.update(status='published',published=TODAY,approved_by=who)
        p=problems(s,{**A[s],**m},A)
        if p:stop('; '.join(p))
        open(A[s]['file'],'w',encoding='utf-8').write(t[:i]+'\n'+json.dumps(m,indent=1,ensure_ascii=False)+'\n'+t[j:]);print(f'{s}: published, dated {TODAY}')
    print('Now run: python3 build.py');sys.exit()
if C['live']:
    todo=[w for ok,w in[('example.com' not in C['base_url'],'set base_url to your domain'),(C['privacy_reviewed'],'read the privacy notice yourself, then set privacy_reviewed to true'),(any(m['status']=='published' for m in A.values()),'publish at least one article')] if not ok]
    if todo:stop('not ready to go live. '+'; '.join(todo))
# analytics and search settings: refuse half-finished values instead of failing silently in the browser
HOST=C['base_url'].split('://')[-1].strip('/')
if C['plausible_domain'] or C['plausible_script']:
    if C['plausible_domain']!=HOST:stop(f'config.json: plausible_domain must be exactly "{HOST}", as added in Plausible')
    if not re.fullmatch(r'https://plausible\.io/js/pa-[A-Za-z0-9_-]+\.js',C['plausible_script']):stop('config.json: plausible_script must be the address in your own Plausible snippet, like https://plausible.io/js/pa-XXXXX.js. See README, "Turn on visitor statistics"')
if re.search(r'X{5}',C['plausible_script']):stop('config.json: plausible_script still has the example XXXXX in it. Use the address from your own Plausible account')
if C['search_console'] and not re.fullmatch(r'[A-Za-z0-9_-]{20,100}',C['search_console']):stop('config.json: search_console takes only the code inside content="...", not the whole tag and not "google-site-verification="')
if C['netlify_host'] and not re.fullmatch(r'[a-z0-9-]+\.netlify\.app',C['netlify_host']):stop('config.json: netlify_host must look like name.netlify.app')
STATS=bool(C['live'] and C['plausible_script'])
DRAFT=lambda s:'' if C['live'] else f'<p class="flag">{s}</p>'

# ---------- budget figures: one source for the calculator, homepage and articles ----------
def tax(month):
    c=max(0,month*12-BUD['earned_income_relief']);t=p=0
    for top,rate in BUD['tax_bands']:
        top=top or 1e15
        if c>p:t+=(min(c,top)-p)*rate
        p=top
    return t/12
S0=BUD['salary'];TX=tax(S0);TOT=[sum(h['amounts'])+TX for h in BUD['households']];LEFT=[S0-x for x in TOT]
rnd=lambda n:int(abs(n)+.5);M=lambda n:f'S${rnd(n):,}';over=lambda n:M(n)+(' left' if n>=0 else ' short')
def btable():
    H=BUD['households'];r=''.join(f'<tr><th>{l}</th>'+''.join(f'<td>{M(h["amounts"][i]) if h["amounts"][i] else "-"}</td>' for h in H)+'</tr>' for i,l in enumerate(BUD['lines']))
    return '<table data-k="example" data-c="Example budgets, not official figures"><thead><tr><th>Each month</th>'+''.join(f'<th>{h["column"]}</th>' for h in H)+'</tr></thead><tbody>'+r+f'<tr><th>Income tax to set aside</th>'+f'<td>{M(TX)}</td>'*3+'</tr><tr><th>Total</th>'+''.join(f'<td><b>{M(x)}</b></td>' for x in TOT)+f'</tr><tr><th>From {M(S0)}</th>'+''.join(f'<td><b>{over(x)}</b></td>' for x in LEFT)+'</tr></tbody></table>'
def even(i,share=0):
    lo,hi=0,1e6;c=sum(BUD['households'][i]['amounts'])
    for _ in range(60):
        m=(lo+hi)/2;lo,hi=(lo,m) if m*(1-share)-tax(m)>=c else (m,hi)
    return 'S$'+f'{-int(-hi//50)*50:,}'
def spare(i,s,less=0):return s-sum(BUD['households'][i]['amounts'])-tax(s)+less
def stable():
    H=BUD['households'];return '<table data-k="example" data-c="Example budgets, not official figures"><thead><tr><th>Salary a month</th>'+''.join(f'<th>{h["column"]}</th>' for h in H)+'</tr></thead><tbody>'+''.join(f'<tr><th>{M(s)}</th>'+''.join(f'<td class="{"neg" if spare(i,s)<0 else "pos"}">{over(spare(i,s))}</td>' for i in range(len(H)))+'</tr>' for s in(4000,5000,6000,7000,8000,10000,12000,15000))+'</tbody></table>'
def famtable():
    h=BUD['households'][2];return '<table data-k="example" data-c="Example budget, not official figures"><thead><tr><th>Each month</th><th>Example</th></tr></thead><tbody>'+''.join(f'<tr><th>{l}</th><td>{M(a)}</td></tr>' for l,a in zip(BUD['lines'],h['amounts']))+f'<tr><th>Income tax to set aside</th><td>{M(tax(6000))}</td></tr><tr><th>Total</th><td><b>{M(sum(h["amounts"])+tax(6000))}</b></td></tr><tr><th>From S$6,000</th><td><b>{over(spare(2,6000))}</b></td></tr></tbody></table>'
def stall(k):
    s=STALLS.get(k) or stop(f'no stall called "{k}" in content/stalls.json')
    row=lambda a,b:f'<div><dt>{a}</dt><dd>{b}</dd></div>'
    opt=lambda f,a:row(a,E(s[f])) if s.get(f) else ''
    src='; '.join(f'<a href="{E(u)}">{E(n)}</a>' for u,n in s['sources'])
    return f'<section class="stall"><h3>{E(s["name"])}</h3><p class="dish">{E(s["dish"])}<span>{E(s["known"])}</span></p>'+dish(k,s)+f'<p>{E(s["about"])}</p><dl>'+opt('why','Why it\'s here')+row('Find it',f'{E(s["centre"])}, <b>{E(s["unit"])}</b>. <a href="{E(s["map"])}" target="_blank" rel="noopener">Open in Google Maps</a>')+opt('mrt','Station')+(row('Latest report found',E(s['latest'][0].upper()+s['latest'][1:])) if s.get('latest') else '')+row('Price',E(s['price']))+opt('spend','Allow each')+row('Open',E(s['hours']))+row('Ordering',E(s['tip']))+('' if s['payment'].startswith('Not confirmed') else row('Paying',E(s['payment'])))+row('Portions',E(s['portion']))+row('Diet',E(s['diet']))+opt('trade','Trade-off')+f'</dl><p class="note">Checked {D(s["checked"])}. How sure I am: {E(s["certainty"][0].lower()+s["certainty"][1:].rstrip("."))}. Sources: {src}.</p></section>'
STALLS=data('content/stalls.json')
for k,s in STALLS.items():
    lack=[f for f in('name','centre','unit','dish','about','price','hours','tip','payment','portion','known','certainty','diet','map','sources','checked') if not s.get(f)]
    if lack or s['checked']>TODAY:stop(f'content/stalls.json: "{k}" '+(f'needs {", ".join(lack)}' if lack else 'has a checked date in the future'))
    old=(datetime.date.today()-datetime.date.fromisoformat(s['checked'])).days
    if old>120:print(f'Reminder: {s["name"]} was last checked {old} days ago. Check its hours and price again.')
def span(a,b):
    a,b=D(a),D(b)
    return a if a==b else (f'{a[:-9]} and {b}' if a[-8:]==b[-8:] and int(b[:-9])-int(a[:-9])==1 else f'{a} to {b}')
def closures(ks):
    """Closing dates that haven't passed. site.js hides one that passes between builds."""
    li='';src={}
    for k in ks.split(','):
        c=CE.get(k) or stop(f'no centre called "{k}" in content/centres.json');live=[x for x in c['closures'] if x['to']>=TODAY];src[c['source'][0]]=(c['source'][1],c['checked'])
        for x in live:li+=f'<li data-until="{x["to"]}"><b>{E(c["name"])}</b> closes for {E(x["why"])} {"from "+D(x["from"])+". I don't have the last day" if x.get("last_day_unknown") else "on "+span(x["from"],x["to"])}.</li>'
        li+=f'<li data-none{" hidden" if live else ""}><b>{E(c["name"])}</b>: I have no later closing dates. Check before you go.</li>'
    s=' '.join(f'<a href="{E(u)}">{E(n)}</a>, checked {D(d)}.' for u,(n,d) in src.items())
    return f'<div data-k="care" data-l="Check before you go"><ul class="shut">{li}</ul><p>Stalls also take their own days off without much notice.</p></div><p class="note">Source: {s}</p>'
PREV=False;USED=set()
LICENCES=('Own photo','CC0','CC BY 2.0','CC BY 3.0','CC BY 4.0','CC BY-SA 2.0','CC BY-SA 3.0','CC BY-SA 4.0')
for k,x in PH.items():
    if not x.get('file'):continue
    lack=[f for f in('alt','by','taken','licence') if not x.get(f)]+([] if x.get('permission') is True else ['permission (true)'])+([f for f in('source','licence_url') if not x.get(f)] if x.get('licence')!='Own photo' else [])
    if lack:stop(f'content/photos.json: "{k}" needs {", ".join(lack)}')
    if x['licence'] not in LICENCES:stop(f'content/photos.json: "{k}" has the licence "{x["licence"]}". Use one of: {", ".join(LICENCES)}')
    if not isdate(x['taken']) or x['taken']>TODAY:stop(f'content/photos.json: "{k}" needs a real "taken" date')
    if not os.path.isfile(x['file']):stop(f'content/photos.json: "{x["file"]}" was not found')
    if not x.get('sizes') or not all(os.path.isfile(f'images/web/{k}-{w}.webp') for w in x['sizes']):stop(f'content/photos.json: "{k}" has no web sizes yet. Run: python3 make_photos.py')
has=lambda k:bool(PH.get(k,{}).get('file'))
WHEN=lambda x:D(x['taken'])[-8:] if int(x['taken'][:4])>2000 else x['taken'][:4]
def credit(k):
    x=PH[k]
    if x['licence']=='Own photo':return f'Photo: {E(x["by"])}, {WHEN(x)}.'
    return f'Photo: <a href="{E(x["source"])}">{E(x["by"])}</a>, {WHEN(x)}, <a href="{E(x["licence_url"])}">{x["licence"]}</a>.'
def picture(k,sizes,alt=None,first=False,cls=''):
    """One photo in several sizes: WebP, with a JPG for old browsers. alt="" when the text beside it already says the same."""
    x=PH[k];USED.add(k);a=x['alt'] if alt is None else alt;w=x['fallback'];h=round(w/1.5);load='fetchpriority="high"' if first else 'loading="lazy" decoding="async"'
    if PREV:return f'<picture{cls}><img src="%%IMG:images/web/{k}-{w if a else 480}.webp%%" alt="{E(a)}" width="{w}" height="{h}" {load}></picture>'
    ss=', '.join(f'%%IMG:images/web/{k}-{n}.webp%% {n}w' for n in x['sizes'])
    return f'<picture{cls}><source type="image/webp" srcset="{ss}" sizes="{sizes}"><img src="%%IMG:images/web/{k}-{w}.jpg%%" alt="{E(a)}" width="{w}" height="{h}" {load}></picture>'
COL='(max-width:760px) 92vw, 680px'
def tag(k,stall=False):
    """The label on a photo of a dish that isn't the plate being described."""
    return ('<p class="tag">Illustrative dish photo\u2014not from this stall.</p>' if stall else '<p class="tag">Illustrative dish photo\u2014your stall\'s version may look different.</p>') if PH[k].get('illustrative') else ''
def dish(k,s):
    """A stall's own photo, called <stall key>-dish, always wins. Until it exists, the general photo shows with its label."""
    own=k+'-dish';g=s.get('dish_photo','')
    if has(own):return f'<figure class="dishpic">{picture(own,"(max-width:600px) 92vw, 260px")}<figcaption>{E(PH[own].get("caption") or "")} <span class="cr">{credit(own)}</span></figcaption></figure>'
    if has(g):
        if not PH[g].get('illustrative'):stop(f'content/stalls.json: "{k}" uses the photo "{g}", which must be marked "illustrative": true. A photo of the real dish belongs in "{own}"')
        return f'<figure class="dishpic">{picture(g,"(max-width:600px) 92vw, 260px")}{tag(g,True)}<figcaption><span class="cr">{credit(g)}</span></figcaption></figure>'
    return f'<figure class="dishpic"><div class="need">Photo needed<span>{E(PH[own]["need"])}</span></div></figure>' if PREV and own in PH else ''
def photo(k,first=False,note=''):
    """A photo with its caption and credit. Until there is one, the preview shows what is needed and the website shows nothing."""
    x=PH.get(k)
    if x is None:stop(f'no photo called "{k}" in content/photos.json')
    if not has(k):return f'<figure class="pic"><div class="need">Photo needed<span>{E(x["need"])}</span></div></figure>' if PREV else ''
    return f'<figure class="pic">{picture(k,COL,first=first)}{tag(k)}<figcaption>{E(x.get("caption") or "")} {note}<span class="cr">{credit(k)}</span></figcaption></figure>'
def pair(ks,rents=True):
    """Two towns side by side, with the rent read from the neighbourhood guide's own table."""
    out='';tb=dict(re.findall(r'<tr><th>([^<]+)</th><td>[^<]*</td><td>(S\$[\d,]+)</td></tr>',A['choosing-a-neighbourhood']['body'])) if 'choosing-a-neighbourhood' in A else {}
    for k in ks:
        n=k.capitalize();v=tb.get(n) or stop(f'no rent for {n} in the neighbourhood guide')
        out+=f'<div>{picture(k,"(max-width:600px) 44vw, 330px") if has(k) else ""}<dl><dt>{n}</dt><dd>{v}</dd></dl></div>'
    return f'<div class="towns">{out}</div>'
def video(k):
    """A short video. Nothing loads until the visitor presses play. Without all its parts it does not appear anywhere."""
    x=VI.get(k)
    if x is None:stop(f'no video called "{k}" in content/videos.json')
    lack=[f for f in('title','file','poster','captions','transcript','length','width','height') if not x.get(f)]
    if lack:stop(f'content/videos.json: "{k}" needs {", ".join(lack)}')
    for f in('file','poster','captions'):
        if not os.path.isfile(x[f]):stop(f'content/videos.json: "{x[f]}" was not found')
    m=os.path.basename;V=lambda f:f'%%IMG:{x[f]}%%'
    return f'<figure class="vid"><a class="play" href="{V("file")}" data-cap="{V("captions")}" data-w="{x["width"]}" data-h="{x["height"]}"><img src="{V("poster")}" alt="" width="{x["width"]}" height="{x["height"]}" loading="lazy"><span class="go-play">Play video<span class="sr">: {E(x["title"])}</span> <i>{E(x["length"])}</i></span></a><figcaption>{E(x["title"])}</figcaption><details><summary>Read the transcript</summary>{"".join(f"<p>{E(y)}</p>" for y in x["transcript"])}</details></figure>'
def ticklist(k):
    x=CL.get(k) or stop(f'no checklist called "{k}" in content/checklists.json');n=0;out=''
    for i,(g,it) in enumerate(x['groups']):
        out+=f'<fieldset><legend>{E(g)}</legend>'+''.join(f'<label class="doc"><input type="checkbox" id="{k}-{i}-{j}"><span>{E(y)}</span></label>' for j,y in enumerate(it))+'</fieldset>';n+=len(it)
    return f'<div class="ticks" data-list="{k}">{out}<p class="note"><span role="status"></span> Your ticks stay in this browser until you close the tab.</p></div>'
def bbars():
    """Budget lines as a table with one bar in each cell, all on the same scale. The figures come from budget.json."""
    H=BUD['households'];top=max(max(h['amounts']) for h in H);cell=lambda n:f'<td>{M(n) if n else "None"}'+(f'<i class="bar" style="width:{n/top*104:.0f}px"></i>' if n else '')+'</td>'
    return '<table class="bb" data-k="example" data-c="Example budgets on S$6,000, not official figures. Bars share one scale"><thead><tr><th>Each month</th>'+''.join(f'<th>{h["column"]}</th>' for h in H)+'</tr></thead><tbody>'+''.join(f'<tr><th>{l}</th>'+''.join(cell(h['amounts'][i]) for h in H)+'</tr>' for i,l in enumerate(BUD['lines']))+'<tr><th>Income tax to set aside</th>'+cell(TX)*3+'</tr><tr><th>Total</th>'+''.join(f'<td><b>{M(x)}</b></td>' for x in TOT)+'</tr></tbody></table>'
def cups():
    """Six coffee orders drawn as glasses. The words carry the meaning; the drawings are not to scale."""
    C_,K,W='#5b3420','#2a1710','#f1dfb8'
    def cup(lay,ice=0,sugar=0):
        y=70;o=''
        for h,c in lay:y-=h;o+=f'<rect x="15" y="{y}" width="38" height="{h+.5}" fill="{c}"/>'
        o+=''.join(f'<rect x="{a}" y="{b}" width="11" height="11" rx="2" fill="#fff" fill-opacity=".55" transform="rotate({q} {a+5} {b+5})"/>' for a,b,q in((20,24,12),(35,27,-14),(27,38,30))) if ice else ''
        o+=''.join(f'<rect x="{a}" y="62" width="6" height="6" fill="#fff"/>' for a in((22,31,40)[:sugar]))
        return f'<svg viewBox="0 0 78 80" width="78" height="80" aria-hidden="true" focusable="false">{o}<path d="M13 12h42l-2 58q0 4-4 4H19q-4 0-4-4z" fill="none" stroke="#6f7f7a" stroke-width="2.5"/><path d="M54 26h8q8 0 8 10v6q0 10-9 10h-8" fill="none" stroke="#6f7f7a" stroke-width="2.5"/></svg>'
    L=[('Kopi','Coffee with sweet condensed milk',cup([(12,W),(38,'#7a4a2c')])),('Kopi C','Coffee with evaporated milk and sugar',cup([(50,'#a0714a')],0,2)),('Kopi O','Black coffee with sugar',cup([(50,K)],0,3)),('Kopi O kosong','Black coffee, no sugar',cup([(50,K)])),('Kopi siew dai','Kopi, less sweet',cup([(5,W),(45,'#6b3f26')])),('Kopi peng','Kopi with ice',cup([(12,W),(38,'#7a4a2c')],1))]
    return '<ul class="cups">'+''.join(f'<li>{s}<b>{n}</b><span>{d}</span></li>' for n,d,s in L)+'</ul>'
net=lambda s,i:s-int(min(s,CPF['ordinary_wage_ceiling'])*CPF['years'][i]['employee']+1e-9)
def cpftable():
    return '<table data-k="example" data-c="Worked out from CPF Board rates. Take-home pay each month"><thead><tr><th>Salary</th>'+''.join(f'<th>{y["name"]}</th>' for y in CPF['years'])+'</tr></thead><tbody>'+''.join(f'<tr><th>{M(s)}</th>'+''.join(f'<td>{M(net(s,i))}</td>' for i in range(3))+'</tr>' for s in(5000,6000,8000,10000,12000))+'</tbody></table>'
def fill(t):
    # {{until:2027-01-03}} ... {{end}} disappears after that day: at the next build, and in the browser if nobody has rebuilt since
    t=re.sub(r'\{\{until:(\d{4}-\d{2}-\d{2})\}\}(.*?)\{\{end\}\}',lambda m:'' if m[1]<TODAY else '<{0} data-until="{1}">{2}</{0}>'.format('div' if m[2].startswith('<div') else 'span',m[1],m[2]),t,flags=re.S)
    t=re.sub(r'\{\{photo:([a-z0-9-]+)\}\}',lambda m:photo(m[1]),t);t=re.sub(r'\{\{photo-first:([a-z0-9-]+)\}\}',lambda m:photo(m[1],True),t);t=re.sub(r'\{\{video:([a-z0-9-]+)\}\}',lambda m:video(m[1]),t);t=re.sub(r'\{\{towns:([a-z,]+)\}\}',lambda m:pair(m[1].split(','))+bylines(m[1].split(',')),t);t=re.sub(r'\{\{ticklist:([a-z0-9-]+)\}\}',lambda m:ticklist(m[1]),t);t=t.replace('{{budget_bars}}',bbars()).replace('{{cups}}',cups());t=re.sub(r'\{\{closures:([a-z0-9,-]+)\}\}',lambda m:closures(m[1]),t)
    t=re.sub(r'\{\{cpf_net:(\d+):(\d)\}\}',lambda m:M(net(int(m[1]),int(m[2]))),t).replace('{{cpf_table}}',cpftable()).replace('{{cpf_rates}}',''.join(f'<tr><th>{y["name"]}</th><td>{y["employee"]*100:.0f}%</td><td>{y["employer"]*100:.0f}%</td></tr>' for y in CPF['years']))
    t=re.sub(r'\{\{stall:([a-z-]+)\}\}',lambda m:stall(m[1]),t)
    t=t.replace('{{salary_table}}',stable()).replace('{{family_table}}',famtable())
    t=re.sub(r'\{\{even:(\d)\}\}',lambda m:even(int(m[1])),t);t=re.sub(r'\{\{save:(\d)\}\}',lambda m:even(int(m[1]),.2),t)
    t=re.sub(r'\{\{left:(\d):(\d+):(-?\d+)\}\}',lambda m:over(spare(int(m[1]),int(m[2]),int(m[3]))),t)
    t=t.replace('{{budget_table}}',btable()).replace('{{budget_salary}}',M(S0))
    t=re.sub(r'\{\{budget_round:(\d)\}\}',lambda m:M(round(TOT[int(m[1])]/100)*100),t)
    if '{{' in t:stop('unknown {{tag}} in an article: '+t[t.index('{{'):][:40])
    return t

# ---------- shared pieces ----------
def path(k,lang='en'):
    pre='' if lang=='en' else lang+'/'
    if k=='home':return ''
    if k in TOP:return TOP[k][1]+'/'
    if k in JO:return JO[k]['folder']+'/'
    if k in A:return f'{pre}guides/{k}/'
    return {'guides':'guides/','about':'about/','help':'how-marcus-can-help/','contact':'contact/','privacy':'privacy/','checklist':'pr-document-checklist/','tools':'tools/','credits':'photo-credits/'}[k]
def subject(k):
    """What a page's WhatsApp button is about: a fixed label for counting, never anything about the visitor."""
    if k in('pr','checklist','national-service-for-sons','changing-jobs') or k in A and A[k]['topic']=='pr':return 'PR or citizenship'
    return 'open' if k in('home','help','about','contact') else 'everyday'
def wa(msg,label='Ask Marcus on WhatsApp',cls='go',place='page',subject='everyday'):
    cls='plain-link' if cls=='text' else 'btn '+cls
    if not C['whatsapp']:return f'<a class="{cls}" href="@contact">Ask Marcus a question</a>'
    also=' data-also="consultation_click"' if TALK in label else ''
    return f'<a class="{cls}" data-ev="whatsapp_click"{also} data-place="{place}" data-subject="{subject}" href="https://wa.me/{C["whatsapp"]}?text={quote(msg)}" target="_blank" rel="noopener">{label}<span class="sr"> (opens WhatsApp)</span></a>'
def say(q):
    """A prefilled WhatsApp message: short, in the visitor's voice. The page and button it came from are counted by data-place, not written here."""
    return 'Hi Marcus, '+q.replace('Tay Central',SITE)
M_ANY="I found you through Tay Central. I'd like to arrange a free consultation about PR or citizenship."
M_PR="I found you through Tay Central. I'm thinking about Singapore PR. Can we talk about my options?"
M_FIRST="I found you through Tay Central. I'm preparing my first PR application. Can we talk about where to start?"
M_REJ="I found you through Tay Central. My PR application was rejected before. Can we discuss what I can do next?"
M_FAM="I found you through Tay Central. I'm thinking of applying for PR with my family. Can we talk about who should be included?"
M_CIT="I found you through Tay Central. I'm a PR thinking about citizenship. Can we talk about what's involved?"
PLANS=say(M_ANY)
OPTIONS=say(M_PR)
TALK='Arrange a free consultation'
EASY='Free initial consultation · No obligation · No documents needed to start'
FREE='Free initial consultation'
ROLE='Associate Director | Singapore Residency Partners'
BUBBLE='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><path d="M4 4h16v12H11l-5 4v-4H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>'
# what I offer now is set in topics.json and journeys.json: "contact": "service" gives WhatsApp buttons, "browse" gives a next page to read
def SERVICE(k):
    if k in A:return (A[k].get('contact') or TP[A[k]['topic']]['contact'])=='service'
    if k in JO:return JO[k]['contact']=='service'
    if k in TOP:return TP[k]['contact']=='service'
    return k in('home','help','about','contact','checklist')
def ctaof(k):
    return ((A[k].get('cta') or TP[A[k]['topic']]['cta']) if k in A else JO[k]['cta'] if k in JO else TP[k]['cta']) if SERVICE(k) and k in {**A,**JO,**TP} else TALK
def msgof(k):
    if not SERVICE(k):return PLANS
    if k in A:return say(A[k].get('question') or TP[A[k]['topic']]['question'])
    if k in TOP:return say(TP[k]['question'])
    if k in JO:return say(JO[k]['question'])
    return PLANS
LIGHT=lambda k:not SERVICE(k)
def browse(x,k,pub,h='h2'):
    """The next page to read, for guides and pages that don't offer a service."""
    if not x or x['guide']==k or x['guide'] not in set(pub)|FIXED:return ''
    return f'<{h}>{E(x["heading"])}</{h}><p>{E(x["text"])}</p><a class="btn alt" href="@{x["guide"]}">{E(x["label"])}</a>'
def prline(page,place):
    """The one quiet invitation allowed on pages about something else."""
    return f'<p class="alt">Thinking about Singapore PR? {wa(OPTIONS,"Discuss my PR options","text",place,"PR or citizenship")}</p>'
SEARCH=lambda i:f'<form class="search" role="search" action="@guides"><label for="{i}">Search the guides</label><input id="{i}" name="q" type="search" placeholder="Try rent, school or PR" autocomplete="off"><div class="hits" hidden></div><span class="sr" role="status"></span></form>'
for k in('photo','photo_small'):
    if C[k] and not os.path.isfile(C[k]):stop(f'{k} "{C[k]}" was not found. Put the file in images/ and check the name')
    if C[k] and os.path.splitext(C[k])[1].lower() not in('.jpg','.jpeg','.png','.webp'):stop(f'{k} must be a JPG, PNG or WebP file')
PICS={'%%PHOTO%%':C['photo'],'%%FACE%%':C['photo_small'] or C['photo']}
def pics(h,src):
    for tag,f in PICS.items():h=h.replace(tag,src(f) if f else '')
    return re.sub(r'%%IMG:([^%]+)%%',lambda m:src(m[1]),h)
PHOTO='<picture><source type="image/webp" srcset="%%IMG:images/web/marcus.webp%%"><img src="%%PHOTO%%" alt="Marcus Tay" width="420" height="525" loading="lazy"></picture>' if C['photo']=='images/marcus.jpg' else '<img src="%%PHOTO%%" alt="Marcus Tay" width="420" height="525">' if C['photo'] else ('' if C['live'] else '<div class="slot">Photo of Marcus to be added</div>')
FACE='<div class="face"><picture><source type="image/webp" srcset="%%IMG:images/web/marcus-small.webp%%"><img src="%%FACE%%" alt="Marcus Tay" loading="lazy" width="112" height="112"></picture></div>' if C['photo_small']=='images/marcus-small.jpg' else '<div class="face"><img src="%%FACE%%" alt="Marcus Tay" loading="lazy" width="112" height="112"></div>' if C['photo'] else ''
def rows(ks,pub,h='h3'):
    def one(k):
        im=A[k].get('image');im=picture(im,'132px','',cls=' class="th"') if im and has(im) else ''
        return f'<a class="r{" has" if im else ""}" href="@{k}">{im}<{h}>{E(A[k]["title"])}</{h}><p>{E(A[k]["description"])}</p></a>'
    return '<div class="rows">'+''.join(one(k) for k in ks if k in pub)+'</div>'
def recent(pub):
    """Guides whose words really changed after they went live: the date and note a person wrote in the guide's details, never the build date."""
    ks=sorted([k for k in pub if A[k].get('update_note') and (A[k].get('updated') or '')>(A[k].get('published') or '9')],key=lambda k:A[k]['updated'],reverse=True)[:3]
    return '<section class="recent" id="recent"><h2>Recently updated</h2><ul>'+''.join(f'<li><span>{D(A[k]["updated"])}</span><p><a href="@{k}">{E(A[k]["title"])}</a> {E(A[k]["update_note"])}</p></li>' for k in ks)+'</ul></section>' if ks else ''
def bylines(ks):
    ks=[k for k in ks if has(k)];n=list(dict.fromkeys(PH[k]['by'] for k in ks))
    return f'<p class="cr-line">Photos: {E(", ".join(n))}. <a href="@credits">Credits and licences</a></p>' if n else ''
def after(s,pub):
    """Read next and related guides: the article's own choices first, then the same topic, then the rest."""
    m=A[s];rn=m.get('read_next') or {};pool=[x for x in pub if x!=s]
    pool=[x for x in m['related'] if x in pool]+[x for x in pool if A[x]['topic']==m['topic']]+pool;pool=list(dict.fromkeys(pool))
    n=rn.get('guide');why=rn.get('why','')
    if n not in pool:n=pool[0] if pool else None;why=E(A[n]['description']) if n else ''
    return n,why,[x for x in pool if x!=n][:2]
def bars(tb):
    """Adds a bar under the last S$ figure in each row, drawn from zero."""
    v=[float(x.replace(',','')) for x in re.findall(r'<td>S\$([\d,.]+)</td></tr>',tb)];top=max(v)
    return re.sub(r'<td>S\$([\d,.]+)</td></tr>',lambda m:f'<td>S${m[1]}<i class="bar" style="width:{float(m[1].replace(",",""))/top*100:.0f}%"></i></td></tr>',tb)
KIND={'rule':'Official','mine':'Suggestion','example':'Example','care':'Important'}
def wide(b):
    """Captions, bars and scroll areas for tables; labels for rule, suggestion, example and caution blocks."""
    head=['Table']
    def lab(m):
        if m[1] not in KIND:stop(f'unknown data-k "{m[1]}". Use {", ".join(KIND)}')
        return f'<div class="k {m[1]}"><p class="lab">{m[2]}</p>'
    b=re.sub(r'<div data-k="([^"]*)" data-l="([^"]*)">',lab,b)
    def f(m):
        if m[0].startswith('<h2'):head[0]=re.sub('<[^>]+>','',m[0]);return m[0]
        tb=bars(m[0]) if 'class="bars"' in m[0] else m[0];k=re.search(r' data-k="([^"]*)" data-c="([^"]*)"',tb)
        if k:
            if k[1] not in KIND:stop(f'unknown data-k "{k[1]}" on a table')
            tb=tb.replace(k[0],'',1);c=re.search(r'^<table class="([^"]*)"',tb)
            tb=tb.replace(f'class="{c[1]}"',f'class="{c[1]} {k[1]}"',1) if c else tb.replace('<table',f'<table class="{k[1]}"',1)
            tb=re.sub(r'^(<table[^>]*>)',lambda z:z[1]+f'<caption>{k[2]}</caption>',tb)
        tb=re.sub(r'<th>&nbsp;</th>','<td></td>',tb);h,_,rest=tb.partition('</thead>')
        tb=h.replace('<th>','<th scope="col">')+_+rest.replace('<th>','<th scope="row">')
        n=tb.split('</tr>')[0];n=n.count('<th ')+n.count('<td')
        return f'<div class="scroll" tabindex="0" role="region" aria-label="{E(head[0])}, table">{tb}</div><p class="swipe">Swipe sideways to see every column.</p>' if n>3 else tb
    return re.sub(r'<h2.*?</h2>|<table.*?</table>',f,b,flags=re.S)
LAB={'confirmed':'Checked','market data':'Market figure','estimate':'Estimate or suggestion'}
def checked(a,T):
    src=''.join(f'<li><a href="{E(u)}">{n}</a></li>' for u,n in a['sources'])
    if not src and not a['checks']:return ''
    li=''.join(f'<li><b>{LAB.get(c["result"],E(c["result"]).capitalize())}:</b> {E(c["claim"])}.'+(f' <a href="{E(c["source"])}">Source</a>' if c['source'] else '')+'</li>' for c in a['checks'])
    d='' if a['status']=='draft' or not li else f'<details class="chk"><summary>What was checked in this guide, and where</summary><div><p>Last checked {D(a["reviewed"])}. "Checked" means the point was compared with the page linked beside it. AI tools helped with this.</p><ul>{li}</ul></div></details>'
    return f'<section class="src"><h2>{T["sources"]}</h2>'+(f'<ol>{src}</ol>' if src else '')+f'<p class="note">{T["sources_note"]}</p>{d}</section>'
def talks(s,body):
    """{{talk:...}} in a guide puts one invitation at the point where the answer depends on the reader's own case."""
    return re.sub(r'{{talk:(.*?)}}',lambda m:'' if LIGHT(s) else f'<div class="talk"><p>{m[1]}</p><p>{wa(msgof(s),BUBBLE+E(ctaof(s)),"text","decision point",subject(s))}<a href="@help">What a free consultation covers</a></p></div>',body,flags=re.S)
def article(s,pub,lang='en'):
    a=ALLA[lang][s];T={**json.load(open('i18n/en.json')),**(json.load(open(f'i18n/{lang}.json')) if os.path.exists(f'i18n/{lang}.json') else {})};t=TOP[a['topic']];nx,why,rel=after(s,pub)
    ti=lambda x:E(ALLA[lang].get(x,A[x])['title']);heads=[]
    def hid(m):heads.append((f'{s}-{len(heads)+1}',re.sub('<[^>]+>','',m[1])));return f'<h2 id="{heads[-1][0]}">{m[1]}</h2>'
    body=wide(re.sub(r'<h2>(.*?)</h2>',hid,fill(talks(s,a['body']))));q,w=ASK[a['topic']];q,w=a.get('ask_heading') or q,a.get('ask_prompt') or w
    pubd=f'{T["published"]} {D(a["published"])}' if a['status']=='published' else T['not_published']
    if a['status']=='published' and (a.get('updated') or '')>a['published']:pubd+=f'</span> <span>{T["updated"]} {D(a["updated"])}'
    chk=f'{T["checked"]} {D(a["reviewed"])}' if a['status']!='draft' else '';by=f'{T["by"]} <a href="@about">Marcus Tay</a>' if a['status']!='draft' else T['not_read']
    notes=lambda k,w:f'<p>{w}</p><ul>'+''.join(f'<li>{E(x)}</li>' for x in a[k])+'</ul>' if a.get(k) else '';hold=f'<div class="flag"><p>{T["draft"] if a.get("hold") or not a["checks"] else T["ready"]}</p>'+notes('hold','Before this can be published:')+notes('decide','For Marcus to decide:')+'</div>' if a['status']=='draft' else ''
    scope=f'<p class="scope"><b>{T["scope"]}</b> {E(a["scope"])}</p>' if a.get('scope') else ''
    also=''.join(f'<li><a href="@{x}">{ti(x)}</a><p>{E(A[x]["description"])}</p></li>' for x in rel)
    nxt=f'<section class="nx"><h2>{T["read_next"]}</h2><p class="big"><a href="@{nx}">{ti(nx)}</a></p><p>{why}</p>'+(f'<h3>{T["also"]}</h3><ul>{also}</ul>' if also else '')+'</section>' if nx else ''
    msg=msgof(s) if lang=='en' else say(a.get('question') or TP[a['topic']]['question'])
    if LIGHT(s):
        x=a.get('action') or TP[a['topic']]['browse'];x={} if x['guide']==s else x
        inner=browse(x,s,pub)+(prline(a['title'],'PR line') if TP[a['topic']].get('pr_line') else '')
        whobox=f'<div class="who light">{inner}</div>' if inner else ''
    else:
        help_=f' <a href="@help">How I can help</a>' if TP[a['topic']].get('help_link') else ''
        whobox=f'''<div class="who{" pic" if FACE else ""}">{FACE}<div><h2>{q}</h2><p>{w}</p>{wa(msg,ctaof(s),place="end of guide",subject=subject(s))}<p class="alt">{T["next"]} {T["or_email"]} <a href="@contact">{T["or_email_link"]}</a></p><p class="note">{T["who"]}{help_}</p></div></div>'''
    # "invite" in a guide adds one line under the opening answer and, on wide screens, a small box beside the guide
    inv=f'<p class="inv">{BUBBLE}<span>{E(a["invite"])} {wa(msg,E(a["invite_link"]),"text","opening answer",subject(s))}<small>{EASY}</small></span></p>' if a.get('invite') and C['whatsapp'] else ''
    side=f'<div class="side off"><p>{E(q)}</p>{wa(msg,BUBBLE+E(ctaof(s)),"soft","beside guide",subject(s))}<p class="note">{FREE}</p></div>' if inv else ''
    end=nxt+whobox if LIGHT(s) else ''
    toc="".join(f'<li><a href="#{i}">{h}</a></li>' for i,h in heads)
    return f'''<div class="band page"><div class="in"><div class="crumbs"><a href="@home">{T["home"]}</a> / <a href="@{a["topic"]}">{E(t[0])}</a></div><div class="art"><article><header class="ah"><h1>{E(a["title"])}</h1><p class="short">{fill(a["short"])}</p>{inv}<p class="by"><span>{by}</span> <span>{pubd}</span>{f" <span>{chk}</span>" if chk else ""}</p>{scope}</header>{hold}{f'<details class="toc-m"><summary>{T["on_page"]}</summary><ul>{toc}</ul></details>' if heads else ""}<div class="body">{body}</div>{"" if LIGHT(s) else whobox}{checked(a,T)}{end or nxt}</article>{f'<aside class="toc"><div class="stick"><nav aria-label="{T["on_page"]}"><h2>{T["on_page"]}</h2><ul>{toc}</ul></nav>{side}</div></aside>' if heads else ''}</div></div></div>'''

# ---------- pages ----------
crumb=lambda n:f'<div class="crumbs"><a href="@home">Home</a> / {n}</div>'
def hdb(n):
    """Original line drawing of an HDB estate: a slab block with corridors, a point block with its painted number, trees."""
    o=[];R=lambda x,y,w,h,c,e='':o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" class="{c}"{e}/>')
    # point block
    R(372,18,96,222,'w1');R(372,18,96,7,'g2')
    for i in range(12):
        for j in range(3):R(383+j*28,54+i*14,17,7,'g3' if (i*5+j*7)%11 else 'y')
    R(372,222,96,18,'g3')
    for j in range(5):R(372+j*22.5,222,6,18,'w1')
    o.append(f'<text x="420" y="46" text-anchor="middle" class="num">{n}</text>')
    # slab block with open corridors
    R(20,76,330,164,'w1');R(20,76,330,6,'g2')
    for i in range(8):
        y=88+i*17;R(20,y,330,10,'w2');R(20,y+7,330,3,'g2')
        for j in range(14):
            x=32+j*23;R(x,y+1,5,6,'g3' if (i*3+j*5)%13 else 'y')
            if j%2:R(x+8,y+1,7,4,'g3')
    R(170,66,34,174,'g1');R(178,222,18,18,'g3')
    R(20,224,150,16,'g3');R(204,224,146,16,'g3')
    for j in range(8):R(20+j*20.6,224,5,16,'w1');R(204+j*20.2,224,5,16,'w1')
    # laundry poles
    for x,y,c in((58,117,'gy'),(104,151,'yg'),(236,134,'yy'),(290,168,'gy')):
        o.append(f'<path d="M{x} {y}h34" class="ln"/>')
        for q,z in enumerate(c+'g'):R(x+4+q*10,y,7,8,'y' if z=='y' else 'g2')
    # rain trees
    for x,s in((498,1),(4,.72),(552,.78)):
        o.append(f'<g transform="translate({x} {240-78*s:.1f}) scale({s})"><path d="M35 78V44M35 56L20 38M35 52L52 36" class="tr"/><path d="M-6 38C-4 20 12 8 34 8s42 12 44 30c-10 6-20 2-26 5-8 4-18 4-26 0-8-4-22 0-32-5z" class="g1"/></g>')
    return '<svg class="hdb" viewBox="0 0 620 240" preserveAspectRatio="xMidYMax meet" aria-hidden="true" focusable="false">'+''.join(o)+'</svg>'
def money():
    """Homepage chart. The numbers here are the starting example; site.js redraws them when the salary changes."""
    top=max(max(TOT),S0)*1.04;out=''
    for i,(h,t,l) in enumerate(zip(BUD['households'],TOT,LEFT)):
        inn=min(t,S0)/top;ov=max(0,t-S0)/top
        out+=f'<div class="b" data-i="{i}"><div class="l"><span>{h["bar"]}</span><b>{over(l)}</b></div><div class="t"><i class="c" style="transform:scaleX({inn:.4f})"></i><i class="over" style="transform:translateX({inn*100:.2f}%) scaleX({ov:.4f})"></i><i class="mk" style="transform:translateX({S0/top*100:.2f}%)"></i></div></div>'
    return out
def stages(j,pub):
    """A journey page: each stage has a heading on the left and its guides on the right."""
    out='';cz='singapore-citizenship'
    for q in JO[j]['stages']:
        ks=[g for g in q['guides'] if g in pub];body=rows(ks,pub) if ks else ''
        if q.get('tool')=='checklist':body=body[:-6]+'<a class="r" href="@checklist"><h3>PR document checklist</h3><p>Answer up to seven questions and get a starting list for your situation.</p></a></div>'
        if cz in q['guides'] and cz not in pub:body='''<div class="cz"><p>Adults can generally apply after at least two years as a PR, from age 21. The ICA fee is S$100 when you apply, plus S$70 for the certificate and S$10 for the identity card if you're approved. ICA says it generally takes within 12 months.</p><p>There are other routes for spouses, children, students and aged parents. I haven't written a full citizenship guide yet.</p><p class="note">Source: <a href="https://www.ica.gov.sg/information-and-e-services/citizenship-and-permanent-residence/citizenship/singapore-citizenship-application">ICA</a>, checked 29 Dec 2026.</p></div>'''
        if body:out+=f'<section class="stage"><div><h2>{E(q["name"])}</h2>'+(f'<p>{E(q["text"])}</p>' if q['text'] else '')+f'</div>{body}</section>'
    return out
def askbox(k,place):
    v=JO[k]
    if not SERVICE(k):return f'<div class="who light">{browse(v["browse"],k,list(A))}{prline(v["name"],"PR line") if v.get("pr_line") else ""}</div>'
    if k=='pr':return f'<div class="wbox two-ways"><h2>{E(v["ask_heading"])}</h2><div><h3>Applying for PR</h3><p>Your first application, an application with your family, or your next step after a rejection.</p>{wa(OPTIONS,"Discuss my PR options",place=place,subject=subject(k))}</div><div><h3>Already a PR</h3><p>Whether citizenship suits you, what it means for your family, and what an application needs.</p>{wa(say(M_CIT),"Discuss my citizenship plans","alt",place+" citizenship",subject(k))}</div><p class="note">{EASY}</p></div>'
    return f'<div class="wbox"><div><h2>{E(v["ask_heading"])}</h2><p>{E(v["ask_prompt"])}</p></div>{wa(msgof(k),v["cta"],place=place,subject=subject(k))}</div>'
def tools(pub):
    r=lambda u,h,p:f'<a class="r" href="@{u}"><h3>{h}</h3><p>{p}</p></a>' if u in FIXED or u in pub else ''
    return f'''<div class="band page"><div class="in">{crumb("Tools")}<h1>Tools</h1><p class="short">Use your own numbers and documents. What you enter stays in your browser until you close the tab.</p>
<section class="stage"><div><h2>Work it out</h2><p>These change as you type or choose.</p></div><div class="rows">{r("singapore-monthly-budget","Monthly budget calculator","Start from an example for one person, a couple or a family, then change any line. It takes off income tax for you.")}{r("checklist","PR document checklist","Answer up to seven questions about your pass, job and family, and get a starting list of papers to collect.")}</div></section>
<section class="stage"><div><h2>Look it up</h2><p>Tables you can compare at a glance.</p></div><div class="rows">{r("salary-needed","What is left at each salary","From S$4,000 to S$15,000 a month, for one person, a couple and a family.")}{r("choosing-a-neighbourhood","Rent by town","Median rent for a whole 4-room flat in 13 HDB towns.")}{r("bring-family","Who can join you","Which family members you can bring, on which pass, and the salary you need.")}</div></section></div></div>'''
def pages(pub):
    P={};N=len(pub);feat=sorted([s for s in pub if A[s]['featured']],key=lambda s:A[s]['featured']) or pub[:4]
    lead,second,rest=feat[0],(feat[1] if len(feat)>1 else None),feat[2:4]
    hascalc='singapore-monthly-budget' in pub;two=''
    if second:
        q=re.findall(r'<tr><th>([^<]+)</th><td>[^<]*</td><td>(S\$[\d,]+)</td></tr>',A[second]['body']);q=[x for x in q if x[0] in('Queenstown','Woodlands')]
        nums=pair(('queenstown','woodlands'))+'<p class="note">Median monthly rent for a whole 4-room HDB flat, third quarter of 2026. Market figures. The photos show each town, not a flat at that rent.</p>'+bylines(['queenstown','woodlands']) if len(q)==2 else ''
        two=f'<div class="second"><h3><a href="@{second}">{E(A[second]["title"])}</a></h3><p>{fill(A[second]["short"])}</p>{nums}</div>'
    facts=''.join(f'<tr><th scope="row">\u201c{E(c["claim"])}\u201d</th><td>{E(c["answer"])} <a href="@{c["guide"]}">{E(c["link"])}</a></td></tr>' for c in data('content/common-claims.json') if c['guide'] in pub);nc=sum(len(A[s]['checks']) for s in pub if A[s]['status']!='draft')
    size=lambda v:len({g for q in v['stages'] for g in q['guides'] if g in pub})
    # the three homepage sections are listed in config.json, "home_features". A draft is never featured, not even in the private preview
    WAY=[(k,JO.get(k) or TP[k]) for k in C['home_features']];feats=lambda v:[g for g in v['home'] if g in pub and A[g]['status']!='draft'][:3]
    alls=lambda k,v:f'See all {size(v)} guides<span class="sr">: {E(v["name"])}</span>' if k in JO else f'See all {E(v["name"])}'
    ways=''.join(f'<div class="way way-{k}">{picture(v["image"],"(max-width:820px) 92vw, 350px","") if has(v.get("image","")) else ""}<h2><a class="plate" href="@{k}">{E(v["name"])}</a></h2><p>{E(v["line"])}</p><ul>'+''.join(f'<li{" class=x" if i else ""}><a href="@{g}">{E(A[g]["title"])}</a></li>' for i,g in enumerate(feats(v)))+f'<li class="all"><a href="@{k}">{alls(k,v)}</a></li></ul></div>' for k,v in WAY if feats(v))
    pick=rows(rest,pub)[:-6]+('<a class="r" href="@singapore-monthly-budget"><h3>Monthly budget calculator</h3><p>Put in your own rent, food and school costs and see what is left after tax.</p></a>' if hascalc else '')+'<a class="r" href="@checklist"><h3>PR document checklist</h3><p>Answer up to seven questions and get a starting list for your situation.</p></a></div>'
    count=lambda k:sum(A[s]['topic']==k for s in pub)
    more=''.join(f'<li><a href="@{k}">{E(v["name"])}</a><span>{count(k)} guide{"" if count(k)==1 else "s"}</span></li>' for k,v in TP.items() if count(k))
    P['home']=(f'Living and Working in Singapore for Foreigners | {SITE}','Plan a move to Singapore, settle in, or prepare for PR. Guides and tools on salary, rent, passes, schools and food, linked to the official sources.',f"""<div class="band hero"><div class="in"><div><h1>Know the costs and rules before your next move in Singapore</h1><p class="short">For foreigners who are moving here, living here or thinking about PR. Guides link to the official source. For PR and citizenship, you can talk to me about your own situation.</p><div class="acts"><a class="btn" href="@guides">Explore Singapore guides</a>{wa(OPTIONS,BUBBLE+"Discuss my PR options","soft","homepage top","PR or citizenship")}</div><p class="note under">PR and citizenship: free initial consultation · No obligation</p></div>{hdb(N)}</div></div>
<div class="band ways"><div class="in">{ways}{bylines([v.get("image","") for _,v in WAY])}</div></div>
<div class="band lead"><div class="in"><h2><a href="@{lead}">{E(A[lead]["title"])}</a></h2>
<div class="sums"><div class="ask"><label for="h-sal">Monthly salary (S$)</label><input id="h-sal" type="number" min="0" max="100000" step="500" inputmode="numeric" value="{S0}" autocomplete="off"></div>{money()}<p class="key"><span class="k1">Costs and tax</span><span class="k2">Over budget</span><span class="k3">Your salary</span></p><p class="note">Example budgets on one income, no CPF.{' <a href="@singapore-monthly-budget">Change the rent, food and school costs</a>' if hascalc else ''}</p></div><div class="say"><p class="short">{fill(A[lead]["short"])}</p><p><a href="@{lead}">Read what is left at each salary</a></p></div></div></div>
<div class="band"><div class="in"><h2>Useful at any stage</h2><div class="duo">{two}<div>{pick}<p class="more-l"><a href="@tools">See all the tools</a></p></div></div></div></div>
<div class="band tint mebox"><div class="in me">{PHOTO}<div><h2>Marcus Tay</h2><p class="role">{ROLE}</p><p>Thinking about PR or citizenship, or deciding what to do after a rejection? We start with your situation: your pass, your job, your family and your plans here. If you want professional support after that, I\'ll explain how SRP works.</p><p>I\'m Singaporean, married and a father of four, so I also know this from the side of family life here. <a href="@help">How I can help</a></p><div class="acts">{wa(PLANS,TALK,place="homepage about",subject="open")}</div><p class="note under">{EASY}</p></div></div></div>
<div class="band"><div class="in browse"><div><h2>Browse by topic</h2><p><a href="@guides">See all {N} guides</a></p></div><ul>{more}</ul></div></div>""")
    for k,(n,_,d) in TOP.items():
        if k in JO:
            P[k]=(n,TP[k].get('search_description') or d,f'<div class="band page"><div class="in">{crumb(E(n))}<h1 class="plate big">{E(n)}</h1><p class="short">{d}</p>{f'<p class="inv">{BUBBLE}<span>Not sure where to start? {wa(PLANS,TALK,"text","topic page top",subject(k))}<small>{EASY}</small></span></p>' if SERVICE(k) else ""}{stages(k,pub)}{askbox(k,"topic page")}{bylines([A[g].get("image","") for q in JO[k]["stages"] for g in q["guides"] if g in pub])}</div></div>');continue
        j=TP[k]['journey'];extra='''<h2 class="sp">How stalls get in</h2><p>Each one needs a unit number, a dish, a price and opening days that I could trace to the stall itself, a recent review or a listing. Every entry shows its sources, how sure I am and the date it was checked. Where sources disagree, the guide says so or leaves the stall out.</p><p>Nobody pays to be included. If a guide doesn't say I visited, take it that the details come from published sources.</p>''' if k=='food' else ''
        tool='<section><h2>Budget calculator</h2><p>Put in your own salary and costs.</p><p><a href="@singapore-monthly-budget">Open the calculator</a></p></section>' if TP[k].get('tool')=='budget' and hascalc else ''
        if k=='food' and 'choosing-a-neighbourhood' in pub:tool='<section><h2>Choosing where to live?</h2><p>Compare rents in 13 HDB towns.</p><p><a href="@choosing-a-neighbourhood">Explore neighbourhoods</a></p></section>'
        if SERVICE(k):side_=f'<section><h2>{ASK[k][0]}</h2><p>{ASK[k][1]}</p>{wa(msgof(k),ctaof(k),"go","topic page",subject(k))}</section>'
        else:side_=(f'<section>{browse(TP[k]["browse"],k,pub)}</section>' if not tool or k!='food' else '')+(f'<section>{prline(n,"PR line")}</section>' if TP[k].get('pr_line') else '')
        ks=[s for s in pub if A[s]['topic']==k]
        P[k]=(n,TP[k].get('search_description') or d,f'<div class="band page"><div class="in"><div class="crumbs"><a href="@home">Home</a> / <a href="@{j}">{E(JO[j]["name"])}</a> / {E(n)}</div><div class="art"><div><h1 class="plate big">{E(n)}</h1><p class="short">{d}</p>{rows(ks,pub,'h2') if ks else "<p>Guides on this topic are being checked and will be added soon.</p>"}{extra}{bylines([A[s].get("image","") for s in ks])}</div><aside>{tool}{side_}</aside></div></div></div>')
    for k,v in JO.items():
        if k in TOP:continue
        tl=''.join(f'<li><a href="@{x}">{E(TP[x]["name"])}</a><span>{E(TP[x]["description"])}</span></li>' for x in v['topics'])
        P[k]=(v['name'],v['search_description'],f'<div class="band page"><div class="in">{crumb(E(v["name"]))}<h1 class="plate big">{E(v["name"])}</h1><p class="short">{E(v["short"])}</p>{stages(k,pub)}<section class="stage"><div><h2>Look by topic</h2></div><ul class="tl2">{tl}</ul></section>{askbox(k,"journey page")}{bylines([A[g].get("image","") for q in v["stages"] for g in q["guides"] if g in pub])}</div></div>')
    for s in pub:P[s]=(A[s]['title'],A[s]['description'],article(s,pub))
    item=lambda s:f'<a class="r" data-t="{A[s]["topic"]}" data-w="{E((A[s]["title"]+" "+A[s]["description"]+" "+A[s]["keywords"]).lower())}" href="@{s}"><h2>{E(A[s]["title"])}</h2><p>{E(A[s]["description"])}</p><p class="meta"><span>{E(TOP[A[s]["topic"]][0])}</span>'+(f'<span>Checked {D(A[s]["reviewed"])}</span>' if A[s]['status']!='draft' else '<span>Draft</span>')+'</p></a>'
    P['guides']=('All guides',f'Every guide on {SITE}, by topic: working in Singapore, living costs, housing, food, family, schools and PR.',f'<div class="band page"><div class="in">{crumb("All guides")}<h1>All guides</h1><p class="short">Choose a topic, or type a word such as rent, helper or appeal.</p><div class="fbar"><div class="opts" id="g-top"><label><input type="radio" name="gt" id="gt-all" value="" checked><span>All</span></label>'+''.join(f'<label><input type="radio" name="gt" id="gt-{k}" value="{k}"><span>{E(x[0])}</span></label>' for k,x in TOP.items())+'</div><div class="fld"><label for="g-q">Find a word</label><input id="g-q" type="search" autocomplete="off"></div></div><p id="g-n" class="note" role="status"></p>'+recent(pub)+'<div class="rows wide" id="g-list">'+''.join(map(item,pub))+'</div></div></div>')
    P['checklist']=('PR document checklist','Answer a few questions and get a starting list of documents for a Singapore PR application.',f'<div class="band page"><div class="in"><div class="crumbs"><a href="@home">Home</a> / <a href="@pr">{E(TOP["pr"][0])}</a> / PR document checklist</div><h1>PR document checklist</h1><p class="short">Answer up to seven questions about your pass, job and family. You\'ll get a starting list of documents, and the questions worth settling before you apply.</p><div class="two tl"><form id="f"><noscript><p class="flag">This checklist needs JavaScript. You can read the <a href="@singapore-pr-application">PR document guide</a> instead.</p></noscript></form><div class="res" id="res" aria-live="polite"></div></div></div></div>')
    P['tools']=('Tools','Free Singapore tools for foreigners: a monthly budget calculator, a PR document checklist, and tables of salaries and rents by town.',tools(pub))
    P['credits']=('Photo credits','Who took the photos on '+SITE+', where they came from and the licence each one is shared under.','%%CREDITS%%')
    P['about']=('About Marcus Tay, Associate Director at SRP',f'Marcus Tay is an Associate Director with Singapore Residency Partners. What he can talk through on PR and citizenship, and how {SITE} checks its guides.',f'''<div class="band page"><div class="in">{crumb("About Marcus")}<div class="me">{PHOTO}<div><h1>Marcus Tay</h1><p class="role">{ROLE}</p><p class="short">I speak with foreigners in Singapore about PR and citizenship, and what it takes to prepare an application that shows their life here clearly.</p>{wa(PLANS,TALK,place="about page",subject="open")}<p class="note under">{EASY}</p><p class="gap">You might be on your first application, bringing your family into it, or looking at a rejection letter. I start with your situation: your pass and job, who is with you here, what you have applied for before, and what you want the next few years to look like. The documents come after that.</p>
<h2 class="sp">What we can talk through</h2><ul><li>Whether PR suits your plans, and what it would change</li><li>Applying now or preparing further</li><li>Applying on your own or with your spouse and children</li><li>What to review after one rejection, or several</li><li>Moving from PR to citizenship</li></ul><p>We can speak in English or Chinese. I also speak Cantonese.</p>
<h2 class="sp">A Singaporean, a husband and a father of four</h2><p>Schools, housing, CPF and National Service are part of family life here. They're also what many families need to settle before they apply for PR. I can explain the official rules, and talk about them as a parent who lives here.</p>
<h2 class="sp">My work with SRP</h2><p>Singapore Residency Partners Pte. Ltd. (SRP) is an immigration consultancy that prepares PR and citizenship applications. I'm your first contact. I learn about your case, explain the process, scope and fee, and coordinate your start with SRP's application team. <a href="@help">What a free consultation covers</a>, or <a href="{E('https://singaporeresidency.com/')}">see SRP's website</a>.</p><p>I'm self-employed, and I may earn a commission if you become an SRP client through me. The guides on this site are free to read either way.</p>
<h2 class="sp">Before SRP</h2><p>I've worked in airport ground operations, delivered food and parcels, and run daily operations and customer service for a small online business. I joined SRP in 2026.</p>
<h2 class="sp">About {SITE}</h2><p>This is my own website. Many HDB towns have a road called Central, such as Toa Payoh Central or Ang Mo Kio Central. I borrowed the idea: one place in the middle with the things you need.</p>
<h2 class="sp">How the guides are checked</h2><p>Rules and fees come from official pages, with AI tools helping to find and compare them. Every guide links to its sources and ends with a list of what was checked. If you spot a mistake, tell me and I'll fix it.</p><p>A label tells you what kind of information you're reading:</p><div class="k rule"><p class="lab">Official rule</p><p>Set by an agency such as MOM, ICA or HDB, and linked under Sources.</p></div><div class="k mine"><p class="lab">My suggestion</p><p>A practical way to go about it. It isn't an official requirement.</p></div><div class="k example"><p class="lab">Example</p><p>Made-up people, sample budgets or market figures. Your numbers will differ.</p></div><div class="k care"><p class="lab">Important</p><p>A limit, deadline or exception that could cost you if you miss it.</p></div>
<h2 class="sp">Advice you may have read, checked</h2><p>{nc} points are recorded across the {N} guides. Three that are often repeated:</p><table class="plain"><tbody>{facts}</tbody></table>
<h2 class="sp">Good to know</h2><p>This isn't a government or SRP website, and it's general information rather than legal, tax or financial advice. ICA decides every application, and you can apply with or without a consultant.</p></div></div></div></div>''')
    ways4=[('First applications',"ICA publishes the document list. The harder questions are whether to apply now, who to include and how to present a career across several companies or countries.",'Discuss my first PR application',M_FIRST),
     ('Previous rejections',"We discuss your previous application, your current circumstances and any developments since your last submission to identify what may deserve further attention. You don't need to have found a change first.",'Discuss my previous application',M_REJ),
     ('Family applications',"We look at who to include, what each person needs, National Service if you have a son, and what CPF would mean for your household budget.","Discuss my family's application",M_FAM),
     ('Citizenship enquiries',"We talk through the decision first: your current citizenship, your ties at home and your children. Then we look at what an application needs.",'Discuss my citizenship plans',M_CIT)]
    who4=''.join(f'<div><h3>{h}</h3><p>{t}</p><p class="go-l">{wa(say(q),l,"text","service page situations","PR or citizenship")}</p></div>' for h,t,l,q in ways4)
    fold=lambda q,a:f'<details><summary>{q}</summary><div>{a}</div></details>'
    faq=''.join(fold(q,a) for q,a in [
     ('What should I confirm before I sign with a consultancy?','<p>Ask for the scope, the total fee including GST, who is covered and any refund terms in writing. Check too whether an appeal or a new application is included.</p>'),
     ('Do I need a consultant to apply?','<p>It\'s your choice. You can apply directly with ICA. Professional help is most useful when your history needs explaining, several family members are applying, you have been rejected before, or you want everything checked before you submit.</p>'),
     ('Should I apply now or prepare further?',"<p>It depends on what your supporting documents demonstrate today and what is about to change. A new job, a promotion, a pass renewal or a child close to 21 can each affect the timing.</p>"),
     ('Should I apply alone or with my family?','<p>ICA allows either. We go through what each choice means for passes, fees, CPF and National Service, so you can decide together.</p>'),
     ("I've been rejected more than once. Is it still worth talking?","<p>Yes. ICA sets no limit on how many times you can apply, and says to apply again when there is a substantial change. We can discuss your earlier applications, your circumstances now and what has changed since the last one.</p>"),
     ('Can I still appeal?',"<p>ICA accepts an appeal within 12 months of the date on your rejection letter, and only if you have no other application pending. After that, the route is a new application. <a href=\"@pr-rejected\">How the two compare</a>.</p>"),
     ('Can you tell me my chances?',"<p>Nobody outside ICA can give you a reliable percentage, so I won't. We can look at how clearly your application would present the factors ICA says it considers.</p>"),
     ('What should I have ready for the first conversation?',"<p>Nothing. A rough idea of your pass, how long you've worked here and who might apply is enough. Please don't send your NRIC, FIN, passport or other documents at this stage.</p>")])
    P['help']=('Singapore PR and Citizenship Guidance','Personalised guidance on Singapore PR and citizenship with Marcus Tay: first applications, rejections and families, and how SRP can support you.',f"""<div class="band page"><div class="in">{crumb("How I can help")}<div class="art"><div class="body svcp"><h1>Personalised Singapore PR and citizenship guidance</h1><p class="short">Two people on the same pass can need very different applications. Tell me about your job, your family and any earlier application. We'll work out what matters in your case and what to prepare.</p><div class="byl">{FACE}<p><b>Marcus Tay</b><span>{ROLE}</span></p></div><div class="acts">{wa(PLANS,BUBBLE+TALK,place="service page top",subject="open")}</div><p class="note under">{EASY}</p>
<h2>Who I help</h2><p>Employment Pass and S Pass holders, their families, and PRs thinking about citizenship.</p><div class="paths four">{who4}</div>
<h2>What you'll gain from your free consultation</h2><p>By the end of it, you should have a clearer idea of where you stand and what to do next. We can discuss:</p><ul class="tick done"><li>Your current circumstances: your pass, job, family and plans here</li><li>Whether to apply now or prepare further</li><li>Applying on your own or with your family</li><li>Areas of your application that may need more preparation</li><li>How professional application support works</li></ul>
<h2>Why speak with Marcus?</h2><div class="why">{PHOTO}<ul><li><b>A local, family view.</b> I'm Singaporean, married and a father of four, so I understand that this is a decision for the whole household.</li><li><b>Your wider plans.</b> We talk about your career, your family and where you see yourselves in the long term, not only the form.</li><li><b>Professional support when you want it.</b> I'm an Associate Director with SRP, so its application team is there if you decide to go ahead.</li></ul></div>
<h2>How it works</h2><ol class="line"><li><b>Send a short message.</b> We'll agree on a time to talk, in English or Chinese. I also speak Cantonese.</li><li><b>We talk.</b> The initial consultation is free, and there's no obligation to continue.</li><li class="big"><b>You decide.</b> Take the time you need. If you'd like professional support after that, we'll go through what it involves.</li></ol>
<h2>My role and SRP's role</h2><p>I'm your first contact. If you engage SRP, its application team prepares the application with you, and your agreement and payment are with SRP. You check every detail and submit with your own Singpass. Never share the password with anyone, including me.</p><h2>Fees</h2><p>The initial consultation is free. Professional support after that is a paid service, and the fee depends on your circumstances and the scope. I'll explain the scope, the fee and the terms before you engage SRP.</p><p>ICA's own fee is separate: S$100 for each person who applies, not refundable.</p><p>I'm self-employed and work with SRP as an Associate Director. <a href="@about">More about me and SRP</a>.</p>
<h2>Frequently asked questions</h2><div class="faq">{faq}</div>
<h2>Good to know</h2><p>The decision is always ICA's. No consultant can guarantee an approval, speed up ICA or find out why you were rejected. ICA doesn't endorse any consultancy, SRP included, and <a href="https://www.ica.gov.sg/about-ica/news-and-publications/public-advisories/application-for-long-term-immigration-facilities-through-commercial-entities-or-consultants">advises caution</a> if you use one. You can also <a href="https://www.ica.gov.sg/reside/PR/apply">apply directly with ICA</a>.</p>
<div class="wbox"><div><h2>Tell me where things stand</h2><p>{EASY}</p><p class="note">Prefer email? <a href="@contact">Send an enquiry</a>.</p></div>{wa(PLANS,TALK,place="help page end",subject="open")}</div></div><aside class="mecard"><div class="stick">{PHOTO}<p><b>Marcus Tay</b></p><p>{ROLE}</p><p>English, Chinese and Cantonese</p><p><a href="@about">About Marcus</a></p><div class="side off">{wa(PLANS,TALK,"soft","service page side","open")}</div></div></aside></div></div></div>""")
    P['help']=(P['help'][0],P['help'][1],wide(P['help'][2]))
    opt=lambda l:''.join(f'<option>{E(x)}</option>' for x in l);api=bool(C['form_endpoint'])
    P['contact']=('Contact Marcus Tay','Talk to Marcus Tay about Singapore PR or citizenship. Arrange a free consultation on WhatsApp, or send an email enquiry.',f'''<div class="band page"><div class="in">{crumb("Contact")}<h1>Talk to me about PR or citizenship</h1><p class="short">A first application, a rejection, your family or your next step after PR. Tell me which one, and we'll arrange a time to go through it.</p>{f'<div class="wbox{" face-in" if FACE else ""}">{FACE}<div><h2>WhatsApp is the quickest way</h2><p>{EASY}</p><p class="note">You can change the message before you send it.</p></div>{wa(PLANS,TALK,place="contact page",subject="open")}</div>' if C["whatsapp"] else ""}
<div class="art"><form id="enq" novalidate><h2>{"Prefer email?" if C["whatsapp"] else "Send an enquiry"}</h2><p>{"Fill this in and I'll reply using the contact method you choose." if api else f'This form prepares an email to <a data-ev="email_click" href="mailto:{C["email"]}">{C["email"]}</a>. <b>You need to press Send in your own email app.</b>'}</p>
<div class="fld"><label for="e-name">Name</label><input id="e-name" autocomplete="name" maxlength="80" required aria-describedby="x-name"><p class="er" id="x-name" hidden></p></div>
<div class="fld"><label for="e-method">How should I reply?</label><select id="e-method">{opt(["Email","WhatsApp","Phone call"])}</select></div>
<div class="fld"><label for="e-detail" id="l-detail">Email address</label><input id="e-detail" type="email" autocomplete="email" inputmode="email" maxlength="120" required aria-describedby="x-detail"><p class="er" id="x-detail" hidden></p></div>
<div class="fld"><label for="e-topic">What is it about?</label><select id="e-topic" required aria-describedby="x-topic"><option value="">Choose a topic</option>{opt(["PR application","PR rejected before","Applying with family","Citizenship","Arrange a free consultation","A correction to a guide","Something else"])}</select><p class="er" id="x-topic" hidden></p></div>
<div class="fld"><label for="e-message">Message (optional)</label><textarea id="e-message" rows="5" maxlength="1000"></textarea><p class="note">Please don't include your NRIC, FIN or passport number, or any documents.</p></div>
<div class="hp" aria-hidden="true"><label for="e-site">Leave this empty</label><input id="e-site" tabindex="-1" autocomplete="off"></div>
<label class="ck"><input type="checkbox" id="e-consent" required aria-describedby="x-consent"><span>I agree that Marcus Tay may contact me about this enquiry using the details above. See the <a href="@privacy">privacy notice</a>.</span></label><p class="er" id="x-consent" hidden></p>
<noscript><p class="flag">This form needs JavaScript. You can email <a href="mailto:{C["email"]}">{C["email"]}</a> instead.</p></noscript><button class="btn alt" id="e-go">{"Send enquiry" if api else "Prepare email"}</button><p id="enq-out" class="out" tabindex="-1" role="status" hidden></p><div id="enq-copy" hidden><p>Nothing opened? Copy your enquiry and email it to <b>{C["email"]}</b>.</p><textarea id="enq-text" rows="7" readonly aria-label="Your enquiry"></textarea><button class="btn alt" type="button" id="enq-cp">Copy enquiry</button></div></form>
<aside><section><h2>What happens next</h2><p>I'll read your message and reply, and we can agree on a time to talk. <a href="@help">How the consultation works</a></p></section><section><h2>Keep your documents for now</h2><p>Please leave out your NRIC, FIN or passport number, payslips and letters. We don't need them to start.</p></section><section><h2>Everyday questions</h2><p>For rent, jobs, schools and food, the <a href="@guides">guides</a> have the answers.</p></section></aside></div></div></div>''')
    flow="When you send the form, your name, contact details, topic and message go to the form service this site uses, and then to me." if api else "The form doesn't send or save anything by itself. It puts your answers into an email on your own device. I only receive them if you press Send in your email app."
    meas="This site uses Plausible, a visitor statistics service, to see which pages are useful. Plausible counts the pages you open, the site or link you came from, how far you scroll and how long you stay, your browser and type of device, and your country, region and city. It uses your IP address and browser details to do this, but says it doesn't store them as they are. It keeps the statistics in the EU and doesn't use cookies.</p><p>I also count when someone taps a WhatsApp button, opens the page about my help, uses the salary box or calculator for the first time, finishes the PR checklist, or prepares an enquiry email. With each one I record the page, the button or tool, whether the button is on a PR page or a general one, the first page and the last guide opened in that tab and, for an email, the topic chosen from the list. To do that, your browser remembers those two pages until you close the tab. A tap doesn't tell me whether you sent anything.</p><p>None of this includes your name, contact details, messages, salary, budget or checklist answers." if STATS else "This site doesn't currently use analytics or count visits."
    P['privacy']=('Privacy notice',f'What {SITE} does with your information when you read a guide, use a tool, send an enquiry or message Marcus on WhatsApp.',f'''<div class="band page"><div class="in prose">{crumb("Privacy notice")}<h1>Privacy notice</h1>{"" if C["privacy_reviewed"] else DRAFT("Draft. Marcus to read before the site goes live.")}<h2>WhatsApp</h2><p>If you message me on WhatsApp, I receive your number, your profile name and what you write. WhatsApp's own privacy policy also applies.</p><h2>Contact form</h2><p>{flow}</p><h2>Budget and checklist tools</h2><p>Your answers stay in your browser until you close the tab. They aren't sent to me unless you choose to send a message.</p><h2>How I use your details</h2><p>I use them to reply to your enquiry. I won't pass them to SRP or anyone else for another service unless you agree first.</p>{"<p>My email address is a Singapore Residency Partners account. Emails you send me are stored on the company's system, and the company may be able to read them.</p>" if C["email"].endswith("@singaporeresidency.com") else ""}<h2>Measurement</h2><p>{meas}</p><h2>Outside services</h2><p>Netlify hosts this site and receives your IP address when you open a page.{' So does Plausible, for the statistics described above.' if STATS else ''} Fonts come from this site, not from Google.</p><h2>Your choices</h2><p>You can ask to see, correct or delete what I hold about you, or tell me to stop contacting you. Email {C["email"]}.</p></div></div>''')
    return P
top=lambda k:'food' if k=='food' or k in A and A[k]['topic']=='food' else TP[A[k]['topic']]['journey'] if k in A else 'tools' if k=='checklist' else TP[k]['journey'] if k in TOP else k
def credits():
    li=''.join(f'<li>{picture(k,"132px","",cls=chr(32)+"class=th")}<div><b>{E(PH[k]["alt"])}</b><span>By {E(PH[k]["by"])}, {D(PH[k]["taken"])}. <a href="{E(PH[k]["source"])}">Original on Wikimedia Commons<span class="sr">: photo by {E(PH[k]["by"])}, {E(k.replace("-"," "))}</span></a>. Licence: <a href="{E(PH[k]["licence_url"])}">{PH[k]["licence"]}</a>.</span></div></li>' for k in PH if k in USED and has(k) and PH[k]['licence']!='Own photo')
    return f'<div class="band page"><div class="in prose">{crumb("Photo credits")}<h1>Photo credits</h1><p class="short">These photographers share their work for others to use. None of them is connected with this site or endorses it.</p><p>I cropped and resized the photos and changed nothing else. My versions of the CC BY-SA photos are shared under the same licence as the original. The portraits of me are mine, and so are the drawings and charts.</p><ul class="crs">{li}</ul></div></div>'
def shell(k,main,msg=PLANS):
    mob='' if k=='contact' or not SERVICE(k) else f'<div class="mob float off">{wa(msg,ctaof(k)+f"<small>{'No obligation' if TALK in ctaof(k) else FREE}</small>",place="phone button",subject=subject(k))}</div><noscript><style>.mob.off,.side.off{{visibility:visible;transform:none}}</style></noscript>'
    cur=top(k)
    nav=''.join(f'<a href="@{x}"{" class=svc" if x=="help" else ""}{" aria-current=page" if x==cur else ""} data-nav="{x}">{E(l)}</a>' for x,l in NAV)+'<div class="more">'+''.join(f'<a href="@{x}">{E(l)}</a>' for x,l in MORE)+'</div>'
    logo=f'<a class="logo" href="@home"><b class="plate">{E(SITE)}</b><small>{E(C["byline"])}</small></a>'
    dr='' if C['live'] else '<div class="draft">Private preview. Not live yet.</div>'
    return f'''<a class="skip" href="#main">Skip to content</a>{dr}<header class="site"><div class="in"><div class="top">{logo}<nav class="sec" aria-label="Secondary"><a href="@guides"{" aria-current=page" if cur=="guides" else ""} data-nav="guides">All guides</a></nav>{SEARCH("s-top")}<a class="mb" href="#site-links">Menu</a></div><nav class="main" id="menu" aria-label="Main">{nav}</nav></div></header><main id="main" tabindex="-1">{main}</main><footer class="band" id="site-links"><div class="in"><div>{logo}<p>Run by Marcus Tay, self-employed Associate Director with Singapore Residency Partners Pte. Ltd., an immigration consultancy.</p></div><nav aria-label="Topics"><h2>Topics</h2>{"".join(f'<a href="@{x}">{E(v["name"])}</a>' for x,v in TP.items())}</nav><nav aria-label="Site"><h2>This site</h2>{"".join(f'<a href="@{x}">{E(l)}</a>' for x,l in NAV if x not in TOP)}<a href="@guides">All guides</a><a href="@about">About Marcus</a><a href="@contact">Contact</a><a href="@privacy">Privacy</a><a href="@credits">Photo credits</a></nav></div></footer>{mob}'''
FONTS=('fira-sans-400','fira-sans-600','gelasio')
PRE=lambda up:''.join(f'<link rel="preload" href="{up}assets/{n}.woff2" as="font" type="font/woff2" crossorigin>' for n in('fira-sans-600','gelasio','fira-sans-400'))
css=open('site.css').read();js=open('site.js').read()
def site(pub,U):
    idx=[dict(t=A[s]['title'],d=A[s]['description'],k=A[s]['keywords'],u=U(s)) for s in pub]+[dict(t='PR document checklist',d='Starting list of documents for a PR application',k='pr papers list',u=U('checklist'))]
    return 'window.SITE='+json.dumps(dict(name=SITE,wa=C['whatsapp'],form=C['form_endpoint'],email=C['email'],budget=BUD,index=idx,**({'stats':{'host':HOST,'src':C['plausible_script']}} if STATS else {})),ensure_ascii=False).replace('<','\\u003c')+';'
# the last real change: publishing, a fact check or new content. Never earlier than the publish date
changed=lambda a:max(a.get('published') or '',a['reviewed'],a.get('updated') or '')
def link(h,L,allow):
    # links to an article that isn't in this build become plain text
    h=re.sub(r'<a (?:class="[^"]*" )?href="@([a-z0-9-]+)">(.*?)</a>',lambda m:m[0] if m[1] in allow else m[2],h,flags=re.S)
    def f(m):
        if m[1] not in allow:stop(f'link to unknown page: {m[1]}')
        return f'href="{L(m[1])}"'
    h=re.sub(r'action="@guides"',lambda m:f'action="{L("guides")}"',h)
    return re.sub(r'href="@([a-z0-9-]+)"',f,h)

# ---------- website files ----------
ok=('published',) if C['live'] else('reviewed','published')
pub=[s for s in A if A[s]['status'] in ok];allow=set(pub)|FIXED
shutil.rmtree('dist',ignore_errors=True);os.makedirs('dist/assets')
SJ=js.replace('/*ROUTER*/','');DJ=site(pub,path)
for n in FONTS:shutil.copy(f'fonts/{n}.woff2','dist/assets/')
for n,x in(('site.css',css),('site.js',SJ),('data.js',DJ)):open('dist/assets/'+n,'w',encoding='utf-8').write(x)
VER=hashlib.sha256((css+SJ+DJ).encode()).hexdigest()[:8]  # changes when the files change, so browsers never use an old copy
END=lambda up:f'<script src="{up}assets/data.js?v={VER}" defer></script><script src="{up}assets/site.js?v={VER}" data-root="{up}" defer></script></body></html>'
open('dist/assets/icon.svg','w').write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="5" fill="#0a5250"/><path d="M7 8h18v5h-6.2v12h-5.6V13H7z" fill="#fff"/></svg>')
if os.path.exists('og.png'):shutil.copy('og.png','dist/assets/og.png')
for f in set(PICS.values())-{''}:shutil.copy(f,'dist/assets/'+os.path.basename(f))
B=C['base_url'].rstrip('/')+'/';locs=[]
def write(k,lang,t,d,main):
    pth=path(k,lang);up='../'*pth.count('/')
    def asset(f):
        n=os.path.basename(f)
        if not os.path.exists('dist/assets/'+n):shutil.copy(f,'dist/assets/'+n)
        return f'{up}assets/{n}'
    L=lambda x:(up+path(x,lang if x in ALLA[lang] and lang!='en' and ALLA[lang][x]['status'] in ok else 'en')) or './'
    a=ALLA[lang].get(k);ttl=t if k=='home' or len(t)+len(SITE)>60 else f'{t} | {SITE}';ld=[]
    if a:
        o={'@context':'https://schema.org','@type':'Article','headline':t,'description':d,'inLanguage':lang,'author':{'@type':'Person','name':'Marcus Tay','url':B+'about/'},'mainEntityOfPage':B+pth}
        if a['status']=='published':o.update(datePublished=a['published'],dateModified=changed(a))
        o['image']=B+'assets/og.png';ld=[o]
    me={'@type':'Person','name':'Marcus Tay','url':B+'about/',**({'image':B+'assets/'+os.path.basename(C['photo'])} if C['photo'] else {})}
    if k=='home':ld=[{'@context':'https://schema.org','@type':'WebSite','name':SITE,'url':B,'description':d,'inLanguage':lang,'publisher':me}]
    elif k=='about':ld=[{'@context':'https://schema.org','@type':'ProfilePage','mainEntity':{**me,'jobTitle':'Associate Director (self-employed)','knowsLanguage':['en','zh','yue']}}]
    trail=[('Home','')]+([(TOP[a['topic']][0],path(a['topic']))] if a else [(TOP['pr'][0],path('pr'))] if k=='checklist' and 'pr' in TOP else [])+([(JO[TP[k]['journey']]['name'],path(TP[k]['journey']))] if k in TOP and TP[k]['journey']!=k else [])+[(t,pth)]
    if k!='home':ld.append({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i+1,'name':n,'item':B+u} for i,(n,u) in enumerate(trail)]})
    vers=[l for l in LANGS if k in ALLA[l] and ALLA[l][k]['status'] in ok] if a else []
    alt=''.join(f'<link rel="alternate" hreflang="{l}" href="{B+path(k,l)}">' for l in vers) if len(vers)>1 else ''
    head=f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="utf-8"><title>{E(ttl)}</title><meta name="description" content="{E(d)}"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="{up}assets/icon.svg"><link rel="canonical" href="{B+pth}">{alt}{f'<meta name="google-site-verification" content="{E(C["search_console"])}">' if C["search_console"] else ""}{"" if C["live"] else "<meta name=robots content=noindex>"}<meta property="og:type" content="{"article" if a else "website"}"><meta property="og:site_name" content="{C["site_name"]}"><meta property="og:title" content="{E(t)}"><meta property="og:description" content="{E(d)}"><meta property="og:url" content="{B+pth}"><meta property="og:image" content="{B}assets/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{E(SITE)}"><meta name="twitter:card" content="summary_large_image">{PRE(up)}<link rel="stylesheet" href="{up}assets/site.css?v={VER}">'+''.join('<script type="application/ld+json">'+json.dumps(x,ensure_ascii=False).replace('<','\\u003c')+'</script>' for x in ld)
    os.makedirs('dist/'+pth,exist_ok=True)
    open('dist/'+pth+'index.html','w',encoding='utf-8').write(head+'</head><body>'+pics(link(shell(k,main,msgof(k)),L,allow),asset)+END(up));locs.append((pth,a))
USED.clear();PG=pages(pub);PG['credits']=(*PG['credits'][:2],credits())
for k,(t,d,m) in PG.items():write(k,'en',t,d,m)
for l in LANGS:
    if l!='en':
        for s,a in ALLA[l].items():
            if a['status'] in ok and s in pub:write(s,l,a['title'],a['description'],article(s,pub,l))
R=lambda x:'/'+path(x)
nf='<div class="band page"><div class="in"><h1>Page not found</h1><p class="short">The address may be mistyped, or the page has moved. The full list of guides is one tap away.</p><a class="btn" href="@guides">See all guides</a></div></div>'
open('dist/404.html','w').write(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Page not found | {C["site_name"]}</title><meta name=robots content=noindex><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/assets/site.css?v={VER}"></head><body>'+link(shell('404',nf),R,allow)+END('/'))
open('dist/sitemap.xml','w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'<url><loc>{B+p}</loc>'+(f'<lastmod>{changed(a)}</lastmod>' if a else '')+'</url>\n' for p,a in locs)+'</urlset>\n')
open('dist/robots.txt','w').write(f'User-agent: *\nAllow: /\n'+(f'Sitemap: {B}sitemap.xml\n' if C['live'] else '# Staging. Every page and header says noindex, which only works if crawlers can read it.\n'))
if C['live'] and C['netlify_host']:open('dist/_redirects','w').write(''.join(f'{s}://{C["netlify_host"]}/* {C["base_url"]}/:splat 301!\n' for s in('https','http')))
org=lambda u:'/'.join(u.split('/')[:3]);PS=' '+C['plausible_script'] if STATS else '';PC=' https://plausible.io/api/event' if STATS else ''
open('dist/_headers','w').write(f'''/*
  Content-Security-Policy: default-src 'self'; script-src 'self'{PS}; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; media-src 'self'; connect-src 'self'{PC}{" "+org(C["form_endpoint"]) if C["form_endpoint"] else ""}; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
{"" if C["live"] else "  X-Robots-Tag: noindex" + chr(10)}'''+''.join(f'/assets/{n}\n  Cache-Control: public, max-age=31536000, immutable\n' for n in('site.css','site.js','data.js',*(x+'.woff2' for x in FONTS),*sorted(f for f in os.listdir('dist/assets') if f.endswith(('.webp','.jpg','.mp4','.vtt')) and f!='og.png'))))
# ---------- verification record, made from the articles so it can't fall out of step ----------
v='# Verification record\n\nMade by `build.py` from the `checks` in each article. "Confirmed" means the claim was compared with the text of the page listed on the date shown. Where a note says "search copy", the page would not load fully, so its text was read through a search engine. Open those pages yourself before publishing. "Market data" and "estimate" are not official figures.\n'
for s,m in A.items():
    v+=f'\n## {m["title"]}\n\nStatus: {m["status"]}. Checked: {m.get("reviewed") or "not yet"} by {m.get("reviewed_by") or "nobody"}. Published: {m.get("published") or "not yet"}.\n\n'
    if m['checks']:v+='| Claim | Result | Source | Note |\n|---|---|---|---|\n'+''.join(f'| {c["claim"]} | {c["result"]} | {c["source"] or "-"} | {c.get("note") or "-"} |\n' for c in m['checks'])
open('VERIFICATION.md','w').write(v)
# ---------- single-file private preview ----------
SITEUSED=set(USED);PREV=True;allp=list(A);PP=pages(allp);PP['credits']=(*PP['credits'][:2],credits());al=set(allp)|FIXED;H=lambda x:'#'+x
views=''.join(f'<section data-view="{k}" data-top="{top(k)}" data-msg="{E(msgof(k))}" data-cta="{E(ctaof(k))}"{" data-light" if LIGHT(k) else ""}{"" if k=="home" else " hidden"}>{m}</section>' for k,(t,d,m) in PP.items())
RT="""const route=f=>{const id=location.hash.slice(1)||'home';if(id==='main')return;const V=[...document.querySelectorAll('[data-view]')],h=V.some(x=>x.dataset.view===id)?null:document.getElementById(id),v=V.find(x=>x.dataset.view===id)||h?.closest('[data-view]')||V[0];const mo=document.querySelector('.mob');mo.hidden=v.dataset.view==='contact'||'light' in v.dataset;if(CFG.wa){const a=mo.querySelector('a');a.href=wa(v.dataset.msg);a.firstChild.textContent=v.dataset.cta}V.forEach(x=>x.hidden=x!==v);window.dispatchEvent(new Event('viewchange'));document.querySelectorAll('[data-nav]').forEach(a=>a.dataset.nav===v.dataset.top?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));if(h)h.scrollIntoView();else if(f!==true)scrollTo(0,0)};addEventListener('hashchange',route);route(true);"""
desc='Private preview of an information website for foreigners living and working in Singapore. Visitors search and filter guides on work passes, living costs, food, renting, schools and permanent residence, edit a monthly budget, answer questions for a PR document checklist, and message the author about PR on WhatsApp or by email. Green and white pages led by text. Also: expat guide, information hub, personal website.'
PCSS=re.sub(r'url\(([\w-]+)\.woff2\)',lambda m:'url(data:font/woff2;base64,'+base64.b64encode(open(f'fonts/{m[1]}.woff2','rb').read()).decode()+')',css)
embed=lambda f:f'data:{mimetypes.guess_type(f)[0]};base64,'+base64.b64encode(open(f,'rb').read()).decode()
open('preview.html','w',encoding='utf-8').write(f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Private preview: {C["site_name"]}</title><meta name="robots" content="noindex,nofollow"><meta name="claude:search" content="{desc}"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{PCSS}</style></head><body>'+pics(link(shell('home',views),H,al),embed)+'<script>'+site(allp,H)+'</script><script>'+js.replace('/*ROUTER*/',RT)+'</script></body></html>')
n=lambda x:sum(m['status']==x for m in A.values())
print(f'{len(locs)} website pages ({"LIVE" if C["live"] else "staging, hidden from search"}). Articles: {n("published")} published, {n("reviewed")} reviewed, {n("draft")} draft.')
