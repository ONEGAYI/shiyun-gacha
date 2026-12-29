import {mountMenu} from "./menu.js"
import {edition,createPlayer} from "./player.js"
import {$,btn,el,icon,size,thumb,markSide,label,toast,watchLibrary,mergeLibrary,comparisonFor,change} from "./ui.js"
import {createFiles} from "./files.js"

for (const e of document.querySelectorAll("[data-icon]")) e.prepend(icon(e.dataset.icon))
const state={menu:location.hash==="#menu",clips:[],a:null,b:null,arrival:null,compare:false,slot:"b",filter:"all",older:false,expanded:new Set()}
const selected=key=>state.clips.find(c=>c.id===state[key])
const usable=()=>state.clips.filter(c=>!c.trashed)
const onMobile=()=>matchMedia("(max-width:900px)").matches
const player=createPlayer($("screen"),{onFrame:position,onError:toast})
const files=createFiles({beforeChange,afterChange,available:()=>state.clips,onConflict:()=>show(true)})

function position(sec){
  const buttons=$("strip").children
  let current=-1
  for (let i=0;i<buttons.length;i++) if(sec+.001>=+buttons[i].dataset.t) current=i
  for(let i=0;i<buttons.length;i++) {
    const active=i===current
    if((buttons[i].getAttribute("aria-current")==="true")!==active)
      buttons[i].setAttribute("aria-current",String(active))
  }
}

function resetFilter(filter="all"){
  state.filter=filter
  $("query").value=""
  state.expanded.clear()
  $("items").scrollTop=0
}
function updateActive() {
  for (const node of $("items").querySelectorAll("[data-id]")){
    const id=node.dataset.id
    const slot=id===state.a ? "A" : (state.compare && id===state.b ? "B" : "")
    node.classList.toggle("selected",!!slot)
    node.querySelector(".pick").setAttribute("aria-current",String(!!slot))
    let side=node.querySelector(".side")
    if(side) side.remove()
    if(state.compare&&slot)markSide(node,slot)
  }
}

function select(clip) {
  const other=state.slot==="b" ? "a":"b"
  if(state.compare && clip.id===state[other]) {
    exchange()
    return
  }
  if(!state.compare&&clip.id===state.a){
    if(onMobile())$("screen").scrollIntoView({block:"center"})
    return
  }
  if(state.compare) state[state.slot]=clip.id
  else state.a=clip.id
  show()
  if(onMobile()) $("screen").scrollIntoView({block:"center"})
}
function exchange(){
  ;[state.a,state.b]=[state.b,state.a]
  show()
}
function visibleClips(){
  const query=$("query").value.trim().toLocaleLowerCase()
  return state.clips.filter(c=>{
    if(c.trashed!==(state.filter==="trash"))return false
    if(state.filter==="favorite"&&!c.favorite)return false
    if(state.filter==="main"&&!c.primary)return false
    return [edition(c),c.filename,c.title,c.kind,c.note].join(" ").toLocaleLowerCase().includes(query)
  }).sort((a,b)=>(state.older ? a.order-b.order:b.order-a.order) ||
        edition(a).localeCompare(edition(b)) || Number(b.primary)-Number(a.primary) ||
        Number(b.managed)-Number(a.managed) || (b.mtime-a.mtime))
}
function item(c,secondary,total) {
  const row=el("div",secondary?"row minor":"row")
  row.dataset.id=c.id
  const pick=label(btn("pick","",()=>select(c)),edition(c)+" "+c.title)
  const info=el("span","pick-copy")
  const text=el("span","label")
  if(!secondary) text.append(el("b","",edition(c)))
  text.append(el("span","truncate",c.title))
  const meta=el("span","sub")
  if(c.favorite)meta.append(icon("star"))
  if(total>1)meta.append(c.kind+" · "+total+" 个文件")
  else meta.append((c.managed?"本地":c.kind)+" · "+c.width+" × "+c.height)
  info.append(text,meta)
  pick.append(thumb(c,null,meta),info)
  row.append(pick)
  return row
}

