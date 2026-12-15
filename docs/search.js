(()=>{
const BASE="https://macprinterdrivers.com",ALIAS={"Dai":"DNP","PIXMA":"Canon","imageRunner":"Canon","Phaser":"Xerox","e-Studio":"Toshiba","MP":"Ricoh","Datamax-ONeil":"Datamax","TASKalfa":"Kyocera","Konica":"Konica Minolta","Fuji":"Fuji Xerox"},PKG_URL="https://github.com/theshiver/apple-silicon-printer-drivers/releases/download/v2.1.2/Mac-Printer-Drivers-2.1.2.pkg";
const cfgEl=document.getElementById('search-i18n');
const box=document.getElementById('search'),qf=document.getElementById('qf'),q=document.getElementById('q'),res=document.getElementById('results'),ans=document.getElementById('answer'),statusEl=document.getElementById('search-status'),emptyEl=document.getElementById('search-nomatch');
if(!cfgEl||!q||!res||!ans)return;
const STR=JSON.parse(cfgEl.textContent);let MODELS=null,sel=-1,st;
const slug=s=>s.replace(/\+/g,' plus').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'');
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const norm=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
function modelPath(m){const w=m.name.split(' ')[0],b=ALIAS[w]||w;return slug(b)+'/'+(slug(m.name.slice((m.name.startsWith(b+' ')?b:w).length))||slug(m.name))}
function engineOf(id){return id.startsWith('brlaser-')?'brlaser':id.startsWith('splix-')?'SpliX':id.startsWith('foo2-')?'foo2zjs':id.startsWith('hbpl1-')?'HBPL':'Gutenprint'}
function announce(msg){if(!statusEl)return;if(statusEl.textContent===msg){statusEl.textContent='';requestAnimationFrame(()=>{statusEl.textContent=msg})}else{statusEl.textContent=msg}}
function closeList(){q.removeAttribute('aria-activedescendant');res.innerHTML='';res.hidden=true;q.setAttribute('aria-expanded','false');sel=-1}
function setActive(idx){const items=[...res.children];sel=idx;items.forEach((li,i)=>{const a=i===sel;li.classList.toggle('sel',a);li.setAttribute('aria-selected',a?'true':'false')});if(items[sel])q.setAttribute('aria-activedescendant',items[sel].id);else q.removeAttribute('aria-activedescendant')}
async function load(){if(!MODELS){MODELS=await(await fetch('/models.json')).json();MODELS.forEach(m=>m.n=norm(m.name+' '+m.id))}}
function score(m,terms){let s=0;for(const t of terms){if(!m.n.includes(t))return 0;s+=(m.n.split(' ').includes(t)?3:1)}return s+Math.max(0,20-m.name.length)/20}
async function search(){await load();const terms=norm(q.value).split(' ').filter(Boolean);closeList();if(!terms.length){emptyEl.classList.add('hidden');emptyEl.textContent='';announce('');return}
 const hits=MODELS.map(m=>[score(m,terms),m]).filter(x=>x[0]>0).sort((a,b)=>b[0]-a[0]).slice(0,8);
 clearTimeout(st);st=setTimeout(()=>window.track&&track('printer_search',{search_term:q.value.trim().slice(0,60),result_count:hits.length}),1500);
 if(!hits.length){emptyEl.textContent=STR.nomatch;emptyEl.classList.remove('hidden');announce(STR.nomatch);return}
 emptyEl.classList.add('hidden');emptyEl.textContent='';
 hits.forEach(([,m],i)=>{const li=document.createElement('li');li.id='res-opt-'+i;li.setAttribute('role','option');li.setAttribute('aria-selected','false');li._m=m;const strong=document.createElement('strong');strong.textContent=m.name;const sp=document.createElement('span');sp.textContent=engineOf(m.id);li.append(strong,sp);li.addEventListener('click',()=>show(m));res.appendChild(li)});
 res.hidden=false;q.setAttribute('aria-expanded','true');
 announce(hits.length===1?STR.countOne:STR.countMany.replace('{n}',String(hits.length)))}
function show(m){closeList();emptyEl.classList.add('hidden');emptyEl.textContent='';q.value=m.name;ans.classList.remove('hidden');window.track&&track('printer_select',{printer_model:m.name});
 const eng=engineOf(m.id),okLine=STR.ok.replace('{name}',m.name)+' · Native arm64 '+eng;
 ans.innerHTML=`<h3>✅ ${esc(okLine)}</h3><p><a class="btn" href="${PKG_URL}" data-loc="search">⬇ ${esc(STR.dl)}</a></p><p>${esc(STR.usb)} <a href="${BASE}/${modelPath(m)}/">${esc(STR.more.replace('{name}',m.name))}</a></p>`;
 announce(okLine);history.replaceState(null,'','#'+encodeURIComponent(m.id));ans.scrollIntoView({behavior:'smooth',block:'center'})}
function pick(){const items=[...res.children];const it=items[sel]||items[0];if(it&&it._m)show(it._m)}
q.addEventListener('input',search);
q.addEventListener('keydown',e=>{const items=[...res.children],open=q.getAttribute('aria-expanded')==='true'&&items.length>0;
 if(e.key==='ArrowDown'&&open){e.preventDefault();setActive(Math.min(sel+1,items.length-1))}
 else if(e.key==='ArrowUp'&&open){e.preventDefault();setActive(Math.max(sel-1,0))}
 else if(e.key==='Enter'&&open){e.preventDefault();pick()}
 else if(e.key==='Escape'&&open){e.preventDefault();closeList()}
 else if(e.key==='Tab'&&open){closeList()}});
if(qf)qf.addEventListener('submit',e=>{e.preventDefault();pick()});
q.addEventListener('search',pick);
document.addEventListener('click',e=>{if(box&&!box.contains(e.target))closeList()});
(async()=>{const h=decodeURIComponent(location.hash.slice(1));if(h){await load();const m=MODELS.find(x=>x.id===h);if(m)show(m)}})();
})();
