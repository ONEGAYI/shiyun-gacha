import {btn,el,icon,label} from "./ui.js"

// 与手机的 PickerShelf 一致：左栏各项给出换选后的道数，不能被本栏当前值锁死。
export function shelf(items,active,filters,query){
  const words=query.toLowerCase().match(/\S+/g)??[]
  const others=Object.entries(filters).filter(([id])=>id!==active)
  const candidates=items.filter(({name,id,labels})=>{
    if(!others.every(([key,value])=>labels[key]?.includes(value)))return false
    const text=[name,id,...Object.values(labels).flat()].join(" ").toLowerCase()
    return words.every(word=>text.includes(word))
  })
  const counts=new Map()
  for(const dish of candidates){
    for(const choice of new Set(dish.labels[active]))counts.set(choice,(counts.get(choice)??0)+1)
  }
  const selected=filters[active]
  const shown=selected?candidates.filter(dish=>dish.labels[active]?.includes(selected)):candidates
  return {shown,total:candidates.length,counts}
}

function photo(dish){
  const img=el("img")
  img.alt=""
  img.width=192
  img.height=152
  img.onerror=()=>img.remove()
  img.src=dish.image
  return img
}

function inspect(root,dish,axes){
  const dialog=el("dialog")
  const page=el("div","food-detail")
  const head=el("div","modal-head")
  const title=el("h2","",dish.name)
  title.id="foodName"
  dialog.setAttribute("aria-labelledby",title.id)
  head.append(title,label(btn("icon-btn","",()=>dialog.close(),"close"),"关闭"))
  page.append(head)
  if(dish.image)page.append(photo(dish))
  const labels=el("dl")
  for(const axis of axes){
    const values=dish.labels[axis.id]
    if(values?.length)labels.append(el("dt","",axis.name),el("dd","",values.join("、")))
  }
  labels.append(el("dt","","餐品 ID"),el("dd","food-id",dish.id))
  page.append(labels)
  dialog.append(page)
  dialog.onclick=e=>{if(e.target===dialog)dialog.close()}
  dialog.onclose=()=>dialog.remove()
  root.append(dialog)
  dialog.showModal()
}

export async function mountMenu(root){
  const note=el("div","list-empty","正在读取菜单")
  note.setAttribute("role","status")
  root.replaceChildren(note)
  let menu
  try{
    const reply=await fetch("/menu.json")
    if(!reply.ok)throw Error()
    menu=await reply.json()
  }catch{
    note.replaceChildren(icon("warn"),"暂时无法读取菜单",btn("","重试",()=>mountMenu(root),"refresh"))
    return
  }
  browse(root,menu)
}

