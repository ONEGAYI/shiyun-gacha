import test from "node:test"
import assert from "node:assert/strict"
import {setImmediate} from "node:timers/promises"
import * as ui from "./static/ui.js"
import {createFiles} from "./static/files.js"

test("星仪只优先同模版试样，对比列表不丢失其他历史版本",()=>{
  const study=n=>({id:"star"+n,version:"V17."+n,order:17000+n*100,primary:true,
    managed:false,filename:"V17."+n+"-stars.mp4",duration:2,fps:60,width:720,height:1600})
  const a=study(1), b=study(2), c=study(3)
  const old={...a,id:"morning",version:"V16.1",filename:"V16.1-morning.mp4",order:16100}
  assert.equal(ui.comparisonFor(a,[c,b,a,old]),b)
  assert.equal(ui.comparisonFor(c,[c,b,a,old]),b)
  assert.equal(ui.comparisonFor(a,[c,a,old]),c)
  assert.equal(ui.comparisonFor(a,[a,old]),old)
})

const clip=n=>({id:"clip"+n,version:"V"+n,order:n*1000,primary:true,trashed:false,
  mtime:1234,size:124567,revision:"file"+n})
const a=clip(15), b=clip(14), next=clip(16)

const sound = (id,order)=>({...clip(16.1),id,order,audio:true,anchor:4.5,
  fps:60,duration:11.4,pts:[0,1/60,2/60]})
const guest=sound("guest",16102), morning=sound("morning",16101), original=sound("old",16100)

test("朱砂首屏默认晨光；直达云上来客展开 V18，对比优先同片另一曲",()=>{
  const edition=(id,order)=>({...sound(id,order),version:"V18",managed:false,
    filename:"V18-"+id+".mp4",pts:Array.from({length:684},(_,i)=>i/60)})
  const dawn=edition("morning",18001), sky=edition("skyguest",18000)
  const clips=[{...guest,pts:sky.pts},sky,clip(17.4),dawn]
  const state={clips:[],expanded:new Set(),filter:"all"}
  ui.mergeLibrary(state,clips,"")
  assert.equal(state.a,dawn.id)
  assert.equal(ui.comparisonFor(dawn,clips),sky)
  assert.equal(ui.comparisonFor(sky,clips),dawn)
  for(const [hash,left,right] of [["#skyguest",sky.id,null],["#morning:skyguest",dawn.id,sky.id]]){
    state.expanded.clear()
    ui.mergeLibrary(state,clips,hash)
    assert.deepEqual([state.a,state.b,state.compare],[left,right,!!right])
    assert(state.expanded.has("V18"))
  }
})

for(const [version,order] of [["V18.1",18100],["V18.2",18200]])
test(version+" 默认晨光，同版对听优先，仍可直达与 V18 并排的画面",()=>{
  const dawn={...morning,version,managed:false,filename:version+"-morning.mp4",order:order+1}
  const sky={...dawn,id:"guest",filename:version+"-skyguest.mp4",order}
  const old={...dawn,id:"seal",version:"V18",filename:"V18-morning.mp4",order:18001}
  const state={clips:[],expanded:new Set(),filter:"all"}
  ui.mergeLibrary(state,[old,sky,dawn],"")
  assert.equal(state.a,dawn.id)
  assert.equal(ui.comparisonFor(dawn,state.clips).id,sky.id)
  assert.equal(ui.comparisonFor(sky,state.clips).id,dawn.id)
  ui.mergeLibrary(state,[old,sky,dawn],"#guest:seal")
  assert.deepEqual([state.a,state.b,state.compare],[sky.id,old.id,true])
  assert(state.expanded.has(version))
})

test("新曲从对比放映进入晨光版；顺序和旧片不改变两者优先度",()=>{
  for(const clips of [[guest,morning,original,next],[next,original,morning,guest]]){
    assert.equal(ui.comparisonFor(guest,clips),morning)
    assert.equal(ui.comparisonFor(morning,clips),guest)
  }
  assert.equal(ui.comparisonFor(guest,[guest,{...morning,audio:false},next]),next)
  assert.equal(ui.comparisonFor(a,[a,b,guest]),b)
  assert.equal(ui.comparisonFor(a,[a]),undefined)
  assert.equal(ui.comparisonFor(undefined,[]),undefined)
})

