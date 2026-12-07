/* USB frame transport: same renderer as the simulator; send only the changing face. */
window.DeviceLink = (() => {
  const SIZE=320;
  const canvas=document.createElement('canvas');
  let status=null, initialized=false, sending=false, lastSent=0, lastDraw=0;
  let fullFrame=true, session=null, petId=null, suspended=false, failedAt=0;
  const $=id=>document.getElementById(id);
  async function api(action,data) {
    const response=await fetch('/api/device/'+action,data===undefined?{}:{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
    });
    const result=await response.json();
    if(!response.ok)throw Error(result.error||'设备请求失败');
    return result;
  }
  function renderStatus() {
    if(!status)return;
    const select=$('device-port'), previous=select.value;
    if([...select.options].map(x=>x.value).join('|')!==status.ports.join('|')) {
      select.replaceChildren(...status.ports.map(port=>new Option(port,port)));
      if(status.ports.includes(previous))select.value=previous;
    }
    $('device-connect').disabled=status.connected||!status.available||!status.ports.length;
    $('device-disconnect').disabled=!status.connected;
    select.disabled=status.connected;
    const el=$('device-status');
    el.dataset.state=status.ready?'ready':status.connected?'waiting':'off';
    el.textContent=status.last_error?status.last_error:status.ready?
      `同步中 · 已确认 ${status.frames} 帧 · 320×320`:
      status.connected?'串口已连接，等待板子就绪…':
      status.available?'未连接 · USB 接上后选择串口':'请使用项目 .venv 中的 Python 启动，以启用 USB';
  }
  async function refresh() {
    try {
      const next=await api('status');
      if(next.session!==session||(!status?.ready&&next.ready))fullFrame=true;
      session=next.session;status=next;renderStatus();
    }catch(error){$('device-status').textContent=error.message;}
  }
  async function connect() {
    $('device-connect').disabled=true;suspended=true;
    try {
      status=await api('connect',{port:$('device-port').value});
      fullFrame=true;failedAt=0;renderStatus();
    }catch(error){$('device-status').textContent=error.message;}
    finally{suspended=false;await refresh();}
  }
  async function disconnect() {
    suspended=true;$('device-disconnect').disabled=true;
    try{status=await api('disconnect',{});renderStatus();}
    catch(error){$('device-status').textContent=error.message;}
    finally{suspended=false;}
  }
  function encode(rect) {
    const pixels=canvas.getContext('2d').getImageData(rect.x,rect.y,rect.width,rect.height).data;
    const bytes=new Uint8Array(rect.width*rect.height*2);
    for(let p=0,i=0;p<pixels.length;p+=4,i+=2){
      const rgb=((pixels[p]>>3)<<11)|((pixels[p+1]>>2)<<5)|(pixels[p+2]>>3);
      bytes[i]=rgb&255;bytes[i+1]=rgb>>8;
    }
    let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return btoa(binary);
  }
  function update(p,{animate,phase,now,eyes}) {
    if(!initialized||suspended||!status?.ready||status.resolution!==SIZE)return;
    if(p.id!==petId){petId=p.id;fullFrame=true;}
    $('device-pet').textContent=`当前板上个体：${p.name}`;
    // Keep blink timing alive even while a USB delivery is awaiting acknowledgement.
    if(now-lastDraw>=40) {
      EyeRenderer.draw(canvas,eyes||p.expression.eyes,{height:SIZE,width:SIZE,pixelRatio:1,
        key:`device-${session}-${p.id}`,animate,phase,now});lastDraw=now;
    }
    if(sending||now-lastSent<125||now-failedAt<1500)return;
    const isFull=fullFrame;
    // Keep each native-resolution tile below the board's 64KB USB buffer.
    // Capture all initial tiles from the same canvas before awaiting any delivery.
    const rects=isFull?Array.from({length:10},(_,i)=>({x:0,y:i*32,width:SIZE,height:32})):
      [{x:80,y:118,width:168,height:76}];
    const packets=rects.map(rect=>({...rect,resolution:SIZE,pixels:encode(rect)}));
    const currentSession=session,currentPet=p.id;
    sending=true;lastSent=now;
    (async()=>{
      let result;
      for(const packet of packets)result=await api('frame',packet);
      return result;
    })().then(result=>{
      if(session===currentSession&&petId===currentPet){fullFrame=false;status.frames=result.frames;}
    }).catch(error=>{
      fullFrame=true;failedAt=performance.now();$('device-status').textContent=error.message;
    }).finally(()=>{sending=false;});
  }
  function init() {
    if(initialized)return;initialized=true;
    $('device-connect').onclick=connect;$('device-disconnect').onclick=disconnect;
    $('device-refresh').onclick=refresh;
    refresh();setInterval(refresh,1000);
  }
  return {init,update};
})();