function browse(root,{axes,items}){
  let active=axes[0],filters={},list=false
  const tools=el("div","food-tools")
  const heading=el("h1")
  const count=el("span","food-count")
  count.setAttribute("role","status")
  heading.append(el("span","food-title","食运家常"),count)
  const tabs=el("div","filters")
  const search=el("div","search")
  const query=el("input")
  query.id="foodQuery"
  query.type="search"
  query.autocomplete="off"
  query.placeholder="搜菜名、标签或 ID"
  query.setAttribute("aria-label","搜索菜品")
  query.title="搜索菜名、类别、口味、做法、食材或餐品 ID"
  const clear=label(btn("icon-btn","",()=>{
    query.value=""
    draw()
    query.focus()
  },"close"),"清除搜索")
  search.append(icon("search"),query,el("kbd","","/"),clear)
  const views=el("div","food-views")
  const grid=label(btn("","",()=>{list=false;draw()}),"图格")
  const rows=label(btn("","",()=>{list=true;draw()}),"列表")
  grid.append(el("span","","图格"))
  rows.append(el("span","","列表"))
  views.append(grid,rows)
  tools.append(heading,tabs,search,views)
  const applied=el("div","food-applied")
  const chips=el("div","food-chips")
  applied.append(chips,btn("","清空筛选",()=>reset(false)))
  const book=el("div","food-book")
  const options=el("div","food-options")
  const results=el("div","food-results")
  book.append(options,results)
  root.replaceChildren(tools,applied,book)

  function reset(clearSearch){
    if(clearSearch)query.value=""
    filters={}
    draw()
    tabs.children[axes.indexOf(active)].focus()
  }

  function card(dish){
    const tile=btn("dish","",()=>inspect(root,dish,axes))
    tile.setAttribute("aria-haspopup","dialog")
    tile.setAttribute("aria-label",dish.name)
    if(dish.image)tile.append(photo(dish))
    const title=el("span","dish-copy")
    title.append(el("strong","",dish.name))
    if(list){
      const tags=el("span","dish-tags")
      for(const {id} of axes){
        const text=dish.labels[id]?.join("、")
        if(text)tags.append(el("span","",text))
      }
      if(tags.childElementCount)title.append(tags)
    }else{
      const pair=active.id==="group"?["flavor","method"]:["group",active.id]
      const caption=pair.map(id=>filters[id]??dish.labels[id]?.[0]).filter(Boolean)
      if(caption.length)title.append(el("span","",caption.join(" · ")))
    }
    tile.append(title)
    return tile
  }

  function draw(){
    const {shown,total,counts}=shelf(items,active.id,filters,query.value)
    count.textContent=shown.length+" 道"
    clear.hidden=!query.value
    results.classList.toggle("list",list)
    grid.setAttribute("aria-pressed",String(!list))
    rows.setAttribute("aria-pressed",String(list))
    chips.replaceChildren()
    for(const [i,axis] of axes.entries()){
      const tab=tabs.children[i]
      tab.setAttribute("aria-pressed",String(active===axis))
      const value=filters[axis.id]
      tab.classList.toggle("filtered",!!value)
      if(!value)continue
      const chip=btn("",value,()=>{
        delete filters[axis.id]
        draw()
        tab.focus()
      })
      chip.append(icon("close"))
      chips.append(label(chip,"移除"+axis.name+"筛选："+value))
    }
    applied.hidden=!chips.childElementCount
    for(const [i,value] of [null,...active.choices].entries()){
      const option=options.children[i]
      const n=value===null?total:counts.get(value)??0
      option.lastChild.textContent=n
      option.setAttribute("aria-label",(value??"全部")+"，"+n+" 道")
      option.setAttribute("aria-pressed",String(value===(filters[active.id]??null)))
      option.disabled=value!==null&&!n
    }
    if(active.id!=="group"&&!filters[active.id]){
      const index=dish=>active.choices.indexOf(dish.labels[active.id]?.[0])
      shown.sort((a,b)=>index(a)-index(b))
    }
    results.replaceChildren(...shown.map(card))
    if(!shown.length){
      const blank=el("div","list-empty")
      blank.append(icon("search"),el("p","",items.length?"没有符合条件的菜":"暂无菜品"))
      if(items.length)blank.append(btn("","查看全部",()=>reset(true)))
      results.append(blank)
    }
    results.scrollTop=0
  }

  function select(axis){
    active=axis
    options.setAttribute("role","group")
    options.setAttribute("aria-label",axis.name)
    options.replaceChildren(...[null,...axis.choices].map(value=>{
      const option=btn("",value??"全部",()=>{
        if(value===null)delete filters[axis.id]
        else filters[axis.id]=value
        draw()
      })
      option.append(el("span"))
      return option
    }))
    options.scrollTop=0
    draw()
  }
  for(const axis of axes)tabs.append(btn("",axis.name,()=>select(axis)))
  query.oninput=draw
  query.onkeydown=e=>{
    if(e.isComposing)return
    if(e.key==="Escape"){
      e.preventDefault()
      query.value=""
      draw()
      query.blur()
    }else if(e.key==="Enter")query.blur()
  }
  select(active)
}