test("直达同版本对听和旧配乐时，展开分组；重扫时尊重手动折叠",()=>{
  for(const hash of ["#guest:morning","#morning","#old"]){
    const state={clips:[],expanded:new Set(),filter:"all"}
    ui.mergeLibrary(state,[original,morning,guest],hash)
    assert(state.expanded.has("V16.1"))
    state.expanded.clear()
    ui.mergeLibrary(state,[original,morning,guest])
    assert.equal(state.expanded.size,0)
  }
})

test("同名等长、保留修改时间的替换要换源；收藏不换源",()=>{
  const before=ui.decorate(a)
  const after=ui.decorate({...a,revision:"different"})
  assert.notEqual(before.url,after.url)
  assert.notEqual(before.posterUrl,after.posterUrl)
  assert.equal(before.url,ui.decorate({...a,favorite:true}).url)
})

test("已选 A/B、对比栏和折叠保持原状，只有新增可用片才提示",()=>{
  const state={clips:[],expanded:new Set(),slot:"b",filter:"all"}
  const minor={...b,primary:false}
  ui.mergeLibrary(state,[a,minor],"#clip15:clip14")
  assert.equal(state.arrival,null)
  assert.deepEqual([...state.expanded],["V14"])
  state.expanded.clear()
  state.slot="a"
  state.filter="favorite"
  ui.mergeLibrary(state,[a,minor,next])
  assert.deepEqual([state.a,state.b,state.compare,state.slot,state.filter],
    [a.id,b.id,true,"a","favorite"])
  assert.equal(state.expanded.size,0)
  assert.equal(state.arrival,next.id)
  ui.mergeLibrary(state,[a,minor,next,{...clip(17),trashed:true}])
  assert.equal(state.arrival,next.id)
  state.a=next.id
  ui.mergeLibrary(state,[a,minor,next])
  assert.equal(state.arrival,null)
  ui.mergeLibrary(state,[a,{...minor,trashed:true},next])
  assert.equal(state.compare,false)
  assert.equal(state.a,next.id)
})

test("空库到片可选最新；已在本页导入的样片不再通知",()=>{
  const state={clips:[],expanded:new Set(),filter:"all"}
  ui.mergeLibrary(state,[],"")
  ui.mergeLibrary(state,[b,a])
  assert.equal(state.a,a.id)
  assert.equal(state.arrival,null)
  state.clips.push(ui.decorate(next))
  ui.mergeLibrary(state,[a,b,next])
  assert.equal(state.arrival,null)
  ui.mergeLibrary(state,[b,next])
  assert.notEqual(state.a,next.id)
})

const page=(revision,items=[a])=>Response.json({items,revision,token:"key-"+revision,warnings:[]})
const same=()=>new Response(null,{status:204})
function browser(t,...responses){
  globalThis.window=new EventTarget()
  globalThis.document=new EventTarget()
  t.after(()=>{delete globalThis.window;delete globalThis.document})
  t.mock.timers.enable({apis:["setTimeout"]})
  const calls=[],updates=[],errors=[]
  t.mock.method(globalThis,"fetch",async(path,options)=>{
    calls.push({path,options})
    return responses.shift()()
  })
  const refresh=ui.watchLibrary(doc=>updates.push(doc.revision),e=>errors.push(e))
  async function tick(ms=3000){
    t.mock.timers.tick(ms)
    await setImmediate()
  }
  return {calls,updates,errors,refresh,tick}
}

