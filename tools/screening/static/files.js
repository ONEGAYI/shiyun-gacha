import {edition} from "./player.js"
import {$,btn,el,icon,stamp,thumb,size,toast,upload,change,reveal} from "./ui.js"

export function createFiles({beforeChange,afterChange,onConflict,available}){
  const dialog=$("files"), body=$("fields"), footer=$("foot")
  const dismiss=$("dismiss"),alert=$("alert")
  let busy=false
  function close(){if(!busy)dialog.close()}
  dismiss.onclick=close
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault()})
  dialog.addEventListener("click",e=>{
    if(e.target===dialog){
      const r=dialog.getBoundingClientRect()
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close()
    }
  })
  function panel(title) {
    $("dialogtitle").textContent=title
    body.replaceChildren()
    footer.replaceChildren()
    alert.hidden=true
    if(!dialog.open)dialog.showModal()
    dialog.scrollTop=0
  }
  function warn(message){
    alert.textContent=message;alert.hidden=false
    alert.scrollIntoView({block:"nearest"})
  }
  async function task(fn) {
    if(busy)return
    busy=true
    alert.hidden=true
    const controls=[...dialog.querySelectorAll("button:not([disabled]),input:not([disabled])")]
    controls.forEach(c=>c.disabled=true)
    try{await fn()}
    catch(e){warn(e.message)}
    finally{
      controls.forEach(c=>c.disabled=false)
      busy=false;dismiss.disabled=false
    }
  }
  function finish(message){dialog.close();toast(message)}
  function field(text,value,limit){
    const node=el("label","field",text)
    const input=el("input")
    input.maxLength=limit; input.value=value; input.type="text";input.autocomplete="off"
    node.append(input)
    return {node,input}
  }
  function versionField(version){
    const {node,input}=field("所属版本",version,12)
    const options=el("datalist")
    options.id="versions"
    for(const v of new Set(available().map(r=>r.version))){
      const option=el("option");option.value=v;options.append(option)
    }
    input.setAttribute("list","versions")
    input.placeholder="V16"
    node.append(options)
    return {node,input}
  }
  function summary(c){
    const row=el("div","detail")
    const text=el("div")
    text.append(el("h3","",c.title),el("p","",edition(c)+" · "+stamp(c.duration)+" · "+size(c.size)))
    row.append(thumb(c),text);body.append(row)
  }
  function primary(action,fn){
    const node=btn("button hot",action,()=>task(fn))
    footer.append(node)
    body.addEventListener("keydown",keyEnter)
    function keyEnter(e){
      if(e.key==="Enter"&&e.target.tagName==="INPUT"&&!e.isComposing&&dialog.open&&node.isConnected){
        e.preventDefault()
        node.click()
      }
    }
    dialog.addEventListener("close",()=>body.removeEventListener("keydown",keyEnter),{once:true})
    return node
  }
  // 弹窗打开后仍会收到新片；不能把旧数据覆写到同名新片上。
  function precondition(c){
    const current=available().find(row=>row.id===c.id)
    if(!current)throw Error("这部样片已移走，请关闭窗口后重新选片。")
    const {revision,version,title,filename,trashed}=c
    const snapshot={revision,version,title,filename,trashed}
    if(Object.keys(snapshot).some(k=>snapshot[k]!==current[k])){
      throw Error("这部样片已更新，输入已保留。请复制需要的文字，重新打开管理窗口后再提交。")
    }
    return snapshot
  }
  async function apply(c,action,data,notice,focus=false){
    const snapshot=precondition(c)
    const reload=["rename","trash","restore"].includes(action)
    if(reload)beforeChange(c)
    let result
    try{ result=await change(c.id,action,data,snapshot) }
    catch(e){ if(reload)onConflict(); throw e }
    afterChange(result,focus)
    finish(notice)
  }
  function manage(c){
    if(!c)return
    if(c.trashed)return restore(c)
    panel("管理文件")
    summary(c)
    if(c.note)body.append(el("p","",c.note))
    const title=field("显示片名",c.title,80)
    const version=versionField(c.version)
    const pair=el("div","form-pair")
    pair.append(title.node,version.node)
    const menu=el("div","actions")
    const action=(name,fn,key,css="")=>menu.append(btn("menu-action "+css,name,fn,key))
    action("在文件夹中显示",()=>task(async()=>{precondition(c);await reveal(c.id);dialog.close()}),"folder")
    if(c.managed)action("重命名文件",()=>rename(c),"edit")
    action(c.managed?"复制样片":"创建可管理的副本",()=>copy(c),"copy")
    action(c.managed?"移到回收站":"从样片库移除",()=>trash(c),"trash","danger")
    const where=el("div","filepath",(c.managed?"样片库文件":"原片只读")+"  /  "+c.relative)
    body.append(pair,menu,where)
    footer.append(btn("button outline","取消",close))
    primary("保存",async()=>{
      const next=title.input.value.trim(),v=version.input.value.trim()
      if(!next||!v)throw Error("请填写显示片名和版本号。")
      return apply(c,"update",{title:next,version:v},"样片信息已保存")
    })
  }
  function rename(c){
    panel("重命名文件");summary(c)
    const filename=field("文件名（保留扩展名）",c.filename,120)
    body.append(filename.node,el("p","","这会修改磁盘上的副本文件名，不会改动显示片名。"))
    footer.append(btn("button outline","返回",()=>manage(c)))
    primary("确认改名",()=>apply(c,"rename",{filename:filename.input.value.trim()},"文件已重命名"))
    filename.input.focus()
    filename.input.setSelectionRange(0,Math.max(0,c.filename.lastIndexOf(".")))
  }
  function copy(c){
    panel("创建副本");summary(c)
    body.append(el("p","","将占用 "+size(c.size)+" 本地空间。副本保存在样片库的 media 目录，可独立改名和回收，原文件保持不变。"))
    footer.append(btn("button outline","返回",()=>manage(c)))
    primary("创建副本",()=>apply(c,"copy",{},"已创建并选中副本",true))
  }
  function trash(c){
    panel(c.managed?"移到回收站？":"从样片库移除？");summary(c)
    body.append(el("p","",c.managed?"此文件将从 media 移入 trash 文件夹，可在回收站恢复。":
      "不会移动或删除原片。它会从日常列表隐藏，可在回收站恢复。"))
    footer.append(btn("button outline","取消",()=>manage(c)),
      btn("button negative",c.managed?"移到回收站":"确认移除",()=>task(()=>apply(c,"trash",{},"已移入回收站"))))
  }
  function restore(c){
    panel("恢复样片");summary(c)
    const filename=c.managed?field("恢复后的文件名",c.filename,120):null
    if(filename){
      body.append(filename.node,el("p","","如已有同名文件，可在上方改名后恢复。保留原扩展名，不会覆盖现有文件。"))
    }else body.append(el("p","","恢复此样片在列表中的显示，原文件没有移动。"))
    footer.append(btn("button outline","取消",close))
    primary("确认恢复",async()=>{
      const name=filename?.input.value.trim()
      if(filename&&!name)throw Error("请填写文件名。")
      const patch=filename&&name!==c.filename?{filename:name}:{}
      return apply(c,"restore",patch,"样片已恢复",true)
    })
    if(filename){
      filename.input.focus()
      filename.input.setSelectionRange(0,Math.max(0,c.filename.lastIndexOf(".")))
    }
  }
  function issues(messages){
    panel("无法读取的文件")
    for(const t of messages)body.append(el("p","",t))
    footer.append(btn("button outline","知道了",close))
  }
  function importClips(initial=[]){
    if(busy)return
    panel("导入样片")
    const input=el("input")
    input.type="file";input.multiple=true;input.accept=".mp4,.webm";input.hidden=true
    const drop=btn("drop","选择或拖放视频",()=>input.click(),"upload")
    drop.append(el("small","","H.264 MP4 或 WebM · 单个文件不超过 2 GB"))
    const picks=el("div","picked-files")
    const latest=available().filter(c=>c.primary).map(c=>Math.floor(c.order/1000))
    const version=versionField("V"+(Math.max(0,...latest)+1))
    const progress=el("progress");progress.hidden=true
    body.append(drop,input,picks,version.node,
      el("p","","复制到本机样片库，不上传到网络。可填写已有版本，或输入新版本号。"),progress)
    footer.append(btn("button outline","取消",close))
    let chosen=[]
    const submit=primary("导入",async()=>{
      const v=version.input.value.trim()
      if(!v)throw Error("请填写版本号，例如 V16。")
      const errors=[],failed=[]
      progress.max=chosen.length;progress.value=0;progress.hidden=false
      for (const file of chosen) {
        try{
          if(!/\.(mp4|webm)$/i.test(file.name))throw Error("仅支持 MP4 和 WebM")
          if(!file.size||file.size>2147483648)throw Error("请选择非空且不超过 2 GB 的样片")
          const c=await upload(file,v)
          afterChange(c,true)
        }catch(e){errors.push(file.name+"："+e.message);failed.push(file)}
        progress.value++
      }
      progress.hidden=true
      if(errors.length){
        display(failed)
        throw Error(errors.join("　"))
      }
      finish("已导入 "+chosen.length+" 个样片文件")
    })
    function display(selection) {
      chosen=Array.from(selection)
      alert.hidden=true
      picks.replaceChildren()
      for(const file of chosen){
        const line=el("span")
        line.append(icon("film"),el("i","truncate",file.name),el("small","",size(file.size)))
        picks.append(line)
      }
      submit.disabled=!chosen.length
      submit.textContent=chosen.length?"导入 "+chosen.length+" 个文件":"导入"
    }
    input.onchange=()=>{display(input.files);input.value=""}
    drop.ondragover=e=>{e.preventDefault();drop.classList.add("over")}
    drop.ondragleave=()=>drop.classList.remove("over")
    drop.ondrop=e=>{
      e.preventDefault();e.stopPropagation();drop.classList.remove("over")
      if(!busy)display(e.dataTransfer.files)
    }
    display(initial)
  }

  const zone=$("dropzone")
  document.addEventListener("dragover",e=>{
    if(!e.dataTransfer.types.includes("Files"))return
    e.preventDefault()
    if(!dialog.open)zone.hidden=false
  })
  document.addEventListener("dragleave",e=>{if(!e.relatedTarget)zone.hidden=true})
  document.addEventListener("drop",e=>{
    e.preventDefault()
    zone.hidden=true
    if(!dialog.open&&e.dataTransfer.files.length)importClips(e.dataTransfer.files)
  })
  return {manage,import:importClips,issues}
}
