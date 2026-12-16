// Video director for the Magnetometer Neural Studio 3D page: VID.render(t) puts the page in the state for time t
// (seconds) and draws it. Injected into the page's own script (see mkpage.py), so it can use APP, D, M, views.
(function(){
'use strict';
window.requestAnimationFrame=()=>0;
let VT=0;performance.now=()=>VT;
let seed=12345;Math.random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};
const TLs=TL.scenes;
const ease=x=>x<=0?0:x>=1?1:x*x*(3-2*x);
const lerp=(a,b,u)=>a+(b-a)*u;
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const fade=(u,a,b,c,d)=>u<a?0:u<b?(u-a)/(b-a):u<c?1:u<d?1-(u-c)/(d-c):0;
const PM=M.profile, MET=M.metrics.test||{};

const vo=document.createElement('div');vo.id='vo';vo.innerHTML=`
 <div id="vTitle"><span></span></div>
 <div id="vCard"><h3></h3><canvas id="vChart" width="1500" height="640"></canvas><div class="foot"></div></div>
 <div id="vStat"></div>
 <div id="vBig"></div>
 <div id="vCap"><span></span></div>
 <div id="vBrand">Lichfield Radio Observatory · UKRAA magnetometer · Magnetometer Neural Studio V1.0</div>
 <div id="vBlack"></div>`;
document.body.appendChild(vo);
const q=s=>vo.querySelector(s);
const cv=q('#vChart'),cx=cv.getContext('2d');
function show(el,a){el.style.opacity=a;el.style.visibility=a>0.001?'visible':'hidden'}
window.dispatchEvent(new Event('resize'));
APP.noCamReset=true;

function camPath(keys,u){let i=0;while(i<keys.length-2&&u>keys[i+1].u)i++;const A=keys[i],B=keys[i+1]||A;const w=B===A?0:ease((u-A.u)/(B.u-A.u));
  APP.camAt([0,1,2].map(k=>lerp(A.tg[k],B.tg[k],w)),lerp(A.d,B.d,w),lerp(A.az,B.az,w),lerp(A.el,B.el,w))}

const COL={a:'#3ee0b0',b:'#7fc4ff',warm:'#ff9a3c',hot:'#ff4d6d',gold:'#ffd166',grid:'#22304f',mute:'#9fb0c8',ink:'#eef2f8',grey:'#8d99b3'};
const F22='22px Segoe UI,Inter,sans-serif',F26='26px Segoe UI,Inter,sans-serif',FB30='bold 30px Segoe UI,Inter,sans-serif';
function axes(x0,y0,w,h,ymin,ymax,yl,ticks,fmt){cx.strokeStyle=COL.grid;cx.lineWidth=1.5;cx.fillStyle=COL.mute;cx.font=F22;cx.textAlign='right';cx.textBaseline='middle';
  for(const t of ticks){const y=y0+h-(t-ymin)/(ymax-ymin)*h;cx.beginPath();cx.moveTo(x0,y);cx.lineTo(x0+w,y);cx.stroke();cx.fillText(fmt?fmt(t):String(t),x0-10,y)}
  if(yl){cx.save();cx.translate(x0-70,y0+h/2);cx.rotate(-Math.PI/2);cx.textAlign='center';cx.fillText(yl,0,0);cx.restore()}}
function legend(items,x,y){cx.font=F26;cx.textBaseline='middle';cx.textAlign='left';
  for(const [c,t,kind] of items){cx.fillStyle=c;cx.strokeStyle=c;if(kind==='line'){cx.lineWidth=5;cx.beginPath();cx.moveTo(x,y);cx.lineTo(x+34,y);cx.stroke()}else cx.fillRect(x+6,y-11,22,22);
    cx.fillStyle=COL.ink;cx.fillText(t,x+46,y);x+=cx.measureText(t).width+90}}

function chartHours(prog){cx.clearRect(0,0,cv.width,cv.height);const p=PM[0],x0=110,y0=60,w=1360,h=480,ym=12;axes(x0,y0,w,h,0,ym,'Jumps per in-range hour',[0,2,4,6,8,10,12]);
  const bw=w/24,lo=p.hour.indexOf(Math.min(...p.hour)),hi=p.hour.indexOf(Math.max(...p.hour));
  for(let k=0;k<24;k++){const a=clamp(prog*26-k,0,1),v=p.hour[k]*a;cx.fillStyle=k===lo?COL.b:k===hi?COL.hot:COL.a;cx.globalAlpha=(k===lo||k===hi)?1:0.8;cx.fillRect(x0+k*bw+5,y0+h-v/ym*h,bw-10,v/ym*h);cx.globalAlpha=1;
    cx.fillStyle=COL.mute;cx.textAlign='center';cx.textBaseline='top';cx.font=F22;if(k%3===0)cx.fillText(String(k).padStart(2,'0')+' UT',x0+k*bw+bw/2,y0+h+12)}
  if(prog>0.95){cx.font=FB30;cx.textAlign='center';cx.fillStyle=COL.b;cx.fillText('fewest: '+p.hour[lo].toFixed(1)+' / h',x0+(lo+0.5)*bw,y0+h-p.hour[lo]/ym*h-40);cx.fillStyle=COL.hot;cx.fillText('most: '+p.hour[hi].toFixed(1)+' / h',x0+(hi+0.5)*bw-60,y0+h-p.hour[hi]/ym*h-40)}
  legend([[COL.a,'CH1, '+p.hours+' in-range hours, Aug 2025 - May 2026','box']],x0+10,22)}
const WDn=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
function chartWeek(prog){cx.clearRect(0,0,cv.width,cv.height);const x0=110,y0=60,w=1360,h=480,ym=12;axes(x0,y0,w,h,0,ym,'Jumps per in-range hour',[0,2,4,6,8,10,12]);
  const gw=w/7;for(let d=0;d<7;d++){for(let c=0;c<2;c++){const a=clamp(prog*9-d-c*0.5,0,1),v=PM[c].weekday[d]*a;cx.fillStyle=c?COL.b:COL.a;cx.globalAlpha=d>=5?1:0.7;cx.fillRect(x0+d*gw+20+c*(gw-40)/2,y0+h-v/ym*h,(gw-40)/2-6,v/ym*h);cx.globalAlpha=1}
    cx.fillStyle=d>=5?COL.gold:COL.mute;cx.font=d>=5?FB30:F26;cx.textAlign='center';cx.textBaseline='top';cx.fillText(WDn[d],x0+(d+0.5)*gw,y0+h+12)}
  legend([[COL.a,'CH1','box'],[COL.b,'CH2','box']],x0+10,22)}
function chartScores(prog){cx.clearRect(0,0,cv.width,cv.height);const x0=150,y0=60,w=1300,h=470,ymin=-30,ymax=30;axes(x0,y0,w,h,ymin,ymax,'% explained on test weeks',[-30,-20,-10,0,10,20,30],t=>(t>0?'+':'')+t);
  const g=[['Hourly jumps',MET.jumps_explained_rhythm,MET.jumps_explained_network],['Noise level',MET.noise_explained_rhythm,MET.noise_explained_network]];
  const y0v=y0+h-(0-ymin)/(ymax-ymin)*h;cx.strokeStyle=COL.ink;cx.lineWidth=2;cx.beginPath();cx.moveTo(x0,y0v);cx.lineTo(x0+w,y0v);cx.stroke();
  g.forEach(([name,r,n],i)=>{const gx=x0+i*w/2+w/4;[[r,COL.grey,-1],[n,COL.a,1]].forEach(([v,c,s],k)=>{const a=clamp(prog*3-i-k*0.4,0,1),vv=100*v*a;const y=y0+h-(vv-ymin)/(ymax-ymin)*h;cx.fillStyle=c;const bx=gx+s*90-80;cx.fillRect(bx,Math.min(y,y0v),160,Math.abs(y-y0v));
      if(a>=1){cx.fillStyle=COL.ink;cx.font=FB30;cx.textAlign='center';cx.textBaseline=vv>=0?'bottom':'top';cx.fillText((vv>0?'+':'')+vv.toFixed(0)+' %',bx+80,vv>=0?y-8:y+8)}});
    cx.fillStyle=COL.ink;cx.font=FB30;cx.textAlign='center';cx.textBaseline='top';cx.fillText(name,gx,y0+h+16)});
  legend([[COL.grey,'daily/weekly rhythm alone','box'],[COL.a,'neural network (ensemble of 5)','box']],x0+10,22)}

function setCard(title,foot,a){q('#vCard h3').textContent=title;q('#vCard .foot').textContent=foot;show(q('#vCard'),a)}
function stat(html,a){q('#vStat').innerHTML=html;show(q('#vStat'),a)}
function big(html,a){q('#vBig').innerHTML=html;show(q('#vBig'),a)}
let curView='';
function view(v,c){const key=v+c;if(key!==curView){APP.setView(v,c);curView=key}}
const C0=M.counts[0],C1=M.counts[1],P=x=>(100*x).toFixed(1)+' %';

const SCENES={
 title(u,t){view('health',0);camPath([{u:0,tg:[0,0,0],d:240,az:-70,el:55},{u:1,tg:[0,0,0],d:185,az:-30,el:36}],u);
   big(`<h1>Magnetometer Neural Studio</h1><p>UKRAA magnetometer · Lichfield Radio Observatory</p><p class="s">${M.summary.first} to ${M.summary.last} · ${M.summary.files} files · two channels</p>`,fade(u,0.04,0.14,0.85,0.97))},
 health(u){view('health',0);camPath([{u:0,tg:[0,0,0],d:185,az:-30,el:36},{u:0.5,tg:[30,0,0],d:120,az:-10,el:30},{u:1,tg:[40,0,0],d:110,az:20,el:42}],u);
   stat(`<b>The instrument</b><span>logged: <b>${(M.summary.logged_minutes/1440).toFixed(0)} days</b></span><span>CH1 in range: <b>${P(C0.good/C0.logged)}</b></span><span>CH1 off scale: <b>${P(C0['off scale']/C0.logged)}</b></span><span>CH2 in range: <b>${P(C1.good/C1.logged)}</b></span>`,fade(u,0.3,0.4,0.92,1))},
 field(u){view('field',0);camPath([{u:0,tg:[0,6,0],d:190,az:-35,el:30},{u:0.6,tg:[20,6,0],d:120,az:-5,el:22},{u:1,tg:[30,6,0],d:100,az:25,el:28}],u)},
 jumps(u){view('field',0);camPath([{u:0,tg:[30,6,0],d:100,az:25,el:28},{u:1,tg:[30,6,0],d:95,az:45,el:30}],u);
   setCard('When does the output jump? (CH1, by hour of day)','A jump: 40 mV or more within a few seconds - steps that stay and spikes that come back.',fade(u,0.12,0.2,0.94,1));chartHours(clamp((u-0.2)/0.45,0,1))},
 week(u){view('activity',0);camPath([{u:0,tg:[0,6,0],d:120,az:-60,el:35},{u:1,tg:[0,6,0],d:112,az:-40,el:32}],u);
   setCard('... and by day of the week','Weekends: about twice the jumps of a Wednesday - the household\'s week, not the Sun\'s.',fade(u,0,0.06,0.62,0.7));chartWeek(clamp((u-0.05)/0.4,0,1))},
 network(u){view('activity',0);camPath([{u:0,tg:[0,6,0],d:112,az:-40,el:32},{u:0.5,tg:[0,6,0],d:95,az:-5,el:28},{u:1,tg:[0,6,0],d:100,az:35,el:38}],u)},
 scores(u){view('activity',0);camPath([{u:0,tg:[0,6,0],d:100,az:35,el:38},{u:1,tg:[0,6,0],d:120,az:60,el:45}],u);
   setCard('Tested on weeks it never saw (every 5th week: '+MET.hours+' in-range hours)','Share of the variation explained, against a constant rate (jumps) or the average (noise).',fade(u,0.05,0.12,0.94,1));chartScores(clamp((u-0.12)/0.45,0,1))},
 spec(u){view('spec',0);camPath([{u:0,tg:[-50,3,0],d:110,az:-70,el:28},{u:0.6,tg:[0,3,0],d:130,az:-40,el:32},{u:1,tg:[30,3,0],d:110,az:-15,el:40}],u)},
 daily(u){view('daily',0);camPath([{u:0,tg:[0,4,6],d:180,az:-60,el:30},{u:1,tg:[0,4,6],d:150,az:-20,el:22}],u);
   const d=D.daily[0];stat(`<b>Daily curve, CH1</b><span>whole days in range: <b>${d.days}</b></span><span>Sq model, days left out: <b>${(100*d.explained_left_out).toFixed(0)} %</b></span><span>not reliably detected</span>`,fade(u,0.35,0.45,0.92,1))},
 advice(u){view('health',1);camPath([{u:0,tg:[20,0,0],d:150,az:-20,el:40},{u:1,tg:[20,0,0],d:130,az:15,el:34}],u);
   stat(`<b>To measure the Earth's field</b><span>1. re-centre the offset: mid-range</span><span>2. tens of metres from house, cars, wiring</span><span>3. bury it: steady temperature</span><span>4. let the network flag quiet times</span>`,fade(u,0.08,0.18,0.92,1))},
 outro(u){view('activity',1);camPath([{u:0,tg:[0,6,0],d:120,az:-30,el:35},{u:1,tg:[0,6,0],d:150,az:40,el:40}],u);
   big(`<h1>Magnetometer Neural Studio V1.0</h1><p>GNU Radio · small blocks · Standalone · offline bundle · 3D model</p><p class="s">github.com/athornett/Magnetometer-Neural-Studio</p><p class="s">Andrew Thornett, astronomy.me.uk · with Claude AI (Anthropic) · GNU AGPL-3.0</p>`,fade(u,0.1,0.2,1.1,1.2))}
};

window.VID={ready:true,gl:()=>!!renderer.getContext(),render(t){VT=t*1000;
  let i=TLs.findIndex(s=>t>=s.t0&&t<s.t1);if(i<0)i=TLs.length-1;const sc=TLs[i],u=(t-sc.t0)/(sc.t1-sc.t0);
  ['#vCard','#vStat','#vBig'].forEach(s=>show(q(s),0));
  SCENES[sc.id](clamp(u,0,1),t);
  const lg=document.getElementById('legend');if(lg)lg.style.opacity=1-Math.max(+q('#vCard').style.opacity||0,+q('#vBig').style.opacity||0);
  q('#vTitle span').textContent=sc.title;show(q('#vTitle'),sc.title?fade(u,0.0,0.06,0.94,1):0);
  const ln=sc.lines.find(l=>t>=l.t0-0.15&&t<=l.t1+0.35);q('#vCap span').textContent=ln?ln.text:'';show(q('#vCap'),ln?1:0);
  show(q('#vBlack'),t<1.0?1-t/1.0:t>TL.total-1.5?(t-(TL.total-1.5))/1.5:0);
  APP.camera.updateProjectionMatrix();APP.draw();return sc.id}};
})();
