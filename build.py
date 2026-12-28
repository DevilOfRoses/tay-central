"""Website builder.

  python3 build.py                 build dist/ (the website) and preview.html (private preview)
  python3 build.py check           check every article's details and list what is missing
  python3 build.py publish SLUG    mark one checked article as published, dated today
  python3 build.py publish all     the same for every checked article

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
DEF=dict(site_name='',byline='',base_url='https://example.com',live=False,whatsapp='',email='',form_endpoint='',plausible_domain='',photo='',photo_small='',privacy_reviewed=False,languages=['en'])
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
BUD=data('budget.json');TP=data('content/topics.json')
oops=['config.json: '+x for x in settings()]+['budget.json: '+x for x in budget_ok(BUD)]+[f'content/topics.json: "{k}" needs "{f}"' for k,v in TP.items() for f in('name','nav','folder','description','ask_heading','ask_prompt') if not v.get(f)]
if oops:stop('\n  '+'\n  '.join(oops))
SITE=C['site_name']
D=lambda s:f"{int(s[8:])} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(s[5:7])-1]} {s[:4]}"
TOP={k:(v['name'],v['folder'],v['description']) for k,v in TP.items()}
ASK={k:(v['ask_heading'],v['ask_prompt']) for k,v in TP.items()}
NAV=[('guides','All Guides')]+[(k,v['nav']) for k,v in TP.items()]+[('about','About Marcus'),('contact','Contact')]
FIXED={'home','guides','about','contact','privacy','checklist'}|set(TOP)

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
    if st=='published':
        if not isdate(m.get('published')) or m['published']>TODAY:p.append('"published" needs a real date. Use the publish command')
        if not m.get('approved_by'):p.append('"approved_by" is missing. Use the publish command')
    elif m.get('published'):p.append('it has a published date but is not marked published')
    return p
LANGS=C.get('languages',['en']);ALLA={l:read(l) for l in LANGS};A=ALLA['en']
bad=[f'{m["file"]}: {x}' for l in LANGS for s,m in ALLA[l].items() for x in problems(s,m,A)]
cmd=sys.argv[1] if len(sys.argv)>1 else 'build'
if cmd=='check':
    for s,m in A.items():print(f'{m["status"]:10}{s}')
    print('\n'.join(bad) or 'No problems found.');sys.exit(bool(bad))
if bad:stop('\n  '+'\n  '.join(bad))
if cmd=='publish':
    if len(sys.argv)<3:stop('use: python3 build.py publish SLUG   or: python3 build.py publish all')
    who='Marcus Tay';pick=[s for s in A if A[s]['status']=='reviewed'] if sys.argv[2]=='all' else [sys.argv[2]]
    for s in pick:
        if s not in A:stop(f'no article called {s}')
        if A[s]['status']!='reviewed':stop(f'{s} is "{A[s]["status"]}". Only a reviewed article can be published')
        t=open(A[s]['file'],encoding='utf-8').read();i=t.index('<!--')+4;j=t.index('-->');m=json.loads(t[i:j]);m.update(status='published',published=TODAY,approved_by=who)
        p=problems(s,{**A[s],**m},A)
        if p:stop('; '.join(p))
        open(A[s]['file'],'w',encoding='utf-8').write(t[:i]+'\n'+json.dumps(m,indent=1,ensure_ascii=False)+'\n'+t[j:]);print(f'{s}: published, dated {TODAY}')
    print('Now run: python3 build.py');sys.exit()
if C['live']:
    todo=[w for ok,w in[('example.com' not in C['base_url'],'set base_url to your domain'),(C['privacy_reviewed'],'read the privacy notice yourself, then set privacy_reviewed to true'),(any(m['status']=='published' for m in A.values()),'publish at least one article')] if not ok]
    if todo:stop('not ready to go live. '+'; '.join(todo))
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
    return '<table><thead><tr><th>Each month</th>'+''.join(f'<th>{h["column"]}</th>' for h in H)+'</tr></thead><tbody>'+r+f'<tr><th>Income tax to set aside</th>'+f'<td>{M(TX)}</td>'*3+'</tr><tr><th>Total</th>'+''.join(f'<td><b>{M(x)}</b></td>' for x in TOT)+f'</tr><tr><th>From {M(S0)}</th>'+''.join(f'<td><b>{over(x)}</b></td>' for x in LEFT)+'</tr></tbody></table>'
def even(i,share=0):
    lo,hi=0,1e6;c=sum(BUD['households'][i]['amounts'])
    for _ in range(60):
        m=(lo+hi)/2;lo,hi=(lo,m) if m*(1-share)-tax(m)>=c else (m,hi)
    return 'S$'+f'{-int(-hi//50)*50:,}'
def spare(i,s,less=0):return s-sum(BUD['households'][i]['amounts'])-tax(s)+less
def stable():
    H=BUD['households'];return '<table><thead><tr><th>Salary a month</th>'+''.join(f'<th>{h["column"]}</th>' for h in H)+'</tr></thead><tbody>'+''.join(f'<tr><th>{M(s)}</th>'+''.join(f'<td class="{"neg" if spare(i,s)<0 else "pos"}">{over(spare(i,s))}</td>' for i in range(len(H)))+'</tr>' for s in(4000,5000,6000,7000,8000,10000,12000,15000))+'</tbody></table>'
def famtable():
    h=BUD['households'][2];return '<table><thead><tr><th>Each month</th><th>Example</th></tr></thead><tbody>'+''.join(f'<tr><th>{l}</th><td>{M(a)}</td></tr>' for l,a in zip(BUD['lines'],h['amounts']))+f'<tr><th>Income tax to set aside</th><td>{M(tax(6000))}</td></tr><tr><th>Total</th><td><b>{M(sum(h["amounts"])+tax(6000))}</b></td></tr><tr><th>From S$6,000</th><td><b>{over(spare(2,6000))}</b></td></tr></tbody></table>'
def fill(t):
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
    if k in A:return f'{pre}guides/{k}/'
    return {'guides':'guides/','about':'about/','contact':'contact/','privacy':'privacy/','checklist':'pr-document-checklist/'}[k]
def wa(msg,label='Ask Marcus on WhatsApp',cls='go'):
    if not C['whatsapp']:return f'<a class="btn {cls}" href="@contact">Ask Marcus a Question</a>'
    return f'<a class="btn {cls}" data-ev="whatsapp_click" href="https://wa.me/{C["whatsapp"]}?text={quote(msg)}" target="_blank" rel="noopener">{label}<span class="sr"> (opens WhatsApp)</span></a>'
HELLO=f'Hi Marcus, I found {SITE} and have a question.'
PLANS=f"Hi Marcus, I found {SITE} and I'd like to discuss my plans in Singapore."
SEARCH=lambda i:f'<form class="search" role="search"><label for="{i}">Search the guides</label><input id="{i}" type="search" placeholder="Search guides: rent, school, PR" autocomplete="off"><div class="hits" hidden></div><span class="sr" role="status"></span></form>'
for k in('photo','photo_small'):
    if C[k] and not os.path.isfile(C[k]):stop(f'{k} "{C[k]}" was not found. Put the file in images/ and check the name')
    if C[k] and os.path.splitext(C[k])[1].lower() not in('.jpg','.jpeg','.png','.webp'):stop(f'{k} must be a JPG, PNG or WebP file')
PICS={'%%PHOTO%%':C['photo'],'%%FACE%%':C['photo_small'] or C['photo']}
def pics(h,src):
    for tag,f in PICS.items():h=h.replace(tag,src(f) if f else '')
    return h
PHOTO='<img src="%%PHOTO%%" alt="Marcus Tay" width="420" height="525">' if C['photo'] else ('' if C['live'] else '<div class="slot">Photo of Marcus to be added</div>')
FACE='<div class="face"><img src="%%FACE%%" alt="Marcus Tay" loading="lazy" width="96" height="96"></div>' if C['photo'] else ''
def rows(ks,pub,h='h3'):return '<div class="rows">'+''.join(f'<a class="r" href="@{k}"><{h}>{E(A[k]["title"])}</{h}><p>{E(A[k]["description"])}</p></a>' for k in ks if k in pub)+'</div>'
def after(s,pub):
    """Read next and related guides: the article's own choices first, then the same topic, then the rest."""
    m=A[s];rn=m.get('read_next') or {};pool=[x for x in pub if x!=s]
    pool=[x for x in m['related'] if x in pool]+[x for x in pool if A[x]['topic']==m['topic']]+pool;pool=list(dict.fromkeys(pool))
    n=rn.get('guide');why=rn.get('why','')
    if n not in pool:n=pool[0] if pool else None;why=E(A[n]['description']) if n else ''
    return n,why,[x for x in pool if x!=n][:2]
