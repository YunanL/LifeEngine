const $ = id => document.getElementById(id);
let lastTickAt = performance.now(), lastTime = -1;
let meta, sim, selected = '0', tab = 'mind', running = false, busy = false, scenarioEnd = null;
let manualVocalizing = false, stimulating = false;
window.phraseDraft={label:'',context:'none'};
const colors = ['#8d571f','#77546e','#88671e','#785345','#9b5d32','#93534c'];
const pct = x => `${Math.round(x * 100)}%`;
const timeLabel = t => `${String(Math.floor(t / 60)).padStart(2,'0')}:${String(t % 60).padStart(2,'0')}`;
const pet = () => sim.pets.find(p=>p.id===selected) || sim.pets[0];
const escapeText = value => String(value).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function request(path, data) {
  const res = await fetch(`/api/${path}`, data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const json = await res.json();
  if(!res.ok) throw Error(json.error || '本地请求失败');
  return json;
}
function showError(error) { $('error').textContent=error.message; $('error').hidden=false; }
async function action(path,data) {
  if(busy) return false;
  busy=true;
  document.querySelectorAll('#play,#step,#advance,#reset,#new-seed,#stimulate,#start-scenario').forEach(el=>el.disabled=true);
  try { sim=await request(path,data); $('error').hidden=true; render(); return true; }
  catch(e) { running=false; showError(e); renderPlay(); return false; }
  finally { busy=false; document.querySelectorAll('#play,#step,#advance,#reset,#new-seed,#stimulate,#start-scenario').forEach(el=>el.disabled=false); }
}
function renderPlay(){ $('play').textContent=running?'暂停运行':'开始运行'; $('status').textContent=running?'本地引擎运行中':'已暂停 · 可单步观察'; }
function render() {
  if(sim.time!==lastTime){lastTickAt=performance.now();lastTime=sim.time;}
  if(!sim.pets.some(p=>p.id===selected)) selected=sim.pets[0].id;
  $('clock').textContent=timeLabel(sim.time); $('run-id').textContent=`RUN ${sim.run_id}`;
  renderPlay();
  $('randomness').value=sim.randomness; $('random-value').textContent=pct(sim.randomness); $('ambient').checked=sim.ambient;
  $('scenario-status').textContent=sim.scenario ? `当前：${meta.scenarios[sim.scenario].name} · 待触发 ${sim.pending} 项` : '尚未运行自动实验';
  renderDeviceSelector(); renderPets(); renderDetail(); drawChart(); renderEvents();
  if(!manualVocalizing&&!stimulating) PetAudio.observe(pet(),sim.run_id);
}
const presentEyes=(p,now=performance.now())=>FaceTracking.apply(EyeRenderer.present(p.expression.eyes,{key:`${sim.run_id}-${p.id}`,now,animate:running}),now);
function selectPet(id){
  if(!sim.pets.some(p=>p.id===id))return;
  selected=id;
  try{localStorage.setItem('lifeengine.selectedPet',JSON.stringify({run:sim.run_id,id}));}catch{}
  render();
}
function renderDeviceSelector(){
  const select=$('device-creature');
  const options=sim.pets.map(p=>({id:p.id,label:p.name===meta.presets[p.preset]?.name?p.name:
    `${p.name} · ${meta.presets[p.preset]?.name||'自定义性格'}`}));
  const signature=JSON.stringify(options);
  if(select.dataset.options!==signature){
    select.replaceChildren(...options.map(p=>new Option(p.label,p.id)));
    select.dataset.options=signature;
  }
  select.value=selected;
  $('device-pet').textContent=`当前板上个体：${pet().name}`;
}
function renderPets(){
  patchHTML($('creatures'),sim.pets.map((p,i)=>`<button class="creature ${p.id===selected?'selected':''} ${p.behavior}" data-pet="${p.id}" style="--pet:${colors[i]};--gaze:${p.expression.eyes.gaze_x*10}px;--open:${Math.max(.04,p.expression.eyes.openness)};--pupil:${p.expression.eyes.pupil_size}" aria-pressed="${p.id===selected}"><div class="pet-index">SPECIMEN ${String(i+1).padStart(2,'0')}</div><h3>${p.name}</h3><canvas class="pet-eye-canvas" data-eye-pet="${p.id}" aria-label="${p.expression.eyes.label}"></canvas><span class="behavior">${meta.behaviors[p.behavior]}</span><div class="body-phase">${p.physiology?.label||'精神充足'}</div><div class="pet-metrics">${['energy','security','stress'].map(k=>`<div class="mini-row"><span>${meta.states[k][0]}</span><span class="track"><i style="width:${pct(p.state[k])}"></i></span><em>${Math.round(p.state[k]*100)}</em></div>`).join('')}</div><div class="motor-mini"><span>振动</span><span class="motor-track"><i style="width:${pct(p.expression.vibration.peak)}"></i></span><em>${p.expression.vibration.pattern}</em></div><div class="pet-meta">${p.owner?'主人在场':'独处'} · ${p.active.length? p.active.map(a=>`${a.label} ${a.remaining}s`).join(' / '):'无持续刺激'}</div></button>`).join(''));
}
function parameter(k, value, group, info){
  return `<div class="parameter"><label for="param-${k}">${info[0]}<output>${pct(value)}</output></label><input id="param-${k}" data-param="${k}" data-group="${group}" type="range" min="0" max="1" step=".01" value="${value}"><p class="hint">${info[1]}</p></div>`;
}
function physiologyPanel(p){
  const r=p.physiology;if(!r)return '';
  return `<div class="physiology-status"><strong>身体阶段 · ${r.label}</strong><p class="hint">${r.reason} · 已持续 ${Math.floor(r.elapsed)} 秒${r.wake_remaining?` · 约 ${Math.ceil(r.wake_remaining)} 秒后尝试继续休息`:''}</p>${parameter('noise_wake_probability',r.noise_wake_probability,'physiology',['噪音唤醒概率上限','每次声音事件只判定一次；轻声、较低敏感度和熟睡会进一步降低概率。触摸会唤醒。'])}<p class="hint">以上时长按模拟时间计算，暂停时不推进。困倦至少持续约 90 秒；睡眠累计至少 300 秒，且困意和体力恢复后才会自然醒来。调高「睡眠压力」后运行，可观察困倦到入睡。</p></div>`;
}
function renderDetail(){
  // Do not replace a slider while the user is dragging or using its keyboard focus.
  if(document.activeElement?.dataset.param || document.activeElement?.dataset.retain || PetAudio.isRecording()) return;
  const p=pet(); $('detail-title').textContent=`${p.name} · 个体参数`;
  if(['mind','voice','learning'].includes(tab)){
    patchHTML($('detail'),LabViews.render(p,tab));
    if(tab==='voice'){$('phrase-label').value=phraseDraft.label;$('phrase-context').value=phraseDraft.context;LabViews.drawVoice(p);}
  } else if(tab==='state' || tab==='traits') {
    const group=tab==='state'?'state':'traits', definitions=tab==='state'?meta.states:meta.traits;
    patchHTML($('detail'),` ${tab==='state'?physiologyPanel(p):''}<div class="parameters">${Object.entries(definitions).map(([k,info])=>parameter(k,p[group][k],group,info)).join('')}</div>`);
  } else if(tab==='decision') {
    patchHTML($('detail'),`<p class="reason">${p.reason}</p><div class="decision"><div><h3>行为评分 · 非选择概率</h3>${Object.entries(p.scores).map(([k,v])=>`<div class="score"><span>${meta.behaviors[k]}</span><div class="bar"><i style="width:${pct(Math.max(0,Math.min(1,v)))}"></i></div><code>${v.toFixed(2)}</code></div>`).join('')}<p class="hint">先筛选可行行为，再带温度抽样；保持期内延续当前行为，安全阈值允许立即打断。</p></div><div><h3>身体表达意图</h3>${[['小怪兽表情',p.expression.eyes.label],['振动',p.expression.vibration.pattern],['振动峰值',pct(p.expression.vibration.peak)],['叫声',p.voice.last.label],['表达幅度',pct(p.expression.amplitude||0)],['PAD 愉悦',p.pad.pleasure.toFixed(2)],['PAD 唤醒',p.pad.arousal.toFixed(2)],['PAD 支配',p.pad.dominance.toFixed(2)]].map(([k,v])=>`<div class="stat-line"><span>${k}</span><strong>${v}</strong></div>`).join('')}<p class="hint">PAD 为派生读数，范围 −1～1。眼睛与嘴部、振动与受限声带共同表达；LCD 可通过 USB 同步；振动与声音尚未接入硬件。</p></div></div>`);
  } else if(tab==='body') {
    const e=presentEyes(p),v=p.expression.vibration;
    patchHTML($('detail'),`${eyeControls(p)}<div class="body-preview"><div><canvas id="eyes-preview" aria-label="小怪兽眼睛与嘴部表情预览"></canvas><p class="hint">${e.mode_control==='auto'?'状态驱动':'手动预览'} · ${e.label} · ${e.description}</p></div><div><h3>振动模组 · ${v.pattern}</h3><canvas id="motor-preview" aria-label="振动脉冲时序预览"></canvas><div class="stat-line"><span>峰值 / 占空比</span><strong>${pct(v.peak)} / ${pct(v.duty_cycle)}</strong></div><div class="stat-line"><span>循环周期</span><strong>${v.period_ms} ms</strong></div><p class="hint">横轴是一个完整循环，亮条为通电幅度，游标为当前相位。强度是归一化驱动意图；ERM 的实际震感需要实机标定。</p></div></div><div class="body-readings">${[['水平注视',e.gaze_x.toFixed(3)],['垂直注视',e.gaze_y.toFixed(3)],['眼睑开合',pct(e.openness)],['瞳孔大小',pct(e.pupil_size)],['眨眼时长',e.blink_duration_ms+' ms']].map(([k,v])=>`<div class="stat-line"><span>${k}</span><strong>${v}</strong></div>`).join('')}</div>${eyeGallery(p)}<p class="hint">振动序列：${v.segments.map(x=>`${x.duration_ms}ms × ${pct(x.intensity)}`).join('，')}。闭眼休息与睡眠时保持静默；持续强刺激优先表达回避。</p>`);
  } else {
    const a=p.appraisal;
    patchHTML($('detail'),`<div class="decision"><div><h3>经历留下的变化</h3><div class="stat-line"><span>主人信任</span><strong>${p.state.trust.toFixed(4)}</strong></div><div class="stat-line"><span>主人熟悉度</span><strong>${p.state.familiarity.toFixed(4)}</strong></div><div class="stat-line"><span>触摸偏好</span><strong>${p.memory.touch_preference.toFixed(4)}</strong></div>${Object.entries(p.memory.habituation).map(([k,v])=>`<div class="stat-line"><span>${meta.events[k.split(':')[0]]} · ${sourceName(k.split(':')[1])}熟悉度</span><strong>${v.toFixed(4)}</strong></div>`).join('')}<p class="hint">相同类型与来源视为同一刺激。只有低威胁经历促进习惯化；本版尚未识别具体声源或物体。</p></div><div><h3>最近一次刺激评价</h3>${a?`<p class="hint">${timeLabel(a.time)} · ${a.label} · 反应增益 ${a.gain.toFixed(2)}</p>${[['新奇程度',a.novelty],['威胁程度',a.threat],['互动价值',a.social_value],['感官负担',a.load]].map(([k,v])=>`<div class="stat-line"><span>${k}</span><strong>${v.toFixed(3)}</strong></div>`).join('')}<p class="hint">瞬时状态变化：${Object.entries(a.delta).map(([k,v])=>`${meta.states[k][0]} ${v>=0?'+':''}${(v*100).toFixed(2)}`).join(' · ')||'无'}。持续影响会在后续时间步累积。</p>`:'<div class="empty">施加一次刺激后显示评价。</div>'}</div></div><h3 style="font-size:14px;margin-top:24px">情景记忆 · 最近 40 次</h3><div class="scroll-table"><table class="appraisal-table"><thead><tr><th>事件 / 时间</th><th>新奇</th><th>威胁</th><th>互动价值</th><th>负担</th></tr></thead><tbody>${p.records.map(a=>`<tr><td>${a.label} ${timeLabel(a.time)}</td><td>${a.novelty.toFixed(3)}</td><td>${a.threat.toFixed(3)}</td><td>${a.social_value.toFixed(3)}</td><td>${a.load.toFixed(3)}</td></tr>`).join('')}</tbody></table></div>`);
  }
  if(tab==='body') renderGallery();
}

function eyeControls(p){
  const e=presentEyes(p);
  return `<div class="eye-controls"><span class="character-label">小怪兽 · 眼睛与嘴部联动</span><button data-eye-mode="auto" class="${e.mode_control==='auto'?'primary':''}" aria-pressed="${e.mode_control==='auto'}">恢复状态驱动</button><span class="eye-control-status">${e.mode_control==='auto'?'自动表达':'手动表情预览'} · ${e.label}</span></div><p class="hint">点击下方图鉴切换当前个体的表情；只变化眼睛和嘴，角色其余部分固定。自动表情至少保持约 4.5 秒，眨眼显示间隔至少约 8 秒；新刺激可立即切换。手动预览不改变内部状态、行为或振动。</p>`;
}
function eyeGallery(p){
  return `<div class="section-title eye-gallery-heading"><h3>表情图鉴 · ${Object.keys(meta.eye_modes).length} 种</h3><span>眼睛与嘴型共同表达</span></div><div class="eye-gallery">${Object.entries(meta.eye_modes).map(([k,v])=>`<button data-eye-mode="${k}" class="eye-mode ${p.expression.eyes.mode_control===k?'selected':''}" aria-pressed="${p.expression.eyes.mode_control===k}" title="${v.description}"><canvas data-eye-sample="${k}" aria-hidden="true"></canvas><strong>${v.name}</strong><span>${v.description}</span></button>`).join('')}</div><p class="hint eye-sources">表达设计参考：<a href="https://github.com/FluxGarage/RoboEyes" target="_blank" rel="noreferrer">RoboEyes</a>、<a href="https://github.com/adafruit/Uncanny_Eyes" target="_blank" rel="noreferrer">Uncanny Eyes</a>、<a href="https://github.com/chrismiller/TeensyEyes" target="_blank" rel="noreferrer">TeensyEyes</a>。角色底图由你提供，眼睛与嘴部使用参数化绘制。</p>`;
}
function renderGallery(){
  const style=pet().expression.eyes.style;
  document.querySelectorAll('[data-eye-sample]').forEach(canvas=>EyeRenderer.draw(canvas,EyeRenderer.sample(canvas.dataset.eyeSample,style,meta.eye_modes),{height:150}));
}

function sourceName(source){return {owner:'主人',stranger:'陌生人',environment:'环境',self:'自身'}[source]||source;}
function renderEvents(){
  $('event-count').textContent=`最近 ${sim.events.length} 条`;
  patchHTML($('event-log'),sim.events.length?[...sim.events].reverse().map(e=>`<div class="event-row"><code>${timeLabel(e.time)}</code><span>${meta.events[e.type]}</span><small>${sourceName(e.source)} · 强度 ${pct(e.intensity)} · ${e.duration}s · ${{manual:'手动',scenario:'实验',ambient:'随机环境'}[e.origin]}</small></div>`).join(''):'<div class="empty">世界暂时很安静。开始运行观察自主行为，或从左侧施加刺激。</div>');
}
function drawChart(){
  if(!sim) return;
  const canvas=$('chart'), width=canvas.clientWidth, height=260, dpr=window.devicePixelRatio||1;
  if(canvas.width!==Math.round(width*dpr)||canvas.height!==Math.round(height*dpr)){canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);}
  const ctx=canvas.getContext('2d'); ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
  const pad={l:35,r:12,t:16,b:28}, w=width-pad.l-pad.r,h=height-pad.t-pad.b;
  const left=Math.max(0,sim.time-599), right=Math.max(60,sim.time), span=right-left;
  const x=t=>pad.l+(t-left)/span*w,y=v=>pad.t+(1-v)*h;
  ctx.font='11px ui-monospace, monospace'; ctx.lineWidth=1;
  for(let v=0;v<=1.01;v+=.25){ctx.strokeStyle='#e2cfaa';ctx.beginPath();ctx.moveTo(pad.l,y(v));ctx.lineTo(width-pad.r,y(v));ctx.stroke();ctx.fillStyle='#79664f';ctx.fillText(Math.round(v*100),3,y(v)+4);}
  for(let i=0;i<=4;i++){const t=left+span*i/4;ctx.fillStyle='#79664f';ctx.fillText(timeLabel(Math.round(t)),Math.min(width-40,Math.max(0,x(t)-15)),height-6);}
  ctx.setLineDash([3,5]);
  sim.events.filter(e=>e.time>=left).forEach(e=>{ctx.strokeStyle='#ae7943';ctx.beginPath();ctx.moveTo(x(e.time),pad.t);ctx.lineTo(x(e.time),height-pad.b);ctx.stroke();});ctx.setLineDash([]);
  const mode=$('chart-mode').value,key=$('chart-state').value;
  $('chart-state').hidden=mode==='individual';
  const lines=mode==='compare'?sim.pets.map((p,i)=>({label:p.name,key,color:colors[i],history:p.history})):['energy','security','stress','arousal','social','exploration'].map(key=>({label:meta.states[key][0],key,color:meta.states[key][2],history:pet().history}));
  $('chart-legend').innerHTML=lines.map(l=>`<span class="legend-item"><i style="background:${l.color}"></i>${l.label}</span>`).join('');
  lines.forEach(l=>{ctx.strokeStyle=l.color;ctx.lineWidth=1.8;ctx.beginPath();l.history.forEach((f,i)=>{const px=x(f.time),py=y(f[l.key]);i===0?ctx.moveTo(px,py):ctx.lineTo(px,py);});ctx.stroke();const last=l.history.at(-1);if(last){ctx.beginPath();ctx.arc(x(last.time),y(last[l.key]),2.5,0,Math.PI*2);ctx.fillStyle=l.color;ctx.fill();}});
}
function resetConfig(){
  const presets=[...document.querySelectorAll('[data-preset]:checked')].map(el=>el.dataset.preset);
  if(!presets.length) throw Error('至少选择一组性格');
  return {presets,seed:Number($('seed').value),randomness:Number($('randomness').value),ambient:$('ambient').checked};
}
async function reset(){running=false;scenarioEnd=null;try{await action('reset',resetConfig());}catch(e){showError(e);}}
async function initialize(){
  try {
    [meta,sim]=await Promise.all([request('meta'),request('state'),EyeRenderer.ready]);
    try{const saved=JSON.parse(localStorage.getItem('lifeengine.selectedPet'));if(saved?.run===sim.run_id&&sim.pets.some(p=>p.id===saved.id))selected=saved.id;}catch{}
    $('preset-list').innerHTML=Object.entries(meta.presets).map(([k,v])=>`<div class="preset-option"><label><input type="checkbox" data-preset="${k}" ${sim.pets.some(p=>p.preset===k)?'checked':''}>${v.name}</label></div>`).join('');
    $('seed').value=sim.seed;
    $('event-type').innerHTML=Object.entries(meta.events).map(([k,v])=>`<option value="${k}">${v}</option>`).join(''); $('event-type').value='touch';
    $('chart-state').innerHTML=Object.entries(meta.states).map(([k,v])=>`<option value="${k}">${v[0]}</option>`).join('');$('chart-state').value='security';
    $('scenario').innerHTML=Object.entries(meta.scenarios).map(([k,v])=>`<option value="${k}">${v.name}</option>`).join('');
    const scenarioDescription=()=>{$('scenario-description').textContent=meta.scenarios[$('scenario').value].description;};scenarioDescription();$('scenario').onchange=scenarioDescription;
    $('open-eyes').onclick=()=>{document.querySelector('[data-tab="body"]').click();$('detail-title').scrollIntoView({behavior:'smooth',block:'start'});};
    $('open-voice').onclick=()=>{document.querySelector('[data-tab="voice"]').click();$('detail-title').scrollIntoView({behavior:'smooth',block:'start'});};
    PetAudio.setStatus(message=>{$('voice-status').textContent=message;$('audio-toggle').textContent=PetAudio.isEnabled()?'关闭声音':'开启声音';});
    $('audio-toggle').onclick=toggleAudio;
    $('audio-test').onclick=()=>auditionVoice('greet');
    $('audio-volume').oninput=()=>PetAudio.setVolume(Number($('audio-volume').value));
    $('play').onclick=async()=>{if(!running)try{await PetAudio.enableForInteraction(sim);}catch(error){showError(error);}running=!running;renderPlay();};
    $('step').onclick=()=>action('step',{seconds:1}); $('advance').onclick=()=>action('step',{seconds:60});
    $('reset').onclick=reset; $('new-seed').onclick=()=>{$('seed').value=crypto.getRandomValues(new Uint32Array(1))[0]%2147483648;reset();};
    $('stimulate').onclick=stimulate;
    $('event-type').onchange=()=>{const k=$('event-type').value;$('source').value=['noise','motion','novelty','quiet','charge'].includes(k)?'environment':'owner';};
    for(const k of ['intensity','duration','novelty','suddenness','randomness']) $(k).oninput=()=>{$(`${k==='randomness'?'random':k}-value`).textContent=k==='duration'?`${$(k).value}s`:pct(Number($(k).value));};
    $('randomness').onchange=()=>action('edit',{randomness:Number($('randomness').value)}); $('ambient').onchange=()=>action('edit',{ambient:$('ambient').checked});
    $('start-scenario').onclick=async()=>{running=false;try{await PetAudio.enableForInteraction(sim);const config=resetConfig();await action('reset',config);if(!$('error').hidden)return;await action('scenario',{key:$('scenario').value});if(!$('error').hidden)return;scenarioEnd=300;running=true;renderPlay();}catch(e){showError(e);}};
    $('creatures').onclick=e=>{const el=e.target.closest('[data-pet]');if(el)selectPet(el.dataset.pet);};
    $('device-creature').onchange=e=>selectPet(e.target.value);
    document.querySelectorAll('[data-tab]').forEach(el=>el.onclick=()=>{tab=el.dataset.tab;document.querySelectorAll('[data-tab]').forEach(x=>x.classList.toggle('active',x===el));renderDetail();});
    $('detail').addEventListener('input',e=>{if(e.target.id==='phrase-label')phraseDraft.label=e.target.value;if(e.target.dataset.param)e.target.previousElementSibling.querySelector('output').textContent=pct(Number(e.target.value));});
    $('detail').addEventListener('click',handleLabClick);
    $('detail').addEventListener('change',e=>{const el=e.target;if(el.id==='phrase-context'){phraseDraft.context=el.value;return;}if(el.id==='learning-enabled'||el.id==='learning-frozen'){el.blur();action('learn',{action:'configure',pet_id:pet().id,[el.id==='learning-enabled'?'enabled':'frozen']:el.checked});return;}if(el.dataset.param){const group=el.dataset.group,key=el.dataset.param,value=Number(el.value);el.blur();action('edit',{pet_id:pet().id,[group]:{[key]:value}});}});
    $('chart-mode').onchange=drawChart;$('chart-state').onchange=drawChart;window.addEventListener('resize',()=>{drawChart();if(tab==='body')renderGallery();if(tab==='voice')LabViews.drawVoice(pet());});
    render();
    DeviceLink.init();
    setInterval(async()=>{
      if(!running||busy||PetAudio.isRecording()||document.activeElement?.dataset.param||document.activeElement?.dataset.retain) return;
      let seconds=Number($('speed').value);
      if(scenarioEnd!==null) seconds=Math.min(seconds,scenarioEnd-sim.time);
      if(seconds>0) await action('step',{seconds});
      if(scenarioEnd!==null&&sim.time>=scenarioEnd){running=false;scenarioEnd=null;renderPlay();}
    },1000);
  }catch(e){showError(e);$('status').textContent='连接失败 · 请确认 server.py 正在运行';}
}

