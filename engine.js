/* Top Trends – analyse og udvælgelse af spil, uden DOM.
   Bruges af index.html (window.TTE) og af scripts i GitHub Actions (require/import), så siden og historikken
   altid vælger de samme spil. Ret logikken her – ikke i index.html.
   Efter en ændring: kør testene (node --test tests/*.test.mjs) og hæv ?v= på <script src="engine.js?v=…"> i index.html,
   så browsere ikke bruger en gammel kopi. Ændrer du bevidst hvilke spil der vælges, skal facit i tests/fixtures/expected.json opdateres. */
(function(root,factory){const M=typeof module==='object'&&module.exports?require('./motivation.js'):root.TTM;const E=factory(M);if(typeof module==='object'&&module.exports)module.exports=E;else root.TTE=E})(typeof self!=='undefined'?self:globalThis,function(TTM){

const dk=x=>String(x).replace('.',',');
const gfor=(m,T)=>m.h===T?m.hg:m.ag, gag=(m,T)=>m.h===T?m.ag:m.hg, tot=m=>m.hg+m.ag;
const sOf=(m,S)=>S[m.id];
const firstOf=(m,S)=>{const s=sOf(m,S);return s?s.f:null};
const cornOf=(m,S)=>{const s=sOf(m,S);return s?s.c:null};
const cardOf=(m,S)=>{const s=sOf(m,S);return s?s.k:null};
const PROPS={
  sc:{own:(m,S,T)=>gfor(m,T)>0,mir:(m,S,T)=>gag(m,T)>0},
  nl:{own:(m,S,T)=>gfor(m,T)>=gag(m,T),mir:(m,S,T)=>gfor(m,T)<=gag(m,T)},
  win:{own:(m,S,T)=>gfor(m,T)>gag(m,T),mir:(m,S,T)=>gfor(m,T)<gag(m,T)},
  sc2:{own:(m,S,T)=>gfor(m,T)>=2,mir:(m,S,T)=>gag(m,T)>=2},
  fs:{own:(m,S,T)=>{const f=firstOf(m,S);return f==null?null:f===T},mir:(m,S,T)=>{const f=firstOf(m,S);return f==null?null:(f!==0&&f!==T)}}
};
const MK=[];
const addM=(id,grp,L,test)=>MK.push({id,grp,type:'m',L,test});
const addT=(id,grp,L,subj,prop)=>MK.push({id,grp,type:'t',L,subj,prop});
addM('o15','ou',()=> 'Over 1,5 mål i kampen',m=>tot(m)>=2);
addM('o25','ou',()=> 'Over 2,5 mål i kampen',m=>tot(m)>=3);
addM('u25','ou',()=> 'Under 2,5 mål i kampen',m=>tot(m)<=2);
addM('u35','ou',()=> 'Under 3,5 mål i kampen',m=>tot(m)<=3);
addM('btts','btts',()=> 'Begge hold scorer: Ja',m=>m.hg>0&&m.ag>0);
addM('bttsn','btts',()=> 'Begge hold scorer: Nej',m=>!(m.hg>0&&m.ag>0));
addT('hs','maal',f=>`${f.hn} scorer (over 0,5)`,'H','sc');
addT('as','maal',f=>`${f.an} scorer (over 0,5)`,'A','sc');
addT('hf','maal',f=>`${f.hn} scorer først`,'H','fs');
addT('af','maal',f=>`${f.an} scorer først`,'A','fs');
addT('w1','res',f=>`${f.hn} vinder`,'H','win');
addT('w2','res',f=>`${f.an} vinder`,'A','win');
addT('h15','maal',f=>`${f.hn} over 1,5 mål (egne mål)`,'H','sc2');
addT('a15','maal',f=>`${f.an} over 1,5 mål (egne mål)`,'A','sc2');
addT('1x','res',f=>`${f.hn} taber ikke (1X)`,'H','nl');
addT('x2','res',f=>`${f.an} taber ikke (X2)`,'A','nl');
for(const l of [8.5,9.5,10.5]){
  addM('co'+l,'hk',()=>`Over ${dk(l)} hjørnespark i kampen`,(m,S)=>{const c=cornOf(m,S);return c==null?null:c>l});
  addM('cu'+l,'hk',()=>`Under ${dk(l)} hjørnespark i kampen`,(m,S)=>{const c=cornOf(m,S);return c==null?null:c<l});
}
for(const l of [3.5,4.5,5.5]){
  addM('ko'+l,'hk',()=>`Over ${dk(l)} kort i kampen`,(m,S)=>{const c=cardOf(m,S);return c==null?null:c>l});
  addM('ku'+l,'hk',()=>`Under ${dk(l)} kort i kampen`,(m,S)=>{const c=cardOf(m,S);return c==null?null:c<l});
}
// Øvrige halve mållinjer (o05 … u55). Kun til value-bets fra Pinnacle-scannet i deep.py: de bliver ikke streak-kandidater
// (scan:true), så High probability og Dagens 10 er uændrede, men siden kan nu vise value på fx over 3,5 mål.
for(const l of [0.5,1.5,2.5,3.5,4.5,5.5])for(const dir of ['o','u']){const id=dir+String(l).replace('.','');if(MK.some(m=>m.id===id))continue;
  MK.push({id,grp:'ou',type:'m',scan:true,L:()=>`${dir==='o'?'Over':'Under'} ${dk(l)} mål i kampen`,test:m=>dir==='o'?tot(m)>l:tot(m)<l})}
const NOTE={sc:['scorer','lukker mål ind'],nl:['taber ikke','vinder ikke'],fs:['scorer først','modstander scorer først'],win:['vinder','taber'],sc2:['scorer 2+','lukker 2+ ind']};
const tcOwn=(m,S,T)=>{const s=sOf(m,S);return s&&s.cs?s.cs[m.h===T?0:1]:null};
const tcOpp=(m,S,T)=>{const s=sOf(m,S);return s&&s.cs?s.cs[m.h===T?1:0]:null};
for(const side of ['H','A'])for(const l of [3.5,4.5,5.5,6.5])for(const dir of ['o','u'])
  MK.push({id:(side==='H'?'h':'a')+'c'+dir+l,grp:'hk',type:'tc',subj:side,line:l,dir,L:f=>`${side==='H'?f.hn:f.an} ${dir==='o'?'over':'under'} ${dk(l)} egne hjørnespark`});
const W={A:.22,B:.22,C:.2,D:.2,E:.16,P:.22,R:0,K:.3}; // R (dommerens rå hitrate) vises, men tæller i kortmodellen K – ikke to gange
const YEAR=31557600000;

function poissonModel(lh,la){
  const pf=(l,k)=>{let p=Math.exp(-l);for(let i=1;i<=k;i++)p*=l/i;return p};
  const ph=[],pa=[];for(let k=0;k<=10;k++){ph.push(pf(lh,k));pa.push(pf(la,k))}
  let o15=0,o25=0,u35=0,bt=0,hw=0,dr=0,aw=0;
  for(let i=0;i<=10;i++)for(let j=0;j<=10;j++){const p=ph[i]*pa[j],t=i+j;if(t>=2)o15+=p;if(t>=3)o25+=p;if(t<=3)u35+=p;if(i>0&&j>0)bt+=p;if(i>j)hw+=p;else if(i===j)dr+=p;else aw+=p}
  return {o15,o25,u25:1-o25,u35,btts:bt,bttsn:1-bt,hs:1-ph[0],as:1-pa[0],h15:1-ph[0]-ph[1],a15:1-pa[0]-pa[1],w1:hw,w2:aw,'1x':hw+dr,x2:aw+dr};
}
function teamModel(results,code,H,A){
  const L=results.filter(m=>m.c===code);if(L.length<30)return null;
  const Lh=L.reduce((s,m)=>s+m.hg,0)/L.length,La=L.reduce((s,m)=>s+m.ag,0)/L.length;
  const k=4,rate=(arr,f,avg)=>(arr.reduce((s,m)=>s+f(m),0)+k*avg)/(arr.length+k);
  const hH=L.filter(m=>m.h===H),aA=L.filter(m=>m.a===A);if(hH.length<3||aA.length<3)return null;
  const attH=rate(hH,m=>m.hg,Lh)/Lh,defH=rate(hH,m=>m.ag,La)/La,attA=rate(aA,m=>m.ag,La)/La,defA=rate(aA,m=>m.hg,Lh)/Lh;
  const lh=Lh*attH*defA,la=La*attA*defH;
  return {lh,la,pm:poissonModel(lh,la)};
}
function computeBase(items,S){
  const seen=new Map();
  for(const it of items)for(const m of [...it.hh,...it.ah,...it.h2])seen.set(m.id,m);
  const ms=[...seen.values()],base={};
  for(const mk of MK){
    let k=0,n=0;
    for(const m of ms){
      if(mk.type==='m'){const v=mk.test(m,S);if(v==null)continue;n++;if(v)k++}
      else if(mk.type==='tc')for(const T of [m.h,m.a]){const c=tcOwn(m,S,T);if(c==null)continue;n++;if(mk.dir==='o'?c>mk.line:c<mk.line)k++}
      else for(const T of [m.h,m.a]){const v=PROPS[mk.prop].own(m,S,T);if(v==null)continue;n++;if(v)k++}
    }
    const raw=n?k/n:.5, r=n>=30?raw:(raw*n+.5*(30-n))/30;
    base[mk.id]={rate:Math.min(.95,Math.max(.05,r)),n,raw};
  }
  return base;
}

function evalRec(mk,m,S,c,H,A){
  if(mk.type==='m')return mk.test(m,S);
  if(mk.type==='tc'){const subj=mk.subj==='H'?H:A,v=(c.T==null||c.T===subj)?tcOwn(m,S,subj):tcOpp(m,S,c.T);return v==null?null:(mk.dir==='o'?v>mk.line:v<mk.line)}
  const subj=mk.subj==='H'?H:A, P=PROPS[mk.prop];
  if(c.T==null)return P.own(m,S,subj);
  return c.T===subj?P.own(m,S,c.T):P.mir(m,S,c.T);
}

function analyzeMatch(it,S,base,good){
  const fx=it.fx,H=fx.h,A=fx.a,now=Date.parse(fx.d);
  const src=[
    {key:'A',label:`${fx.hn} – seneste 10`,recs:it.hh.slice(0,10),T:H},
    {key:'C',label:`${fx.hn} hjemme`,recs:it.hh.filter(m=>m.h===H).slice(0,10),T:H},
    {key:'B',label:`${fx.an} – seneste 10`,recs:it.ah.slice(0,10),T:A},
    {key:'D',label:`${fx.an} ude`,recs:it.ah.filter(m=>m.a===A).slice(0,10),T:A},
    {key:'E',label:'Indbyrdes opgør (maks. 3 år)',recs:it.h2.filter(m=>now-Date.parse(m.d)<=3*YEAR).slice(0,8),T:null}];
  const out=[];
  for(const mk of MK){
    const b=base[mk.id].rate;
    const comps=src.map(c=>{
      const seq=[];let wk=0,wn=0;
      for(const m of c.recs){
        const v=evalRec(mk,m,S,c,H,A);if(v==null)continue;
        seq.push(v);
        const w=c.key==='E'?Math.exp(-Math.max(0,(now-Date.parse(m.d))/YEAR)/2):1;
        wn+=w;if(v)wk+=w;
      }
      const n=seq.length,k=seq.filter(Boolean).length;let streak=0;for(const v of seq){if(v)streak++;else break}
      let label=c.label;
      if(mk.type==='t'&&c.T!=null){const subj=mk.subj==='H'?H:A,own=c.T===subj;label+=' · '+NOTE[mk.prop][own?0:1]}
      return {key:c.key,label,k,n,rate:n?k/n:null,wk,wn,streak,seq};
    });
    const km=/^k[ou]/.test(mk.id)?cardModel(it):null,pK=km?cardMarketP(km,mk.id):null;
    if(pK!=null)comps.push({key:'K',label:km.ref&&km.ref.n?`Kortmodel (hold + dommer ${it.fx.ref})`:'Kortmodel (hold, ingen dommerdata)',k:Math.round(pK*10),n:10,rate:pK,wk:pK*10,wn:10,streak:0,seq:[],model:true});
    if(it.refK&&it.refK.length>=5&&/^k[ou]/.test(mk.id)){const l=parseFloat(mk.id.slice(2)),seq=it.refK.map(v=>mk.id[1]==='o'?v>l:v<l),k=seq.filter(Boolean).length;
      comps.push({key:'R',label:`Dommer ${it.fx.ref}`,k,n:seq.length,rate:k/seq.length,wk:k,wn:seq.length,streak:0,seq,ref:true})}
    if(it.model&&it.model.pm&&it.model.pm[mk.id]!=null){const pr=it.model.pm[mk.id];
      comps.push({key:'P',label:'Målmodel (Poisson)',k:Math.round(pr*10),n:10,rate:pr,wk:pr*10,wn:10,streak:0,seq:[],model:true})}
    let num=0,den=0;
    for(const c of comps){if(!c.n)continue;const pi=(c.wk+2*b)/(c.wn+2),w=W[c.key]*c.wn/(c.wn+4);num+=w*pi;den+=w}
    const p=den?num/den:b;
    const valid=comps.filter(c=>c.n>=4);
    const support=valid.filter(c=>c.rate>=b+.05).length;
    const against=valid.filter(c=>c.rate<=b-.10||c.rate<=p-.40);
    const z=(p-b)/Math.sqrt(b*(1-b));
    const cons=valid.length?support/valid.length:0;
    const N=comps.filter(c=>'ABE'.includes(c.key)).reduce((s,c)=>s+c.n,0);
    const rel=Math.min(1,N/24);
    let sc=100*(.5*Math.min(1,Math.max(0,z)/.6)+.3*cons+.2*rel);
    sc*=Math.max(.4,1-.12*against.length);
    if(valid.length<3)sc*=.7;
    const score=Math.max(1,Math.min(100,Math.round(sc)));
    const gv=good&&good.bets&&good.bets[`${fx.id}|${mk.id}`],isVal=!!(gv&&gv.cats&&gv.cats.includes('value')),elig=mk.scan?isVal:(score>=60&&p>=.6&&support>=3&&z>=.2)||isVal; // value-bets fra Pinnacle-scannet (deep.py) vises også uden streak-krav
    const mv=motVeto(fx,mk.id);
    out.push({id:mk.id,grp:mk.grp,label:mk.L(fx),p,base:b,score,elig:elig&&!mv,...(mk.scan?{scan:true}:{}),support,valid:valid.length,against,comps,N,...(mv?{motVeto:mv}:{})});
  }
  out.sort((a,b)=>b.score-a.score||b.p-a.p);
  return out;
}

/* Kampmotivation (motivation.js) i udvælgelsen: spil på at et hold vinder/scorer/ikke taber fravælges, når holdet har
   højst 3/10 i motivation og modstanderen mindst 8/10 (fx allerede sikret mod et hold der skal vinde). */
const MOTSIDE={w1:'h',hs:'h',hf:'h',h15:'h','1x':'h',w2:'a',as:'a',af:'a',a15:'a',x2:'a'};
function motVeto(fx,id){const m=fx.mot,sd=MOTSIDE[id];if(!m||!sd)return null;const me=m[sd],op=m[sd==='h'?'a':'h'];
  if(me.s!=null&&op.s!=null&&me.s<=3&&op.s>=8)return `${sd==='h'?fx.hn:fx.an} har ${me.s}/10 i motivation mod ${op.s}/10`;return null}
const motRot=(fx,T)=>{const m=fx.mot;if(!m)return false;const t=T===fx.h?m.h:m.a;return t.rot&&t.rot.lvl==='Høj'};
function teamStreaks(hist,T,S){
  const r=hist.slice(0,10),P=[
    ['Mere end 2,5 mål',m=>tot(m)>=3],['Mindre end 2,5 mål',m=>tot(m)<=2],
    ['Begge hold scorer',m=>m.hg>0&&m.ag>0],['Ikke begge hold scorer',m=>!(m.hg>0&&m.ag>0)],
    ['Scorer',m=>gfor(m,T)>0],['Scorer ikke',m=>gfor(m,T)===0],
    ['Sejre',m=>gfor(m,T)>gag(m,T)],['Ingen nederlag',m=>gfor(m,T)>=gag(m,T)],
    ['Nederlag',m=>gfor(m,T)<gag(m,T)],['Ingen sejre',m=>gfor(m,T)<=gag(m,T)],
    ['Holder buret rent',m=>gag(m,T)===0],['Lukker mål ind',m=>gag(m,T)>0],
    ['Scorer først',m=>{const f=firstOf(m,S);return f==null?null:f===T}],
    ['Over 9,5 hjørnespark',m=>{const c=cornOf(m,S);return c==null?null:c>9.5}],['Under 9,5 hjørnespark',m=>{const c=cornOf(m,S);return c==null?null:c<9.5}],
    ['Over 4,5 kort',m=>{const c=cardOf(m,S);return c==null?null:c>4.5}],['Under 4,5 kort',m=>{const c=cardOf(m,S);return c==null?null:c<4.5}]];
  const res=[];
  for(const [lab,f] of P){
    const seq=r.map(f).filter(v=>v!=null),n=seq.length,k=seq.filter(Boolean).length;
    let st=0;for(const v of seq){if(v)st++;else break}
    if(n>=5&&k/n>=.7)res.push({lab,k,n,st});
  }
  return res.sort((a,b)=>b.k/b.n-a.k/a.n||b.st-a.st);
}

/* ---------- dommeranalyse: kort og frispark ----------
   Forventede kort og frispark (fouls) i en kamp = ligaens snit (hjemme/ude) × holdenes egne tal × modstanderens tal
   × dommerens faktor × kampens intensitet. Alle faktorer krympes mod ligasnittet, så små stikprøver ikke dominerer:
   faktor = (sum + k × snit) / (n + k) / snit. Dommerens faktor er snittet af (kort i kampen / ligasnittet i den turnering)
   over hans kampe, krympet med kR. Antal kort/frispark følger en negativ binomialfordeling (varians = μ + μ²/r).
   kT, kR og r er fundet ved walk-forward-kalibrering på afsluttede kampe (scripts/kortkalib.mjs → kortkalib.json).
   Intensitet: fx.mot.intF fra motivationsanalysen (1,0 hvis den mangler). Frispark = fouls i API-Footballs statistik. */
// Standard = walk-forward-fit 9. dec. 2026 (979 kampe). Workflowet kører kalibreringen igen ved hver opdatering og lægger
// de nye parametre i data_af.json (kcal); de bruges, når de bygger på mindst 300 kampe.
const KCAL={k:{kT:50,kR:15,r:100},fo:{kT:10,kR:25,r:100}};
const kcalOf=d=>{const c=d&&d.kcal,ok=x=>x&&[x.kT,x.kR,x.r].every(v=>typeof v==='number'&&v>0);return c&&c.n>=300&&ok(c.k)&&ok(c.fo)?{k:c.k,fo:c.fo,n:c.n,date:c.date}:KCAL};
const REFMIN=8; // mindst 8 dommerkampe med kortdata, før et kortspil kan anbefales
const KLINES=[2.5,3.5,4.5,5.5,6.5],FLINES=[18.5,20.5,22.5,24.5,26.5];
// Statistik uden data (alle skud og fouls 0) tæller som manglende, ikke som 0 kort
const kOk=s=>!!(s&&s.ks&&!(s.fo&&s.fo[0]+s.fo[1]===0&&(!s.sh||s.sh[0]+s.sh[1]===0)));
function nbOver(mu,r,line){if(!(mu>0))return 0;const q=mu/(r+mu);let p=Math.pow(r/(r+mu),r),cdf=0;
  for(let x=0;x<=Math.floor(line);x++){cdf+=p;p*=(x+r)/(x+1)*q}return Math.min(1,Math.max(0,1-cdf))}
// Ligasnit pr. turnering (og 'all'): kort og frispark for hjemme- og udehold. Små turneringer blandes med det samlede snit.
function leagueCards(results,S){const acc={};
  for(const m of results){const s=S[m.id];if(!kOk(s))continue;for(const c of [m.c,'all']){if(c==null)continue;const a=acc[c]||(acc[c]={nk:0,kh:0,ka:0,nf:0,fh:0,fa:0});
    if(s.ks){a.nk++;a.kh+=s.ks[0];a.ka+=s.ks[1]}if(s.fo){a.nf++;a.fh+=s.fo[0];a.fa+=s.fo[1]}}}
  const all=acc.all||{nk:0,kh:0,ka:0,nf:0,fh:0,fa:0},AK=all.nk?[all.kh/all.nk,all.ka/all.nk]:[2.1,2.3],AF=all.nf?[all.fh/all.nf,all.fa/all.nf]:[11.5,11.8];
  const out={};for(const [c,a] of Object.entries(acc))out[c]={nk:a.nk,nf:a.nf,kh:(a.kh+30*AK[0])/(a.nk+30),ka:(a.ka+30*AK[1])/(a.nk+30),fh:(a.fh+30*AF[0])/(a.nf+30),fa:(a.fa+30*AF[1])/(a.nf+30)};
  out._all={nk:all.nk,nf:all.nf,kh:AK[0],ka:AK[1],fh:AF[0],fa:AF[1]};return out}
const lgOf=(LC,c)=>LC[c]||LC._all;
// Et holds kort- og frisparksprofil i de seneste n kampe med statistik: egne kort, modstanderens kort, begåede og tilkendte frispark.
function teamCardProfile(hist,T,S,n=10){const o={nk:0,own:0,prov:0,nf:0,fo:0,fd:0};
  for(const m of hist.slice(0,n)){const s=S[m.id];if(!kOk(s))continue;const i=m.h===T?0:1;if(s.ks){o.nk++;o.own+=s.ks[i];o.prov+=s.ks[1-i]}if(s.fo){o.nf++;o.fo+=s.fo[i];o.fd+=s.fo[1-i]}}return o}
// Kernen i modellen (bruges også af kalibreringen): L={h,a} ligasnit, th/ta={n,own,prov}, ref={n,rs} (rs = sum af kampforhold)
function cardLambda(L,th,ta,ref,P,intF){const Lt=(L.h+L.a)/2,f=(s,n)=>(s+P.kT*Lt)/(n+P.kT)/Lt;
  const fhO=f(th.own,th.n),fhP=f(th.prov,th.n),faO=f(ta.own,ta.n),faP=f(ta.prov,ta.n),fR=ref&&ref.n?(ref.rs+P.kR)/(ref.n+P.kR):1,i=intF||1;
  const lh=L.h*fhO*faP*fR*i,la=L.a*faO*fhP*fR*i;return {lh,la,mu:lh+la,fR,fhO,fhP,faO,faP}}
const seasonStart=(d,code)=>{const t=new Date(d),y=t.getUTCFullYear();return code===103?Date.UTC(y,0,1):Date.UTC(t.getUTCMonth()>=6?y:y-1,6,1)};
// Dommerens kampe (nyeste først) som rækker med kort, gule, røde, frispark, straffespark og korttidspunkter.
function refRows(d,S,name,byId){if(!name)return [];const ids=new Set(((d.refs||{})[name])||[]);
  for(const m of d.results)if(m.ref===name)ids.add(m.id);
  const rows=[];for(const id of ids){const m=byId.get(id),s=S[id];if(!m||!kOk(s))continue;
    rows.push({id,d:m.d,c:m.c,lg:m.lg,h:m.h,a:m.a,hn:m.hn,an:m.an,k:s.k,ks:s.ks,y:s.yc?s.yc[0]+s.yc[1]:null,r:s.rc?s.rc[0]+s.rc[1]:null,fo:s.fo?s.fo[0]+s.fo[1]:null,fos:s.fo,pen:s.pen??null,kb:s.kb||null})}
  return rows.sort((a,b)=>Date.parse(b.d)-Date.parse(a.d)).slice(0,30)}
const avgOf=(L,f)=>{const v=L.map(f).filter(x=>x!=null);return v.length?{v:v.reduce((a,b)=>a+b,0)/v.length,n:v.length}:null};
const shareOf=(L,f)=>{const v=L.map(f).filter(x=>x!=null);return v.length?{v:v.filter(Boolean).length/v.length,k:v.filter(Boolean).length,n:v.length}:null};
// Sammenfatning af dommerens statistik til analysen. Felter er null, når data mangler – intet gættes.
function refSummary(rows,fx,LC){const ss=seasonStart(fx.d,fx.code),sea=rows.filter(r=>Date.parse(r.d)>=ss),comp=rows.filter(r=>r.c===fx.code),wf=rows.filter(r=>r.fo!=null);
  const blk=L=>L.length?{n:L.length,k:avgOf(L,r=>r.k),y:avgOf(L,r=>r.y),r:avgOf(L,r=>r.r),fo:avgOf(L,r=>r.fo)}:null;
  const kbN=rows.filter(r=>r.kb),kbT=kbN.reduce((a,r)=>[a[0]+r.kb[0],a[1]+r.kb[1],a[2]+r.kb[2]],[0,0,0]),kbS=kbT[0]+kbT[1]+kbT[2];
  const lk=r=>{const l=lgOf(LC,r.c);return l.kh+l.ka},lf=r=>{const l=lgOf(LC,r.c);return l.fh+l.fa};
  return {n:rows.length,nF:wf.length,all:blk(rows),season:blk(sea),comp:blk(comp),
    over:Object.fromEntries(KLINES.map(l=>[l,shareOf(rows,r=>r.k>l)])),foOver:Object.fromEntries(FLINES.map(l=>[l,shareOf(wf,r=>r.fo>l)])),
    foTeam:avgOf(wf,r=>r.fo/2),pen:avgOf(rows,r=>r.pen),kb:kbS?{n:kbN.length,s:kbT.map(v=>v/kbS)}:null,
    home:avgOf(rows,r=>r.ks?r.ks[0]:null),away:avgOf(rows,r=>r.ks?r.ks[1]:null),
    lgK:avgOf(rows,lk),lgF:avgOf(wf,lf),rsK:rows.reduce((a,r)=>a+r.k/lk(r),0),rsF:wf.reduce((a,r)=>a+r.fo/lf(r),0),
    first:rows.length?rows[rows.length-1].d:null,last:rows.length?rows[0].d:null}}
// Forventede kort og frispark for en kamp (cache på it). Kræver API-Football-data (it.kc sat i prepare).
function cardModel(it){const kc=it.kc;if(!kc)return null;const fx=it.fx,intF=(fx.mot&&fx.mot.intF)||1;
  if(it.kmod&&it.kmod.intF===intF)return it.kmod;
  const L=kc.L,R=kc.ref,th=kc.th,ta=kc.ta,P=kc.P||KCAL;
  const K=th.nk>=3&&ta.nk>=3?cardLambda({h:L.kh,a:L.ka},{n:th.nk,own:th.own,prov:th.prov},{n:ta.nk,own:ta.own,prov:ta.prov},R&&R.n?{n:R.n,rs:R.rsK}:null,P.k,intF):null;
  const F=th.nf>=3&&ta.nf>=3?cardLambda({h:L.fh,a:L.fa},{n:th.nf,own:th.fo,prov:th.fd},{n:ta.nf,own:ta.fo,prov:ta.fd},R&&R.nF?{n:R.nF,rs:R.rsF}:null,P.fo,intF):null;
  const K0=K&&R&&R.n?cardLambda({h:L.kh,a:L.ka},{n:th.nk,own:th.own,prov:th.prov},{n:ta.nk,own:ta.own,prov:ta.prov},null,P.k,intF):null;
  const pk=K?Object.fromEntries(KLINES.map(l=>[l,nbOver(K.mu,P.k.r,l)])):null,pf=F?Object.fromEntries(FLINES.map(l=>[l,nbOver(F.mu,P.fo.r,l)])):null;
  it.kmod={intF,K,F,K0,pk,pf,ref:R,appointed:!!fx.ref,L,th,ta,P};return it.kmod}
// Sandsynlighed for et kortmarked (ko4.5/ku4.5) fra modellen
function cardMarketP(km,id){if(!km||!km.K)return null;const m=/^k([ou])(\d+(?:\.\d)?)$/.exec(id);if(!m)return null;const p=nbOver(km.K.mu,km.P.k.r,parseFloat(m[2]));return m[1]==='o'?p:1-p}
/* Samlet DOMMERANALYSE for en kamp (bruges af siden). mk: det analyserede marked (fx 'ko4.5' eller 'P123card'), PD: spillerdata.
   Returnerer kun tal fra data; mangler noget, står det i warn. */
function refReport(it,S,PD,mk){const fx=it.fx,km=cardModel(it);if(!km)return null;const R=km.ref,warn=[];
  if(!fx.ref)warn.push('Dommeren er ikke udpeget endnu (eller ikke offentliggjort i API-Football). Kortspil vurderes kun ud fra holdene og anbefales ikke, før dommeren kendes.');
  else if(!R||!R.n)warn.push(`Ingen kampe med kortstatistik for ${fx.ref} i datasættet – dommerens tendens indgår ikke.`);
  else if(R.n<REFMIN)warn.push(`Kun ${R.n} kampe med kortdata for dommeren – for lidt til at stole på; dommerens tal vægtes lavt, og kortspil anbefales ikke.`);
  else if(R.n<20)warn.push(`${R.n} dommerkampe i datasættet (målet er 20–30) – tallene er usikre.`);
  if(R&&R.n&&R.nF<R.n)warn.push(`Frispark kendes kun fra ${R.nF} af dommerens ${R.n} kampe.`);
  if(R&&R.n&&(!R.pen||R.pen.n<R.n))warn.push(`Straffespark og korttidspunkter kendes kun fra ${R.pen?R.pen.n:0} af kampene (kræver hændelsesdata).`);
  if(!km.K)warn.push('For få af holdenes kampe har kortstatistik – ingen forventet kortprognose.');
  if(!km.F)warn.push('For få af holdenes kampe har frisparksstatistik – ingen forventet frisparksprognose.');
  warn.push('Frispark = fouls i API-Footballs kampstatistik (frispark for offside og hånd kan mangle). Bet365-odds på samlede frispark findes ikke i dataene, så der beregnes ingen EV for dem.');
  const od=(fx.odds&&fx.odds.m)||{},pin=(fx.odds&&fx.odds.pin)||{};
  const cardLines=km.K?KLINES.map(l=>{const p=km.pk[l],oo=od['ko'+l],ou=od['ku'+l],rs=R&&R.over[l];
    return {l,p,pNoRef:km.K0?nbOver(km.K0.mu,km.P.k.r,l):null,ref:rs,oo,ou,po:pin['ko'+l]||null,pu:pin['ku'+l]||null,evo:oo?p*oo-1:null,evu:ou?(1-p)*ou-1:null}}):[];
  const foulLines=km.F?FLINES.map(l=>({l,p:km.pf[l],ref:R&&R.foOver[l]})):[];
  const tp=T=>{const L=(PD&&PD.players[String(T)])||[];const q=L.filter(p=>p.min>=450);
    return {foul:q.filter(p=>p.fc!=null).map(p=>({n:p.n,v:p.fc/p.min*90})).sort((a,b)=>b.v-a.v).slice(0,3),card:q.map(p=>({n:p.n,v:(p.yc+p.rc)/p.min*90,c:p.yc+p.rc})).sort((a,b)=>b.v-a.v).slice(0,3)}};
  const prof=(t,T,name)=>({name,nk:t.nk,own:t.nk?t.own/t.nk:null,prov:t.nk?t.prov/t.nk:null,nf:t.nf,fo:t.nf?t.fo/t.nf:null,fd:t.nf?t.fd/t.nf:null,...tp(T)});
  const h2k=it.h2.slice(0,6).map(m=>S[m.id]).filter(s=>s&&s.k!=null),h2=h2k.length?{n:h2k.length,k:h2k.reduce((a,s)=>a+s.k,0)/h2k.length,fo:(()=>{const f=h2k.filter(s=>s.fo);return f.length?f.reduce((a,s)=>a+s.fo[0]+s.fo[1],0)/f.length:null})()}:null;
  // Passer dommeren til markedet? Ud fra dommerens faktor (kort i hans kampe / ligasnittet, krympet) og retningen på spillet.
  let fit=null;const m=mk&&/^k([ou])(\d+(?:\.\d)?)$/.exec(mk),pm=mk&&/^P\d+(card|fo[12])$/.exec(mk);
  if((m||pm)&&R&&R.n){const over=m?m[1]==='o':true,f=m||(pm&&pm[1]==='card')?(km.K?km.K.fR:null):(km.F?km.F.fR:null);
    if(f!=null){const d=f-1,txt=Math.abs(d)<.05?'neutral':(d>0)===over?'understøtter':'svækker';
      fit={f,txt,small:R.n<REFMIN,why:`Dommeren giver ${d>=0?'+':''}${Math.round(d*100)} % ${m||pm[1]==='card'?'kort':'frispark'} i forhold til ligasnittet (krympet mod snittet efter ${R.n} kampe)`}}}
  return {name:fx.ref||null,appointed:!!fx.ref,R:R?Object.assign({},R,{rows:undefined}):null,rows:R?R.rows:[],K:km.K,K0:km.K0,F:km.F,intF:km.intF,lgK:km.L.kh+km.L.ka,lgF:km.L.fh+km.L.fa,
    cardLines,foulLines,teams:[prof(km.th,fx.h,fx.hn),prof(km.ta,fx.a,fx.an)],h2,fit,warn,cal:km.P}}
// Kortmodellen for alle analyserede kampe (til deep.py's value-scan): {fid: {mu, ref, refN, p: {'ko4.5': …, 'ku4.5': …}}}
function cardTable(ctx){const out={};for(const a of (ctx&&ctx.ALL)||[]){const it=a.it,km=cardModel(it);if(!km||!km.K)continue;const p={};
  for(const l of KLINES){p['ko'+l]=+km.pk[l].toFixed(3);p['ku'+l]=+(1-km.pk[l]).toFixed(3)}
  out[it.fx.id]={mu:+km.K.mu.toFixed(2),ref:it.fx.ref||null,refN:km.ref?km.ref.n:0,p}}return out}
const isCardMk=id=>/^k[ou]/.test(id)||/^P\d+(card|fo[12])$/.test(id);

/* ---------- konklusion og kombi (ærlige tal) ---------- */
// Konklusion for et spil ud fra good.json-posten (g). Skalaen: Ingen dokumenteret værdi / Interessant, men utilstrækkeligt
// datagrundlag / Mulig værdi / Stærkere statistisk understøttelse. Den sidste bruges først, når et marked har en valideret
// model og positiv CLV over mange spil – det har intet marked endnu. Høj sandsynlighed alene giver aldrig «værdi».
const VERDICTS={none:'Ingen dokumenteret værdi',weak:'Interessant, men utilstrækkeligt datagrundlag',value:'Mulig værdi',strong:'Stærkere statistisk understøttelse'};
// Kortspil (mk ko/ku og spillerkort) er «utilstrækkeligt datagrundlag», indtil Bet365's og Pinnacles kortregler er tjekket
// (Viktors valg 9. dec. 2026): tæller de røde kort eller andet gule kort forskelligt, er forskellen i pris ikke en fordel.
const isCardMarket=mk=>/^k[ou]/.test(mk||'')||/^P\d+card$/.test(mk||'');
function verdict(g,mk){if(!g)return null;const ev=g.ev;
  if(isCardMarket(mk)&&ev!=null&&ev>=0)return {k:'weak',txt:VERDICTS.weak,why:'kortregler hos Bet365 og Pinnacle er ikke tjekket – prisforskellen kan skyldes forskellige regler'};
  if(g.cats&&g.cats.includes('value')&&g.str==='Pinnacle'&&ev!=null&&ev>=.03)return {k:'value',txt:VERDICTS.value,why:'Bet365 betaler mere end Pinnacles fair pris'};
  if(ev==null||ev<0)return {k:'none',txt:VERDICTS.none,why:ev==null?'ingen odds at sammenligne med':'forventet værdi er negativ'};
  return {k:'weak',txt:VERDICTS.weak,why:'kun vores egen model, som ikke er valideret mod markedet'}}
// Samlet sandsynlighed og EV for en kombi. legs: [{fid,p,o,est}] hvor est=true betyder, at p er det kalibrerede estimat
// (good.json), ikke den rå streak-sandsynlighed. EV beregnes kun, når alle ben har estimat og odds og kommer fra hver sin kamp:
// ben fra samme kamp hænger sammen, og et produkt af dem er forkert.
function comboSum(legs){const p=legs.reduce((s,l)=>s*l.p,1),all=legs.every(l=>l.o),o=legs.reduce((s,l)=>s*(l.o||1/Math.max(.01,l.p)),1);
  const fids=legs.map(l=>String(l.fid)),same=new Set(fids).size<fids.length,est=legs.every(l=>l.est);
  return {p,o,all,same,est,ev:all&&est&&!same?p*o-1:null}}

/* ---------- ligaer og tilstande ---------- */
const LEAGUES=[[39,'Premier League','England'],[135,'Serie A','Italien'],[140,'La Liga','Spanien'],[78,'Bundesliga','Tyskland'],[61,'Ligue 1','Frankrig'],[94,'Primeira Liga','Portugal'],[144,'Pro League','Belgien'],[88,'Eredivisie','Holland'],[203,'Süper Lig','Tyrkiet'],[345,'Chance Liga','Tjekkiet'],[106,'Ekstraklasa','Polen'],[197,'Super League','Grækenland'],[103,'Eliteserien','Norge'],[119,'Superligaen','Danmark'],[318,'1. Division','Cypern'],[207,'Super League','Schweiz'],[218,'Bundesliga','Østrig'],[271,'NB I','Ungarn'],[179,'Premiership','Skotland'],[210,'HNL','Kroatien'],[2,'Champions League','UEFA'],[3,'Europa League','UEFA'],[848,'Conference League','UEFA']];
const RANK=new Map(LEAGUES.map(([id],i)=>[id,i]));
const FDC=[['PL','England: Premier League'],['PD','Spanien: La Liga'],['SA','Italien: Serie A'],['BL1','Tyskland: Bundesliga'],['FL1','Frankrig: Ligue 1'],['PPL','Portugal: Primeira Liga'],['DED','Holland: Eredivisie'],['ELC','England: Championship'],['CL','Champions League']];
const FDRANK=new Map(FDC.map(([c],i)=>[c,i]));
const MODES={strict:{n:'Skrappest',p:.75,o:1.2,h2h:3,st:9,g:10,sc:75,sup:4,ag:0,ev:.03,hits:4},
  std:{n:'Standard',p:.7,o:1.2,h2h:2,st:8,g:10,sc:70,sup:4,ag:0,ev:0,hits:3},
  loose:{n:'Alle gode bets',p:.6,o:1.2,h2h:0,st:6,g:8,sc:60,sup:3,ag:1,ev:-.05,hits:2}};

/* ---------- målmodel fra tabellen og holdsnit ---------- */
function teamModelTable(tb,code,H,A){
  const rh=tb[String(H)],ra=tb[String(A)];if(!rh||!ra||rh.c!==ra.c||rh.hp==null)return null;
  const rows=Object.values(tb).filter(x=>x.c===rh.c&&x.hp!=null);
  const hp=rows.reduce((s,x)=>s+x.hp,0),ap=rows.reduce((s,x)=>s+x.ap,0);if(hp<30||ap<30)return null;
  const Lh=rows.reduce((s,x)=>s+x.hgf,0)/hp,La=rows.reduce((s,x)=>s+x.agf,0)/ap,k=4;
  if(rh.hp<3||ra.ap<3)return null;
  const attH=(rh.hgf+k*Lh)/(rh.hp+k)/Lh,defH=(rh.hga+k*La)/(rh.hp+k)/La,attA=(ra.agf+k*La)/(ra.ap+k)/La,defA=(ra.aga+k*Lh)/(ra.ap+k)/Lh;
  const lh=Lh*attH*defA,la=La*attA*defH;return {lh,la,pm:poissonModel(lh,la)};
}
function teamAvg(hist,T,S){let sh=0,xg=0,ns=0,nx=0;for(const m of hist.slice(0,10)){const s=S[m.id];if(!s)continue;const i=m.h===T?0:1;
  if(s.sh){sh+=s.sh[i];ns++}if(s.xg){xg+=s.xg[i];nx++}}return {sh:ns?sh/ns:null,xg:nx?xg/nx:null}}

/* ---------- spillerodds ---------- */
const PK=[['g','Målscorer','scorer mindst ét mål'],['sot','1+ skud på mål','mindst ét skud på mål'],['sh','2+ skud','mindst 2 skud i alt (på og ved siden af mål)'],['card','Får kort','får mindst ét gult eller rødt kort'],
  ['fo1','1+ frispark begået','begår mindst ét frispark (foul)'],['fo2','2+ frispark begået','begår mindst 2 frispark (fouls)']];
const norm=s=>String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
function pOdds(fx,kind,name){const P=fx.odds&&fx.odds.p;if(!P)return null;const nm=norm(name).replace(/\./g,''),parts=nm.split(' ').filter(Boolean),last=parts[parts.length-1],fi=parts.length>1?parts[0][0]:null;
  for(const [bn,vals] of Object.entries(P)){const b=bn.toLowerCase();
    const ok=kind==='g'?/anytime goal ?scorer/.test(b):kind==='sot'?/player shots on target/.test(b):kind==='sh'?/player shots$/.test(b):/^fo/.test(kind)?/player fouls? committed/.test(b):/booked|player.*card/.test(b);
    if(!ok)continue;
    for(const [lab,o] of Object.entries(vals)){const l=norm(lab);if(!l.includes(last))continue;if(fi&&!l.split(/[\s.-]+/).some(w=>w[0]===fi))continue;
      if(kind==='sot'&&!/(-\s*1|over 0[.,]5|1\+)\s*$/.test(l))continue;if(kind==='sh'&&!/(-\s*2|over 1[.,]5|2\+)\s*$/.test(l))continue;
      if(kind==='fo1'&&!/(-\s*1|over 0[.,]5|1\+)\s*$/.test(l))continue;if(kind==='fo2'&&!/(-\s*2|over 1[.,]5|2\+)\s*$/.test(l))continue;if(/under|no goal/.test(l))continue;
      return {o,b:bn}}}
  return null}

/* Sandsynligheder uden margin efter Shins metode – samme som deep.py's shin(). Marginen ligger tungest på de lange
   odds, så favoritten får lidt mere end ved proportional fjernelse. */
function shin(odds){const pi=odds.map(o=>1/o),S=pi.reduce((a,b)=>a+b,0);if(S<=1)return pi.map(x=>x/S);
  const ps=z=>pi.map(x=>(Math.sqrt(z*z+4*(1-z)*x*x/S)-z)/(2*(1-z)));let lo=0,hi=.4;
  for(let i=0;i<60;i++){const z=(lo+hi)/2;if(ps(z).reduce((a,b)=>a+b,0)>1)lo=z;else hi=z}
  const p=ps((lo+hi)/2),t=p.reduce((a,b)=>a+b,0);return p.map(x=>x/t)}

/* ---------- datakilde og forberedelse (det scanGH gjorde med de hentede data) ---------- */
// Vælger datasæt som siden: API-Football så længe det er under 36 timer gammelt og har kampe, der ikke er startet,
// ellers football-data.org, ellers det gamle API-Football. (Tidligere 6 timer: med to opdateringer om dagen skiftede siden
// så det meste af døgnet til football-data.org uden odds, og alle bets forsvandt.)
const AF_MAX_AGE=36*36e5;
const afFresh=(af,now)=>!!(af&&af.fixtures&&af.fixtures.some(f=>Date.parse(f.d)>now)&&now-Date.parse(af.generated)<AF_MAX_AGE);
function pickSource(af,fd,now){
  if(afFresh(af,now))return af;
  if(fd)return fd;
  if(af)return af;
  return null;
}
// o: {now,days,max,cups,leagues,fdComps,prio}
function prepare(d,o){
  const now=o.now,gen=Date.parse(d.generated),end=now+o.days*864e5,isAF=d.source==='api-football';
  const okComp=f=>isAF?(f.cup?o.cups!==false:o.leagues.includes(f.code)):o.fdComps.includes(f.code);
  const fx=d.fixtures.filter(f=>Date.parse(f.d)>now&&Date.parse(f.d)<end&&okComp(f))
    .map(f=>isAF?Object.assign({},f):Object.assign({},f,{lg:(FDC.find(c=>c[0]===f.code)||[0,f.code])[1]}));
  const rk=f=>isAF?(RANK.has(f.code)?RANK.get(f.code):40):(FDRANK.has(f.code)?FDRANK.get(f.code):50);
  fx.sort((a,b)=>o.prio==='rank'?(rk(a)-rk(b)||Date.parse(a.d)-Date.parse(b.d)):Date.parse(a.d)-Date.parse(b.d));
  const pick=fx.slice(0,o.max).sort((a,b)=>Date.parse(a.d)-Date.parse(b.d));
  const byId=new Map(d.results.map(m=>[m.id,m]));
  const byTeam=new Map();for(const m of d.results){for(const T of [m.h,m.a]){if(!byTeam.has(T))byTeam.set(T,[]);byTeam.get(T).push(m)}}
  const last=isAF?T=>((d.teams||{})[String(T)]||[]).map(id=>byId.get(id)).filter(Boolean).sort((a,b)=>Date.parse(b.d)-Date.parse(a.d)).slice(0,20)
    :T=>(byTeam.get(T)||[]).slice().sort((a,b)=>Date.parse(b.d)-Date.parse(a.d)).slice(0,20);
  const rest=(T,dd)=>{const l=last(T);return l.length?Math.floor((Date.parse(dd)-Date.parse(l[0].d))/864e5):null};
  const tb=d.table||{},pos=T=>tb[String(T)]||null;
  const AFS=isAF?(d.stats||{}):{};
  const PD=isAF?{players:d.players||{},pmatch:d.pmatch||{},teams:d.teams||{},table:d.table||{}}:null;
  const LC=isAF?leagueCards(d.results,AFS):null; // ligasnit for kort/frispark (dommeranalysen)
  const motCtx=isAF?{stand:d.stand||null,sched:d.sched||null,table:d.table||null,results:d.results,players:d.players||{},fixtures:d.fixtures,now}:null;
  const items=pick.map(f=>{const hh=last(f.h),ah=last(f.a);
    if(hh.length<4||ah.length<4)return {fx:f,fail:'For få afsluttede kampe i datasættet til en analyse.'};
    const model=isAF?teamModelTable(tb,f.code,f.h,f.a):(f.code!=='CL'&&d.results[0]&&d.results[0].c!==undefined?teamModel(d.results,f.code,f.h,f.a):null);
    const extra={rh:rest(f.h,f.d),ra:rest(f.a,f.d),ph:pos(f.h),pa:pos(f.a)};
    let refK=null,kc=null;if(isAF){const rows=refRows(d,AFS,f.ref,byId),R=rows.length?Object.assign(refSummary(rows,f,LC),{rows}):null,lg=lgOf(LC,f.code);
      if(R){refK=rows.map(x=>x.k);extra.refS={n:R.n,k:R.all.k.v,fo:R.all.fo?R.all.fo.v:null}}
      kc={L:lg,ref:R,th:teamCardProfile(hh,f.h,AFS),ta:teamCardProfile(ah,f.a,AFS),P:kcalOf(d)}}
    if(isAF){const id=String(f.id);Object.assign(extra,{inj:(d.injuries||{})[id]||null,lu:(d.lineups||{})[id]||null,odds:(d.odds||{})[id]||null,avh:teamAvg(hh,f.h,AFS),ava:teamAvg(ah,f.a,AFS)})}
    const fo=Object.assign({},f,extra);
    if(isAF&&TTM)try{fo.mot=TTM.analyze(fo,motCtx)}catch(e){fo.mot=null} // kampmotivation (motivation.js)
    return {fx:fo,hh,ah,h2:d.h2h[String(f.id)]||[],t:gen,model,refK,kc}});
  const bases={};for(const c of new Set(pick.map(f=>f.code))){const L=d.results.filter(m=>m.c===c);if(L.length>=40)bases[c]=computeBase([{hh:L,ah:[],h2:[]}],AFS)}
  let note=isAF?'':'football-data.org leverer ikke hjørnespark, kort eller første målscorer, så de spil vurderes ikke.';
  if(d.errors&&d.errors.length)note+=' Nogle data kunne ikke hentes ved sidste opdatering.';
  return {gen,isAF,total:fx.length,items,byId,AFS,PD,bases,note:note.trim()};
}
// Analysér alle kampe med data (det render gjorde): [{it,res}]. good: good.json (value-bets herfra er altid med)
function analyzeAll(items,S,bases,good){
  const ok=items.filter(x=>!x.fail),base=computeBase(ok,S);
  return ok.map(it=>({it,res:analyzeMatch(it,S,(bases&&bases[it.fx.code])||base,good)}));
}

/* ---------- krav og udvælgelse ---------- */
const modeOf=m=>MODES[m]||MODES.std;
function oddFor(fx,r){return fx.odds&&fx.odds.m?fx.odds.m[r.id]:null}
const goodOf=(good,fx,r)=>good&&good.bets?good.bets[`${fx.id}|${r.id}`]:undefined;
// mm: tilstandens krav (MODES[...]), af: data fra API-Football
function dataCheck(it,S,mm,af){const fx=it.fx,miss=[];
  if(it.hh.length<mm.g||it.ah.length<mm.g)miss.push(`færre end ${mm.g} kampe for et af holdene`);
  const hv=it.hh.slice(0,20).filter(m=>m.h===fx.h).length,av=it.ah.slice(0,20).filter(m=>m.a===fx.a).length;if(hv<4||av<4)miss.push('for få hjemme-/udekampe');
  const h2r=it.h2.filter(m=>Date.parse(fx.d)-Date.parse(m.d)<=3*31557600000).length;if(h2r<mm.h2h)miss.push(`kun ${h2r} indbyrdes opgør de seneste 3 år (kræver ${mm.h2h})`);
  if(af){const cov=hh=>hh.slice(0,10).filter(m=>S[m.id]&&S[m.id].c!=null).length;if(cov(it.hh)<mm.st||cov(it.ah)<mm.st)miss.push('mangler kampstatistik');
    if(!fx.inj)miss.push('skader ikke hentet endnu');if(!fx.odds)miss.push('ingen Bet365-odds');if(!it.model)miss.push('ingen tabeldata til målmodellen')}
  return miss}
// c: {af,good,mm}
function okVal(fx,r,c){const o=oddFor(fx,r);
  if(c.af){if(fx.miss&&fx.miss.length)return false;
    if(c.good)return !!goodOf(c.good,fx,r)&&!!o;
    const mm=c.mm;if(!o||o<mm.o||r.p<mm.p)return false;
    if(/^k[ou]/.test(r.id)&&!(fx.ref&&fx.refS&&fx.refS.n>=REFMIN))return false; // kortspil kræver udpeget dommer med nok kampe
    if(r.grp==='hk'){const A=r.comps.find(c=>c.key==='A'),B=r.comps.find(c=>c.key==='B');if(!A||!B||A.n<8||B.n<8)return false}
    if(!(r.score>=mm.sc&&r.against.length<=mm.ag&&r.support>=mm.sup&&r.p*o-1>=mm.ev))return false;
    if(r.p-1/o>.25)return false}
  return !o||r.p*o-1>=-.05}
// Spillerspil for alle analyserede kampe. Kræver API-Football-data (PD).
function buildPlayers(ALL,PD,af,good,mm){
  const PLAY=[];if(!PD||!af)return PLAY;
  const tb=PD.table;
  for(const a of ALL){const it=a.it,fx=it.fx;if(!fx.inj||(fx.miss&&fx.miss.length))continue;
    for(const side of ['H','A']){const T=side==='H'?fx.h:fx.a,O=side==='H'?fx.a:fx.h,tn=side==='H'?fx.hn:fx.an;
      const fids=(PD.teams[String(T)]||[]).slice(0,6).filter(f=>PD.pmatch[String(f)]&&PD.pmatch[String(f)][String(T)]);if(fids.length<5)continue;
      const ro=tb[String(O)];let defF=1;if(ro&&ro.pl){const rows=Object.values(tb).filter(x=>x.c===ro.c&&x.pl),lg=rows.reduce((s,x)=>s+x.hga+x.aga,0)/Math.max(1,rows.reduce((s,x)=>s+x.pl,0));defF=Math.min(1.4,Math.max(.7,((ro.hga+ro.aga)/ro.pl)/(lg||1)))}
      const injN=(fx.inj||[]).filter(x=>x.t===T).map(x=>norm(x.n));
      const lu=fx.lu&&fx.lu[String(T)]?fx.lu[String(T)].p.map(norm):null;
      // Dommerens faktor og kampens intensitet påvirker spillerkort og -frispark (kun med udpeget dommer; ellers 1)
      const km=cardModel(it),fRk=km&&km.K&&km.ref&&km.ref.n?km.K.fR:1,fRf=km&&km.F&&km.ref&&km.ref.nF?km.F.fR:1,iF=km?km.intF:1;
      for(const pl of PD.players[String(T)]||[]){if(pl.min<450)continue;
        if(injN.includes(norm(pl.n)))continue;if(lu&&!lu.includes(norm(pl.n)))continue;
        const rec=fids.map(f=>PD.pmatch[String(f)][String(T)].find(x=>x.id===pl.id)||null),l5=rec.slice(0,5);
        const starts=l5.filter(x=>x&&!x.sub&&x.min>=45);if(starts.length<3)continue;
        const expMin=Math.min(90,starts.reduce((s,x)=>s+x.min,0)/starts.length);
        const played=rec.filter(Boolean),rmin=played.reduce((s,x)=>s+x.min,0);
        const pos=/attack|forward/i.test(pl.pos||'')?'F':/mid/i.test(pl.pos||'')?'M':'D',PRI={g:{F:.35,M:.12,D:.05},sot:{F:1,M:.5,D:.2},sh:{F:2.4,M:1.4,D:.6},card:{F:.15,M:.2,D:.2},fo:{F:1.1,M:1.3,D:1.1}};
        const per=(sv,rv,kk)=>{const pr=PRI[kk][pos],s90=(sv+pr*10)/(pl.min+900)*90;if(rmin<270)return s90;return .5*s90+.5*((played.reduce((s,x)=>s+rv(x),0)+pr*3)/(rmin+270)*90)};
        const foOk=pl.fc!=null&&played.every(x=>x.fc!=null),lamFo=foOk?per(pl.fc,x=>x.fc,'fo')*expMin/90*fRf*iF:null;
        const lam={g:per(pl.g,x=>x.g,'g')*expMin/90*defF,sot:per(pl.sot,x=>x.sot,'sot')*expMin/90*defF,sh:per(pl.sh,x=>x.sh,'sh')*expMin/90*defF,card:per(pl.yc+pl.rc,x=>x.c,'card')*expMin/90*fRk*iF,fo1:lamFo,fo2:lamFo};
        const hitF={g:x=>x.g>=1,sot:x=>x.sot>=1,sh:x=>x.sh>=2,card:x=>x.c>=1,fo1:x=>x.fc>=1,fo2:x=>x.fc>=2},pl5=played.slice(0,5);
        for(const [k,lab,desc] of PK){const L=lam[k];if(!(L>0))continue;const p=k==='sh'||k==='fo2'?1-Math.exp(-L)*(1+L):1-Math.exp(-L);
          const hits=pl5.filter(hitF[k]).length,od=pOdds(fx,k,pl.n),o=od?od.o:null,ev=o?p*o-1:null;
          const refOk=!/^(card|fo)/.test(k)||!!(fx.ref&&fx.refS&&fx.refS.n>=REFMIN);
          const motOut=motRot(fx,T)&&!lu; // høj rotationsrisiko og ingen startopstilling endnu
          const pass=!motOut&&(good?!!o&&!!good.bets[`${fx.id}|P${pl.id}${k}`]:refOk&&!!o&&o>=mm.o&&p>=mm.p&&ev>=mm.ev&&hits>=mm.hits&&p-1/o<=.25);
          const r={id:'P'+pl.id+k,label:`${pl.n} – ${lab}`,p,o,grp:'pl'};
          PLAY.push({fx,T,tn,pl,k,lab,desc,p,hits,motOut,n:pl5.length,expMin,rate:{g:pl.g,sot:pl.sot,sh:pl.sh,card:pl.yc+pl.rc,fo1:pl.fc,fo2:pl.fc}[k]/pl.min*90,ref:/^(card|fo)/.test(k)?{f:k==='card'?fRk:fRf,i:iF,name:fx.ref||null}:null,o,ev,b:od&&od.b,pass,defF,r})}}}}
  PLAY.sort((x,y)=>(y.pass-x.pass)||y.p-x.p);
  return PLAY;
}
// Sæt fx.miss for en tilstand og byg spillerspil. ctx: {ALL,S,PD,af,good}
function applyMode(ctx,mm){for(const a of ctx.ALL)a.it.fx.miss=dataCheck(a.it,ctx.S,mm,ctx.af);return buildPlayers(ctx.ALL,ctx.PD,ctx.af,ctx.good,mm)}

/* Alle spil der klarer kravene i en tilstand (strict/std/loose/wide), med komponenter og fakta til den dybe analyse.
   Sætter fx.miss for tilstanden; siden sætter dem tilbage bagefter. */
function cands(ctx,mode){const mm=modeOf(mode),PLAY=applyMode(ctx,mm),c={af:ctx.af,good:ctx.good,mm},out=[];
  for(const a of ctx.ALL){const fx=a.it.fx;if(fx.miss&&fx.miss.length)continue;
    for(const r of a.res.filter(r=>r.elig&&!r.scan&&(mode==='wide'?!!oddFor(fx,r):okVal(fx,r,c))))out.push({fid:fx.id,d:fx.d,lg:fx.lg,m:`${fx.hn} – ${fx.an}`,mk:r.id,lab:r.label,p:+r.p.toFixed(3),base:+r.base.toFixed(3),o:oddFor(fx,r),sc:r.score,
      comps:r.comps.filter(c=>c.n).map(c=>`${c.label}: ${c.k}/${c.n}`+(c.key!=='E'&&c.key!=='P'&&c.key!=='R'&&c.seq&&c.seq.length>=5?` (seneste 5: ${c.seq.slice(0,5).filter(Boolean).length}/5)`:'')+(c.streak>=3?` · streak ${c.streak}`:'')),against:r.against.map(c=>c.label),h:fx.h,a:fx.a,hn:fx.hn,an:fx.an,
      inj:(fx.inj||[]).filter(x=>x.y!=='Questionable').map(x=>(x.t===fx.h?fx.hn:fx.an)+': '+x.n+' ('+x.r+')'),ref:fx.ref||null,refK:fx.refS?+fx.refS.k.toFixed(2):null,...cardFields(a.it,r.id),...(fx.mot&&(fx.mot.h.s!=null||fx.mot.a.s!=null)?{mot:{h:fx.mot.h.s,a:fx.mot.a.s,imp:fx.mot.imp}}:{})})}
  for(const x of PLAY)if(mode==='wide'?x.o:x.pass)out.push({fid:x.fx.id,d:x.fx.d,lg:x.fx.lg,m:`${x.fx.hn} – ${x.fx.an}`,mk:x.r.id,pid:x.pl.id,lab:x.r.label,p:+x.p.toFixed(3),o:x.o,t:'player',h:x.fx.h,a:x.fx.a,hn:x.fx.hn,an:x.fx.an,...(x.r.id.match(/(card|fo[12])$/)?{ref:x.fx.ref||null,refN:x.fx.refS?x.fx.refS.n:0}:{})});
  return out}
// Ekstra felter til deep.py for kortspil: modellens sandsynlighed, forventede kort og dommerens datagrundlag
function cardFields(it,id){if(!/^k[ou]/.test(id))return {};const km=cardModel(it),pk=cardMarketP(km,id);
  return {pk:pk!=null?+pk.toFixed(3):null,kmu:km&&km.K?+km.K.mu.toFixed(2):null,refN:it.fx.refS?it.fx.refS.n:0}}

/* De spil siden anbefaler. mode: value/hp (strategierne i good.json), best, eller en tilstand. */
function picks(ctx,mode){const good=ctx.good,mm=modeOf(['best','value','hp'].includes(mode)?'loose':mode),PLAY=applyMode(ctx,mm),c={af:ctx.af,good,mm};
  const G=(fid,mk)=>{const g=good&&good.bets&&good.bets[`${fid}|${mk}`];return g?{est:g.est,ev:g.ev,pm:g.pm,pms:g.pms,stake:g.stake,pb:g.pb,str:g.str,n:g.n,both:!!(g.cats&&g.cats.length>1)}:{}},inC=(fid,mk)=>{const g=good&&good.bets&&good.bets[`${fid}|${mk}`];return !!(g&&g.cats&&g.cats.includes(mode))},strat=mode==='value'||mode==='hp';
  const out=[];
  for(const a of ctx.ALL){const fx=a.it.fx,r=a.res.find(r=>r.elig&&(strat?inC(fx.id,r.id):okVal(fx,r,c)));if(r&&(mode!=='best'||goodOf(good,fx,r)))out.push({fid:fx.id,d:fx.d,lg:fx.lg,m:`${fx.hn} – ${fx.an}`,mk:r.id,lab:r.label,p:+r.p.toFixed(4),o:oddFor(fx,r),sc:r.score,t:'team',...G(fx.id,r.id)})}
  for(const x of PLAY)if(mode==='wide'?x.o:strat?inC(x.fx.id,x.r.id)&&!x.motOut:mode==='best'?x.pass&&!!(good&&good.bets[`${x.fx.id}|${x.r.id}`]):x.pass)out.push({fid:x.fx.id,d:x.fx.d,lg:x.fx.lg,m:`${x.fx.hn} – ${x.fx.an}`,mk:x.r.id,pid:x.pl.id,lab:x.r.label,p:+x.p.toFixed(4),o:x.o,t:'player',...G(x.fx.id,x.r.id)});
  return out}

/* Hele kæden uden side: data (data_af.json/data.json) → analyse → kontekst til cands/picks.
   o: {now, good, days=3, max=500, cups=true, leagues=alle, fdComps=alle, prio='rank'} – samme som sidens scanAll. */
function run(af,fd,o){o=o||{};const now=o.now!=null?o.now:Date.now();
  const d=pickSource(af,fd,now);if(!d)return null;
  const P=prepare(d,{now,days:o.days??3,max:o.max??500,cups:o.cups??true,leagues:o.leagues||LEAGUES.map(l=>l[0]),fdComps:o.fdComps||FDC.map(c=>c[0]),prio:o.prio||'rank'});
  const S=P.isAF?P.AFS:{},good=o.good&&o.good.bets?o.good:null;
  return {ALL:analyzeAll(P.items,S,P.bases,good),S,PD:P.PD,af:P.isAF,good,prep:P};
}

return {dk,gfor,gag,tot,sOf,firstOf,cornOf,cardOf,PROPS,MK,NOTE,tcOwn,tcOpp,W,YEAR,poissonModel,teamModel,computeBase,evalRec,analyzeMatch,teamStreaks,
  LEAGUES,RANK,FDC,FDRANK,MODES,modeOf,teamModelTable,teamAvg,PK,norm,pOdds,oddFor,goodOf,dataCheck,okVal,buildPlayers,
  afFresh,pickSource,prepare,analyzeAll,cands,picks,run,VERDICTS,verdict,isCardMarket,comboSum,shin,
  KCAL,kcalOf,REFMIN,kOk,KLINES,FLINES,nbOver,leagueCards,teamCardProfile,cardLambda,refRows,refSummary,cardModel,cardMarketP,isCardMk,refReport,cardTable,
  motVeto,motRot,TTM};
});
