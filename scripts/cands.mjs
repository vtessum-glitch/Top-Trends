// Eksporterer alle kandidat-spil (alle tilstande) til den daglige dybe analyse. Brug: node scripts/cands.mjs . cands.json
import { JSDOM } from 'jsdom';
import fs from 'node:fs';
const dir=process.argv[2];const html=fs.readFileSync(dir+'/index.html','utf8');
const dom=new JSDOM(html,{url:'https://vtessum-glitch.github.io/Top-Trends/',runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){
  w.fetch=async(u)=>{const n=['data_af.json','data.json','history.json'].find(k=>String(u).includes(k));const f=dir+'/'+n;if(!n||!fs.existsSync(f))return{ok:false,json:async()=>null};const b=fs.readFileSync(f,'utf8');return{ok:true,json:async()=>JSON.parse(b)}};
  w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.IntersectionObserver=class{observe(){}};}});
const w=dom.window;const sleep=ms=>new Promise(r=>setTimeout(r,ms));
for(let i=0;i<100&&!w.__TT;i++)await sleep(100);
await w.__TT.scanAll();
const out={};for(const m of ['strict','std','loose','wide'])out[m]=w.__TT.cands(m);
fs.writeFileSync(process.argv[3],JSON.stringify(out,null,1));console.log(Object.entries(out).map(([k,v])=>k+'='+v.length).join(' '));process.exit(0);