async function stimulate(){
  if(busy||stimulating)return;
  stimulating=true;
  const event={type:$('event-type').value,source:$('source').value,
    ...Object.fromEntries(['intensity','duration','novelty','suddenness'].map(k=>[k,Number($(k).value)]))};
  const previous=new Map(sim.pets.map(p=>[p.id,p.voice.last.id]));
  // Start audio from the click gesture, but never make the stimulus wait for it.
  let audioReady;
  try{audioReady=Promise.resolve(PetAudio.enableForInteraction(sim));}
  catch(error){audioReady=Promise.reject(error);}
  // Handle an audio failure immediately, even while the stimulus request is in flight.
  const ready=audioReady.then(()=>true,error=>{
    $('voice-status').textContent=`声音暂不可用：${error.message}；刺激仍会生效`;return false;
  });
  try{
    const ok=await action('event',event);
    if(!ok)return;
    $('stimulus-feedback').textContent=event.source==='self'||event.type==='voice_echo'?
      '自身反馈已记录，不触发外界反应或重复叫声。':
      `已施加「${meta.events[event.type]}」 · ${timeLabel(sim.time)} · ${sim.pets.length} 只小牛已接收`;
    const responsePet=pet(),run=sim.run_id,command=responsePet.voice.last.id;
    if(command!==previous.get(responsePet.id)){
      // A slow audio device must not lock the button or play an obsolete response later.
      ready.then(available=>{
        if(available&&sim.run_id===run&&pet().id===responsePet.id&&pet().voice.last.id===command)
          return PetAudio.play(responsePet,run,true);
      }).catch(error=>{$('voice-status').textContent=`声音播放失败：${error.message}；刺激已生效`;});
    }
  }finally{stimulating=false;}
}

