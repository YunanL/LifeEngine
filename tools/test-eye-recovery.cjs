/* Every exaggerated pose must return pixel-exactly to a freshly drawn neutral pose. */
const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});try{
 const page=await browser.newPage();await page.goto(process.env.LIFEENGINE_TEST_URL||'http://localhost:8767');
 await page.waitForSelector('[data-eye-pet][data-expression]');
 const results=await page.evaluate(async()=>{
  await EyeRenderer.ready;
  const neutral=EyeRenderer.sample('neutral','organic',meta.eye_modes);
  const fresh=document.createElement('canvas');EyeRenderer.draw(fresh,neutral,{width:320,height:320,pixelRatio:1});
  const expected=fresh.getContext('2d').getImageData(0,0,320,320).data;
  return Object.keys(meta.eye_modes).map(mode=>{
   const c=document.createElement('canvas'),key=`recover-${mode}`;
   EyeRenderer.draw(c,EyeRenderer.sample(mode,'organic',meta.eye_modes),{key,now:0,width:320,height:320,pixelRatio:1});
   for(let frame=1;frame<=120;frame++)EyeRenderer.draw(c,neutral,{key,now:frame*16,width:320,height:320,pixelRatio:1});
   const actual=c.getContext('2d').getImageData(0,0,320,320).data;
   let changed=0;for(let i=0;i<actual.length;i+=4)if(actual[i]!==expected[i]||actual[i+1]!==expected[i+1]||actual[i+2]!==expected[i+2]||actual[i+3]!==expected[i+3])changed++;
   return {mode,residualPixels:changed};
  });
 });
 for(const result of results)assert.equal(result.residualPixels,0,result.mode);
 console.log({posesTested:results.length,residualPixels:results.reduce((sum,r)=>sum+r.residualPixels,0)});
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
