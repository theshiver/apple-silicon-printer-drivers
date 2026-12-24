// Printer search, inlined into every page with a search box by build-site.py. tests/test_site_search.py runs it in Node.
const norm=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const splitNum=s=>s.replace(/([a-z])(?=\d)|(\d)(?=[a-z])/g,'$1$2 ');
const NOISE=new Set('driver drivers printer printers series for mac macos the my'.split(' '));
let WORDS;
// aliases: {id: ["F4280", ...]}, the printers an "HP Deskjet f4200 Series" entry covers
function prepare(models,aliases){
 WORDS=new Set();
 for(const m of models){
  m.a=aliases[m.id]||[];m.n=norm([m.name,m.id,...m.a].join(' '));m.w=new Set(m.n.split(' '));m.s=' '+splitNum(norm([m.name,...m.a].join(' ')));
  for(const w of norm(m.name).split(' '))if(/^[a-z]{5,}$/.test(w)&&!NOISE.has(w))WORDS.add(w);
 }
}
// true when a and b differ by one typed, missing, extra or swapped letter
function oneOff(a,b){
 if(Math.abs(a.length-b.length)>1)return false;
 let i=0;while(i<a.length&&a[i]===b[i])i++;
 const x=a.slice(i),y=b.slice(i);
 return x.slice(1)===y.slice(1)||x===y.slice(1)||x.slice(1)===y||(x[0]===y[1]&&x[1]===y[0]&&x.slice(2)===y.slice(2));
}
function score(m,terms,has){let s=0;for(const t of terms){if(!has(m,t))return 0;s+=m.w.has(t)?3:1}return s+Math.max(0,20-m.name.length)/20}
function best(models,terms,has){
 const hits=[];
 for(const m of models){const s=score(m,terms,has);if(s<=0||(hits.length===8&&s<=hits[7][0]))continue;let i=hits.length<8?hits.length:7;while(i>0&&s>hits[i-1][0]){hits[i]=hits[i-1];i--}hits[i]=[s,m]}
 return hits.map(h=>h[1]);
}
// "CanonMP495" -> canon mp495, "Epsom" -> epson, "laser jet1022" -> laserjet 1022, "driver for mac" -> nothing
function repair(query,models){
 const out=[];
 for(let t of norm(query).replace(/\b(laser|desk|office) jet/g,'$1jet').split(' ')){
  if(/^hp[a-z]{4}/.test(t)){out.push('hp');t=t.slice(2)}
  const w=[...WORDS].filter(w=>t.startsWith(w)).sort((a,b)=>b.length-a.length)[0];
  if(w){out.push(w);t=t.slice(w.length)}
  if(!t||NOISE.has(t))continue;
  if(/^[a-z]{4,}$/.test(t)&&!models.some(m=>m.n.includes(t)))t=[...WORDS].find(w=>oneOff(t,w))||t;
  out.push(t);
 }
 return out;
}
function findModels(query,models){
 const terms=norm(query).split(' ').filter(Boolean);
 if(!terms.length)return[];
 const hits=best(models,terms,(m,t)=>m.n.includes(t));
 if(hits.length)return hits;
 // nothing as typed: repair it, and let "hl1110" match "HL-1110" but not "CP900" match "SC-P9000"
 const fixed=repair(query,models);
 if(!fixed.length)return[];
 // the last word may still be half typed ("hl11"); an earlier number is complete, so "PRO100 S" isn't "Pro 10000"
 const res=new Map(fixed.map((t,i)=>[t,new RegExp(' '+splitNum(t)+(i<fixed.length-1&&/\d$/.test(t)?'(?!\\d)':''))]));
 return best(models,fixed,(m,t)=>res.get(t).test(m.s));
}
// the covered printer the query names, when the entry's own name doesn't show it
function alias(m,query){
 const own=norm(m.name),ts=norm(query).split(' ').filter(t=>/\d{3}/.test(t)&&!own.includes(t));
 return m.a.find(a=>ts.includes(norm(a)))||m.a.find(a=>ts.some(t=>norm(a).includes(t)))||'';
}
