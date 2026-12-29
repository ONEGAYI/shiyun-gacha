import {edition,canMonitor,sealTrack,starStudy} from "./player.js"

// 只渲染本地维护的线稿。片名、文件名与备注始终按纯文本插入。
const glyphs = {
  menu:"M3 17h18M4 14a8 8 0 0 1 16 0H4ZM12 6V3M10 3h4M7 20h10",
  film: "M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1ZM7.5 3v18m9-18v18M3 8h4.5M3 13h4.5M3 17h4.5m9-9H21m-4.5 5H21m-4.5 4H21M7.5 12h9",
  panels:"M3.5 4H10v16H3.5A1.5 1.5 0 0 1 2 18.5v-13A1.5 1.5 0 0 1 3.5 4ZM14 4h6.5A1.5 1.5 0 0 1 22 5.5v13a1.5 1.5 0 0 1-1.5 1.5H14Z",
  refresh:"M20.5 10A8.6 8.6 0 0 0 6 6L3.5 8.5M3.5 3.7v4.8h4.8M3.5 14A8.6 8.6 0 0 0 18 18l2.5-2.5m0 4.8v-4.8h-4.8",
  plus:"M12 4.5v15m-7.5-7.5h15",star:"M12 2.8l2.95 5.93 6.55.95-4.75 4.66 1.12 6.5L12 17.76l-5.87 3.08 1.12-6.5L2.5 9.68l6.55-.95Z",
  download:"M12 3v12m-5-5 5 5 5-5M3.5 16v3q0 2 2 2h13q2 0 2-2v-3",
  upload:"M12 15V3M7 8l5-5 5 5M3.5 15v4q0 2 2 2h13q2 0 2-2v-4",
  sliders:"M3 7h3M11 7h10M3 17h10M18 17h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Zm7 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z",
  folder:"M3 8V5a1 1 0 0 1 1-1h5l2 2h8a1 1 0 0 1 1 1v2M3 9h18l-1.7 10.3a1 1 0 0 1-1 .7H5.5a1 1 0 0 1-1-.8L3 9Z",
  swap:"M3 8h17l-4.5-4.5M21 16H4l4.5 4.5",
  down:"m6 9 6 6 6-6",sort:"M4 6h10M4 12h7M4 18h4M18 4v16m-4-4 4 4 4-4",
  search:"M18.25 10.5a7.75 7.75 0 1 1-15.5 0 7.75 7.75 0 1 1 15.5 0ZM16 16l5 5",
  trash:"M3 6h18M9 6V3h6v3M5 6l1.1 14a1.2 1.2 0 0 0 1.2 1.1h9.4a1.2 1.2 0 0 0 1.2-1.1L19 6M10 10v7m4-7v7",
  restore:"M3 5v6h6M3.8 11a8.35 8.35 0 1 1 2 7.2M12 7.5v5l3.2 2.3",
  copy:"M8 8h13v13H8zM4 16H3V3h13v1",edit:"m15 5 4 4m-16 12 5-1 13-13q1-1 0-2l-2-2q-1-1-2 0L4 16Z",
  close:"M5 5l14 14M19 5 5 19",screen:"M3 4.5h18v12H3zM8 20h8m-4-3v3",
  tick:"M5 12l5 5 10-11",warn:"M12 3 2 21h20L12 3Zm0 6v5m0 3.5v.1",
}
export const $ = id => document.getElementById(id)
export function el(tag, css, value) {
  const node = document.createElement(tag)
  if (css) node.className = css
  if (value != null) node.textContent = value
  return node
}
export function icon(key) {
  const ns="http://www.w3.org/2000/svg"
  const svg=document.createElementNS(ns,"svg")
  for(const [attr, v] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",
    "stroke-width":"1.7","stroke-linejoin":"round","stroke-linecap":"round","aria-hidden":"true",class:"svg"})){
    svg.setAttribute(attr,v)
  }
  const path=document.createElementNS(ns,"path")
  path.setAttribute("d",glyphs[key])
  svg.append(path)
  return svg
}
export function btn(css,txt,handler,glyph) {
  const n=el("button",css,txt)
  n.type="button"
  if(glyph)n.prepend(icon(glyph))
  n.addEventListener("click",handler)
  return n
}
export function stamp(t) {
  const s=Math.floor(t + .001)
  return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")
}
export const size = bytes => bytes>1048576000 ? (bytes/1073741824).toFixed(2)+" GB" :
  (bytes/1048576).toFixed(1)+" MB"
export function thumb(clip, chapter=null, caption=null) {
  const tile=el("span","thumb")
  const img=el("img")
  img.loading="lazy"
  img.decoding="async"
  img.alt=""
  const point = chapter===null ? "poster" : chapter
  img.src=clip.posterUrl+"&s=1&at="+point
  img.onerror=()=>{img.hidden=true}
  const cue = clip.chapters[chapter]
  const focus = {"起势":52,"贴镜":53,"触梁":58,"撞镜":48,"湖心":65,"俯冲":60,"落碟":62,"落盘":60,"偷看":85,"云海":35}
  tile.style.setProperty("--pos",(cue?.y ?? focus[cue?.label] ?? clip.posterY ?? 56)+"%")
  if (cue?.label==="偷看") tile.classList.add("peek")
  const time=cue ? cue.t.toFixed(2)+" s" : stamp(clip.duration)
  const clock=el("time","",time)
  tile.append(img)
  // 朱砂版的星和字占满横裁画面，时间改放在说明行；管理弹窗已有片长。
  if(clip.primary && !clip.managed && sealTrack(clip) &&
      (!cue || cue.label==="推盘")){
    tile.classList.add("seal")
    if(cue)caption?.append(" · ",clock)
    else caption?.prepend(clock," · ")
  }else tile.append(clock)
  return tile
}
export function markSide(row,slot){
  const tile=row.querySelector(".thumb")
  const badge=el("span","side",slot)
  if(tile.classList.contains("seal")){
    Object.assign(badge.style,{position:"static",display:"inline-block",marginRight:"5px"})
    row.querySelector(".sub").prepend(badge)
  }else tile.append(badge)
}
export function label(node,title) {
  node.title=title
  node.setAttribute("aria-label",title)
  return node
}
let timer
export function toast(txt) {
  const t=$("toast")
  clearTimeout(timer)
  t.textContent=txt
  t.hidden=false
  timer=setTimeout(()=>{t.hidden=true},3300)
}

