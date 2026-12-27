// 把 glTF、食单渲染图和 Three.js 一同嵌入。双击单文件即可断网查看。
import {createRequire} from 'node:module'
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
const load=createRequire(import.meta.url)
const src=path.dirname(fileURLToPath(import.meta.url))
const out=path.resolve(process.argv[2])
const rows=JSON.parse(fs.readFileSync(path.join(out,'catalog.json'),'utf8'))
if(rows.length!==18)throw Error('餐单缺菜')
for(const item of rows){
  item.picture=fs.readFileSync(path.join(out,'stills',item.slug+'.jpg'),'base64')
  item.model=fs.readFileSync(path.join(out,item.file),'base64')
}
const {outputFiles}=await load('esbuild').build({
  entryPoints:[path.join(src,'gallery.js')],format:'iife',minify:true,bundle:true,write:false,
  nodePaths:(process.env.NODE_PATH||'').split(path.delimiter).filter(Boolean),legalComments:'inline'
})
const license=fs.readFileSync(path.resolve(path.dirname(load.resolve('three')),'../LICENSE'),'utf8')
const client='/* '+license+' */\n'+outputFiles[0].text
const template=fs.readFileSync(path.join(src,'gallery.html'),'utf8')
const html=template.replace('__RECORDS__',()=>JSON.stringify(rows).replaceAll('<','\\u003c'))
                   .replace('__MODULE__',()=>client.replaceAll('</script','<\\/script'))
fs.writeFileSync(path.join(out,'早市十八味.html'),html)
console.log('offline gallery:',rows.length,'models',Buffer.byteLength(html),'bytes')
