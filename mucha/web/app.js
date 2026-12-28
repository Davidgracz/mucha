/* Wspólne funkcje panelu. */
const $=id=>document.getElementById(id);
const PUBLIC=document.documentElement.dataset.public==="1";
const API=PUBLIC?"/api/public/":"/api/";
const esc=v=>String(v??"").replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const num=v=>Number(v||0);
const nfmt=n=>num(n).toLocaleString("pl-PL");
const f=(v,d=2)=>v==null||Number.isNaN(Number(v))?"—":Number(v).toLocaleString("pl-PL",{minimumFractionDigits:d,maximumFractionDigits:d}).replace("-","−");
const signed=(v,d=2)=>(num(v)>0?"+":num(v)<0?"−":"")+f(Math.abs(num(v)),d);
const tiny=v=>num(v)===0?"0":Math.abs(num(v))<.001?(num(v)<0?"−":"")+"<0,001":f(v,4);
const pct=v=>Math.round(clamp(num(v),0,1)*100)+"%";
const clock=t=>new Date(num(t)*1000).toLocaleTimeString("pl-PL",{hour:"2-digit",minute:"2-digit"});
function dur(s){s=Math.max(0,Math.round(num(s)));if(s<60)return s+"\u00a0s";const m=Math.floor(s/60);if(m<60)return m+"\u00a0min"+(m<10&&s%60?" "+s%60+"\u00a0s":"");const h=Math.floor(m/60);if(h<48)return h+"\u00a0godz."+(m%60?" "+m%60+"\u00a0min":"");return Math.floor(h/24)+"\u00a0dni"}
function bytes(n){n=num(n);if(!n)return "—";const u=["B","KB","MB","GB","TB"];let i=0;while(n>=1024&&i<4){n/=1024;i++}return f(n,i>2?1:0)+" "+u[i]}
const people=n=>n===1?"1 osoba":(n%10>1&&n%10<5&&!(n%100>11&&n%100<15))?n+" osoby":n+" osób";
const ACTIONS={stay:"zostań",voice_move:"zmień kanał",voice_leave:"wyjdź",voice_join:"wejdź",speak:"mów",react:"reaguj",explore:"eksploruj"};
const COLORS={stay:"var(--stay)",voice_move:"var(--move)",voice_leave:"var(--leave)",voice_join:"var(--join)",speak:"var(--speak)",react:"var(--react)",explore:"var(--explore)"};
const ROLES={sensory:"czuciowe",internal:"wewnętrzne",modulatory:"modulujące",output:"wyjściowe"};
const act=a=>ACTIONS[a]||a||"—";
const key=a=>'<span class="key" style="--c:'+(COLORS[a]||"var(--ink2)")+'"><i></i>'+esc(act(a))+'</span>';
const pick=a=>'<span class="pick" style="--c:'+(COLORS[a]||"var(--ink2)")+'">'+esc(act(a))+'</span>';
function meter(label,value,o={}){
 return '<div class="meter"><span>'+label+(o.note?' <small>'+esc(o.note)+'</small>':'')+'</span><output>'+(o.text??f(value,2))+'</output>'+
 '<div class="track"'+(o.color?' style="--c:'+o.color+'"':'')+'><i style="width:'+(clamp(num(value),0,1)*100).toFixed(1)+'%"></i>'+(o.mark==null?'':'<u style="left:'+(clamp(num(o.mark),0,1)*100).toFixed(1)+'%" title="próg '+f(o.mark,2)+'"></u>')+'</div></div>';
}
const facts=rows=>rows.map(([k,v])=>'<div><dt>'+esc(k)+'</dt><dd>'+v+'</dd></div>').join("");
const table=(head,rows,none)=>rows.length?'<div class="scroll"><table><thead><tr>'+head.map(h=>'<th'+(h[0]==="#"?' class="n">'+esc(h.slice(1)):'>'+esc(h))+'</th>').join("")+'</tr></thead><tbody>'+rows.join("")+'</tbody></table></div>':'<p class="empty">'+esc(none||"Brak danych.")+'</p>';
/* innerHTML tylko przy zmianie, żeby nie gubić zaznaczenia i przewinięcia */
function put(id,html){const e=$(id);if(e&&e._h!==html){e._h=html;e.innerHTML=html}}
async function get(path){const r=await fetch(API+path,{cache:"no-store"});if(r.status===401){location="/login";throw new Error("logowanie")}if(!r.ok)throw new Error("HTTP "+r.status);return r.json()}
function poll(path,render,ms){
 let busy=false;
 const run=async()=>{
  if(busy||document.hidden)return;busy=true;
  try{render(await get(typeof path==="function"?path():path));online(true)}
  catch(e){console.error(e);online(false,e)}finally{busy=false}
 };
 setInterval(run,ms);document.addEventListener("visibilitychange",run);run();return run;
}
let seen=0;
function online(ok,e){const c=$("conn");if(ok){seen=Date.now();c.className="";c.textContent="na żywo"}else{c.className="off";c.textContent=e instanceof TypeError||/HTTP|logow/.test(e.message)?"brak połączenia"+(seen?" od "+dur((Date.now()-seen)/1000):""):"błąd panelu"}}
(()=>{const b=$("theme");if(!b)return;const root=document.documentElement,names={"":"motyw: auto",light:"motyw: jasny",dark:"motyw: ciemny"};
 const show=()=>b.textContent=names[root.dataset.theme||""];
 b.onclick=()=>{const o=["","light","dark"],n=o[(o.indexOf(root.dataset.theme||"")+1)%3];if(n)root.dataset.theme=n;else delete root.dataset.theme;localStorage.setItem("mucha-theme",n);show()};show()})();