function drawShelf(){
  const clips=visibleClips()
  const searching=!!$("query").value.trim()
  const groups=new Map()
  for(const c of clips) {
    if(!groups.has(edition(c)))groups.set(edition(c),[])
    groups.get(edition(c)).push(c)
  }
  const zone=$("items"),scroll=zone.scrollTop
  const frag=document.createDocumentFragment()
  $("count").textContent=clips.length
  $("shelfHeading").firstChild.nodeValue=searching?"搜索结果 ":state.compare?"选择 "+state.slot.toUpperCase()+" 片 ":
    ({all:"全部样片",main:"各版主片",favorite:"我的收藏",trash:"回收站"})[state.filter]+" "
  for(const filter of document.querySelectorAll("[data-filter]"))filter.setAttribute("aria-pressed",String(filter.dataset.filter===state.filter))
  label($("sort"),state.older?"切换至新版优先":"切换至旧版优先").setAttribute("aria-pressed",String(state.older))
  for(const [version,list] of groups){
    const row=item(list[0],false,list.length)
    frag.append(row)
    if(list.length===1)continue
    const open=state.expanded.has(version)
    const children=el("div","children")
    children.hidden=!open
    function addRows(){
      if(!children.children.length) for(const c of list.slice(1))children.append(item(c,true,1))
    }
    const more=btn("expander","",()=>{
      children.hidden=!children.hidden
      if(children.hidden)state.expanded.delete(version)
      else{state.expanded.add(version);addRows()}
      name()
      updateActive()
    },"down")
    const name=()=>{
      label(more,(children.hidden?"展开":"收起")+version+" 的 "+(list.length-1)+" 个其他文件")
      more.setAttribute("aria-expanded",String(!children.hidden))
    }
    name()
    if(open)addRows()
    row.append(more)
    frag.append(children)
  }
  if(!clips.length){
    const blank=el("div","list-empty")
    blank.append(icon(searching?"search":state.filter==="trash"?"trash":"film"))
    blank.append(el("p","",searching?"没有找到匹配的样片":state.filter==="favorite"?
      "点击星标，把常看的样片收在这里。":state.filter==="trash"?"回收站为空":"暂无样片"))
    blank.append(searching?btn("","清除搜索",()=>{$("query").value="";drawShelf()}):
      state.filter==="all"?btn("","导入样片",()=>files.import()):btn("","返回全部",()=>filterBy("all")))
    frag.append(blank)
  }
  zone.replaceChildren(frag)
  zone.scrollTop=scroll
  updateActive()
}
function filterBy(filter){
  if(state.compare && filter==="trash"){
    state.compare=false
    state.b=null
  }
  resetFilter(filter)
  if(filter==="favorite" || filter==="trash")for(const c of visibleClips())state.expanded.add(edition(c))
  const isTrash=selected("a")?.trashed
  if((filter==="trash")!==!!isTrash || !selected("a")) {
    state.a=visibleClips()[0]?.id??(filter==="trash"?null:usable()[0]?.id)
  }
  show()
}
function controls(c) {
  const fav=$("favoriteBtn")
  fav.setAttribute("aria-pressed",String(c.favorite))
  label(fav,c.favorite?"取消收藏":"收藏")
  $("saveBtn").href=c.url+"&download=1"
  $("saveBtn").download=c.filename
  $("version").textContent=edition(c)
  $("title").textContent=c.title
  $("title").title=c.title
  const rate=Number(c.fps.toFixed(2))
  $("specs").replaceChildren(...[c.filename.split(".").at(-1).toUpperCase(),
    c.width+" × "+c.height,rate+" fps",size(c.size)].map(t=>el("span","",t)))
  $("detailsBtn").lastChild.nodeValue=c.trashed?"恢复样片":"管理文件"
}
function chooseSlot(slot){
  state.slot=slot
  for(const node of document.querySelectorAll(".slot")) {
    const c=selected(node.dataset.slot)
    node.setAttribute("aria-pressed",String(slot===node.dataset.slot))
    if(c)node.querySelector("span").textContent=edition(c)+"  "+c.title
  }
}
function updateArrival(){
  const button=$("arrival"),clip=selected("arrival")
  if(!clip||clip.trashed||clip.id===state.a||state.compare&&clip.id===state.b){
    state.arrival=null
    button.hidden=true
    return
  }
  const action=state.compare?"换到 "+state.slot.toUpperCase()+" 栏":"查看"
  const title=action+"新片 "+edition(clip)+" "+clip.title
  if(button.title!==title){
    label(button,title)
    button.replaceChildren(el("span","truncate","新片 "+edition(clip)+" →"))
  }
  button.hidden=false
}
let last=""
function show(fresh=false){
  const a=selected("a"),b=selected("b")
  if(!b || !a)state.compare=false
  const key=[a?.url,state.compare?b?.url:"",a?.version,b?.version].join("|")
  $("screen").hidden=!a
  $("placeholder").hidden=!!a
  $("info").hidden=!a||state.compare
  $("pairbar").hidden=!state.compare
  $("libraryTab").setAttribute("aria-pressed",String(!state.menu&&!state.compare))
  $("compareTab").setAttribute("aria-pressed",String(!state.menu&&state.compare))
  $("menuTab").setAttribute("aria-pressed",String(state.menu))
  updateArrival()
  if(!a){
    const trash=state.filter==="trash"
    const missing=state.clips.some(c=>c.trashed===trash)
    $("placeholder").querySelector("h2").textContent=missing?"请选择另一部样片":trash?"回收站为空":"还没有样片"
    $("placeholder").querySelector("p").textContent=""
    const act=$("placeholder").querySelector("button")
    act.hidden=false
    act.textContent=trash||missing?"返回全部":"导入样片"
    act.onclick=()=>trash||missing?filterBy("all"):files.import()
  }else{
    controls(a)
    if(state.compare)chooseSlot(state.slot)
  }
  const hash=state.menu?"menu":!a?"":state.compare?a.id+":"+b.id:a.id
  if(location.hash.slice(1)!==hash)history.replaceState(null,"",location.pathname+location.search+(hash?"#"+hash:""))
  if(!state.menu&&(last!==key||fresh)){
    last=key
    $("strip").replaceChildren()
    $("locator").hidden=!a?.chapters.length
    if(a){
      $("strip").style.setProperty("--n",Math.max(4,a.chapters.length))
      a.chapters.forEach((c,i)=>{
        const cue=btn("cue","",()=>{ player.seek(c.t);cue.blur() })
        cue.dataset.t=c.t
        label(cue,"跳到 "+c.label+" "+c.t.toFixed(2)+" 秒")
        const caption=el("span","",c.label)
        cue.append(thumb(a,i,caption),caption)
        $("strip").append(cue)
      })
    }
    player.load(a||null,state.compare?b:null)
  }
  drawShelf()
}
function compare(enable){
  if(!enable){
    if(state.compare){state.compare=false;state.b=null;show()}
    else filterBy("all")
    return
  }
  if(state.compare)return
  const prior=selected("a")
  resetFilter()
  const clips=visibleClips()
  const a=prior&&!prior.trashed?prior:clips[0]
  const b=comparisonFor(a,clips)
  if(!b){drawShelf();toast("需要两部可用样片才能对比");return}
  state.a=a.id;state.b=b.id;state.slot="b";state.compare=true
  if(!a.primary||edition(a)===edition(b))state.expanded.add(edition(a))
  show()
}
function beforeChange(c) {
  if(c?.id===state.a || c?.id===state.b){
    player.load(null)
    last=""
  }
}
function afterChange(row,focus=false){
  const i=state.clips.findIndex(c=>c.id===row.id)
  if(i<0)state.clips.push(row)
  else state.clips[i]=row
  if(focus) {
    if(state.menu)menu(false)
    resetFilter()
    state.a=row.id;state.b=null;state.compare=false
    state.expanded.add(edition(row))
  }
  if(row.trashed&&state.filter!=="trash"&&row.id===state.a){
    state.a=visibleClips()[0]?.id??usable()[0]?.id??null
  }else if(state.filter==="trash"&&!row.trashed){
    resetFilter()
    state.a=row.id
    if(!row.primary)state.expanded.add(edition(row))
  }
  if(!row.primary&&!row.trashed&&row.id===state.a)state.expanded.add(edition(row))
  show()
  if(focus) $("items").querySelector('[data-id="'+row.id+'"]')?.scrollIntoView({block:"nearest"})
}
function libraryChanged({items,warnings},first,refresh){
  mergeLibrary(state,items,first?location.hash:undefined)
  $("issues").hidden=!warnings.length
  if(warnings.length)$("issues").replaceChildren(btn("",warnings.length+" 个文件未能读取",()=>files.issues(warnings),"warn"))
  show()
  if(first||refresh)$("refresh").disabled=false
  if(refresh)toast("已重新扫描 · "+state.clips.length+" 个文件")
}
function libraryError(e,first){
  $("refresh").disabled=false
  if(!first){toast(e.message);return}
  $("placeholder").querySelector("h2").textContent="暂时无法读取样片库"
  $("placeholder").querySelector("p").textContent=e.message+" 正在自动重试。"
  const retry=$("placeholder").querySelector("button")
  retry.hidden=false;retry.textContent="重试";retry.onclick=refresh
}
function menu(open){
  state.menu=open
  $("library").hidden=open
  $("menu").hidden=!open
  document.querySelector(".mast-actions").hidden=open
  if(open){
    player.pause()
    if(!$("menu").childElementCount)mountMenu($("menu"))
  }
  show()
}
$("screen").hidden=true
if(state.menu)menu(true)
$("menuTab").onclick=()=>menu(true)
$("libraryTab").onclick=()=>{
  const leaving=state.menu
  if(leaving)menu(false)
  if(!leaving||state.compare)compare(false)
  if(onMobile())$("shelfHeading").scrollIntoView({block:"start"})
}
$("compareTab").onclick=()=>{if(state.menu)menu(false);compare(true)}
$("arrival").onclick=()=>{
  const clip=selected("arrival")
  if(!clip)return
  if(state.menu)menu(false)
  if(state.filter==="trash")resetFilter()
  if(!clip.primary)state.expanded.add(edition(clip))
  select(clip)
}
$("importBtn").onclick=()=>files.import()
$("sort").onclick=()=>{state.older=!state.older;$("items").scrollTop=0;drawShelf()}
$("swap").onclick=exchange
for(const slot of document.querySelectorAll(".slot"))slot.onclick=()=>{
  chooseSlot(slot.dataset.slot);updateArrival();drawShelf()
  if(onMobile())$("shelfHeading").scrollIntoView({block:"start"})
}
for(const f of document.querySelectorAll("[data-filter]"))f.onclick=()=>filterBy(f.dataset.filter)
$("query").oninput=()=>{
  state.expanded.clear()
  if($("query").value.trim())for(const c of visibleClips())state.expanded.add(edition(c))
  $("items").scrollTop=0
  drawShelf()
}
$("favoriteBtn").onclick=async()=>{
  const c=selected("a")
  if(!c)return
  try{
    const updated=await change(c.id,"update",{favorite:!c.favorite})
    afterChange(updated)
    toast(updated.favorite?"已收藏":"已取消收藏")
  }catch(e){toast(e.message)}
}
$("detailsBtn").onclick=()=>files.manage(selected("a"))
window.addEventListener("keydown",e=>{
  if(document.querySelector("dialog[open]")||e.ctrlKey||e.metaKey||e.altKey||e.isComposing)return
  if(e.key==="/"&&e.target.tagName!=="INPUT"){
    const field=$(state.menu?"foodQuery":"query")
    e.preventDefault();field?.focus();field?.select()
  }else if(!state.menu&&e.key==="Escape"&&document.activeElement===$("query")){
    $("query").blur();$("query").value="";drawShelf()
  }
})
$("refresh").disabled=true
const refresh=watchLibrary(libraryChanged,libraryError)
$("refresh").onclick=()=>{$("refresh").disabled=true;refresh()}
