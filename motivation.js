/* Top Trends – KAMPMOTIVATION: hvor vigtig er kampen for hvert hold?
   Bygger kun på dokumenterbare data fra API-Football: fulde tabeller (point, placering, målforskel, zone-beskrivelser),
   resten af sæsonens kampprogram (præcist antal kampe tilbage), afsluttede kampe (første kamp i en dobbeltkamp),
   skader, startopstillinger og spillernes kort. Turneringsregler, som ikke står i data, ligger i RULES herunder med kilde.

   Princip: et hold regnes kun som "sikret" eller "ude", når det er matematisk afgjort under de værst tænkelige
   udfald i alle andre kampe, og lige point regnes altid som usikkert (tiebreak afgør). Derfor kan analysen aldrig
   påstå, at et hold er kvalificeret alene ud fra tabellen – også når flere kampe spilles samtidig.

   Bruges af engine.js (prepare sætter fx.mot) og af index.html (TTM.html viser sektionen KAMPMOTIVATION). */
(function(root,factory){const M=factory();if(typeof module==='object'&&module.exports)module.exports=M;else root.TTM=M})(typeof self!=='undefined'?self:globalThis,function(){

const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const dk=x=>String(x).replace('.',',');

/* ---------- turneringsregler (det som ikke står i API-Football-data) ---------- */
// tb: tiebreak-rækkefølge ved lige point. src: hvor reglen er kontrolleret. games: kampe i grundspillet, hvis kampprogrammet mangler.
// split: grundspil efterfulgt af slutspil/opdeling – matematiske afgørelser gælder pladsen efter grundspillet.
const UEFA_TB='Målforskel, scorede mål, scorede udemål, sejre, udesejre, modstandernes samlede point, -målforskel og -scorede mål, fairplay, klubkoefficient (ikke indbyrdes opgør)';
const UEFA_SRC='UEFA-reglement 2026/27, artikel 18 (documents.uefa.com)';
const RULES={
  2:{n:'Champions League',uefa:true,games:8,tb:UEFA_TB,src:UEFA_SRC},
  3:{n:'Europa League',uefa:true,games:8,tb:UEFA_TB,src:UEFA_SRC},
  848:{n:'Conference League',uefa:true,games:6,tb:UEFA_TB,src:UEFA_SRC},
  39:{tb:'Målforskel, scorede mål, point i indbyrdes opgør, udemål i indbyrdes opgør – derefter omkamp ved titel, Europa eller nedrykning',src:'Premier League 2025/26-regler (via NBC Sports)'},
  179:{split:'Grundspil på 33 runder, derefter deling i top 6 og bund 6'},
  144:{split:'Grundspil efterfulgt af slutspil (point kan blive halveret)'},
  119:{split:'Grundspil på 22 runder, derefter mesterskabs- og nedrykningsspil'},
  218:{split:'Grundspil på 22 runder, derefter deling – point halveres'},
  207:{split:'Grundspil på 33 runder, derefter deling i top 6 og bund 6'},
  318:{split:'Grundspil efterfulgt af slutspil'},
  197:{split:'Grundspil efterfulgt af slutspil'},
  345:{split:'Grundspil på 30 runder, derefter slutspilsgrupper'}};
// UEFA's ligafase (36 hold): 1–8 direkte til 1/8-finalen, 9–24 playoff (9–16 seedet), 25–36 ude.
const UEFA_ZONES=[{b:8,kind:'r16',w:.9,lab:'top 8 (direkte til 1/8-finalen)'},{b:24,kind:'po',w:.95,lab:'top 24 (videre til playoff)'},{b:16,kind:'seed',w:.35,lab:'top 16 (seedet i playoff)'},{b:1,kind:'first',w:.3,lab:'1. pladsen (bedste seedning)'}];

// Zone-beskrivelser fra API-Football → mål for holdet. b = holdet vil slutte på plads b eller bedre.
function zoneKind(desc,uefa){const d=desc.toLowerCase();
  if(uefa){if(/1\/8|round of 16|next round/.test(d))return {kind:'r16',w:.9};if(/play[- ]?off|1\/16|knockout/.test(d))return {kind:'po',w:.95}}
  if(/relegation/.test(d)){if(/round|group/.test(d))return {kind:'split-',w:.35,neg:true};if(/play[- ]?off/.test(d))return {kind:'rpo',w:.75,neg:true};return {kind:'rel',w:.95,neg:true}}
  if(/champions league/.test(d))return {kind:'cl',w:/qualif/.test(d)?.8:.9};
  if(/europa league/.test(d))return {kind:'el',w:/qualif|play/.test(d)?.6:.7};
  if(/conference league/.test(d))return {kind:'ecl',w:.55};
  if(/championship round|championship group|title|champion/.test(d))return {kind:'split+',w:.65};
  if(/1\/8|round of 16|next round/.test(d))return {kind:'r16',w:.9};
  if(/play[- ]?off|1\/16/.test(d))return {kind:'po',w:.8};
  if(/promotion/.test(d))return {kind:'promo',w:.7};
  return {kind:'oth',w:.5}}
const ZN={cl:'Champions League',el:'Europa League',ecl:'Conference League',rel:'nedrykning',rpo:'nedrykningsplayoff','split-':'nedrykningsspillet','split+':'mesterskabsspillet',r16:'direkte til 1/8-finalen',po:'playoff',promo:'oprykning'};
function zonesOf(rows,cid){const R=RULES[cid]||{},Z=[],seen=new Map();
  for(const r of rows){if(!r.desc)continue;if(!seen.has(r.desc))seen.set(r.desc,{lo:r.p,hi:r.p});const z=seen.get(r.desc);z.lo=Math.min(z.lo,r.p);z.hi=Math.max(z.hi,r.p)}
  for(const [desc,z] of seen){const k=zoneKind(desc,R.uefa);
    if(k.kind==='oth')k.neg=z.lo>rows.length/2;
    const nm=ZN[k.kind]||desc;
    if(k.neg){if(z.lo>1)Z.push({b:z.lo-1,kind:k.kind,w:k.w,neg:true,lab:`undgå ${nm} (plads ${z.lo}${z.hi>z.lo?'–'+z.hi:''})`,desc})}
    else Z.push({b:z.hi,kind:k.kind,w:k.w,lab:`top ${z.hi} (${nm})`,desc})}
  if(R.uefa){if(!Z.length)Z.push(...UEFA_ZONES.filter(z=>z.kind!=='first'));Z.push(UEFA_ZONES.find(z=>z.kind==='first'));if(!Z.some(z=>z.b===16))Z.push(UEFA_ZONES.find(z=>z.kind==='seed'))}
  else Z.push({b:1,kind:'title',w:.95,lab:'mesterskabet (1. pladsen)'});
  // samme grænse kun én gang (den vigtigste)
  const by=new Map();for(const z of Z)if(!by.has(z.b)||by.get(z.b).w<z.w)by.set(z.b,z);
  return [...by.values()].sort((a,b)=>a.b-b.b)}

/* ---------- matematik: sikret / umulig / åben ---------- */
// L: [{id,pts,left}]. Holdet T med point pT og kampe tilbage lT. Konservativt: lige point = usikkert.
function statusFor(L,T,pT,lT,b){const others=L.filter(o=>o.id!==T),maxT=pT+3*lT;
  const could=others.filter(o=>o.pts+3*o.left>=pT).length,ahead=others.filter(o=>o.pts>maxT).length;
  return could<=b-1?'sikret':ahead>=b?'umulig':'åben'}
const RES=[['V',3,0],['U',1,1],['T',0,3]];

/* ---------- datagrundlag for en turnering ---------- */
function compData(ctx,cid){
  const st=ctx.stand&&ctx.stand[String(cid)];let rows=null,src=null;
  if(st&&st.rows&&st.rows.length){rows=st.rows;src='stand'}
  else if(ctx.table){const t=Object.entries(ctx.table).filter(([,r])=>r.c===cid).map(([id,r])=>Object.assign({team:+id},r));
    if(t.length&&t.length===t[0].n)rows=t,src='table'} // kun hvis tabellen er komplet (ellers kan regnestykket ikke laves sikkert)
  if(!rows)return null;
  const sched=ctx.sched&&ctx.sched[String(cid)];return {rows,src,sched:sched||null}}
/* ---------- holdets situation i en liga/ligafase ---------- */
function leagueSit(ctx,fx,T,O,cd){
  const R=RULES[fx.code]||{},me=cd.rows.find(r=>r.team===T);if(!me)return null;
  const grp=cd.rows.filter(r=>(r.g||null)===(me.g||null));
  if(grp.length<4)return null;
  let leftSrc='kampprogram';
  const leftOf=r=>{if(cd.sched){const n=cd.sched.filter(f=>(f[2]===r.team||f[3]===r.team)&&Date.parse(f[1])>=ctx.now-3*36e5).length;return n}
    leftSrc='beregnet';const tot=R.games||2*(grp.length-1);return Math.max(0,tot-(r.pl||0))};
  const L=grp.map(r=>({id:r.team,pts:r.pts,left:leftOf(r),p:r.p,tn:r.tn}));
  const mine=L.find(x=>x.id===T),total=(me.pl||0)+mine.left;
  if(mine.left<1)return null;
  const opp=L.find(x=>x.id===O); // modstanderen er i samme gruppe → begge får resultatet
  if(!R.uefa&&!grp.some(r=>r.desc))return {type:'liga',nozones:true,pos:me.p,pts:me.pts,n:grp.length};
  const zones=zonesOf(grp,fx.code),sorted=L.slice().sort((a,b)=>b.pts-a.pts);
  const phase=clamp((me.pl||0)/Math.max(1,total),0,1),reach=3*mine.left;
  const targets=[];
  for(const z of zones){if(z.b>=grp.length)continue;
    const now=statusFor(L,T,mine.pts,mine.left,z.b);
    const sc={};for(const [k,r,ro] of RES){const L2=L.map(x=>x.id===T?{...x,pts:x.pts+r,left:x.left-1}:opp&&x.id===O?{...x,pts:x.pts+ro,left:x.left-1}:x);
      sc[k]=statusFor(L2,T,mine.pts+r,mine.left-1,z.b)}
    const inside=me.p<=z.b,edge=inside?sorted[z.b]:sorted[z.b-1],gap=edge?(inside?mine.pts-edge.pts:edge.pts-mine.pts):0;
    const close=clamp(1-Math.abs(gap)/(.5*reach+3),0,1);
    // hvor realistisk det er at nå målet: point der mangler ud over denne kamp, og hvor mange hold der skal overhales
    const g2=gap-3,climb=me.p-z.b,real=inside?1:(.4+.6*(g2<=0?1:mine.left>1?clamp(1-g2/(3*(mine.left-1)),0,1):0))/(1+Math.max(0,climb-1)/3);
    const threat=sc.T==='sikret'?0:inside?clamp(1-(gap-3)/(3*mine.left),0,1):1; // hvor truet pladsen er, hvis holdet taber
    let P=now==='åben'?z.w*close*(.45+.55*phase):0,need=null;
    if(now==='åben'){
      if(sc.U==='sikret'){need='Uafgjort er nok';P=Math.max(P,z.w*.8*(.4+.6*threat))}
      else if(sc.U==='umulig'&&sc.V!=='umulig'){need='Skal vinde';P=Math.max(P,z.w*.97*real)}
      else if(sc.T==='umulig'&&sc.U!=='umulig'){need='Må ikke tabe';P=Math.max(P,z.w*.85*real)}
      else if(sc.V==='sikret'){need='Sejr sikrer';P=Math.max(P,z.w*.88*(.4+.6*threat))}}
    // rivaler om grænsen: hold der stadig kan ende på begge sider af den
    const riv=now==='åben'?L.filter(x=>x.id!==T&&statusFor(L,x.id,x.pts,x.left,z.b)==='åben').sort((a,b)=>Math.abs(a.pts-mine.pts)-Math.abs(b.pts-mine.pts)).slice(0,3):[];
    targets.push({lab:z.lab,kind:z.kind,neg:!!z.neg,b:z.b,w:z.w,now,sc,gap,inside,need,P,threat,riv:riv.map(x=>({tn:x.tn||nameOf(ctx,x.id),pts:x.pts,left:x.left,nx:nextIn(cd.sched,x.id,ctx.now)}))})}
  return {type:'liga',pos:me.p,pts:me.pts,pl:me.pl,gd:me.gd,form:me.form||null,n:grp.length,group:me.g||null,left:mine.left,leftSrc,total,phase,targets,src:cd.src}}
function nameOf(ctx,id){for(const f of ctx.fixtures||[]){if(f.h===id)return f.hn;if(f.a===id)return f.an}for(const m of ctx.results||[]){if(m.h===id)return m.hn;if(m.a===id)return m.an}return 'hold '+id}
function nextIn(sched,T,now){if(!sched)return null;const f=sched.find(f=>(f[2]===T||f[3]===T)&&Date.parse(f[1])>=now-3*36e5);return f?{d:f[1],h:f[2],a:f[3],r:f[4]}:null}

/* ---------- knockout (pokal og UEFA-slutspil) ---------- */
function koSit(ctx,fx,T,O){
  const prev=(ctx.results||[]).filter(m=>m.c===fx.code&&((m.h===T&&m.a===O)||(m.h===O&&m.a===T))&&Date.parse(fx.d)-Date.parse(m.d)<45*864e5&&Date.parse(m.d)<Date.parse(fx.d));
  const leg1=prev.sort((a,b)=>Date.parse(b.d)-Date.parse(a.d))[0]||null;
  if(!leg1)return {type:'ko',leg:null};
  const agg=(leg1.h===T?leg1.hg-leg1.ag:leg1.ag-leg1.hg);
  return {type:'ko',leg:2,agg,leg1:`${leg1.hn} ${leg1.hg}-${leg1.ag} ${leg1.an}`}}

/* ---------- motivation 1–10 for ét hold ---------- */
function score(sit){const why=[];
  if(!sit)return {s:null,why:['Ingen komplet tabel eller kampprogram for turneringen – motivation kan ikke beregnes ud fra data.']};
  if(sit.type==='ko'){
    if(sit.leg!==2){why.push('Knockoutkamp: taberen er ude af turneringen.');return {s:8,why,need:'Knockout'}}
    const a=sit.agg;why.push(`Returkamp – første kamp: ${sit.leg1}.`);
    if(a>=3){why.push(`Fører samlet med ${a} mål – kan tillade sig at tabe med op til ${a-1}.`);return {s:4,why,need:`Må tabe med højst ${a-1}`}}
    if(a<=-3){why.push(`Er bagud samlet med ${-a} mål – skal vinde med mindst ${-a} for forlænget spilletid.`);return {s:6,why,need:`Skal vinde med ${-a}+`}}
    if(a>0){why.push(`Fører samlet med ${a} – uafgjort er nok.`);return {s:8,why,need:'Uafgjort er nok'}}
    if(a<0){why.push(`Er bagud samlet med ${-a} – skal vinde.`);return {s:10,why,need:'Skal vinde'}}
    why.push('Samlet uafgjort – vinderen går videre.');return {s:10,why,need:'Skal vinde'}}
  if(sit.nozones)return {s:null,why:[`Nr. ${sit.pos} af ${sit.n} med ${sit.pts} point.`,'Tabellens zoner (Europa, nedrykning m.m.) er ikke hentet endnu – motivationen beregnes først, når de er hentet.']};
  const open=sit.targets.filter(t=>t.now==='åben').sort((a,b)=>b.P-a.P);
  why.push(`Nr. ${sit.pos} af ${sit.n}${sit.group&&sit.n<20?` (${sit.group})`:''} med ${sit.pts} point · ${sit.left} kamp${sit.left===1?'':'e'} tilbage${sit.leftSrc==='beregnet'?' (beregnet ud fra ligaformatet)':''}.`);
  for(const t of sit.targets.filter(t=>t.now!=='åben'&&t.w>=.5))why.push(`${t.now==='sikret'?'Matematisk sikret':'Kan matematisk ikke længere nå'}: ${t.lab}.`);
  if(!open.length){why.push('Intet tabelmæssigt at spille for (alt er matematisk afgjort). Holdet kan stadig spille for præmiepenge, hjemmepublikum eller pladser på holdet – det kan ikke måles i data.');return {s:3,why,need:'Intet afgørende'}}
  for(const t of open.slice(0,3)){const g=t.gap;
    why.push(`Åben: ${t.lab} – ${t.inside?(g>0?`${g} point foran første hold udenfor`:'lige på point med første hold udenfor'):(g>0?`${g} point efter sidste hold indenfor`:'lige på point med sidste hold indenfor')}${t.need?` · ${t.need.toLowerCase()} i denne kamp`:''}.`)}
  const P=Math.min(1,open[0].P+.2*(open[1]?open[1].P:0)),s=clamp(Math.round(3+7*P),3,10);
  const top=open.find(t=>t.need&&t.P>=open[0].P*.8)||null;
  return {s,why,need:top?`${top.need} (${top.lab.replace(/ \(.*\)$/,'')})`:'Kampen afgør ikke noget alene',top}}

/* ---------- rotation, skader, karantænefare, kampprogram ---------- */
function upcoming(ctx,fx,T){const out=[];
  for(const [cid,L] of Object.entries(ctx.sched||{}))for(const f of L){if(f[0]===fx.id||(f[2]!==T&&f[3]!==T))continue;const t=Date.parse(f[1]);if(t>Date.parse(fx.d)&&t-Date.parse(fx.d)<=5*864e5)out.push({d:f[1],cid:+cid,days:Math.round((t-Date.parse(fx.d))/864e5*10)/10})}
  for(const f of ctx.fixtures||[]){if(f.id===fx.id||(f.h!==T&&f.a!==T))continue;const t=Date.parse(f.d);if(t>Date.parse(fx.d)&&t-Date.parse(fx.d)<=5*864e5&&!out.some(x=>x.d===f.d))out.push({d:f.d,cid:f.code,days:Math.round((t-Date.parse(fx.d))/864e5*10)/10,cup:f.cup})}
  return out.sort((a,b)=>Date.parse(a.d)-Date.parse(b.d))}
function rotation(ctx,fx,T,m,rest){const why=[];let pts=0;
  const lu=fx.lu&&fx.lu[String(T)];
  if(m.s!=null&&m.s<=3){pts+=2;why.push('Lidt på spil i kampen.')}
  const nx=upcoming(ctx,fx,T)[0];
  if(nx){const big=RULES[nx.cid]&&RULES[nx.cid].uefa||nx.cup,thisBig=RULES[fx.code]&&RULES[fx.code].uefa||fx.cup;
    const nm=compName(ctx,nx.cid);
    if(nx.days<=4){pts+=big&&!thisBig?2:1;why.push(`Næste kamp om ${dk(nx.days)} dage${nm?` (${nm})`:''}${big&&!thisBig?' – en turnering holdet kan prioritere højere':''}.`)}}
  if(fx.cup&&ctx.table){const O=T===fx.h?fx.a:fx.h,lt=x=>ctx.table[String(x)],top=r=>r&&!(RULES[r.c]&&RULES[r.c].uefa);
    if(top(lt(T))&&!top(lt(O))){pts+=2;why.push('Pokalkamp mod et hold uden for de ligaer, appen følger – favoritter roterer ofte i den slags kampe.')}}
  if(rest!=null&&rest<=3){pts+=1;why.push(`Kun ${rest} dages hvile siden sidste kamp.`)}
  const lvl=lu?'Kendt':pts>=3?'Høj':pts>=2?'Middel':'Lav';
  if(lu)why.unshift('Startopstillingen er offentliggjort – rotationen er kendt.');
  return {lvl,why,next:nx?{d:nx.d,cid:nx.cid,days:nx.days,lg:compName(ctx,nx.cid)}:null}}
function compName(ctx,cid){const R=RULES[cid];if(R&&R.n)return R.n;const f=(ctx.fixtures||[]).find(f=>f.code===cid);return f?f.lg:null}
function absences(ctx,fx,T){const inj=(fx.inj||[]).filter(x=>x.t===T),pl=(ctx.players&&ctx.players[String(T)])||[];
  const key=new Set(pl.slice().sort((a,b)=>b.min-a.min).slice(0,11).map(p=>p.n));
  const out=inj.map(x=>({n:x.n,r:x.r,y:x.y,key:key.has(x.n)}));
  const yc=pl.filter(p=>p.yc>=4&&!inj.some(x=>x.n===p.n)).sort((a,b)=>b.yc-a.yc).slice(0,4).map(p=>({n:p.n,yc:p.yc}));
  return {inj:out,yc,hasInj:!!fx.inj,hasPl:pl.length>0}}

/* ---------- hele analysen for én kamp ---------- */
// ctx: {stand, sched, table, results, players, fixtures, now}
function analyze(fx,ctx){
  const R=RULES[fx.code]||{},cd=compData(ctx,fx.code);
  const rnd=cd&&cd.sched?((cd.sched.find(f=>f[0]===fx.id)||[])[4]||''):'';
  const koRound=/round of|play[- ]?offs?$|knockout|final|quarter|semi|1\/\d/i.test(rnd)&&!/league|regular|stage -|championship round|relegation round/i.test(rnd);
  const isLeague=!!cd&&!fx.cup&&!koRound&&cd.rows.some(r=>r.team===fx.h)&&cd.rows.some(r=>r.team===fx.a);
  const cupGroup=fx.cup&&/group/i.test(rnd);
  const sitOf=(T,O)=>isLeague?leagueSit(ctx,fx,T,O,cd):((fx.cup&&!cupGroup)||koRound)?koSit(ctx,fx,T,O):null;
  const sh=sitOf(fx.h,fx.a),sa=sitOf(fx.a,fx.h),mh=score(sh),ma=score(sa);
  const h={...mh,sit:sh,rot:rotation(ctx,fx,fx.h,mh,fx.rh),abs:absences(ctx,fx,fx.h)},a={...ma,sit:sa,rot:rotation(ctx,fx,fx.a,ma,fx.ra),abs:absences(ctx,fx,fx.a)};
  const S=[h.s,a.s].filter(x=>x!=null),mx=S.length?Math.max(...S):null;
  const decisive=[h,a].some(t=>t.top&&t.top.w>=.7&&(/Skal vinde|Må ikke tabe/.test(t.top.need||'')||(/Sejr sikrer|Uafgjort er nok/.test(t.top.need||'')&&t.top.threat>=.7)))||[h,a].some(t=>t.sit&&t.sit.type==='ko'&&t.sit.leg===2&&Math.abs(t.sit.agg)<=1);
  const imp=mx==null?null:decisive?'Afgørende':mx>=8?'Høj':mx>=6?'Middel':'Lav';
  const intens=S.length?clamp(Math.round(S.reduce((x,y)=>x+y,0)/S.length+(imp==='Afgørende'?1:0)),1,10):null;
  const intF=intens==null?1:+clamp(.9+.25*(intens-3)/7,.9,1.15).toFixed(3);
  const tact=[[fx.hn,h],[fx.an,a]].map(([n,t])=>({n,txt:tactic(t)}));
  const res={v:1,src:cd?cd.src:null,comp:{n:R.n||fx.lg,tb:R.tb||null,src:R.src||null,split:R.split||null,type:isLeague?'liga':'ko'},h,a,imp,int:intens,intF,tact};
  res.markets=marketNotes(fx,res);res.notes=notes(fx,res);
  return res}
function tactic(t){const n=t.need||'';
  if(t.s==null)return 'Kan ikke vurderes – mangler data.';
  if(/^Skal vinde/.test(n))return 'Skal vinde: forventes at tage flere chancer, især hvis det står lige sent i kampen.';
  if(/^Uafgjort er nok/.test(n))return 'Uafgjort er nok: kan vælge en forsigtig tilgang med lavere tempo og færre spillere frem.';
  if(/^Må ikke tabe/.test(n))return 'Må ikke tabe: forventes at spille kontrolleret og undgå unødig risiko.';
  if(/^Må tabe/.test(n))return 'Har et komfortabelt forspring: kan spille på resultatet og rotere.';
  if(t.s<=3)return 'Lidt på spil: risiko for lavere intensitet og udskiftninger i startopstillingen.';
  if(t.s>=8)return 'Meget på spil: høj intensitet og pres forventes.';
  return 'Normal kamp: tabellen giver ingen grund til en særlig taktisk tilgang.'}
function marketNotes(fx,m){const out=[],h=m.h,a=m.a,nh=fx.hn,na=fx.an;
  if(h.s!=null&&a.s!=null){
    if(h.s<=3&&a.s>=8)out.push(`1X2: ${nh} har lidt på spil mod et motiveret hold – modellen fravælger spil på at ${nh} vinder eller scorer.`);
    if(a.s<=3&&h.s>=8)out.push(`1X2: ${na} har lidt på spil mod et motiveret hold – modellen fravælger spil på at ${na} vinder eller scorer.`);
    const needs=[h.need||'',a.need||''];
    if(needs.some(x=>/^Uafgjort er nok/.test(x))&&needs.some(x=>/^Skal vinde/.test(x)))out.push('Mål og kort: det ene hold kan nøjes med uafgjort, det andet skal vinde – typisk lukket start og stigende pres og flere frispark sent i kampen.');
    else if(needs.every(x=>/^Skal vinde/.test(x)))out.push('Mål: begge skal vinde – en åben kamp er mere sandsynlig end normalt, men det er en tendens, ikke en målt effekt.');
    if(m.int!=null)out.push(`Kort og frispark: forventet intensitet ${m.int}/10 – dommermodellen bruger intensitetsfaktoren ${dk(m.intF.toFixed(2))} på forventede kort og frispark.`)}
  for(const [n,t] of [[nh,h],[na,a]])if(t.rot.lvl==='Høj')out.push(`Spillerspil: ${n} har høj rotationsrisiko – spillerspil på holdet fravælges, indtil startopstillingen er kendt.`);
  if(!out.length)out.push('Ingen særlig effekt på markederne ud fra kampens betydning.');
  return out}
function notes(fx,m){const out=[];
  if(m.comp.split)out.push(`Format: ${m.comp.split}. Sikret/ude gælder pladsen efter grundspillet.`);
  if(m.comp.tb)out.push(`Ved lige point: ${m.comp.tb}. Kilde: ${m.comp.src}.`);
  else if(m.comp.type==='liga')out.push('Tiebreak-reglerne for denne liga er ikke kontrolleret automatisk – derfor regnes lige point altid som usikkert.');
  if(m.src==='table')out.push('Kampprogrammet er ikke hentet endnu – antal kampe tilbage er beregnet ud fra ligaformatet.');
  out.push('Sikret/umulig er regnet konservativt: alle andre kampe (også dem der spilles samtidig) antages at falde værst/bedst ud for holdet.');
  out.push('Trænerudtalelser om rotation findes ikke i datakilderne – tjek pressemødet før spil på enkelte spillere.');
  return out}

/* ---------- visning (index.html) ---------- */
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function badge(fx){const m=fx.mot;if(!m||m.h.s==null&&m.a.s==null)return '';
  return `<div class="motl">Motivation <b>${m.h.s??'–'}/10</b> – <b>${m.a.s??'–'}/10</b>${m.imp?` · Betydning <b>${m.imp}</b>`:''}</div>`}
function html(fx){const m=fx.mot;if(!m)return '';
  const team=(n,t)=>`<div class="motm"><div class="motn"><b>${esc(n)}</b><span class="mots${t.s>=8?' hi':t.s!=null&&t.s<=3?' lo':''}">${t.s!=null?t.s+'/10':'–'}</span></div>
    <div class="motr">${esc(t.need||'')}</div><ul class="motw">${t.why.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>
    <div class="motr">Rotation: <b>${t.rot.lvl}</b>${t.rot.why.length?` – ${esc(t.rot.why.join(' '))}`:''}</div>
    ${t.abs.inj.length?`<div class="motr">Fravær: ${t.abs.inj.slice(0,6).map(x=>esc(x.n)+(x.key?' <b>(nøglespiller)</b>':'')+(x.y==='Questionable'?' (tvivlsom)':'')).join(', ')}</div>`:t.abs.hasInj?'<div class="motr">Ingen kendte skader eller karantæner.</div>':'<div class="motr">Skader er ikke hentet endnu.</div>'}
    ${t.abs.yc.length?`<div class="motr">Mange gule kort i sæsonen (karantænefare – tjek grænsen): ${t.abs.yc.map(x=>esc(x.n)+' '+x.yc).join(', ')}</div>`:''}
    ${riv(t)}</div>`;
  return `<section class="mvsec" id="mv-mot"><h3>Kampmotivation</h3>
  <div class="motk"><span>Kampens betydning <b>${m.imp||'ukendt'}</b></span>${m.int!=null?`<span>Forventet intensitet <b>${m.int}/10</b></span>`:''}<span>${esc(m.comp.n||'')}</span></div>
  <div class="motg">${team(fx.hn,m.h)}${team(fx.an,m.a)}</div>
  <h4>Forventet taktisk tilgang</h4><ul class="motw">${m.tact.map(x=>`<li><b>${esc(x.n)}:</b> ${esc(x.txt)}</li>`).join('')}</ul>
  <h4>Betydning for bettingmarkederne</h4><ul class="motw">${m.markets.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
  <details class="more"><summary>Regler og forbehold</summary><ul class="motw">${m.notes.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></details></section>`}
function riv(t){const tg=t.top||(t.sit&&t.sit.targets&&t.sit.targets.filter(x=>x.now==='åben'&&x.riv.length&&x.w>=.5).sort((a,b)=>b.P-a.P)[0]);if(!tg||!tg.riv||!tg.riv.length)return '';
  return `<div class="motr">Konkurrenter om ${esc(tg.lab.replace(/ \(.*\)$/,''))}: ${tg.riv.map(r=>`${esc(r.tn)} ${r.pts} p (${r.left} tilbage)`).join(', ')}</div>`}

return {RULES,UEFA_ZONES,zoneKind,zonesOf,statusFor,leagueSit,koSit,score,analyze,tactic,html,badge};
});
