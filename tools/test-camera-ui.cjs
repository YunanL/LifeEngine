/* Use a supplied portrait as a fake camera; run the real local detector in its worker. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{
 const portrait=process.env.FACE_TEST_IMAGE;if(!portrait)throw Error('Set FACE_TEST_IMAGE to a portrait JPEG');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||undefined});
 try{
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(({image})=>{
  window.cameraCanvas=document.createElement('canvas');cameraCanvas.width=640;cameraCanvas.height=480;
  const photo=new Image();photo.src=image;
  window.paintFace=async(x=180)=>{await photo.decode();const c=cameraCanvas.getContext('2d');c.fillStyle='white';c.fillRect(0,0,640,480);if(x!==null)c.drawImage(photo,x,0,280,480);};
  navigator.mediaDevices.getUserMedia=async()=>{await paintFace();window.testStream=cameraCanvas.captureStream(15);return testStream;};
 },{image:'data:image/jpeg;base64,'+fs.readFileSync(portrait).toString('base64')});
 await page.goto(process.env.LIFEENGINE_TEST_URL||'http://localhost:8766');
 await page.waitForSelector('[data-eye-pet][data-expression]');
 await page.click('#camera-toggle');
 await page.waitForFunction(()=>document.getElementById('camera-status').textContent.includes('正在注视'),{},{timeout:45000});
 const pose=()=>page.evaluate(()=>{const p=sim.pets[0],e=presentEyes(p);return {x:e.gaze_x,y:e.gaze_y,mode:e.mode,original:p.expression.eyes.mode};});
 await page.evaluate(()=>paintFace(0));await page.waitForTimeout(1400);const left=await pose();
 await page.evaluate(()=>paintFace(350));await page.waitForTimeout(1400);const right=await pose();
 assert(left.x>right.x+.3,JSON.stringify({left,right}));assert.equal(right.mode,right.original);
 await page.evaluate(()=>paintFace(null));await page.waitForTimeout(2100);
 assert.match(await page.textContent('#camera-status'),/没有看到人脸/);
 const recovered=await pose();const native=await page.evaluate(()=>sim.pets[0].expression.eyes.gaze_x);assert(Math.abs(recovered.x-native)<.03);
 await page.click('#camera-toggle');assert.equal(await page.evaluate(()=>testStream.getTracks()[0].readyState),'ended');
 await page.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('denied','NotAllowedError');};});await page.click('#camera-toggle');await page.waitForTimeout(100);
 assert.match(await page.textContent('#camera-status'),/未获摄像头权限/);assert.deepEqual(errors,[]);
 console.log({realDetector:true,tracking:{left:left.x,right:right.x},lostFaceRecovery:true,cameraStopped:true,permissionDenied:true,pageErrors:errors});
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
