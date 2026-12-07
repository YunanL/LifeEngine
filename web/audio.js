/* Local Web Audio synthesis playback and explicitly requested microphone features. */
window.PetAudio = (()=>{
  let context,source,gainNode,currentKey='',enabled=false,volume=.35,recording=false,lastPlay=0;
  let userMuted=false,playTicket=0;
  try{userMuted=localStorage.getItem('lifeengine.desktopAudio')==='off';}catch{}
  const preference=value=>{try{localStorage.setItem('lifeengine.desktopAudio',value);}catch{}};
  const seen=new Map();
  let status=()=>{};
  async function unlock(){
    if(!context||context.state==='closed')context=new (window.AudioContext||window.webkitAudioContext)();
    if(context.state!=='running'){
      let timeout;
      try{
        await Promise.race([context.resume(),new Promise((_,reject)=>{
          timeout=setTimeout(()=>reject(Error('浏览器未启动声音，可点击「开启声音」重试')),1500);
        })]);
      }finally{clearTimeout(timeout);}
    }
  }
  function stop(){if(source){try{source.stop();}catch{}source=null;}}
  async function enable(sim){enabled=true;userMuted=false;preference('on');for(const p of sim.pets)seen.set(`${sim.run_id}:${p.id}`,p.voice.last.id);status('电脑声音已开启 · 仅播放当前选中个体');}
  function disable(){enabled=false;userMuted=true;preference('off');playTicket++;stop();fetch('/api/speaker/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).catch(()=>{});status('电脑声音已静音');}
  async function enableForInteraction(sim){if(!userMuted&&!enabled)await enable(sim);}
  async function play(p,runId,force=false){
    const command=p.voice.last,key=`${runId}:${p.id}`;
    seen.set(key,command.id);currentKey=key;
    if(!enabled||!command.id||recording)return;
    if(!force&&performance.now()-lastPlay<1500)return;
    const ticket=++playTicket;
    const response=await fetch('/api/speaker/play',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({pet_id:p.id,command_id:command.id,run:runId,volume})});
    const result=await response.json();
    if(!response.ok)throw Error(result.error||'电脑播放失败');
    if(ticket===playTicket){lastPlay=performance.now();status(`${p.name} · ${command.label} · 电脑扬声器`);}
  }
  function observe(p,runId){
    const key=`${runId}:${p.id}`,old=seen.get(key)||0;
    if(currentKey&&currentKey!==key){playTicket++;stop();}currentKey=key;
    if(p.voice.last.id!==old){seen.set(key,p.voice.last.id);if(enabled)play(p,runId).catch(e=>status(e.message));}
    if(seen.size>100)seen.clear();
  }
  function features(buffer){
    const original=buffer.getChannelData(0),rate=buffer.sampleRate;
    const audio=new Float32Array(Math.floor(original.length*8000/rate));
    for(let i=0;i<audio.length;i++)audio[i]=original[Math.min(original.length-1,Math.round(i*rate/8000))];
    const frames=[];
    for(let start=0;start+256<audio.length;start+=128){
      const window=audio.subarray(start,start+256);
      let energy=0;for(const x of window)energy+=x*x;
      const rms=Math.sqrt(energy/256);
      let pitch=0,best=.58;
      if(rms>.006){
        for(let lag=9;lag<=100;lag++){
          let cross=0,powerA=0,powerB=0;
          for(let j=0;j<256-lag;j++){cross+=window[j]*window[j+lag];powerA+=window[j]**2;powerB+=window[j+lag]**2;}
          const correlation=cross/Math.sqrt(powerA*powerB||1);
          if(correlation>best){best=correlation;pitch=8000/lag;}
        }
      }
      frames.push({rms,pitch});
    }
    const peak=Math.max(0,...frames.map(f=>f.rms));
    if(peak<.006)throw Error('未检测到足够声音，请靠近麦克风再试。');
    const threshold=Math.max(.006,peak*.12);
    const first=frames.findIndex(f=>f.rms>threshold);
    let last=frames.length-1;while(last>first&&frames[last].rms<=threshold)last--;
    const active=frames.slice(first,last+1),energy=[],pitch=[];
    for(let slot=0;slot<12;slot++){
      const group=active.slice(Math.floor(slot*active.length/12),Math.max(Math.floor(slot*active.length/12)+1,Math.floor((slot+1)*active.length/12)));
      energy.push(Math.min(1,group.reduce((sum,f)=>sum+f.rms,0)/Math.max(1,group.length)/peak));
      const voiced=group.filter(f=>f.pitch>0);
      const f0=voiced.length?voiced.reduce((sum,f)=>sum+f.pitch,0)/voiced.length:150;
      pitch.push(Math.max(0,Math.min(1,Math.log(f0/80)/Math.log(900/80))));
    }
    let peaks=0,inside=false;for(const value of energy){if(value>.45&&!inside){peaks++;inside=true;}if(value<.3)inside=false;}
    return {pitch,energy,duration:Math.max(.1,Math.min(5,active.length*.016)),syllables:Math.min(6,Math.max(1,peaks))};
  }
  async function record(){
    if(recording)throw Error('正在录音');
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('当前浏览器不支持麦克风示范，请使用 Chrome 或文字台架示范。');
    recording=true;playTicket++;stop();let stream,complete=false;
    try{
      await unlock();stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:false}});
      status('正在本地录音 3 秒；只发送声学特征，不上传原始录音');
      const chunks=[],recorder=new MediaRecorder(stream);
      const blob=await new Promise((resolve,reject)=>{
        recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
        recorder.onerror=e=>reject(Error(e.error?.message||'录音失败'));
        recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType}));
        recorder.start();setTimeout(()=>{if(recorder.state==='recording')recorder.stop();},3000);
      });
      const buffer=await context.decodeAudioData(await blob.arrayBuffer());
      const result=features(buffer);complete=true;return result;
    }catch(error){
      if(error.name==='NotAllowedError')throw Error('麦克风权限未开启。允许 localhost 使用麦克风，或先用文字台架示范。');
      throw error;
    }finally{stream?.getTracks().forEach(track=>track.stop());recording=false;status(complete?'录音已完成 · 特征已在浏览器内提取':'录音未完成，可重试或使用文字台架');}
  }
  return {enable,enableForInteraction,disable,play,observe,record,features,setVolume:v=>{volume=Math.max(0,Math.min(.6,v));if(gainNode&&context)gainNode.gain.setTargetAtTime(volume,context.currentTime,.04);},
          setStatus:f=>{status=f;status(userMuted?'声音已静音 · 点击「开启声音」恢复':'声音由电脑直接播放 · 点击「试听电脑叫声」检查');},isEnabled:()=>enabled,isRecording:()=>recording};
})();
