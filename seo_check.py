"""Checks the finished pages in dist/ for search problems. Run after build.py:  python3 seo_check.py
It reads files only. It cannot tell you whether Google has indexed a page: only Search Console can."""
import glob,html,json,os,re,sys
D=sys.argv[1] if len(sys.argv)>1 else 'dist';C=json.load(open(os.path.join(os.path.dirname(os.path.abspath(D)),'config.json')));B=C['base_url']+'/';LIVE=C['live'];bad=[];note=[]
rd=lambda f:open(os.path.join(D,f),encoding='utf-8').read()
P={os.path.relpath(f,D):open(f,encoding='utf-8').read() for f in glob.glob(D+'/**/*.html',recursive=True)};E404=P.pop('404.html')
url=lambda f:B+f[:-len('index.html')];one=lambda t,p:(re.findall(p,t,re.S) or [''])[0];U=html.unescape;text=lambda s:re.sub(r'\s+',' ',U(re.sub('<[^>]+>',' ',s))).strip()
sm=dict(re.findall(r'<loc>(.*?)</loc>(?:<lastmod>(.*?)</lastmod>)?',rd('sitemap.xml')));H=rd('_headers');R=rd('robots.txt');T={};De={};In={f:set() for f in P}
if set(sm)!={url(f) for f in P}:bad.append(f'sitemap and pages differ: {set(sm)^{url(f) for f in P}}')
if 'Disallow: /' in R:bad.append('robots.txt blocks crawlers')
if LIVE and ('X-Robots-Tag' in H or f'Sitemap: {B}sitemap.xml' not in R):bad.append('production headers say noindex, or robots.txt does not name the sitemap')
if not LIVE and 'X-Robots-Tag: noindex' not in H:bad.append('staging has no noindex header')
if 'noindex' not in E404:bad.append('404 page can be indexed')
for f,t in {**P,'404.html':E404}.items():
    for x in re.findall(r'(?:href|src)="([^"]*assets/site\.(?:css|js)[^"]*|[^"]*assets/data\.js[^"]*)"',t):
        if '?v=' not in x:bad.append(f'{f}: {x} has no version')
for f,t in P.items():
    b=lambda m:bad.append(f'{f}: {m}');u=url(f);ti=U(one(t,'<title>(.*?)</title>'));de=U(one(t,'<meta name="description" content="(.*?)"'));m=t[t.index('<main'):t.index('</main>')];hs=[int(x) for x in re.findall(r'<h([1-6])',m)]
    T.setdefault(ti,[]).append(f);De.setdefault(de,[]).append(f)
    if ('noindex' in t.split('</head>')[0])==LIVE:b('noindex is wrong for this build')
    if one(t,'<link rel="canonical" href="(.*?)"')!=u or one(t,'property="og:url" content="(.*?)"')!=u:b('canonical or og:url is not its own address')
    if not ti or not de:b('no title or description')
    if len(ti)>65 or not 70<=len(de)<=160:note.append(f'{f}: title {len(ti)}, description {len(de)} characters')
    if hs.count(1)!=1 or hs[0]!=1 or any(y-x>1 for x,y in zip(hs,hs[1:])):b(f'heading order {hs}')
    kinds=[]
    for l in re.findall(r'<script type="application/ld\+json">(.*?)</script>',t,re.S):
        j=json.loads(l);kinds.append(j['@type'])
        if j['@type']=='Article':
            if j['headline']!=text(one(m,'<h1[^>]*>(.*?)</h1>')):b('structured headline is not the visible one')
            if LIVE:
                if j['dateModified']<j['datePublished']:b('modified before published')
                if sm[u]!=j['dateModified']:b(f'sitemap date {sm[u]} is not the modified date {j["dateModified"]}')
                if j['author']['name'] not in text(m):b('author is not visible')
        if j['@type']=='BreadcrumbList' and j['itemListElement'][-1]['item']!=u:b('breadcrumb does not end at this page')
    if f!='index.html' and 'BreadcrumbList' not in kinds:b('no breadcrumb data')
    if f.count('/')==2 and f.startswith('guides/') and 'Article' not in kinds:b('no article data')
    for h in re.findall(r'<a[^>]+href="([^"#?]+)',m):
        if re.match(r'https?:|mailto:',h):continue
        x=os.path.normpath(os.path.join(os.path.dirname(f),h,'index.html'))
        if x not in P:b(f'link to a missing page: {h}')
        elif x!=f:In[x].add(f)
for k in(T,De):bad+=[f'same title or description: {v}' for v in k.values() if len(v)>1]
bad+=[f'{f}: no other page links to it from its main text' for f,v in In.items() if not v]
print(f'{len(P)} pages checked. {len(bad)} problems.');print('\n'.join('  PROBLEM '+x for x in bad));print('\n'.join('  Note '+x for x in note));sys.exit(bool(bad))
