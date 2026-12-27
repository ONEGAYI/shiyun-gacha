// 从棚拍成片排一页 A4 餐单。文字和图框独立，PDF 中菜名可以检索。
import fs from "node:fs"
import path from "node:path"
import {createRequire} from "node:module"
import {fileURLToPath} from "node:url"
import assert from "node:assert/strict"

const req=createRequire(import.meta.url)
const {chromium}=req("@playwright/test")
const dir=path.resolve(process.argv[2])
const data=JSON.parse(fs.readFileSync(path.join(dir,"catalog.json"),"utf8"))
assert.equal(data.length,18)
const layout=fs.readFileSync(fileURLToPath(new URL("sheet.html",import.meta.url)),"utf8")
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
const page=await browser.newPage({viewport:{width:1200,height:1697},deviceScaleFactor:2,offline:true,locale:'zh-CN'})
try{
  await page.setContent(layout)
  await page.evaluate(rows=>{
    function el(tag,prop,value) {
      const item=document.createElement(tag)
      item.className=prop
      if(value)item.textContent=value
      return item
    }
    const card=(r,i)=>{
      const item=el('article','dish')
      const img=el('img','')
      img.src='data:image/jpeg;base64,'+r.image
      img.alt=r.name
      const copy=el('div','dish-copy')
      copy.append(el('h3','',r.name),el('p','',r.detail))
      item.append(img,copy)
      return item
    }
    const slots=[rows.slice(16), ...[0,4,8,12].map(k=>rows.slice(k,k+4))]
    for (const [i,items] of slots.entries()) {
      const band=el('section',i?'':'special')
      const heading=el('div','rail')
      const tag=el('span','badge',['荐','壹','贰','叁','肆'][i])
      heading.append(tag,el('h2','',i?items[0].section:'招牌两味'))
      band.append(heading,...items.map(card))
      document.querySelector("main").append(band)
    }
  },data.map(r=>({...r,image:fs.readFileSync(path.join(dir,'stills',r.slug+'.jpg'),'base64')})))
  const checks=await page.evaluate(async()=>{
    await Promise.all(Array.from(document.images).map(img=>img.decode()))
    await document.fonts.ready
    const list=Array.from(document.querySelectorAll('.dish'))
    const cuts=Array.from(document.querySelectorAll('.dish p,h3')).filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.innerText)
    return {n:list.length,cuts,over:document.body.scrollHeight>1697,
      bottom:Math.round(document.querySelector('footer').getBoundingClientRect().bottom)}
  })
  console.log("page geometry",checks)
  assert.equal(checks.n,18);assert(!checks.over&&checks.bottom<=1697)
  assert.deepEqual(checks.cuts,[])
  await page.screenshot({path:path.join(dir,'早餐餐单.jpg'),type:'jpeg',quality:95})
  const pdf=await page.pdf({format:"A4",printBackground:true,displayHeaderFooter:false,margin:{top:0,bottom:0,left:0,right:0},preferCSSPageSize:true})
  const pages=(pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)||[]).length
  assert.equal(pages,1)
  fs.writeFileSync(path.join(dir,'早餐餐单.pdf'),pdf)
  console.log('A4',pages,'page',pdf.length,'bytes')
} finally {await browser.close()}