async function toggleAudio(){
  try{if(PetAudio.isEnabled())PetAudio.disable();else await PetAudio.enable(sim);renderDetail();}catch(error){showError(error);}
}
async function auditionVoice(kind,phraseId){
  if(busy||manualVocalizing||PetAudio.isRecording())return;
  try{
    if(!PetAudio.isEnabled())await PetAudio.enable(sim);
    manualVocalizing=true;
    const ok=await action('vocalize',{pet_id:pet().id,kind,phrase_id:phraseId});
    if(ok)await PetAudio.play(pet(),sim.run_id,true);
  }catch(error){showError(error);}finally{manualVocalizing=false;}
}
async function handleLabClick(event){
  const el=event.target.closest('button');if(!el||el.disabled)return;
  if(el.dataset.eyeMode){await action('edit',{pet_id:pet().id,eye_mode:el.dataset.eyeMode});return;}
  if(el.dataset.vocal){await auditionVoice(el.dataset.vocal);return;}
  if(el.dataset.phrase){await auditionVoice('phrase',el.dataset.phrase);return;}
  if(el.dataset.rename){await action('learn',{action:'rename_phrase',pet_id:pet().id,phrase_id:el.dataset.rename,label:$('phrase-label').value.trim()});return;}
  if(el.dataset.feedback){await action('learn',{action:'feedback',pet_id:pet().id,decision_id:pet().mind.decision?.id,reward:Number(el.dataset.feedback)});return;}
  if(el.dataset.candidate){await action('learn',{action:'apply',pet_id:pet().id,candidate_id:Number(el.dataset.candidate)});return;}
  const kind=el.dataset.lab;
  if(kind==='audio-toggle'){await toggleAudio();return;}
  if(kind==='echo'){await action('event',{type:'voice_echo',source:'self',pet_id:pet().id});return;}
  if(['consolidate','search','experiment','rollback'].includes(kind)){await action('learn',{action:kind,pet_id:pet().id});return;}
  if(kind==='text-demo'||kind==='record'){
    if(busy||PetAudio.isRecording())return;
    const label=$('phrase-label').value.trim(),context=$('phrase-context').value,petId=pet().id;
    phraseDraft.label=label;phraseDraft.context=context;
    if(kind==='text-demo'&&!label){showError(Error('文字台架示范需要标签；麦克风测试可以留空。'));return;}
    el.disabled=true;
    try{
      let features;
      if(kind==='record'){
        $('record-status').textContent='请允许麦克风，然后说一小段话；录制 3 秒。';
        features=await PetAudio.record();
      }
      await action('event',{type:'utterance',source:'owner',pet_id:petId,label,context,mode:kind==='record'?'microphone':'simulated',features,intensity:.3});
    }catch(error){showError(error);el.disabled=false;}
    renderDetail();
  }
}

