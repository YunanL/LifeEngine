/* Run with PLAYWRIGHT_MODULE pointing at an installed Playwright package. */
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
 try {
  const page=await browser.newPage();
  await page.goto(process.env.LIFEENGINE_URL||'http://localhost:8766');
  await page.waitForSelector('[data-eye-pet][data-expression]');
  const pixels=await page.evaluate(async()=>{
   await EyeRenderer.ready;
   const c=document.createElement('canvas');
   EyeRenderer.draw(c,EyeRenderer.sample('neutral','organic',meta.eye_modes),{height:320,width:320,pixelRatio:1});
   return Array.from(c.getContext('2d').getImageData(0,0,320,320).data);
  });
  const values=[];
  for(let i=0;i<pixels.length;i+=4)values.push(((pixels[i]>>3)<<11)|((pixels[i+1]>>2)<<5)|(pixels[i+2]>>3));
  let text='#include <stdint.h>\nconst uint16_t character_pixels[320*320] = {\n';
  for(let i=0;i<values.length;i+=16)text+=values.slice(i,i+16).map(v=>'0x'+v.toString(16)).join(',')+',\n';
  text+='};\n';
  fs.writeFileSync(path.resolve(__dirname,'../firmware/MonsterDisplay/character.c'),text);
  console.log('Exported 320x320 RGB565 default portrait from the same web renderer.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
