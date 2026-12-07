window.FaceTracking=(()=>{
  const $=id=>document.getElementById(id),video=$('camera-video');
  let stream,worker,timer,generation=0,starting=false,inflight=false,ready=false;
  let target=null,lastSeen=-Infinity,previous=null,lastVideoTime=-1;
  let gaze={x:0,y:0},lastApplied=0;
  const clamp=x=>Math.max(-1,Math.min(1,x));
  const status=text=>{$('camera-status').textContent=text;};
  function clearBox(){const c=$('camera-overlay');c.getContext('2d').clearRect(0,0,c.width,c.height);}
  function stop(message='摄像头已关闭'){
    generation++;clearInterval(timer);timer=null;
    worker?.terminate();worker=null;stream?.getTracks().forEach(t=>t.stop());stream=null;
    video.srcObject=null;ready=false;inflight=false;starting=false;target=null;previous=null;lastSeen=-Infinity;lastVideoTime=-1;
    $('camera-preview').hidden=true;$('camera-toggle').textContent='开启摄像头';status(message);clearBox();
  }
  function faces(data){
    inflight=false;
    const boxes=data.faces.filter(b=>b.width>0&&b.height>0);
    const center=b=>({x:(b.originX+b.width/2)/data.width,y:(b.originY+b.height/2)/data.height});
    // Prefer the existing nearby face; otherwise choose the largest visible face.
    let box;
    if(previous){
      const ranked=boxes.map(b=>({b,p:center(b)})).sort((a,b)=>Math.hypot(a.p.x-previous.x,a.p.y-previous.y)-Math.hypot(b.p.x-previous.x,b.p.y-previous.y));
      if(ranked[0]&&Math.hypot(ranked[0].p.x-previous.x,ranked[0].p.y-previous.y)<.3)box=ranked[0].b;
    }
    box??=boxes.sort((a,b)=>b.width*b.height-a.width*a.height)[0];
    clearBox();
    if(!box){if(performance.now()-lastSeen>900){previous=null;status('没有看到人脸 · 正在寻找你');}return;}
    previous=center(box);lastSeen=performance.now();
    // Preview is mirrored: the gaze follows the same screen direction as the face.
    target={x:clamp((.5-previous.x)*2.6),y:clamp((previous.y-.5)*2.6)};
    const canvas=$('camera-overlay');canvas.width=data.width;canvas.height=data.height;
    const c=canvas.getContext('2d');c.strokeStyle='#edc66a';c.lineWidth=3;c.strokeRect(box.originX,box.originY,box.width,box.height);
    status($('camera-follow').checked?`看到 ${boxes.length} 张人脸 · 正在注视${boxes.length>1?'其中一位':''}`:'已看到人脸 · 眼睛跟随已暂停');
  }
  async function capture(){
    if(!ready||inflight||document.hidden||video.readyState<2||video.currentTime===lastVideoTime)return;
    inflight=true;const session=generation;
    try{
      const frame=await createImageBitmap(video);
      if(session!==generation){frame.close();return;}
      lastVideoTime=video.currentTime;worker.postMessage({type:'frame',frame,timestamp:performance.now()},[frame]);
    }catch(error){if(session===generation)stop('无法读取摄像头画面，请重新开启：'+error.message);}
  }
  async function start(){
    if(starting||stream){stop();return;}
    if(!navigator.mediaDevices?.getUserMedia){status('请通过 http://localhost:8766 打开模拟器，并使用支持摄像头的浏览器');return;}
    starting=true;const session=++generation;$('camera-toggle').textContent='取消开启';status('请允许浏览器使用摄像头…');
    try{
      const acquired=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:640},height:{ideal:480},frameRate:{ideal:15,max:20}},audio:false});
      if(session!==generation){acquired.getTracks().forEach(t=>t.stop());return;}
      stream=acquired;video.srcObject=stream;await video.play();if(session!==generation)return;
      stream.getVideoTracks()[0].addEventListener('ended',()=>{if(session===generation)stop('摄像头连接已结束，请重新开启');});
      $('camera-preview').hidden=false;$('camera-toggle').textContent='关闭摄像头';status('正在加载本地人脸检测…');
      worker=new Worker('/face-worker.js');
      worker.onmessage=({data})=>{if(session!==generation)return;if(data.type==='ready'){ready=true;starting=false;status('摄像头已开启 · 正在寻找人脸');timer=setInterval(capture,120);}else if(data.type==='faces')faces(data);else stop('人脸检测加载失败，请重新开启：'+data.message);};
      worker.onerror=()=>{if(session===generation)stop('人脸检测运行失败，请刷新页面重试');};
      worker.postMessage({type:'init'});
    }catch(error){if(session===generation)stop(error.name==='NotAllowedError'?'未获摄像头权限，请在浏览器地址栏允许摄像头后重试':error.name==='NotFoundError'?'未找到摄像头，请检查设备连接':'无法开启摄像头：'+error.message);}
  }
  function apply(eyes,now=performance.now()){
    if(eyes.physiology_mode==='sleeping')return eyes;
    const active=ready&&$('camera-follow').checked&&target&&now-lastSeen<900;
    const gain=eyes.physiology_mode&&eyes.physiology_mode!=='alert'?.25:1;
    const desired=active?{x:target.x*gain,y:target.y*gain}:{x:eyes.gaze_x||0,y:eyes.gaze_y||0};
    const alpha=1-Math.exp(-Math.min(100,Math.max(0,now-lastApplied))/160);lastApplied=now;
    gaze.x+=(desired.x-gaze.x)*alpha;gaze.y+=(desired.y-gaze.y)*alpha;
    if(!active&&Math.abs(gaze.x-desired.x)+Math.abs(gaze.y-desired.y)<.005)return eyes;
    return {...eyes,gaze_x:gaze.x,gaze_y:gaze.y};
  }
  $('camera-toggle').onclick=start;
  $('camera-follow').onchange=()=>status($('camera-follow').checked?(ready?'正在寻找人脸':'摄像头未开启'):'眼睛跟随已暂停');
  window.addEventListener('pagehide',()=>stop());
  return {apply};
})();