def bars(tb):
    """Adds a bar under the last S$ figure in each row, drawn from zero."""
    v=[int(x.replace(',','')) for x in re.findall(r'<td>S\$([\d,]+)</td></tr>',tb)];top=max(v)
    return re.sub(r'<td>S\$([\d,]+)</td></tr>',lambda m:f'<td>S${m[1]}<i class="bar" style="width:{int(m[1].replace(",",""))/top*100:.0f}%"></i></td></tr>',tb)
def wide(b):
    head=['Table']
    def f(m):
        if m[0].startswith('<h2'):head[0]=re.sub('<[^>]+>','',m[0]);return m[0]
        tb=bars(m[0]) if 'class="bars"' in m[0] else m[0]
        return f'<div class="scroll" tabindex="0" role="region" aria-label="{E(head[0])}, table">{tb}</div>' if tb.split('</tr>')[0].count('<th')>3 else tb
    return re.sub(r'<h2.*?</h2>|<table.*?</table>',f,b,flags=re.S)
LAB={'confirmed':'Checked','market data':'Market figure','estimate':'Estimate or suggestion'}
def checked(a):
    if a['status']=='draft' or not a['checks']:return ''
    li=''.join(f'<li><b>{LAB[c["result"]]}:</b> {E(c["claim"])}.'+(f' <a href="{E(c["source"])}">Source</a>' if c['source'] else '')+'</li>' for c in a['checks'])
    return f'<details class="chk"><summary>What was checked in this guide, and where</summary><p>Last checked {D(a["reviewed"])}. "Checked" means the point was compared with the page linked beside it. AI tools helped with this. Rules change, so open the page before you act.</p><ul>{li}</ul></details>'