function animateBody(){
  if(sim){
    const now=performance.now();
    DeviceLink.update(pet(),{animate:running,phase:now/1000,now,eyes:presentEyes(pet(),now)});
    document.querySelectorAll('[data-eye-pet]').forEach(canvas=>{
      const p=sim.pets.find(p=>p.id===canvas.dataset.eyePet);
      if(p)EyeRenderer.draw(canvas,presentEyes(p,now),{height:190,key:`mini-${sim.run_id}-${p.id}`,animate:running,phase:now/1000,now});
    });
    if(tab==='body'){
      const p=pet(),e=presentEyes(p,now),v=p.expression.vibration;
      const eyes=$('eyes-preview');
      if(eyes)EyeRenderer.draw(eyes,e,{height:380,key:`full-${sim.run_id}-${p.id}`,animate:running,phase:now/1000,now});
      const motor=$('motor-preview');
      if(motor){
        const w=motor.clientWidth,h=100,dpr=devicePixelRatio||1;if(motor.width!==Math.round(w*dpr)||motor.height!==Math.round(h*dpr)){motor.width=Math.round(w*dpr);motor.height=Math.round(h*dpr);}
        const c=motor.getContext('2d');c.setTransform(dpr,0,0,dpr,0,0);c.fillStyle='#fff8e3';c.fillRect(0,0,w,h);
        let pos=0;for(const seg of v.segments){const x=pos/v.period_ms*w,sw=seg.duration_ms/v.period_ms*w;c.fillStyle=seg.intensity>0?'#8a541e':'#e2cfaa';c.fillRect(x,80-seg.intensity*65,Math.max(1,sw-1),Math.max(2,seg.intensity*65));pos+=seg.duration_ms;}
        const fraction=running?Math.min(1,(now-lastTickAt)/1000)*Number($('speed').value):0;
        const phase=((sim.time+fraction)*1000%v.period_ms)/v.period_ms;
        c.strokeStyle='#59432d';c.beginPath();c.moveTo(phase*w,8);c.lineTo(phase*w,90);c.stroke();
        c.font='11px monospace';c.fillStyle='#79664f';c.fillText('0',4,98);c.fillText(v.period_ms+' ms',Math.max(0,w-65),98);
      }
    }
  }
  requestAnimationFrame(animateBody);
}
initialize();
requestAnimationFrame(animateBody);
