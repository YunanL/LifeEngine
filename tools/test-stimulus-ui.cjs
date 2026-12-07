/* Regression checks against an isolated server on port 8767; never use a live experiment. */
const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{
  const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
  try{
    const page=await browser.newPage();const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto(process.env.LIFEENGINE_TEST_URL||'http://localhost:8767');
    await page.waitForFunction(()=>document.querySelector('#device-creature')?.options.length>0);
    await page.evaluate(()=>{
      window.realEnable=PetAudio.enableForInteraction;
      PetAudio.enableForInteraction=()=>new Promise(()=>{});
    });
    async function stimulateOnce(){
      const before=await page.evaluate(()=>({events:sim.events.length,voice:pet().voice.last.id,time:sim.time}));
      await page.click('#stimulate');
      await page.waitForFunction(before=>!busy&&!stimulating&&sim.events.length===before.events+1,before);
      assert.equal(await page.evaluate(()=>sim.time),before.time);
      assert(await page.evaluate(id=>pet().voice.last.id>id,before.voice));
      assert.equal(await page.locator('#stimulate').isEnabled(),true);
      assert((await page.locator('#stimulus-feedback').textContent()).includes('已施加'));
    }
    // A never-resolving audio start previously swallowed all future stimuli.
    await stimulateOnce();await stimulateOnce();
    await page.evaluate(()=>{manualVocalizing=true;PetAudio.isRecording=()=>true;});
    await stimulateOnce();
    await page.evaluate(()=>{manualVocalizing=false;PetAudio.isRecording=()=>false;PetAudio.enableForInteraction=()=>Promise.reject(Error('模拟音频拒绝'));});
    await stimulateOnce();
    assert((await page.locator('#voice-status').textContent()).includes('刺激仍会生效'));
    await page.evaluate(()=>{PetAudio.enableForInteraction=()=>{throw Error('模拟音频初始化失败');};});
    await stimulateOnce();
    // Exercise the real audio timeout rather than only a rejected test promise.
    await page.evaluate(()=>{
      PetAudio.enableForInteraction=window.realEnable;
      window.AudioContext=class{constructor(){throw Error('Browser audio is disabled');}};
    });
    await stimulateOnce();await stimulateOnce();
    // Computer playback must not need a browser AudioContext at all.
    await page.reload();
    await page.waitForFunction(()=>document.querySelector('#device-creature')?.options.length>0);
    await page.selectOption('#device-creature','1');
    await stimulateOnce();
    await page.waitForFunction(()=>PetAudio.isEnabled());
    assert.deepEqual(errors,[]);
    console.log('PASS: stimulus delivery survives pending, rejected, thrown and timed-out audio; controls remain usable; selected personality receives stimuli.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exit(1);});