def article(s,pub,lang='en'):
    a=ALLA[lang][s];T={**json.load(open('i18n/en.json')),**(json.load(open(f'i18n/{lang}.json')) if os.path.exists(f'i18n/{lang}.json') else {})};t=TOP[a['topic']];nx,why,rel=after(s,pub)
    ti=lambda x:E(ALLA[lang].get(x,A[x])['title']);heads=[]
    def hid(m):heads.append((f'{s}-{len(heads)+1}',re.sub('<[^>]+>','',m[1])));return f'<h2 id="{heads[-1][0]}">{m[1]}</h2>'
    body=wide(re.sub(r'<h2>(.*?)</h2>',hid,fill(a['body'])));q,w=ASK[a['topic']]
    pubd=f'{T["published"]} {D(a["published"])}' if a['status']=='published' else T['not_published']
    chk=f' · {T["checked"]} {D(a["reviewed"])}' if a['status']!='draft' else ''
    also=f'<p>{T["also"]} '+' and '.join(f'<a href="@{x}">{ti(x)}</a>' for x in rel)+'</p>' if rel else ''
    nxt=f'<div class="nx"><h2>{T["read_next"]}</h2><p><a class="big" href="@{nx}">{ti(nx)}</a><br>{why}</p>{also}</div>' if nx else ''
    msg=(a.get('whatsapp') or '').replace('{site}',SITE) or f'Hi Marcus, I found {SITE}. I read "{a["title"]}" and have a question.'
    src=''.join(f'<li><a href="{E(u)}">{n}</a></li>' for u,n in a['sources'])
    return f'''<div class="band"><div class="in"><div class="crumbs"><a href="@home">{T["home"]}</a> / <a href="@{a["topic"]}">{E(t[0])}</a> / {E(a["title"])}</div><div class="art"><article><h1>{E(a["title"])}</h1><div class="by">{T["by"]} <a href="@about">Marcus Tay</a> · {pubd}{chk}</div>{f'<p class="flag">{T["draft"]}</p>' if a["status"]=="draft" else ""}<p class="short">{fill(a["short"])}</p>{body}{checked(a)}{nxt}
<div class="who{" pic" if FACE else ""}">{FACE}<div><h2>{q}</h2><p>{T["who"]} {w}</p>{wa(msg,T["cta"])}<p class="alt">{T["or_email"]} <a href="@contact">{T["or_email_link"]}</a></p></div></div></article><aside>{f'<section class="toc"><h2>{T["on_page"]}</h2><ul>'+"".join(f'<li><a href="#{i}">{h}</a></li>' for i,h in heads)+'</ul></section>' if heads else ''}{f'<section><h2>{T["sources"]}</h2><ul>{src}</ul><p class="note">{T["sources_note"]}</p></section>' if src else ''}</aside></div></div></div>'''