/* wybór serwera, gdy Mucha jest na kilku */
function guildPicker(list,render){
 const saved=localStorage.getItem("mucha-guild");
 const v=list.find(x=>String(x.guild)===saved)||list.find(x=>x.current)||list[0];
 put("guilds",list.length>1?'<div class="seg">'+list.map(x=>'<button type="button" data-g="'+esc(x.guild)+'" class="'+(x===v?"on":"")+'">'+esc(x.guild)+'</button>').join("")+'</div>':"");
 document.querySelectorAll("[data-g]").forEach(b=>b.onclick=()=>{localStorage.setItem("mucha-guild",b.dataset.g);render()});
 return v;
}
/* Neurony na ciemnym tle: kolor i kształt mówią to samo. */
const ROLE_COLORS={sensory:"#00a888",internal:"#338ced",modulatory:"#dfe7e4",output:"#e76624"};
function mark(c,role,x,y,r){c.beginPath();
 if(role==="output")c.rect(x-r*.9,y-r*.9,r*1.8,r*1.8);
 else if(role==="modulatory"){c.moveTo(x,y-r*1.25);c.lineTo(x+r*1.25,y);c.lineTo(x,y+r*1.25);c.lineTo(x-r*1.25,y);c.closePath()}
 else c.arc(x,y,r,0,Math.PI*2)}
