{
const $=i=>document.getElementById(i),CFG=window.SITE,ROOT=document.currentScript?.dataset.root||'';
// dated notes go away once their last day has passed in Singapore, even if the site hasn't been rebuilt
const sgt=new Date(Date.now()+288e5).toISOString().slice(0,10);document.querySelectorAll('[data-until]').forEach(e=>{if(e.dataset.until<sgt)e.remove()});
// restarts a short CSS animation on an element. Motion is only ever feedback, so nothing waits for it
const play=(e,c)=>{if(!e)return;e.classList.remove(c);void e.offsetWidth;e.classList.add(c)};
const wa=m=>'https://wa.me/'+CFG.wa+'?text='+encodeURIComponent(m);
let st={b:{h:0,s:CFG.budget.salary,v:{}},a:{},have:[],f:{},g:{t:'',q:''}};
// tool answers last until the tab is closed. Contact details are never stored
const save=()=>{window.claude?.hot?.snapshot?.(()=>st);try{sessionStorage.setItem('tools',JSON.stringify({b:st.b,a:st.a,have:st.have}))}catch{}};
// Measurement. Off unless config.json holds a Plausible script AND the page is on the real domain, so previews and
// copies load nothing and count nothing. Only page addresses and fixed labels are sent, never anything typed.
const HERE=document.querySelector('[data-view]')||document.title.startsWith('Page not found')?'':location.pathname,STATS=!!CFG.stats&&location.hostname===CFG.stats.host&&HERE!=='';
const okPath=p=>/^\/[a-z0-9/-]{0,120}$/.test(p||'')?p:'other',guide=(/^\/(?:[a-z]{2}\/)?guides\/([a-z0-9-]+)\/$/.exec(HERE)||[])[1];
const tab=(k,v)=>{try{if(v)sessionStorage.setItem(k,v);return sessionStorage.getItem(k)}catch{return v||null}};
if(STATS){if(!tab('tc-landing'))tab('tc-landing',okPath(HERE));if(guide)tab('tc-guide',guide);
window.plausible=window.plausible||function(){(plausible.q=plausible.q||[]).push(arguments)};plausible.init=plausible.init||function(i){plausible.o=i||{}};plausible.init({logging:false});
const s=document.createElement('script');s.async=true;s.src=CFG.stats.src;document.head.append(s)}
const from=()=>({page:okPath(HERE||location.pathname),landing:okPath(STATS?tab('tc-landing'):HERE),article:guide||(STATS&&tab('tc-guide'))||'none'});
const track=(n,p)=>{try{window.plausible?.(n,{props:{...from(),...p}})}catch{}};
const once=new Set(),used=n=>{if(!once.has(n)){once.add(n);track('tool_used',{tool:n})}};
for(const ev of['click','auxclick'])document.addEventListener(ev,e=>{const a=e.target.closest('[data-ev]');if(a&&(ev==='click'||e.button===1)){const p={place:a.dataset.place||'tool',subject:a.dataset.subject||'everyday'};track(a.dataset.ev,p);if(a.dataset.also)track(a.dataset.also,p)}
// a click through to the service page, by the part of the page it came from
const h=e.target.closest('a[href*="how-marcus-can-help"]');if(h&&(ev==='click'||e.button===1)&&!HERE.includes('how-marcus-can-help'))track('service_page_click',{place:h.closest('header.site')?'menu':h.closest('footer')?'footer':h.closest('.talk')?'decision point':h.closest('.who')?'end of guide':'page text'})});
// phone and tablet menu. Without JavaScript the Menu link jumps to the links in the footer
const mb=document.querySelector('.mb'),mn=$('menu'),setMenu=o=>{mn.classList.toggle('open',o);mb.setAttribute('aria-expanded',o);mb.textContent=o?'Close':'Menu'};
if(mb){mb.setAttribute('role','button');mb.setAttribute('aria-controls','menu');setMenu(false);
mb.addEventListener('click',e=>{e.preventDefault();setMenu(!mn.classList.contains('open'))});
mb.addEventListener('keydown',e=>{if(e.key===' '){e.preventDefault();mb.click()}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&mn.classList.contains('open')){setMenu(false);mb.focus()}});
mn.addEventListener('click',e=>{if(e.target.closest('a'))setMenu(false)});
document.addEventListener('click',e=>{if(mn.classList.contains('open')&&!e.target.closest('header'))setMenu(false)});
mn.addEventListener('focusout',e=>{if(e.relatedTarget&&!e.relatedTarget.closest('header'))setMenu(false)})}
// phone WhatsApp button, and the one beside long pages on wide screens: both step aside while another WhatsApp link is on screen
const mob=document.querySelector('.mob'),sides=document.querySelectorAll('.side');if((mob||sides.length)&&'IntersectionObserver'in window){const seen=new Set(),upd=()=>{mob?.classList.toggle('off',scrollY<420||seen.size>0);sides.forEach(e=>e.classList.toggle('off',scrollY<200||seen.size>0))},io=new IntersectionObserver(E=>{E.forEach(e=>e.isIntersecting?seen.add(e.target):seen.delete(e.target));upd()});
document.querySelectorAll('main [data-ev=whatsapp_click],[data-quiet],footer').forEach(e=>e.closest('.side')||io.observe(e));addEventListener('scroll',upd,{passive:true});upd()}
// a closing date that has passed since the last build is hidden
const sg=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Singapore'});document.querySelectorAll('.shut').forEach(u=>{let on=0;for(const l of u.children)if(l.dataset.until){l.hidden=l.dataset.until<sg;on+=!l.hidden}else{l.hidden=on>0;on=0}});
// marks the section being read in "On this page"
const tocs=[...document.querySelectorAll('.toc')].map(t=>[...t.querySelectorAll('a')].map(a=>[a,$(a.hash.slice(1))]));let tick=0;
const mark=()=>{tick=0;for(const L of tocs){if(!L.length||!L[0][0].offsetParent)continue;let on=null;for(const[a,h]of L)if(h&&h.getBoundingClientRect().top<140)on=a;for(const[a]of L)a.classList.toggle('on',a===on)}};
if(tocs.length)addEventListener('scroll',()=>{tick||=requestAnimationFrame(mark)},{passive:true});
// tick lists: remembered in this tab only
document.querySelectorAll('.ticks').forEach(u=>{const B=[...u.querySelectorAll('input')],s=u.querySelector('[role=status]'),show=()=>{s.textContent=B.filter(b=>b.checked).length+' of '+B.length+' done.'};let on=[];try{on=JSON.parse(sessionStorage.getItem('ticks-'+u.dataset.list))||[]}catch{}
B.forEach(b=>b.checked=on.includes(b.id));show();u.addEventListener('change',()=>{show();used('moving checklist');try{sessionStorage.setItem('ticks-'+u.dataset.list,JSON.stringify(B.filter(b=>b.checked).map(b=>b.id)))}catch{}})});
// video: the file is requested only after a press. Without JavaScript the link opens the file itself
document.addEventListener('click',e=>{const a=e.target.closest('a.play');if(!a||e.ctrlKey||e.metaKey||e.button)return;e.preventDefault();const v=document.createElement('video'),c=document.createElement('track');v.controls=v.playsInline=true;v.width=a.dataset.w;v.height=a.dataset.h;v.poster=a.querySelector('img').src;c.kind='captions';c.src=a.dataset.cap;c.srclang='en';c.label='English';c.default=true;v.src=a.href;v.append(c);a.replaceWith(v);v.focus();v.play().catch(()=>{})});
// all-guides filter
let list=()=>{};if($('g-list')){const L=[...$('g-list').children],q=$('g-q');
list=()=>{q.value=st.g.q;$('gt-'+(st.g.t||'all')).checked=true;const w=st.g.q.toLowerCase().split(/\s+/).filter(Boolean);let n=0;for(const a of L){const ok=(!st.g.t||a.dataset.t===st.g.t)&&w.every(x=>a.dataset.w.includes(x));if(ok&&a.hidden)play(a,'in-now');a.hidden=!ok;n+=ok}if($('recent'))$('recent').hidden=!!(w.length||st.g.t);$('g-n').textContent=n?n+(n===1?' guide':' guides'):'No guides match. Clear the word or choose All.'};
$('g-top').addEventListener('change',e=>{st.g.t=e.target.value;list();save()});q.addEventListener('input',()=>{st.g.q=q.value;list();save()});const u=new URLSearchParams(location.search).get('q');if(u)st.g.q=u}
// search
document.querySelectorAll('.search').forEach(s=>{const i=s.querySelector('input'),h=s.querySelector('.hits');
const go=()=>{const w=i.value.toLowerCase().split(/\s+/).filter(Boolean);h.replaceChildren();h.hidden=!w.length;if(!w.length)return;
const r=CFG.index.map(x=>{const t=x.t.toLowerCase(),d=(x.d+' '+x.k).toLowerCase();return[w.every(q=>t.includes(q)||d.includes(q))?w.reduce((n,q)=>n+(t.includes(q)?3:1),0):0,x]}).filter(x=>x[0]).sort((a,b)=>b[0]-a[0]).slice(0,7);
if(!r.length){const p=document.createElement('p');p.textContent='No guide on that yet. Try another word, such as rent, school or PR.';h.append(p)}
for(const[,x]of r){const a=document.createElement('a');a.href=ROOT+x.u;a.textContent=x.t;h.append(a)}say.textContent=r.length?r.length+(r.length===1?' guide found':' guides found'):'No guide found'};
const say=s.querySelector('.sr');s.addEventListener('keydown',e=>{const L=[...h.querySelectorAll('a')],n=L.indexOf(document.activeElement);if(h.hidden||!L.length||!['ArrowDown','ArrowUp'].includes(e.key))return;e.preventDefault();const k=n+(e.key==='ArrowDown'?1:-1);k<0?i.focus():L[Math.min(k,L.length-1)].focus()});
i.addEventListener('input',go);i.addEventListener('focus',go);s.addEventListener('submit',e=>{const a=h.querySelector('a');if(a){e.preventDefault();a.click()}else if(!i.value.trim()||!h.hidden)e.preventDefault()});
h.addEventListener('click',()=>{h.hidden=true;i.value=''});s.addEventListener('keydown',e=>{if(e.key==='Escape'&&!h.hidden){i.focus();h.hidden=true}});s.addEventListener('focusout',e=>{if(e.relatedTarget&&!s.contains(e.relatedTarget))h.hidden=true});document.addEventListener('click',e=>{if(!s.contains(e.target))h.hidden=true})});
let draw=()=>{},bud=()=>{},fill=()=>{};
if($('f')){
const NS='Not sure';
const Q=[['pass','What pass do you hold?',{ep:'Employment Pass',sp:'S Pass',dp:"Dependant's Pass",ot:'Another pass',ns:NS}],
['past','Have you applied for PR before?',{no:'Never',re:'Yes, rejected',pe:'Yes, still waiting',ns:NS}],
['when','What date is on your latest rejection letter?',{in:'Within the last 12 months',out:'More than 12 months ago',ns:NS},a=>a.past==='re'],
['work','How do you work?',{em:'Employed',se:'Self-employed',no:'Not working',ns:NS}],
['job','How long have you been in this job?',{lt:'Less than 6 months',ge:'6 months or more'},a=>a.work==='em'],
['fam','Who might apply?',{me:'Just me',sp:'Me and my spouse',all:'Me, my spouse and children',kid:'Me and my children',ns:NS}],
['son','Would a son be applying?',{no:'No',yes:'Yes',ns:NS},a=>a.fam==='all'||a.fam==='kid']];
const on=q=>!q[3]||q[3](st.a),live=()=>Q.filter(on),T=k=>Q.find(q=>q[0]===k)[2][st.a[k]];
$('f').innerHTML=Q.map(q=>`<fieldset id="q-${q[0]}"><legend>${q[1]}</legend><div class="opts">${Object.entries(q[2]).map(([v,l])=>`<label><input type="radio" name="${q[0]}" id="${q[0]}-${v}" value="${v}"><span>${l}</span></label>`).join('')}</div></fieldset>`).join('')+'<button class="btn alt" type="button" id="f-reset">Start again</button>';
function calc(){const a=st.a,C=[],D=[],N=[];
if(a.pass==='ep'||a.pass==='sp')C.push('ICA accepts applications from Employment Pass and S Pass holders without a sponsor.');
else if(a.pass==='dp')C.push("A Dependant's Pass isn't its own category for a PR application. If your spouse holds an Employment Pass or S Pass, check if you could be included in their application.");
else if(a.pass==='ot')C.push('Check ICA\u2019s categories first. They cover some spouses, children, aged parents, students and investors as well as Employment Pass and S Pass holders.');
else C.push('Check which pass you hold, for example in the SGWorkPass or Singpass app. ICA\u2019s categories depend on it.');
if(a.past==='pe')C.push('ICA doesn\u2019t accept a new application for the same person while one is still in process. Use the time to keep your documents current.');
if(a.past==='ns')C.push('Find out if you were ever included in an earlier application, for example by a former employer, spouse or parent.');
if(a.past==='re'){if(a.when==='in')C.push('ICA accepts appeals only within 12 months of the date on the rejection letter, so check that date. An appeal needs new or updated information. A new application is the other route.');
else if(a.when==='out')C.push('ICA accepts appeals only within 12 months of the date on the rejection letter. If yours is older, the route to look at is a new application.');
else C.push('Find your rejection letter and check its date. ICA accepts appeals only within 12 months of it.');
C.push('ICA says the outcome will stay the same if your circumstances and documents haven\u2019t changed. Changes are easy to miss, so compare the two applications line by line.');D.push(['old','Your last application and rejection letter','To compare with today'],['new','Proof of anything that has changed','Such as a new job, qualification or family change'])}
if(a.son==='yes'||a.son==='ns')C.push('Sons who become PRs under a parent\u2019s sponsorship are liable for National Service. Read this together before you apply.');
if(a.work==='em'){D.push(['letter','Employer letter','Job, start date, basic and gross pay. Dated within 3 months of applying'],['pay','Payslips for the last 6 months','']);if(a.job==='lt')N.push('I\u2019ve been in my job for under six months. How should I show my earlier payslips?')}
if(a.work==='se')D.push(['acra','Latest ACRA business registration certificate',''],['acc','Balance sheets and profit and loss statements','Latest 3 years']);
if(a.work==='no'||a.work==='ns')C.push('The work documents depend on your situation. ICA lists different ones for employed and self-employed applicants.');
D.push(['pp','Passport',''],['photo','Recent passport photo','Follow ICA\u2019s photo guidelines'],['edu','Educational certificates and transcripts',''],['birth','Your birth certificate or household register','If not registered in Singapore']);
if(a.fam==='sp'||a.fam==='all')D.push(['mar','Marriage certificate','If not registered in Singapore'],['spd','Your spouse\u2019s own documents','Passport, education and work papers']);
if(a.fam==='all'||a.fam==='kid')D.push(['kid','Children\u2019s birth certificates and passports','For unmarried children under 21']);
if(a.fam==='ns')C.push('Settle who would apply before you start the online form. You can\u2019t add a person to a draft without deleting it and starting again. After you submit, ICA lets eligible applicants add a spouse or child.');
D.push(['tr','Official translations','For anything not in English']);
if(a.past==='re')N.push('Has enough changed since my last application?');if(a.past==='pe')N.push('What should I keep updated while I wait?');
if(a.pass!=='ep'&&a.pass!=='sp')N.push('Which ICA category, if any, might fit me?');if(a.fam&&a.fam!=='me')N.push('Who in my family should be part of the application?');
if(a.son==='yes'||a.son==='ns')N.push('What would National Service mean for my son?');if(!N.length)N.push('Should I apply now or prepare further?','Do my documents cover my full history here?');
return{C,D,N}}
const ask=r=>'Hi Marcus, I\u2019ve just done the PR checklist on '+CFG.name+' and would like to go through my situation. '+r.N[0],msg=r=>!st.inc?ask(r):ask(r)+'\n\nMy answers:\n'+live().map(q=>({pass:'Pass',past:'PR application before',when:'Rejection letter',work:'Work',job:'Time in this job',fam:'Applying',son:'Son applying'})[q[0]]+': '+T(q[0])).join('\n');
let ready=false,done=false;
const tally=n=>{const k=$('res').querySelectorAll('.doc').length;$('d-n').textContent=n+' of '+k;$('d-m').style.transform='scaleX('+(k?n/k:0)+')'};
draw=()=>{for(const q of Q){const o=on(q);const fs=$('q-'+q[0]);if(o&&fs.hidden&&ready)play(fs,'in-now');fs.hidden=!o;if(!o)delete st.a[q[0]];for(const v in q[2])$(q[0]+'-'+v).checked=st.a[q[0]]===v}
const L=live(),left=L.filter(q=>!st.a[q[0]]).length,was=done;done=!left;
if(left){$('res').innerHTML=`<h2>Your list will appear here</h2><p>${left===L.length?'Answer the questions to start. Choose \u201cNot sure\u201d if you need to.':left+(left===1?' question':' questions')+' to go.'}</p><p class="note">Nothing is saved or sent.</p>`;return}
if(ready&&!was&&!once.has('list')){once.add('list');track('checklist_completed',{place:'PR checklist'})}const r=calc(),n=r.D.filter(d=>st.have.includes(d[0])).length,m=msg(r);
$('res').innerHTML=`<div class="${ready&&!was?'fresh':''}"><h2>What to check first</h2><ul>${r.C.map(x=>`<li>${x}</li>`).join('')}</ul><h3>Documents to start collecting</h3><p style="margin:0">Tick what you have: <b id="d-n"></b></p><div class="meter"><i id="d-m" style="transform:scaleX(${n/r.D.length})"></i></div>${r.D.map(d=>`<label class="doc"><input type="checkbox" id="d-${d[0]}" ${st.have.includes(d[0])?'checked':''}><span>${d[1]}${d[2]?`<small>${d[2]}</small>`:''}</span></label>`).join('')}<p class="note">This is a starting list based on <a href="https://www.ica.gov.sg/docs/ica/ica/ipses/pr-document-checklist.pdf">ICA\u2019s checklist</a>, not a decision on whether you qualify. ICA may ask for more. Checked 26 Dec 2026.</p><div class="beyond"><h3>What a list can\u2019t settle</h3><p>Many people need the same documents. These depend on you:</p><ul>${r.N.slice(0,3).map(x=>`<li>${x}</li>`).join('')}</ul><p>We can go through them together.</p><p class="note">Free initial consultation · No obligation · No documents needed to start</p></div><label class="ck"><input type="checkbox" id="inc" ${st.inc?'checked':''}><span>Add my answers to the message. They\u2019re left out unless you tick this</span></label><div class="msg" id="msg"></div><div class="acts">${CFG.wa?`<a class="btn go" data-ev="whatsapp_click" data-also="checklist_whatsapp_click" data-place="PR checklist" data-subject="PR or citizenship" target="_blank" rel="noopener" id="go-wa" href="${wa(m)}">Discuss my PR options</a>`:''}<button class="btn alt" type="button" id="copy">Copy message</button></div></div>`;$('msg').textContent=m;tally(n)};
$('f').addEventListener('change',e=>{st.a[e.target.name]=e.target.value;draw();save()});$('f').addEventListener('submit',e=>e.preventDefault());
$('f-reset').addEventListener('click',()=>{st.a={};st.have=[];st.inc=false;draw();save();$('pass-ep').focus({preventScroll:true});$('f').scrollIntoView({block:'nearest'})});
queueMicrotask(()=>ready=true);
$('res').addEventListener('change',e=>{if(e.target.id==='inc'){st.inc=e.target.checked;const m=msg(calc());$('msg').textContent=m;if($('go-wa'))$('go-wa').href=wa(m);return}const k=e.target.id.slice(2);st.have=e.target.checked?[...st.have,k]:st.have.filter(x=>x!==k);tally($('res').querySelectorAll('.doc input:checked').length);save()});
$('res').addEventListener('click',async e=>{if(e.target.id!=='copy')return;try{await navigator.clipboard.writeText($('msg').textContent);e.target.textContent='Copied'}catch{getSelection().selectAllChildren($('msg'));e.target.textContent='Selected, now copy it'}});
}
const B=CFG.budget,H=B.households,M=n=>'S$'+Math.round(Math.abs(n)).toLocaleString('en-SG'),val=e=>Math.min(1e6,Math.max(0,+e.target.value||0));
const tax=m=>{const c=Math.max(0,m*12-B.earned_income_relief);let t=0,p=0;for(const[u,r]of B.tax_bands){const top=u??1e15;if(c>p)t+=(Math.min(c,top)-p)*r;p=top}return t/12};
let chart=()=>{};if($('h-sal')){const R=[...document.querySelectorAll('.sums .b')];
chart=()=>{const s=st.b.s,x=tax(s),T=H.map(h=>h.amounts.reduce((a,c)=>a+c,0)+x),top=Math.max(s,...T)*1.04;if(document.activeElement!==$('h-sal'))$('h-sal').value=s;
R.forEach((r,i)=>{const l=s-T[i];r.querySelector('b').textContent=M(l)+(l>=0?' left':' short');r.querySelector('.c').style.transform=`scaleX(${Math.min(T[i],s)/top})`;r.querySelector('.over').style.transform=`translateX(${s/top*100}%) scaleX(${Math.max(0,-l)/top})`;r.querySelector('.mk').style.transform=`translateX(${s/top*100}%)`})};
$('h-sal').addEventListener('input',e=>{st.b.s=val(e);chart();save();used('homepage salary')});$('h-sal').addEventListener('change',()=>bud())}
if($('b-sal')){
const vals=()=>st.b.v[st.b.h]||H[st.b.h].amounts;
let seen=null;const sum=()=>{const x=tax(st.b.s),l=st.b.s-x-vals().reduce((a,c)=>a+c,0);$('b-tax').textContent=M(x);const bt=$('bt'),neg=l<0;bt.textContent=M(l)+(neg?' short each month':' left each month');if(seen!=null&&seen!==neg)play(bt,'flash');seen=neg;bt.classList.toggle('neg',neg);const V=vals(),all=V.reduce((a,c)=>a+c,0)+x,w=Math.max(st.b.s,all,1);let at=0;[V[0],all-x-V[0],x].forEach((n,i)=>{$('bs').children[i].style.transform=`translateX(${at/w*100}%) scaleX(${n/w})`;at+=n});$('bn').textContent='The example assumes '+H[st.b.h].home+'. Tax resident, one income, no CPF.';$('b-people').textContent=H[st.b.h].people+'.';$('b-home').textContent='The rent example is for '+H[st.b.h].home+'.'};
bud=()=>{$('bh').innerHTML=H.map((h,i)=>`<label><input type="radio" name="bh" id="bh-${i}" ${i===st.b.h?'checked':''}><span>${h.label}</span></label>`).join('');$('b-sal').value=st.b.s;
$('bl').innerHTML=B.lines.map((n,i)=>`<div class="row"><label for="bl-${i}">${n}</label><input id="bl-${i}" type="number" min="0" step="10" inputmode="numeric" value="${vals()[i]}"></div>`).join('')+'<div class="row"><span>Income tax to set aside (estimate)</span><b id="b-tax"></b></div>';sum()};
$('bh').addEventListener('change',e=>{st.b.h=+e.target.id.slice(3);bud();$('bh-'+st.b.h).focus();save()});
$('b-sal').addEventListener('input',e=>{st.b.s=val(e);sum();chart();save();used('budget calculator')});
$('bl').addEventListener('input',e=>{const v=[...vals()];v[+e.target.id.slice(3)]=val(e);st.b.v[st.b.h]=v;sum();save();used('budget calculator')});
$('b-reset').addEventListener('click',()=>{st.b={h:st.b.h,s:B.salary,v:{}};bud();chart();save()})}
if($('enq')){const F=$('enq'),ids=['name','method','detail','topic','message'],out=$('enq-out');
fill=()=>{for(const k of ids)if(st.f[k]!=null)$('e-'+k).value=st.f[k];hint()};
const hint=()=>{const m=$('e-method').value==='Email',d=$('e-detail');$('l-detail').textContent=m?'Email address':'Phone number, with country code';d.type=m?'email':'tel';d.autocomplete=m?'email':'tel';d.inputMode=m?'email':'tel'};
F.addEventListener('input',e=>{const k=e.target.id.slice(2);if(ids.includes(k)){st.f[k]=e.target.value;save()}hint();for(const x of k==='method'?['detail']:[k])if($('x-'+x)&&!$('x-'+x).hidden)err(x,'')});
const err=(k,m)=>{const x=$('x-'+k);x.textContent=m;x.hidden=!m;m?$('e-'+k).setAttribute('aria-invalid','true'):$('e-'+k).removeAttribute('aria-invalid');return !m};
F.addEventListener('submit',async e=>{e.preventDefault();out.hidden=true;const v=k=>$('e-'+k).value.trim(),mail=v('method')==='Email';
const ok=[err('name',v('name')?'':'Please enter your name.'),err('detail',(mail?/^\S+@\S+\.\S+$/:/^\+?[\d\s-]{8,18}$/).test(v('detail'))?'':mail?'Please enter a valid email address.':'Please enter a valid phone number.'),err('topic',v('topic')?'':'Please choose a topic.'),err('consent',$('e-consent').checked?'':'Please tick this so I can reply to you.')];
if(ok.includes(false)){F.querySelector('[aria-invalid=true]').focus();return}
const say=(t,good)=>{out.textContent=t;out.className='out'+(good?' ok':'');out.hidden=false;out.focus()};
if(!CFG.form){const text='Name: '+v('name')+'\nContact me by: '+v('method')+'\nContact details: '+v('detail')+'\nTopic: '+v('topic')+(v('message')?'\n\n'+v('message'):'')+'\n\nI agree that Marcus Tay may contact me about this enquiry.';
const box=$('enq-text');box.value=text;$('enq-cp').textContent='Copy enquiry';$('enq-cp').onclick=async()=>{try{await navigator.clipboard.writeText(text);$('enq-cp').textContent='Copied'}catch{box.focus();box.select();$('enq-cp').textContent='Selected, now copy it'}};$('enq-copy').hidden=false;
say('Not sent yet. Your email app should open with your enquiry typed in. Press Send there to finish.');track('enquiry_prepared',{topic:v('topic'),place:'contact form'});
const a=document.createElement('a');a.href='mailto:'+CFG.email+'?subject='+encodeURIComponent('Enquiry from '+CFG.name+': '+v('topic'))+'&body='+encodeURIComponent(text);a.click();return}
if($('e-site').value){say('Your enquiry was not sent. Please use WhatsApp or email.');return}
const go=$('e-go'),label=go.textContent,stopper=new AbortController(),timer=setTimeout(()=>stopper.abort(),15000);go.disabled=true;go.textContent='Sending\u2026';
try{const r=await fetch(CFG.form,{method:'POST',signal:stopper.signal,headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({name:v('name'),method:v('method'),contact:v('detail'),topic:v('topic'),message:v('message'),consent:true,page:location.href})});if(!r.ok)throw 0;
track('enquiry_accepted',{topic:v('topic'),place:'contact form'});F.reset();st.f={};hint();say('Thank you. The form service has accepted your enquiry and will pass it to me. If you don\u2019t hear back, message me on WhatsApp.',true)}
catch{say('Your enquiry was NOT sent. What you typed is still here. Please try again, or use WhatsApp or email.')}finally{clearTimeout(timer);go.disabled=false;go.textContent=label}});}
const boot=d=>{if(d?.a){st={...st,...d};for(const k in st.a)if(typeof st.a[k]!=='string')delete st.a[k]}draw();bud();chart();fill();list()};
window.claude?.hot?.ready?window.claude.hot.ready(boot):boot(window.claude?.hot?.data||(()=>{try{return JSON.parse(sessionStorage.getItem('tools'))}catch{}})());
/*ROUTER*/
}