# ---------- pages ----------
crumb=lambda n:f'<div class="crumbs"><a href="@home">Home</a> / {n}</div>'
def pages(pub):
    P={};mx=max(max(TOT),S0)
    bars=''.join(f'<div class="b"><div class="l"><span>{h["bar"]}</span><b>{over(l)}</b></div><div class="t"><i{" class=over" if l<0 else ""} style="width:{min(100,t/S0*100):.1f}%"></i></div></div>' for h,t,l in zip(BUD['households'],TOT,LEFT))
    feat=sorted([s for s in pub if A[s]['featured']],key=lambda s:A[s]['featured'])[:5] or pub[:5]
    topics=''.join(f'<div><h3><a class="plate" href="@{k}">{E(t[0])}</a></h3><ul>'+''.join(f'<li><a href="@{s}">{E(A[s]["title"])}</a></li>' for s in pub if A[s]['topic']==k)+'</ul></div>' for k,t in TOP.items() if any(A[s]['topic']==k for s in pub))
    calc=f'<div><h3><a href="@singapore-monthly-budget">Monthly budget calculator</a></h3><p>See what your salary leaves after rent, food, school and tax. Start from an example for one person, a couple or a family, then change any line.</p></div>' if 'singapore-monthly-budget' in pub else ''
    facts=''.join(f'<div><h3>\u201c{E(c["claim"])}\u201d</h3><p>{E(c["answer"])}</p><p><a href="@{c["guide"]}">{E(c["link"])}</a></p></div>' for c in data('content/common-claims.json') if c['guide'] in pub);nc=sum(len(A[s]['checks']) for s in pub)
    P['home']=(f'Living and Working in Singapore for Foreigners | {SITE}','Practical guidance for foreign professionals and families: what life in Singapore costs, where to live, work passes, schools and PR. Free to read.',f'''<div class="band hero"><div class="in"><div><h1>Practical guidance for foreign professionals and families building a life in Singapore</h1><p>Straight answers on what life costs, where to live, work passes, schools and PR. Free to read, with no sign-up.</p><div class="acts"><a class="btn light" href="@guides">Explore Singapore Guides</a>{wa(PLANS,"Discuss Your Plans With Marcus","line")}</div>{SEARCH("s-hero")}</div>
<div class="sums"><h2>How far does {M(S0)} a month go?</h2>{bars}<p>Example budgets on one income, including estimated tax. No CPF.{' <a href="@singapore-monthly-budget">Change the numbers</a>' if calc else ''}</p></div></div></div>
<div class="band"><div class="in two"><div><h2>Start with these questions</h2>{rows(feat,pub)}<p class="more"><a href="@guides">See all guides</a></p></div><div><h2>Two tools you can use now</h2><div class="tools">{calc}<div><h3><a href="@checklist">PR document checklist</a></h3><p>Answer a few questions and get a starting list of papers for your situation, plus what to check with ICA. It doesn't predict your result.</p></div></div><p class="note">Your answers stay in your browser.</p></div></div></div>
<div class="band tint"><div class="in me">{PHOTO}<div><h2>Hi, I'm Marcus</h2><p>I'm Marcus Tay, a husband and father. I'm self-employed, and I started this site to help foreigners with everyday questions about living in Singapore.</p><p>I also work with Singapore Residency Partners (SRP), a private immigration consultancy. This is my own website, not SRP's and not a government one. <a href="@about">More about me</a></p><div class="acts">{wa(PLANS,"Discuss Your Plans With Marcus")}<a class="btn alt" href="@contact">Email Instead</a></div></div></div></div>
<div class="band"><div class="in"><h2>Checked, not copied</h2><p class="short">A lot of advice online is repeated from site to site. Every guide here shows what was checked, where and when.</p><div class="facts">{facts}</div><p class="note">{nc} points are recorded across {len(pub)} guides, each marked as checked, a market figure or an estimate. Open "What was checked" at the end of any guide. <a href="@about">How the guides are checked</a></p></div></div>
<div class="band tint"><div class="in"><h2>Browse by topic</h2><div class="topics">{topics}</div></div></div>''')
    for k,(n,_,d) in TOP.items():
        extra='''<h2 class="sp">Becoming a citizen</h2><p>Adults can generally apply after at least two years as a PR, from age 21. The ICA fee is S$100 when you apply, plus S$70 for the certificate and S$10 for the identity card if you're approved. ICA says it generally takes within 12 months.</p><p>There are other routes for spouses, children, students and aged parents. A full citizenship guide isn't written yet.</p><p class="note">Source: <a href="https://www.ica.gov.sg/information-and-e-services/citizenship-and-permanent-residence/citizenship/singapore-citizenship-application">ICA</a>, checked 26 Dec 2026.</p>''' if k=='pr' else ''
        tool='<section><h2>PR document checklist</h2><p>Answer a few questions and get a list to work from.</p><p><a href="@checklist">Open the checklist</a></p></section>' if TP[k].get('tool')=='checklist' else ('<section><h2>Budget calculator</h2><p>Put in your own salary and costs.</p><p><a href="@singapore-monthly-budget">Open the calculator</a></p></section>' if TP[k].get('tool')=='budget' and calc else '')
        ks=[s for s in pub if A[s]['topic']==k]
        P[k]=(n,TP[k].get('search_description') or d,f'<div class="band"><div class="in">{crumb(E(n))}<div class="art"><div><h1 class="plate big">{E(n)}</h1><p class="short">{d}</p>{rows(ks,pub,'h2') if ks else "<p>Guides on this topic are being checked and will be added soon.</p>"}{extra}</div><aside>{tool}<section><h2>Have a question?</h2><p>Tell me your situation and what you\'re trying to decide.</p>{wa(f"Hi Marcus, I found {SITE} and have a question about {n.lower() if k!="pr" else "PR or citizenship"}.")}</section></aside></div></div></div>')
    for s in pub:P[s]=(A[s]['title'],A[s]['description'],article(s,pub))
    item=lambda s:f'<a class="r" data-t="{A[s]["topic"]}" data-w="{E((A[s]["title"]+" "+A[s]["description"]+" "+A[s]["keywords"]).lower())}" href="@{s}"><h2>{E(A[s]["title"])}</h2><p>{E(A[s]["description"])}</p><p class="meta">{E(TOP[A[s]["topic"]][0])}'+(f' · Facts checked {D(A[s]["reviewed"])}' if A[s]['status']!='draft' else ' · Draft')+'</p></a>'
    P['guides']=('All guides','All the guides on working, living, family life and PR in Singapore.',f'<div class="band"><div class="in">{crumb("All guides")}<h1>All guides</h1><p class="short">Free to read. Filter by topic or type a word.</p><div class="fbar"><div class="opts" id="g-top"><label><input type="radio" name="gt" id="gt-all" value="" checked><span>All</span></label>'+''.join(f'<label><input type="radio" name="gt" id="gt-{k}" value="{k}"><span>{E(x[0])}</span></label>' for k,x in TOP.items())+'</div><div class="fld"><label for="g-q">Filter by word</label><input id="g-q" type="search" autocomplete="off"></div></div><p id="g-n" class="note" role="status"></p><div class="rows" id="g-list">'+''.join(map(item,pub))+'</div></div></div>')
    P['checklist']=('PR document checklist','Answer a few questions and get a starting list of documents for a Singapore PR application.',f'<div class="band"><div class="in"><div class="crumbs"><a href="@home">Home</a> / <a href="@pr">PR &amp; Citizenship</a> / PR document checklist</div><h1>PR document checklist</h1><p class="short">Tell me about your situation to see a starting list. It shows what to collect and check. It can\'t tell you if you qualify or how ICA will decide.</p><div class="two"><form id="f"><noscript><p class="flag">This checklist needs JavaScript. You can read the <a href="@singapore-pr-application">PR document guide</a> instead.</p></noscript></form><div class="res" id="res" aria-live="polite"></div></div></div></div>')
    P['about']=('About Marcus',f'Who runs {SITE}, how I earn from it, and how guides are checked.',f'''<div class="band"><div class="in">{crumb("About Marcus")}<div class="me">{PHOTO}<div><h1>Hi, I'm Marcus</h1><p class="short">I'm a husband and father living in Singapore. I help foreigners make sense of living, working and staying here.</p><p>I haven't had one straight career. I've worked in airport ground operations, delivered food and parcels, and run daily operations and customer service for a small online business. In 2026 I joined an immigration consultancy, where I now speak with foreigners about their plans here.</p><p>{SITE} is my own website. I put the answers here so you can read them first, without having to speak to anyone.</p><p>Many HDB towns have a road called Central, such as Toa Payoh Central or Ang Mo Kio Central. This site borrows the idea: one place in the middle with the things you need.</p>
<h2 class="sp">What you can ask me</h2><ul><li>Whether your salary is likely to cover life here</li><li>What to sort out before your family joins you</li><li>What changes if you become a PR, and what to check after a rejection</li></ul><p>You can message me in English or Chinese. I also speak Cantonese.</p>
<h2 class="sp">How I earn</h2><p>The guides are free. I'm also a self-employed Associate Director with Singapore Residency Partners Pte. Ltd. (SRP), a private immigration consultancy. If you become an SRP client through me, I may earn a commission.</p><p>If I can introduce you to someone else who can help, I'll ask before I share your details and tell you if I'd be paid.</p>
<h2 class="sp">How I check the guides</h2><p>I use official pages for rules and fees, with AI tools helping to find and compare them. Every guide links to its sources and ends with a list of what was checked. If you spot a mistake, tell me and I'll fix it. Rents and example budgets aren't official, so they're labelled.</p>
<h2 class="sp">Good to know</h2><p>This isn't a government or SRP website, and it's general information rather than legal, tax or financial advice. You can apply for PR without a consultant. ICA doesn't endorse any consultancy, including SRP, and <a href="https://www.ica.gov.sg/about-ica/news-and-publications/public-advisories/application-for-long-term-immigration-facilities-through-commercial-entities-or-consultants">advises caution</a> if you use one. Nobody can promise you an approval, and I won't.</p>{wa(PLANS,"Discuss Your Plans With Marcus")}</div></div></div></div>''')
    opt=lambda l:''.join(f'<option>{E(x)}</option>' for x in l);api=bool(C['form_endpoint'])
    P['contact']=('Contact Marcus','Message Marcus Tay on WhatsApp or send an email enquiry.',f'''<div class="band"><div class="in">{crumb("Contact")}<h1>Discuss your plans</h1><p class="short">Tell me what you're trying to decide. It doesn't have to be about PR.</p>{f'<div class="wbox"><div><h2>WhatsApp is the quickest way</h2><p>Your message opens in WhatsApp first, so you can change it before you send.</p></div>{wa(PLANS)}</div>' if C["whatsapp"] else ""}
<div class="art"><form id="enq" novalidate><h2>{"Prefer email?" if C["whatsapp"] else "Send an enquiry"}</h2><p>{"Fill this in and I'll reply using the contact method you choose." if api else f'This form prepares an email to <a data-ev="email_click" href="mailto:{C["email"]}">{C["email"]}</a>. <b>You need to press Send in your own email app.</b>'}</p>
<div class="fld"><label for="e-name">Name</label><input id="e-name" autocomplete="name" maxlength="80" required aria-describedby="x-name"><p class="er" id="x-name" hidden></p></div>
<div class="fld"><label for="e-method">How should I reply?</label><select id="e-method">{opt(["Email","WhatsApp","Phone call"])}</select></div>
<div class="fld"><label for="e-detail" id="l-detail">Email address</label><input id="e-detail" type="email" autocomplete="email" inputmode="email" maxlength="120" required aria-describedby="x-detail"><p class="er" id="x-detail" hidden></p></div>
<div class="fld"><label for="e-topic">What is it about?</label><select id="e-topic" required aria-describedby="x-topic"><option value="">Choose a topic</option>{opt(["Request an appointment"]+[v.get("enquiry_topic") or v["name"] for v in TP.values()]+["PR rejected before","Citizenship","Something else"])}</select><p class="er" id="x-topic" hidden></p></div>
<div class="fld"><label for="e-message">Message (optional)</label><textarea id="e-message" rows="5" maxlength="1000"></textarea><p class="note">Please don't include your NRIC, FIN or passport number, or any documents.</p></div>
<div class="hp" aria-hidden="true"><label for="e-site">Leave this empty</label><input id="e-site" tabindex="-1" autocomplete="off"></div>
<label class="ck"><input type="checkbox" id="e-consent" required aria-describedby="x-consent"><span>I agree that Marcus Tay may contact me about this enquiry using the details above. See the <a href="@privacy">privacy notice</a>.</span></label><p class="er" id="x-consent" hidden></p>
<noscript><p class="flag">This form needs JavaScript. You can email <a href="mailto:{C["email"]}">{C["email"]}</a> instead.</p></noscript><button class="btn alt" id="e-go">{"Send Enquiry" if api else "Prepare Email"}</button><p id="enq-out" class="out" tabindex="-1" role="status" hidden></p><div id="enq-copy" hidden><p>Nothing opened? Copy your enquiry and email it to <b>{C["email"]}</b>.</p><textarea id="enq-text" rows="7" readonly aria-label="Your enquiry"></textarea><button class="btn alt" type="button" id="enq-cp">Copy Enquiry</button></div></form>
<aside><section><h2>What happens next</h2><p>I'll read your message and reply. You can stop at any time.</p></section><section><h2>Please don't send</h2><p>NRIC, FIN or passport numbers, payslips or other documents in your first message.</p></section></aside></div></div></div>''')
    flow="When you send the form, your name, contact details, topic and message go to the form service this site uses, and then to me." if api else "The form doesn't send or save anything by itself. It puts your answers into an email on your own device. I only receive them if you press Send in your email app."
    meas="This site uses Plausible to count page visits, WhatsApp clicks and enquiries." if C['plausible_domain'] else "This site doesn't currently use analytics or count visits."
    P['privacy']=('Privacy notice','What this website does with your information.',f'''<div class="band"><div class="in">{crumb("Privacy notice")}<h1>Privacy notice</h1>{"" if C["privacy_reviewed"] else DRAFT("Draft. Marcus to read before the site goes live.")}<h2>WhatsApp</h2><p>If you message me on WhatsApp, I receive your number, your profile name and what you write. WhatsApp's own privacy policy also applies.</p><h2>Contact form</h2><p>{flow}</p><h2>Budget and checklist tools</h2><p>Your answers stay in your browser until you close the tab. They aren't sent to me unless you choose to send a message.</p><h2>How I use your details</h2><p>I use them to reply to your enquiry. I won't pass them to SRP or anyone else for another service unless you agree first.</p>{"<p>My email address is a Singapore Residency Partners account. Emails you send me are stored on the company's system, and the company may be able to read them.</p>" if C["email"].endswith("@singaporeresidency.com") else ""}<h2>Measurement</h2><p>{meas}</p><h2>Outside services</h2><p>Fonts are loaded from Google Fonts, which receives your IP address when you open a page.</p><h2>Your choices</h2><p>You can ask to see, correct or delete what I hold about you, or tell me to stop contacting you. Email {C["email"]}.</p></div></div>''')
    return P
