// 用离线浏览器校验导出的单文件。运行图录本身不需要 Node。
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {setTimeout as delay} from 'node:timers/promises'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
import path from 'node:path'

const base=path.resolve(process.argv[2])
const html=path.join(base,'早市十八味.html')
const req=createRequire(import.meta.url)
const {chromium}=req('@playwright/test')
assert.ok(fs.existsSync(html),'没有可直接打开的三维餐单')
const meals=JSON.parse(fs.readFileSync(path.join(base,'catalog.json'),'utf8'))
const captures=process.argv[3]
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
const ctx=await browser.newContext({locale:'zh-CN',viewport:{width:1440,height:900},offline:true})
const page=await ctx.newPage(), errors=[]
page.on('pageerror',e=>errors.push(String(e)))
page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text())})
page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('external URL: '+r.url().slice(0,150))})
const $=s=>page.locator(s)
const view=async name=>{if(captures) await page.screenshot({path:path.join(captures,name+'.jpg'),type:'jpeg',quality:84})}
const idle=async()=>page.waitForFunction(()=>document.querySelector('#hero').complete && document.querySelector('#hero').naturalWidth>0)
const model=async id=>page.waitForFunction(id=>document.querySelector('#stage canvas')?.dataset.loaded===id,id,{timeout:15000})
const fit=async()=>{
  const issue=await page.evaluate(()=>{
    const clip=Array.from(document.querySelectorAll('#label,#note,.mode button,.entry strong,header h1')).filter(x=>x.scrollWidth>x.clientWidth+1)
    return {overflow:document.documentElement.scrollWidth-innerWidth,cuts:clip.map(x=>x.innerText)}
  })
  assert.deepEqual(issue,{overflow:0,cuts:[]})
}
try{
  await page.goto(pathToFileURL(html).href);await idle()
  assert.equal(await $('.entry').count(),18)
  await fit()
  await view('catalogue')
  await $('#spin').click()
  for(const meal of meals){
    await $('.entry[data-id="'+meal.slug+'"]').click()
    await model(meal.slug)
    assert.equal(await $('#label').innerText(),meal.name)
    assert.equal(await $('.entry[aria-current="true"]').count(),1)
    assert.equal(await $('#download').getAttribute('download'),meal.slug+'.glb')
    const triangles=Number(await $('canvas').getAttribute('data-triangles'))
    assert.equal(triangles,meal.triangles,meal.slug)
    // 逐份看清模型后再取文件，避免把单份另存模拟成同一秒内连续下载十多项。
    await idle()
    await fit()
    await delay(350)
    const seen=await page.evaluate(()=>{
      const c=document.querySelector('#stage canvas')
      const small=document.createElement('canvas')
      small.width=48;small.height=36
      const ctx=small.getContext("2d")
      ctx.drawImage(c,0,0,48,36)
      return ctx.getImageData(0,0,48,36).data.filter((v,i)=>i%4===3 && v>200).length
    })
    assert(seen>70,meal.name+' 没有显示模型')
    const downloaded=page.waitForEvent('download')
    await $('#download').click()
    const file=await downloaded
    const bytes=fs.readFileSync(await file.path())
    assert.deepEqual(bytes,fs.readFileSync(path.join(base,meal.file)),meal.name)
    await file.delete()
    console.log('3D',meal.slug,triangles,bytes.length,'area',seen,Date.now())
  }
  const v=$('#stage canvas')
  const box=await v.boundingBox()
  async function pixels(){return await page.evaluate(()=>{
    const c=document.querySelector('#stage canvas'),d=document.createElement('canvas')
    d.width=54; d.height=47
    d.getContext('2d').drawImage(c,0,0,54,47)
    return Array.from(d.getContext('2d').getImageData(0,0,54,47).data)
  })}
  const before=await pixels()
  assert(before.some((v,i)=>i%4===3&&v>150))
  await page.mouse.move(box.x+box.width*.35,box.y+box.height*.54)
  await page.mouse.down()
  await page.mouse.move(box.x+box.width*.59,box.y+box.height*.44,{steps:11})
  await page.mouse.up()
  const moved=await pixels()
  assert(before.filter((x,i)=>Math.abs(moved[i]-x)>12).length>100,'转动没有改变画面')
  await view('turned')
  await $('#reset').click()
  await view('custard-model')
  await page.mouse.move(box.x+box.width*.5,box.y+box.height*.5)
  await page.mouse.wheel(0,-120)
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
  const enlarged=await pixels()
  assert(enlarged.filter((x,i)=>Math.abs(before[i]-x)>12).length>100,'缩放没有改变画面')
  await $('#reset').click()
  await $('#next').click()
  assert.notEqual(await $('#label').innerText(),meals.at(-1).name)
  await $('#prev').click();await model('custard')
  await $('#photo').click();await idle()
  assert.equal(await $('#hero').isVisible(),true)
  await page.setViewportSize({width:1280,height:720})
  await fit()
  await page.setViewportSize({width:390,height:844})
  await $('.entry[data-id="buns"]').click();await idle()
  await fit()
  await page.evaluate(()=>scrollTo(0,0))
  await view('phone-photo')
  await $('#spin').click();await model('buns')
  await fit()
  await view('phone-model')
  assert.deepEqual(errors,[])
  console.log('PASS: 18 models, arcball, reset, next/previous, original GLB, desktop + mobile, offline.')
} catch(e) {
  console.error(e,errors)
  await view('check-site-error')
  process.exitCode=1
} finally{await browser.close()}