test("只在前台单飞，恢复可见或聚焦立即补查，204 不解析，断线后沿用旧游标",async t=>{
  const slow=Promise.withResolvers()
  const {calls,tick,updates,errors,refresh}=browser(t,()=>page("a/?"),same,()=>slow.promise,
    ()=>{throw Error("offline")},()=>page("b"),()=>page("c"),same)
  await setImmediate()
  assert.equal(calls[0].path,"/api/library")
  await tick()
  assert.equal(calls[1].path,"/api/library?since=a%2F%3F")
  document.hidden=true
  document.dispatchEvent(new Event("visibilitychange"))
  await tick(9000)
  assert.equal(calls.length,2)
  document.hidden=false
  document.dispatchEvent(new Event("visibilitychange"))
  window.dispatchEvent(new Event("focus"))
  await tick(6000)
  assert.equal(calls.length,3)
  slow.resolve(same())
  await setImmediate()
  window.dispatchEvent(new Event("focus"))
  await setImmediate()
  assert.equal(calls.length,4)
  await tick()
  assert.equal(calls[4].path,calls[1].path)
  assert.deepEqual(updates,["a/?","b"])
  assert.deepEqual(errors,[])
  refresh()
  await setImmediate()
  assert.equal(calls[5].path,"/api/refresh")
  assert.equal(calls[5].options.headers["X-Room-Token"],"key-b")
  await tick()
  assert.equal(calls[6].path,"/api/library?since=c")
})

test("收藏期间旧快照晚到不能覆盖新数据；导入未完成时不抢读",async t=>{
  const slow=Promise.withResolvers(),file=Promise.withResolvers()
  const {calls,tick,updates}=browser(t,()=>page("start"),()=>slow.promise,
    ()=>Response.json({item:{...a,favorite:true}}),()=>file.promise,()=>page("end",[a,next]))
  await setImmediate()
  await tick()
  const row=await ui.change(a.id,"update",{favorite:true})
  assert.ok(row.favorite)
  slow.resolve(page("stale"))
  await setImmediate()
  assert.deepEqual(updates,["start"])
  const upload=ui.upload({name:"test.mp4"},"V16")
  await tick()
  assert.equal(calls.length,4)
  file.resolve(Response.json({item:next}))
  await upload
  await tick()
  assert.equal(calls[4].path,"/api/library?since=start")
  assert.deepEqual(updates,["start","end"])
})

test("管理请求传递 ifMatch，旧调用不增加字段",async t=>{
  const bodies=[]
  t.mock.method(globalThis,"fetch",async(path,op)=>{
    bodies.push(JSON.parse(op.body))
    return Response.json({item:a})
  })
  const id=a.id,action="update",data={title:"改名"}
  const ifMatch={revision:a.revision,title:"原片",version:a.version}
  await ui.change(id,action,data)
  await ui.change(id,action,data,ifMatch)
  assert.deepEqual(bodies,[{id,action,data},{id,action,data,ifMatch}])
})

test("手动刷新排在已发出的查询之后，使用重连后的令牌",async t=>{
  const slow=Promise.withResolvers()
  const {calls,tick,refresh,updates}=browser(t,()=>page("old"),()=>slow.promise,
    ()=>page("refreshed"),same)
  await setImmediate()
  await tick()
  refresh()
  assert.equal(calls.length,2)
  slow.resolve(page("new"))
  await setImmediate()
  await tick(0)
  assert.equal(calls[2].path,"/api/refresh")
  assert.equal(calls[2].options.headers["X-Room-Token"],"key-new")
  assert.deepEqual(updates,["old","new","refreshed"])
  await tick()
  assert.equal(calls[3].path,"/api/library?since=refreshed")
})

test("回收站不抢放新片，空的回收站收到首条回收项后才选中它",()=>{
  const state={clips:[a],a:null,filter:"trash",expanded:new Set()}
  const removed={...b,trashed:true}
  ui.mergeLibrary(state,[a,next])
  assert.equal(state.a,null)
  assert.equal(state.arrival,next.id)
  ui.mergeLibrary(state,[a,next,removed])
  assert.equal(state.a,b.id)
  assert.equal(state.arrival,next.id)
})