def shell(k,main,msg=HELLO):
    mob='' if k=='contact' else f'<div class="mob">{wa(msg)}</div>'
    cur=A[k]['topic'] if k in A else('pr' if k=='checklist' else k)
    nav=''.join(f'<a href="@{x}"{" aria-current=page" if x==cur else ""} data-nav="{x}">{E(l)}</a>' for x,l in NAV)
    logo=f'<a class="logo" href="@home"><b class="plate">{E(SITE)}</b><small>{E(C["byline"])}</small></a>'
    dr='' if C['live'] else '<div class="draft">Private preview. Not live yet.</div>'
    return f'''<a class="skip" href="#main">Skip to content</a>{dr}<header><div class="in"><div class="top">{logo}<button class="mb" type="button" aria-expanded="false" aria-controls="menu">Menu</button>{SEARCH("s-top")}</div><nav class="main" id="menu" aria-label="Main">{nav}</nav></div></header><main id="main" tabindex="-1">{main}</main><footer class="band"><div class="in two"><div>{logo}<br>{"".join(f'<a href="@{x}">{E(l)}</a>' for x,l in NAV)}<a href="@privacy">Privacy</a></div><p>Owned and run by Marcus Tay, who is also a self-employed Associate Director with Singapore Residency Partners Pte. Ltd. Not a government website, and not affiliated with or endorsed by ICA, MOM or any government agency. General information only. ICA decides all PR and citizenship applications.</p></div></footer>{mob}'''
