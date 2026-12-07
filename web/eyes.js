/* Fixed user-supplied artwork; only the two eye masks and mouth are animated. */
window.EyeRenderer = (() => {
  const artwork = new Image();
  let baseArtwork;
  let eyeMasks=[];
  const ready = new Promise((resolve, reject) => {
    artwork.onload = () => {
      // Remove the original mouth ink locally, sampling its actual skin texture.
      // The source PNG is kept unchanged and all other pixels are copied verbatim.
      baseArtwork=document.createElement('canvas');baseArtwork.width=1254;baseArtwork.height=1254;
      const c=baseArtwork.getContext('2d');c.drawImage(artwork,0,0,1254,1254);
      const frame=c.getImageData(0,0,1254,1254), original=new Uint8ClampedArray(frame.data);
      eyeMasks=makeEyeMasks(original);
      const anchors=[[335,662],[350,651],[375,640],[400,632],[425,626],[475,617],[525,612],[625,609],[700,611],[750,615],[800,621],[825,626],[850,631],[875,638],[900,649],[925,665],[950,672]];
      for(let x=335;x<=950;x++) {
        const i=Math.max(0,anchors.findIndex((a,j)=>j<anchors.length-1&&x>=a[0]&&x<=anchors[j+1][0]));
        const [ax,ay]=anchors[i], [bx,by]=anchors[i+1];
        const guess=Math.round(mix(ay,by,(x-ax)/(bx-ax)));
        let row=guess, darkest=765;
        for(let y=guess-3;y<=guess+3;y++) {
          const k=(y*1254+x)*4, value=original[k]+original[k+1]+original[k+2];
          if(value<darkest){darkest=value;row=y;}
        }
        if(darkest>500)continue;
        for(let y=row-4;y<=row+4;y++) {
          const k=(y*1254+x)*4, above=((row-7)*1254+x)*4, below=((row+7)*1254+x)*4;
          for(let channel=0;channel<3;channel++)frame.data[k+channel]=mix(original[above+channel],original[below+channel],(y-row+7)/14);
        }
      }
      c.putImageData(frame,0,0);resolve();
    };
    artwork.onerror = () => reject(new Error('小怪兽图片加载失败，请刷新页面重试。'));
  });
  artwork.src = '/assets/monster.png';
  const transitions = new Map(), ink = '#29231f';
  // Coordinates use the original 1254 × 1254 artwork. The body never moves.
  function makeEyeMasks(pixels) {
    // Trace the original sclera's lower silhouette, including its antialiased rim.
    // A hand-estimated oval left the old eye visible underneath the new eyelids.
    return [[363,563,492,-.045],[693,893,484,.04]].map(([left,right,top,slope])=>{
      const mask=new Path2D(), bounds=[];
      for(let x=left;x<=right;x++) {
        let bottom=-1,first=592;
        for(let y=480;y<592;y++) {
          const i=(y*1254+x)*4, r=pixels[i],g=pixels[i+1],b=pixels[i+2];
          if(g>90&&r>80&&b>75&&g>=r-4&&b>=r-18){bottom=y;first=Math.min(first,y);}
        }
        const brim=top+(x-left)*slope;
        if(bottom<0)bottom=brim+3;
        bounds.push({x,top:Math.min(brim,first-2),bottom:Math.min(591,bottom+3)});
      }
      bounds.forEach((p,i)=>i?mask.lineTo(p.x,p.top):mask.moveTo(p.x,p.top));
      for(const p of bounds.reverse())mask.lineTo(p.x,p.bottom);
      mask.closePath();return mask;
    });
  }
  // Lip tension, smile curvature, opening, asymmetric pull. The mouth stays full-width.
  const toothMask=new Path2D('M824 623 L895 641 C884 656 868 674 856 685 C843 693 835 655 824 623 Z');
  const mouths = {
    asymmetric:[.6,-.22,.48,22],tinyeyes:[.6,0,.9,0],dilated:[1,.72,.82,0],pinpoint:[.85,-.3,.38,0],
    neutral:[1,0,0,0], curious:[.43,.12,.65,20], focused:[.65,-.15,0,0],
    happy:[1,1,.88,0], excited:[.9,1,1,0], affectionate:[.78,.85,.5,0],
    sleepy:[.55,-.08,.3,0], asleep:[.32,0,.18,0], startled:[.40,0,1,0],
    wary:[.67,-.4,.45,0], annoyed:[.87,-.95,.58,0], sad:[.72,-1,.12,0],
    shy:[.52,.6,.15,-20], bored:[.67,-.22,0,0], confused:[.6,-.35,.58,28],
    playful:[.88,1,.85,-20], wink:[.85,.9,.3,-18], skeptical:[.67,-.4,.12,25],
  };
  const mix = (a,b,t) => {
    const value=a+(b-a)*t;
    return Math.abs(value-b)<.001?b:value;
  };
  function symbol(c,shape,x,y,r) {
    c.beginPath();
    if(shape==='heart') {
      c.moveTo(x,y+r);c.bezierCurveTo(x-r*2,y-r*.3,x-r,y-r*1.5,x,y-r*.4);
      c.bezierCurveTo(x+r,y-r*1.5,x+r*2,y-r*.3,x,y+r);
    } else if(shape==='star') {
      for(let i=0;i<10;i++) {
        const a=-Math.PI/2+i*Math.PI/5, radius=r*(i%2?.45:1);
        const px=x+Math.cos(a)*radius, py=y+Math.sin(a)*radius;
        i?c.lineTo(px,py):c.moveTo(px,py);
      }
      c.closePath();
    } else c.ellipse(x,y,r,r*1.12,0,0,Math.PI*2);
    c.fill();
  }
  function eye(c,e,pose,index,blink,phase) {
    const cx=index?793:463, side=index?1:-1;
    c.save();
    // First clear every original eye pixel, then draw the new eye in that socket.
    c.fillStyle='#201d19';c.fill(eyeMasks[index]);
    let eyeScale=pose.eye_scale??1;
    if(e.mode==='asymmetric')eyeScale=index?1:.36;
    else if(e.mode==='tinyeyes')eyeScale=.17;
    else if(['curious','confused','skeptical'].includes(e.mode)&&index===0)eyeScale*=.78;
    if(eyeScale<.999){c.translate(cx,535);c.scale(eyeScale,eyeScale);c.translate(-cx,-535);}
    c.clip(eyeMasks[index]);
    const sclera=c.createLinearGradient(0,484,0,588);
    sclera.addColorStop(0,'#afc9c2');sclera.addColorStop(1,'#e4efdf');
    c.fillStyle=sclera;c.fillRect(cx-110,480,225,110);
    const jitter=e.mode==='confused'?Math.sin(phase*7)*2:0;
    const px=cx-side*19+(e.gaze_x||0)*27+jitter;
    const py=518+(e.gaze_y||0)*15+(e.mode==='shy'?12:0);
    c.fillStyle='#98b5ac';c.strokeStyle=ink;c.lineWidth=3.5;
    c.beginPath();c.ellipse(px,py,23,25,0,0,Math.PI*2);c.fill();c.stroke();
    c.fillStyle=ink;
    const emphasis=pose.pupil_shape==='star'?1.9:pose.pupil_shape==='heart'?1.65:e.mode==='dilated'?1.2:e.mode==='startled'?.65:1;
    const size=(pose.pupil_shape==='small'?5:9)*(e.pupil_size||.62)/.62*(pose.pupil_scale??1)*emphasis;
    symbol(c,pose.pupil_shape,px,py,size*(pose.pupil_shape==='round'?1:1.55));
    c.fillStyle='#f6fbf1';c.beginPath();c.arc(px-5,py-7,3,0,Math.PI*2);c.fill();
    const expressive=!['neutral','bored','focused','sleepy','asleep'].includes(e.mode);
    const open=Math.max(0,Math.min(1,(expressive ? .5+(pose.openness-.5)*1.35 : pose.openness)*blink));
    const lid=486+(1-open)*93, tilt=-(pose.lid_tilt||0)*side*145;
    c.fillStyle='#201d19';
    c.beginPath();c.moveTo(cx-120,475);c.lineTo(cx+120,475);
    c.lineTo(cx+120,lid+tilt);c.quadraticCurveTo(cx,lid+7,cx-120,lid-tilt);c.closePath();c.fill();
    if(pose.lower_lid>.001) {
      c.beginPath();c.ellipse(cx,640-pose.lower_lid*112,115,47,0,0,Math.PI*2);c.fill();
    }
    if(['happy','playful'].includes(e.mode)&&open>.35){
      c.fillStyle='#201d19';c.fillRect(cx-115,480,230,112);
      c.strokeStyle='#dcecdf';c.lineWidth=13;c.lineCap='round';
      c.beginPath();c.moveTo(cx-72,551);c.bezierCurveTo(cx-40,493,cx+40,493,cx+72,551);c.stroke();
    }
    if(open<.07) {
      c.fillStyle='#201d19';c.fillRect(cx-115,480,230,110);
      c.strokeStyle='#b3c9bd';c.lineWidth=5;c.lineCap='round';c.beginPath();
      c.moveTo(cx-65,544);c.quadraticCurveTo(cx,562,cx+65,544);c.stroke();
    }
    c.restore();
  }
  function mouth(c,pose) {
    const [tension,smile,opening,offset]=pose;
    c.save();
    // One continuous mouth spans both cheeks. Its right upper lip carries the tusk.
    // Keep that attachment fixed, and express opening with the full lower lip.
    const bend=smile*(smile>0?43:34), pull=offset*.8, lipTension=(1-tension)*16;
    // Exaggerate inside the original muzzle: never spill over its chin or scarf.
    const muzzle=new Path2D('M326 650 C420 579 765 574 952 650 L949 750 C836 745 730 733 625 735 C515 735 423 749 331 757 Z');
    c.clip(muzzle);
    const outline=new Path2D();
    outline.moveTo(335,662);
    outline.bezierCurveTo(440+pull,606+bend+lipTension,675+pull,588+bend,825,626);
    outline.bezierCurveTo(885,639,929,658,950,672);
    if(opening>.04) {
      const upperMiddle=609+bend*.75+lipTension*.375;
      const depth=Math.min(opening*178,Math.max(40,(736-upperMiddle)/.8));
      // Lower lip follows the entire upper seam when closed, then opens smoothly.
      outline.bezierCurveTo(929,658+depth*.28,885,639+depth*.62,825,Math.min(742,626+depth*.78));
      outline.bezierCurveTo(675+pull,588+bend+depth,440+pull,606+bend+lipTension+depth*.8,335,662);
      outline.closePath();c.fillStyle='#49322d';c.fill(outline);
      c.save();c.clip(outline);c.fillStyle='#c78379';c.beginPath();
      c.ellipse(625,upperMiddle+depth*.79,195,depth*.29,0,0,Math.PI*2);c.fill();c.restore();
    }
    c.strokeStyle=ink;c.lineWidth=6;c.lineCap='round';c.lineJoin='round';c.stroke(outline);
    // Restore the original tooth, including its texture, over the moving mouth.
    c.save();c.clip(toothMask);c.drawImage(artwork,0,0,1254,1254);c.restore();
    c.restore();
  }
  function draw(canvas,eyes,{height=360,key,animate=false,phase=0,now=performance.now(),pixelRatio=window.devicePixelRatio||1,width=canvas.clientWidth||160}={}) {
    const w=width, ratio=pixelRatio;
    if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(height*ratio)) {
      canvas.width=Math.round(w*ratio);canvas.height=Math.round(height*ratio);
    }
    const c=canvas.getContext('2d');c.setTransform(ratio,0,0,ratio,0,0);c.clearRect(0,0,w,height);
    if(!artwork.complete||!artwork.naturalWidth)return;
    let e=eyes, blink=1, m=mouths[eyes.mode]||mouths.neutral;
    if(key) {
      let cache=transitions.get(key);
      if(!cache) {
        cache={last:now,eyes:structuredClone(eyes),mouth:[...m],blinkId:eyes.blink_id,blinkAt:-1000};
        if(transitions.size>64)transitions.delete(transitions.keys().next().value);
        transitions.set(key,cache);
      }
      const alpha=1-Math.exp(-Math.max(0,Math.min(100,now-cache.last))/100);
      for(const k of ['gaze_x','gaze_y','pupil_size'])cache.eyes[k]=mix(cache.eyes[k]||0,eyes[k]||0,alpha);
      for(const side of ['left','right']) {
        for(const k of ['openness','lid_tilt','lower_lid','eye_scale','pupil_scale']){const fallback=['eye_scale','pupil_scale'].includes(k)?1:0;cache.eyes[side][k]=mix(cache.eyes[side][k]??fallback,eyes[side][k]??fallback,alpha);}
        cache.eyes[side].pupil_shape=eyes[side].pupil_shape;
      }
      cache.eyes.mode=eyes.mode;cache.mouth=cache.mouth.map((v,i)=>mix(v,m[i],alpha));
      if(cache.blinkId!==eyes.blink_id){cache.blinkId=eyes.blink_id;if(animate)cache.blinkAt=now;}
      const age=now-cache.blinkAt,duration=eyes.blink_duration_ms||160;
      if(animate&&age>=0&&age<duration)blink=Math.abs(age/duration*2-1);
      cache.last=now;e=cache.eyes;m=cache.mouth;
    }
    const size=Math.min(w,height), scale=size/1254;
    c.save();c.translate((w-size)/2,(height-size)/2);c.scale(scale,scale);
    c.drawImage(baseArtwork||artwork,0,0,1254,1254);
    eye(c,e,e.left,0,blink,animate?phase:0);eye(c,e,e.right,1,blink,animate?phase:0);
    mouth(c,m);c.restore();canvas.dataset.expression=e.mode;
  }
  function sample(mode,style,definitions) {
    const [open,tilt,bottom,left,right,pupil]=definitions[mode].pose;
    const pose=(scale,index)=>({eye_scale:definitions[mode].eye_scale?.[index]??1,pupil_scale:definitions[mode].pupil_scale??1,openness:Math.min(1,open*scale*.9),lid_tilt:tilt,lower_lid:bottom,pupil_shape:pupil});
    return {mode,style,gaze_x:0,gaze_y:0,pupil_size:.62,left:pose(left,0),right:pose(right,1),blink_id:0};
  }
  const presentations=new Map();
  function present(eyes,{key,now=performance.now(),animate=true}){
    let state=presentations.get(key);
    if(!state){
      if(presentations.size>=128)presentations.delete(presentations.keys().next().value);
      state={pose:structuredClone(eyes),until:now+4500,reaction:eyes.reaction_id||0,blink:eyes.blink_id,lastBlink:-10000};
      presentations.set(key,state);
    }
    const manual=eyes.mode_control!=='auto';
    const reaction=(eyes.reaction_id||0)!==state.reaction;
    const urgent=['asleep','startled','tinyeyes','pinpoint','annoyed','wary'].includes(eyes.mode);
    const interrupt=urgent&&!['asleep','startled','tinyeyes','pinpoint','annoyed','wary'].includes(state.pose.mode)&&!(state.pose.reaction_id&&now<state.until);
    const bodyChanged=eyes.physiology_mode!==state.pose.physiology_mode;
    if(manual||bodyChanged||eyes.mode_control!==state.pose.mode_control||reaction||
        (animate&&(now>=state.until||interrupt))){
      if(eyes.mode!==state.pose.mode||reaction)state.until=now+4500;
      state.pose=structuredClone(eyes);state.reaction=eyes.reaction_id||0;
    }else if(eyes.mode===state.pose.mode)state.pose=structuredClone(eyes);
    if(eyes.blink_id!==state.blink&&now-state.lastBlink>=8000){state.blink=eyes.blink_id;state.lastBlink=now;}
    return {...state.pose,gaze_x:eyes.gaze_x,gaze_y:eyes.gaze_y,pupil_size:eyes.pupil_size,blink_id:state.blink};
  }
  return {draw,sample,ready,present};
})();