let token="",writes=0,generation=0
async function api(path,op) {
  let reply
  try {
    reply=await fetch(path,op && {method:"POST",body:op.body,
      headers:{"X-Room-Token":token,...op.headers}})
  } catch {throw Error("本机样片室连接中断，请检查服务。")}
  if(reply.status===204)return null
  const page=await reply.json()
  if(!reply.ok)throw Error(page.error||"操作没有完成")
  return page
}
export function decorate(row) {
  const v=encodeURIComponent(row.revision??row.mtime)
  return {...row,url:"/api/file/"+row.id+"?v="+v,posterUrl:"/api/thumb/"+row.id+"?v="+v}
}
async function write(path,op){
  generation++
  writes++
  try{return decorate((await api(path,op)).item)}
  finally{writes--}
}
export const change = (id,action,data={},ifMatch)=>write("/api/change",
    {body:JSON.stringify({id,action,data,ifMatch}),headers:{"Content-Type":"application/json"}})
export const reveal = id=>api("/api/reveal",{body:JSON.stringify({id}),headers:{"Content-Type":"application/json"}})
export const upload = (file,version)=>write("/api/import",{
    body:file,headers:{"X-Filename":encodeURIComponent(file.name),"X-Version":encodeURIComponent(version),
      "Content-Type":"application/octet-stream"}})

// 只让一个请求决定下一次查询的游标。手动扫描与前台轮询共用这条队列。
export function watchLibrary(onData,onError){
  let revision,timer,reading=false,manual=false
  async function read(){
    clearTimeout(timer)
    if(document.hidden||reading)return
    if(writes){timer=setTimeout(read,3000);return}
    const first=revision===undefined, refresh=manual&&!first, start=generation
    reading=true
    manual=false
    try{
      const doc=await (refresh ? api("/api/refresh",{body:""}) :
        api("/api/library"+(first?"":"?since="+encodeURIComponent(revision))))
      // 写入期间抵达的快照可能早于本页更新，既不能覆盖界面也不能推进游标。
      if(start!==generation){manual ||= refresh;return}
      if(!doc)return
      token=doc.token
      onData(doc,first,refresh)
      revision=doc.revision
    }catch(e){
      if(first||refresh)onError(e,first)
    }finally{
      reading=false
      if(!document.hidden)timer=setTimeout(read,manual?0:3000)
    }
  }
  document.addEventListener("visibilitychange",read)
  window.addEventListener("focus",read)
  read()
  return ()=>{manual=true;read()}
}

// 同一画面有多个配乐时，优先和最新的另一条对听；其他片目仍选较早一版。
export function comparisonFor(a,clips){
  if(!a)return
  if(starStudy(a)){
    const peers=clips.filter(c=>c.id!==a.id&&starStudy(c))
    if(peers.length)return peers.sort((x,y)=>Math.abs(x.order-a.order)-Math.abs(y.order-a.order)||x.order-y.order)[0]
  }
  const editions=clips.filter(c=>c.primary&&c.id!==a.id&&canMonitor(a,c))
  if(editions.length)return editions.sort((l,r)=>r.order-l.order)[0]
  const other=clips.filter(c=>c.primary&&edition(c)!==edition(a))
  return other.find(c=>c.order<a.order)??other[0]??clips.find(c=>c.id!==a.id)
}

// URL 只用于首屏。之后以当前选择为准，连同查询、展开状态和用户指定的对比栏保留。
export function mergeLibrary(state,items,initialHash){
  const first=initialHash!==undefined
  const trash=state.filter==="trash"
  const empty=!state.clips.some(c=>c.trashed===trash)
  const seen=new Set(state.clips.filter(c=>!c.trashed).map(c=>c.id))
  state.clips=items.map(decorate).sort((a,b)=>b.order-a.order||Number(b.primary)-Number(a.primary)||b.mtime-a.mtime)
  const group=state.clips.filter(c=>c.trashed===trash)
  const [a,b]=first?initialHash.slice(1).split(":"):[state.a,state.compare?state.b:null]
  let left=group.find(c=>c.id===a)
  let right=!trash&&group.find(c=>c.id===b&&c.id!==a)
  if(!left&&right){left=right;right=null}
  if(!left&&(first||empty))left=group[0]
  state.a=left?.id??null
  state.b=right?.id??null
  state.compare=!!right
  if(first)for(const c of [left,right]){
    if(c&&(!c.primary||group.find(item=>edition(item)===edition(c))!==c))state.expanded.add(edition(c))
  }
  const arrival=state.clips.find(c=>!c.trashed&&!seen.has(c.id))??
    state.clips.find(c=>!c.trashed&&c.id===state.arrival)
  state.arrival=!first&&arrival&&arrival!==left&&arrival!==right?arrival.id:null
}