msgof=lambda k:((A[k].get('whatsapp') or '').replace('{site}',SITE) or HELLO) if k in A else HELLO
FONT='<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" data-font media="print" href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;600;700&display=swap">'
css=open('site.css').read();js=open('site.js').read()
def site(pub,U):
    idx=[dict(t=A[s]['title'],d=A[s]['description'],k=A[s]['keywords'],u=U(s)) for s in pub]+[dict(t='PR document checklist',d='Starting list of documents for a PR application',k='pr papers list',u=U('checklist'))]
    return 'window.SITE='+json.dumps(dict(name=SITE,wa=C['whatsapp'],form=C['form_endpoint'],email=C['email'],budget=BUD,index=idx),ensure_ascii=False).replace('<','\\u003c')+';'
def link(h,L,allow):
    # links to an article that isn't in this build become plain text
    h=re.sub(r'<a (?:class="[^"]*" )?href="@([a-z0-9-]+)">(.*?)</a>',lambda m:m[0] if m[1] in allow else m[2],h,flags=re.S)
    def f(m):
        if m[1] not in allow:stop(f'link to unknown page: {m[1]}')
        return f'href="{L(m[1])}"'
    return re.sub(r'href="@([a-z0-9-]+)"',f,h)

# ---------- website files ----------
ok=('published',) if C['live'] else('reviewed','published')
pub=[s for s in A if A[s]['status'] in ok];allow=set(pub)|FIXED
shutil.rmtree('dist',ignore_errors=True);os.makedirs('dist/assets')
SJ=js.replace('/*ROUTER*/','');DJ=site(pub,path)
for n,x in(('site.css',css),('site.js',SJ),('data.js',DJ)):open('dist/assets/'+n,'w',encoding='utf-8').write(x)
VER=hashlib.sha256((css+SJ+DJ).encode()).hexdigest()[:8]  # changes when the files change, so browsers never use an old copy
END=lambda up:f'<script src="{up}assets/data.js?v={VER}" defer></script><script src="{up}assets/site.js?v={VER}" data-root="{up}" defer></script></body></html>'
open('dist/assets/icon.svg','w').write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="5" fill="#0a5250"/><path d="M7 8h18v5h-6.2v12h-5.6V13H7z" fill="#fff"/></svg>')
if os.path.exists('og.png'):shutil.copy('og.png','dist/assets/og.png')
for f in set(PICS.values())-{''}:shutil.copy(f,'dist/assets/'+os.path.basename(f))
B=C['base_url'].rstrip('/')+'/';locs=[]
def write(k,lang,t,d,main):
    pth=path(k,lang);up='../'*pth.count('/')
    L=lambda x:(up+path(x,lang if x in ALLA[lang] and lang!='en' and ALLA[lang][x]['status'] in ok else 'en')) or './'
    a=ALLA[lang].get(k);ttl=t if k=='home' or len(t)+len(SITE)>60 else f'{t} | {SITE}';ld=[]
    if a:
        o={'@context':'https://schema.org','@type':'Article','headline':t,'description':d,'inLanguage':lang,'author':{'@type':'Person','name':'Marcus Tay','url':B+'about/'},'mainEntityOfPage':B+pth}
        if a['status']=='published':o.update(datePublished=a['published'],dateModified=max(a['published'],a['reviewed']))
        ld=[o]
    me={'@type':'Person','name':'Marcus Tay','url':B+'about/',**({'image':B+'assets/'+os.path.basename(C['photo'])} if C['photo'] else {})}
    if k=='home':ld=[{'@context':'https://schema.org','@type':'WebSite','name':SITE,'url':B,'description':d,'inLanguage':lang,'publisher':me}]
    elif k=='about':ld=[{'@context':'https://schema.org','@type':'ProfilePage','mainEntity':{**me,'jobTitle':'Associate Director (self-employed)','knowsLanguage':['en','zh','yue']}}]
    trail=[('Home','')]+([(TOP[a['topic']][0],path(a['topic']))] if a else [(TOP['pr'][0],path('pr'))] if k=='checklist' and 'pr' in TOP else [])+[(t,pth)]
    if k!='home':ld.append({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i+1,'name':n,'item':B+u} for i,(n,u) in enumerate(trail)]})
    vers=[l for l in LANGS if k in ALLA[l] and ALLA[l][k]['status'] in ok] if a else []
    alt=''.join(f'<link rel="alternate" hreflang="{l}" href="{B+path(k,l)}">' for l in vers) if len(vers)>1 else ''
    head=f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="utf-8"><title>{E(ttl)}</title><meta name="description" content="{E(d)}"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="{up}assets/icon.svg"><link rel="canonical" href="{B+pth}">{alt}{"" if C["live"] else "<meta name=robots content=noindex>"}<meta property="og:type" content="{"article" if a else "website"}"><meta property="og:site_name" content="{C["site_name"]}"><meta property="og:title" content="{E(t)}"><meta property="og:description" content="{E(d)}"><meta property="og:url" content="{B+pth}"><meta property="og:image" content="{B}assets/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{E(SITE)}"><meta name="twitter:card" content="summary_large_image">{FONT}<link rel="stylesheet" href="{up}assets/site.css?v={VER}">'+''.join('<script type="application/ld+json">'+json.dumps(x,ensure_ascii=False).replace('<','\\u003c')+'</script>' for x in ld)
    if C['plausible_domain']:head+=f'<script defer data-domain="{C["plausible_domain"]}" src="https://plausible.io/js/script.js"></script>'
    os.makedirs('dist/'+pth,exist_ok=True)
    open('dist/'+pth+'index.html','w',encoding='utf-8').write(head+'</head><body>'+pics(link(shell(k,main,msgof(k)),L,allow),lambda f:f'{up}assets/{os.path.basename(f)}')+END(up));locs.append((pth,a))
