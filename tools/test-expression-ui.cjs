/* Run against an isolated test server on 8767 with PLAYWRIGHT_MODULE / CHROME_PATH. */
const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1100}});const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>localStorage.setItem('lifeengine.desktopAudio','off'));
  await page.goto(process.env.LIFEENGINE_TEST_URL||'http://localhost:8767');
  await page.waitForSelector('[data-eye-pet][data-expression]');await page.click('#open-eyes');
  await page.evaluate(()=>{window.savedCanvases=[document.querySelector('[data-eye-pet]'),document.querySelector('#eyes-preview'),document.querySelector('[data-eye-sample]')];});
  for(let i=0;i<15;i++){
   await page.evaluate(()=>action('step',{seconds:1}));
   assert(await page.evaluate(()=>savedCanvases.every(c=>c.isConnected)),'Telemetry replaced a live canvas');
  }
  const held=await page.evaluate(()=>{
   const sample=mode=>({...EyeRenderer.sample(mode,'organic',meta.eye_modes),mode_control:'auto',reaction_id:0});
   const call=(mode,now,extra={})=>EyeRenderer.present({...sample(mode),...extra},{key:'test-hold',now}).mode;
   return [call('neutral',0),call('curious',500),call('curious',4499),call('curious',4501),
           call('happy',4600,{reaction_id:1}),call('asleep',5000,{reaction_id:1})];
  });
  assert.deepEqual(held,['neutral','neutral','neutral','curious','happy','happy']);
  const blink=await page.evaluate(()=>{
   const e={...EyeRenderer.sample('neutral','organic',meta.eye_modes),mode_control:'auto'};
   return [[0,0],[1,1000],[2,2000],[3,3000],[4,9500]].map(([id,now])=>EyeRenderer.present({...e,blink_id:id},{key:'test-blink',now}).blink_id);
  });
  assert.deepEqual(blink,[0,1,1,1,4]);
  assert.equal(await page.locator('[data-eye-sample]').count(),22);
  for(const mode of ['asymmetric','tinyeyes','dilated','pinpoint']){
   await page.locator(`[data-eye-mode="${mode}"]`).click();
   await page.waitForFunction(mode=>!busy&&document.querySelector('#eyes-preview').dataset.expression===mode,mode);
  }
  await page.locator('[data-eye-mode="auto"]').click();await page.waitForFunction(()=>!busy);
  await page.screenshot({path:'/tmp/lifeengine-cream-desktop.png',fullPage:true});
  await page.locator('.eye-gallery').screenshot({path:'/tmp/lifeengine-cream-expressions.png'});
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(100);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:'/tmp/lifeengine-cream-mobile.png',fullPage:true});
  assert.deepEqual(errors,[]);
  console.log({stableCanvasesAcrossUpdates:15,heldModes:held,blinkIds:blink,expressions:22,mobileOverflow:false,pageErrors:errors});
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