const roleLegend=()=>Object.entries(ROLES).map(([k,n])=>'<span><i style="--c:'+ROLE_COLORS[k]+(k==="output"?';border-radius:1px':k==="modulatory"?';border-radius:1px;transform:rotate(45deg);box-shadow:0 0 0 1px var(--line2)':'')+'"></i>'+n+'</span>').join("");
function fit(canvas,wrap){const r=wrap.getBoundingClientRect(),d=Math.min(2,window.devicePixelRatio||1);canvas.width=Math.max(1,r.width*d|0);canvas.height=Math.max(1,r.height*d|0);canvas.getContext("2d").setTransform(d,0,0,d,0,0)}
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0)/4294967295}
/* Wykres liniowy: t = czasy (s), series = [{name,color,v}], wins = zwycięskie czynności pod osią. */
function lineChart(id,o){
 const box=$(id);if(!box)return;
 if(!box._ready){box._ready=1;box.className="chart";box.innerHTML='<svg role="img"></svg><div class="tip"></div>';
  const svg=box.firstChild,tip=box.lastChild;
  const move=e=>{const c=box._c;if(!c||!c.o.t.length)return;const x=e.clientX-svg.getBoundingClientRect().left;let i=0,b=1e9;c.o.t.forEach((t,j)=>{const q=Math.abs(c.x(t)-x);if(q<b){b=q;i=j}});
   const px=c.x(c.o.t[i]);svg.querySelector(".cross").setAttribute("transform","translate("+px+",0)");svg.querySelector(".cross").style.display="";
   tip.innerHTML='<b>'+new Date(c.o.t[i]*1000).toLocaleTimeString("pl-PL")+'</b>'+(c.o.wins?'<br>wygrało: '+esc(act(c.o.wins[i])):'')+c.o.series.map(s=>'<br>'+esc(s.name)+' '+c.o.fmt(s.v[i])).join("")+(c.o.note?'<br>'+esc(c.o.note[i]||""):"");
   tip.style.display="block";const w=tip.offsetWidth;tip.style.left=clamp(px+14+w>c.w?px-14-w:px+14,0,Math.max(0,c.w-w))+"px";tip.style.top="8px"};
  svg.addEventListener("pointermove",move);svg.addEventListener("pointerdown",move);
  box.addEventListener("pointerleave",()=>{tip.style.display="none";const c=svg.querySelector(".cross");if(c)c.style.display="none"});
  addEventListener("resize",()=>box._c&&lineChart(id,box._c.o));
 }
 o.fmt=o.fmt||(v=>f(v,2));
 const svg=box.firstChild,w=box.clientWidth||600,h=o.h||230,L=44,R=8,T=8,B=o.wins?44:24;
 const all=o.series.flatMap(s=>s.v).filter(Number.isFinite);
 if(o.t.length<2||!all.length){svg.setAttribute("height",60);svg.innerHTML='<text x="0" y="30">'+esc(o.empty||"Zbieram pomiary…")+'</text>';box._c=null;return}
 let lo=Math.min(...all),hi=Math.max(...all);if(o.zero){lo=Math.min(0,lo);hi=Math.max(0,hi)}
 const raw=Math.max(hi-lo,o.min||1e-6)/3,p=10**Math.floor(Math.log10(raw)),st=[1,2,5,10].map(q=>q*p).find(q=>q>=raw);
 lo=Math.floor(lo/st+1e-9)*st;hi=Math.ceil(hi/st-1e-9)*st;if(hi<=lo)hi=lo+st;
 const t0=o.t[0],t1=Math.max(t0+1,o.t.at(-1)),x=t=>L+(t-t0)/(t1-t0)*(w-L-R),y=v=>T+(1-(v-lo)/(hi-lo))*(h-T-B);
 const dig=Math.max(0,-Math.floor(Math.log10(st)+1e-9));let g="";
 for(let v=lo;v<=hi+st/2;v+=st)g+='<line x1="'+L+'" x2="'+(w-R)+'" y1="'+y(v)+'" y2="'+y(v)+'" stroke="var(--line)"/><text x="'+(L-8)+'" y="'+(y(v)+4)+'" text-anchor="end">'+f(Math.abs(v)<st/1e3?0:v,dig)+'</text>';
 const lines=o.series.map(s=>{let d="",pen=0;s.v.forEach((v,i)=>{if(!Number.isFinite(v)){pen=0;return}d+=(pen?"L":"M")+x(o.t[i]).toFixed(1)+" "+y(v).toFixed(1);pen=1});return '<path d="'+d+'" fill="none" stroke="'+s.color+'" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'}).join("");
 const wins=o.wins?o.t.map((t,i)=>{const a=x(t),b=i+1<o.t.length?x(o.t[i+1]):w-R;return '<rect x="'+a.toFixed(1)+'" y="'+(h-B+8)+'" width="'+Math.max(1,b-a-(b-a>5?1.5:0)).toFixed(1)+'" height="10" fill="'+(COLORS[o.wins[i]]||"var(--ink2)")+'"/>'}).join("")+'<text x="0" y="'+(h-B+17)+'">wybór</text>':"";
 svg.setAttribute("height",h);svg.setAttribute("aria-label",o.label||"Wykres");
 svg.innerHTML=g+lines+wins+'<text x="'+L+'" y="'+(h-4)+'">'+clock(t0)+'</text><text x="'+(w-R)+'" y="'+(h-4)+'" text-anchor="end">'+clock(t1)+'</text><line class="cross" style="display:none" y1="'+T+'" y2="'+(h-B+18)+'" stroke="var(--ink)"/><rect x="'+L+'" width="'+(w-L-R)+'" height="'+h+'" fill="transparent"/>';
 box._c={o,x,w};
}