for k,(t,d,m) in pages(pub).items():write(k,'en',t,d,m)
for l in LANGS:
    if l!='en':
        for s,a in ALLA[l].items():
            if a['status'] in ok and s in pub:write(s,l,a['title'],a['description'],article(s,pub,l))
R=lambda x:'/'+path(x)
nf='<div class="band"><div class="in"><h1>Page not found</h1><p class="short">That page has moved or never existed.</p><a class="btn" href="@guides">See all guides</a></div></div>'
open('dist/404.html','w').write(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Page not found | {C["site_name"]}</title><meta name=robots content=noindex><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/assets/site.css"></head><body>'+link(shell('404',nf),R,allow)+END('/'))
open('dist/sitemap.xml','w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'<url><loc>{B+p}</loc>'+(f'<lastmod>{a["reviewed"]}</lastmod>' if a else '')+'</url>\n' for p,a in locs)+'</urlset>\n')
open('dist/robots.txt','w').write(f'User-agent: *\n{"Allow: /" if C["live"] else "Disallow: /"}\nSitemap: {B}sitemap.xml\n')
org=lambda u:'/'.join(u.split('/')[:3]);PL=' https://plausible.io' if C['plausible_domain'] else ''
open('dist/_headers','w').write(f'''/*
  Content-Security-Policy: default-src 'self'; script-src 'self'{PL}; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'{PL}{" "+org(C["form_endpoint"]) if C["form_endpoint"] else ""}; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
{"" if C["live"] else "  X-Robots-Tag: noindex" + chr(10)}'''+''.join(f'/assets/{n}\n  Cache-Control: public, max-age=31536000, immutable\n' for n in('site.css','site.js','data.js')))
# ---------- verification record, made from the articles so it can't fall out of step ----------
v='# Verification record\n\nMade by `build.py` from the `checks` in each article. "Confirmed" means the claim was compared with the text of the page listed on the date shown. Where a note says "search copy", the page would not load fully, so its text was read through a search engine. Open those pages yourself before publishing. "Market data" and "estimate" are not official figures.\n'
for s,m in A.items():
    v+=f'\n## {m["title"]}\n\nStatus: {m["status"]}. Checked: {m.get("reviewed") or "not yet"} by {m.get("reviewed_by") or "nobody"}. Published: {m.get("published") or "not yet"}.\n\n'
    if m['checks']:v+='| Claim | Result | Source | Note |\n|---|---|---|---|\n'+''.join(f'| {c["claim"]} | {c["result"]} | {c["source"] or "-"} | {c.get("note") or "-"} |\n' for c in m['checks'])
open('VERIFICATION.md','w').write(v)
# ---------- single-file private preview ----------
allp=list(A);PP=pages(allp);al=set(allp)|FIXED;H=lambda x:'#'+x
views=''.join(f'<section data-view="{k}" data-top="{A[k]["topic"] if k in A else("pr" if k=="checklist" else k)}" data-msg="{E(msgof(k))}"{"" if k=="home" else " hidden"}>{m}</section>' for k,(t,d,m) in PP.items())
RT="""const route=f=>{const id=location.hash.slice(1)||'home';if(id==='main')return;const V=[...document.querySelectorAll('[data-view]')],h=V.some(x=>x.dataset.view===id)?null:document.getElementById(id),v=V.find(x=>x.dataset.view===id)||h?.closest('[data-view]')||V[0];const mo=document.querySelector('.mob');mo.hidden=v.dataset.view==='contact';if(CFG.wa)mo.querySelector('a').href=wa(v.dataset.msg);V.forEach(x=>x.hidden=x!==v);document.querySelectorAll('[data-nav]').forEach(a=>a.dataset.nav===v.dataset.top?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));if(h)h.scrollIntoView();else if(f!==true)scrollTo(0,0)};addEventListener('hashchange',route);route(true);"""
desc='Private preview of an information website for foreigners living and working in Singapore. Visitors search and filter guides on work passes, living costs, renting, schools and permanent residence, edit a monthly budget, answer questions for a PR document checklist, and message the author on WhatsApp or by email. Green and white pages led by text. Also: expat guide, information hub, personal website.'
embed=lambda f:f'data:{mimetypes.guess_type(f)[0]};base64,'+base64.b64encode(open(f,'rb').read()).decode()
open('preview.html','w',encoding='utf-8').write(f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>{C["site_name"]}</title><meta name="claude:search" content="{desc}"><meta name="viewport" content="width=device-width,initial-scale=1">{FONT}<style>{css}</style></head><body>'+pics(link(shell('home',views),H,al),embed)+'<script>'+site(allp,H)+'</script><script>'+js.replace('/*ROUTER*/',RT)+'</script></body></html>')
n=lambda x:sum(m['status']==x for m in A.values())
print(f'{len(locs)} website pages ({"LIVE" if C["live"] else "staging, hidden from search"}). Articles: {n("published")} published, {n("reviewed")} reviewed, {n("draft")} draft.')