function mockDocument(t){
  class Node extends EventTarget{
    children=[]
    style={setProperty(){}}
    classList={
      add:name=>{this.className+=" "+name},
      contains:name=>this.className.split(" ").includes(name)
    }
    append(...nodes){this.children.push(...nodes)}
    prepend(...nodes){this.children.unshift(...nodes)}
    replaceChildren(...nodes){this.children=nodes}
    setAttribute(){}
    showModal(){this.open=true}
    scrollIntoView(){}
    querySelectorAll(){return []}
    click(){this.dispatchEvent(new Event("click"))}
    find(text){
      if(this.textContent===text)return this
      for(const n of this.children){
        const result=n.find?.(text)
        if(result)return result
      }
    }
  }
  const elements={}
  globalThis.document=Object.assign(new EventTarget(),{
    createElement:()=>new Node(),createElementNS:()=>new Node(),
    getElementById:id=>elements[id]??=new Node()
  })
  t.after(()=>{delete globalThis.document})
  return elements
}

test("朱砂海报和推盘图把时码、对比栏标放到说明行，其他镜头保留角标",t=>{
  mockDocument(t)
  const source={...clip(18),duration:11.4,managed:false,filename:"V18-morning.mp4",
    chapters:[{label:"执筷",t:0},{label:"推盘",t:464/60}]}
  for(const version of ["V18","V18.1","V18.2"])for(const mix of ["morning","skyguest"]){
    for(const [chapter,time] of [[null,"00:11"],[1,"7.73 s"]]){
      const line=ui.el("span","")
      const tile=ui.thumb({...source,version,filename:version+"-"+mix+".mp4"},chapter,line)
      assert(!tile.find(time))
      assert(line.find(time))
      if(chapter===null){
        ui.markSide({querySelector:key=>key===".thumb"?tile:line},"B")
        assert(!tile.find("B"))
        assert(line.find("B"))
      }
    }
  }
  assert(ui.thumb(source,0).find("0.00 s"))
  const old=ui.thumb({...source,filename:"V17.3-stars.mp4",duration:2,version:"V17.3"})
  assert(old.find("00:02"))
  ui.markSide({querySelector:()=>old},"A")
  assert(old.find("A"))
})

// 用实际管理弹窗的按钮触发提交，网络只记录请求，不碰磁盘。
function editing(t){
  const elements=mockDocument(t)
  const state={clips:[],expanded:new Set(),filter:"all"}
  const old={...a,title:"原片",filename:"sample.mp4",duration:9,chapters:[]}
  ui.mergeLibrary(state,[old],"")
  const calls=[]
  t.mock.method(globalThis,"fetch",async()=>{
    calls.push("request")
    throw Error("offline")
  })
  const files=createFiles({available:()=>state.clips,
    beforeChange(){calls.push("unload")},
    onConflict(){calls.push("reopen")},
    afterChange(){calls.push("commit")}})
  files.manage(state.clips[0])
  const input=elements.fields.find("显示片名").children[0]
  input.value="我的改名"
  return {state,old,calls,elements,input}
}

test("旧弹窗不覆盖已变化的样片，保留用户输入；仅收藏变化仍能提交",async t=>{
  const {state,old,calls,elements,input}=editing(t)
  for(const patch of [{version:"V18"},{revision:"new"},{filename:"new.mp4"},{trashed:true},{title:"已改名"}]){
    ui.mergeLibrary(state,[{...old,...patch}])
    elements.foot.find("保存").click()
    await setImmediate()
    assert.deepEqual(calls,[])
    assert.equal(elements.alert.hidden,false)
    assert.equal(input.value,"我的改名")
  }
  ui.mergeLibrary(state,[{...old,favorite:true},next])
  elements.foot.find("保存").click()
  await setImmediate()
  assert.deepEqual(calls,["request"])
})

test("移除确认前样片已移走，不提交；请求失败仅重开放映，不重新写入旧记录",async t=>{
  const {state,old,calls,elements}=editing(t)
  elements.fields.find("从样片库移除").click()
  ui.mergeLibrary(state,[])
  elements.foot.find("确认移除").click()
  await setImmediate()
  assert.deepEqual(calls,[])
  assert.equal(elements.alert.hidden,false)
  ui.mergeLibrary(state,[old])
  elements.foot.find("确认移除").click()
  await setImmediate()
  assert.deepEqual(calls,["unload","request","reopen"])
})
