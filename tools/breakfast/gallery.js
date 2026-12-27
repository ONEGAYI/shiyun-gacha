import * as THREE from "three"
import {GLTFLoader} from "three/examples/jsm/loaders/GLTFLoader.js"
import {OrbitControls} from "three/examples/jsm/controls/OrbitControls.js"

const $=key=>document.getElementById(key)
const stage=$('stage'), hero=$('hero'), shelf=$('shelf'), status=$('status')
const meals=JSON.parse($('records').textContent)
const dishes=[...meals.slice(16), ...meals.slice(0,16)]
let focus=0, spin=false, sequence=0, currentUrl
let renderer,scene,eye,controls,food,root,scale,aspect
const cameraFrom=new THREE.Vector3(.12,.78,1).normalize()

function frame(){
  renderer.render(scene,eye)
}

function resize(){
  if(!renderer || !scale) return
  const w=stage.clientWidth,h=stage.clientHeight
  if(!w||!h)return
  const r=w/h
  renderer.setSize(w,h,false)
  const height=Math.max(scale/r,aspect)
  eye.left=-height*r/2;eye.right=height*r/2
  eye.top=height/2;eye.bottom=-height/2
  eye.updateProjectionMatrix()
  frame()
}

function setup(){
  scene=new THREE.Scene()
  eye=new THREE.OrthographicCamera(-1,1,1,-1,.002,8)
  renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
  renderer.setPixelRatio(Math.min(devicePixelRatio,2))
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=THREE.PCFSoftShadowMap
  const canvas=renderer.domElement
  canvas.setAttribute("aria-label","旋转早餐模型，拖动观察，滚轮或双指缩放")
  stage.append(canvas)
  controls=new OrbitControls(eye,canvas)
  controls.enablePan=false
  controls.minZoom=.75
  controls.maxZoom=3.25
  controls.minPolarAngle=.055
  controls.maxPolarAngle=Math.PI-0.08
  controls.addEventListener('change',frame)
  new ResizeObserver(resize).observe(stage)
  const sky=new THREE.HemisphereLight(0xfff9ec,0xcfc3b1,1.58)
  const lamp=new THREE.DirectionalLight(0xffebd4,2.08)
  lamp.position.set(-.3,.49,-.23)
  lamp.castShadow=true
  lamp.shadow.mapSize.set(1536,1536)
  Object.assign(lamp.shadow.camera,{left:-.18,right:.18,top:.18,bottom:-.18,near:.01,far:1.3})
  lamp.shadow.camera.updateProjectionMatrix()
  lamp.shadow.normalBias=.00038
  lamp.shadow.bias=-.000055
  const fill=new THREE.DirectionalLight(0xe4f1ff,.8)
  fill.position.set(.26,.3,.44)
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(1.4,1.4),new THREE.ShadowMaterial({opacity:.15,color:0x60422a}))
  ground.rotation.x=-Math.PI/2
  ground.receiveShadow=true
  ground.position.y=-.0001
  scene.add(sky,lamp,fill,ground)
  root=new THREE.Group()
  scene.add(root)
}
function dispose(group){
  group?.traverse(o=>{
    o.geometry?.dispose()
    if(o.material) o.material.dispose()
  })
}
function resetCamera(){
  if(!food)return
  const box=new THREE.Box3().setFromObject(root)
  controls.target.copy(box.getCenter(new THREE.Vector3()))
  eye.position.copy(controls.target).addScaledVector(cameraFrom,.5)
  eye.zoom=1
  controls.update()
  resize()
}
function decode(d){
  const binary=atob(d.model),data=new Uint8Array(binary.length)
  for(let i=0;i<data.length;i++)data[i]=binary.charCodeAt(i)
  return data
}
async function present(d){
  const turn=++sequence
  stage.classList.remove("is-model")
  $('photo').setAttribute('aria-pressed',String(!spin))
  $('spin').setAttribute('aria-pressed',String(spin))
  $('reset').hidden=true
  status.textContent=''
  if(!spin)return
  status.textContent='正在摆盘…'
  try{
    if(!renderer)setup()
    const gltf=await new GLTFLoader().parseAsync(decode(d).buffer,'')
    if(turn!==sequence){dispose(gltf.scene);return}
    if(food){root.remove(food);dispose(food)}
    food=gltf.scene
    let triangles=0
    food.traverse(o=>{
      if(!o.isMesh)return
      o.castShadow=true;o.receiveShadow=true
      triangles+=o.geometry.index.count/3
    })
    root.add(food)
    const size=new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3())
    scale=Math.max(size.x,size.z)*1.15
    aspect=Math.max(size.y*1.33,scale*.82)
    stage.classList.add("is-model")
    $('reset').hidden=false
    resetCamera()
    renderer.domElement.dataset.loaded=d.slug
    renderer.domElement.dataset.triangles=String(triangles)
    status.textContent='拖动旋转 · 双指或滚轮缩放'
  }catch(err){
    spin=false
    stage.classList.remove("is-model")
    $('photo').setAttribute('aria-pressed','true')
    $('spin').setAttribute('aria-pressed','false')
    $('reset').hidden=true
    status.textContent='未能打开 3D，请下载模型查看'
  }
}
function choose(index,source='button'){
  focus=(index+dishes.length)%dishes.length
  const d=dishes[focus]
  $('serial').textContent=String(focus+1).padStart(2,'0')
  $('category').textContent=d.section
  $('label').textContent=d.name
  $('note').textContent=d.detail
  hero.alt=d.name
  hero.src='data:image/jpeg;base64,'+d.picture
  if(currentUrl)URL.revokeObjectURL(currentUrl)
  currentUrl=URL.createObjectURL(new Blob([decode(d)],{type:"model/gltf-binary"}))
  $('download').href=currentUrl
  $('download').download=d.slug+'.glb'
  document.querySelectorAll('.entry').forEach(b=>b.setAttribute('aria-current',String(b.dataset.id===d.slug)))
  if(source==='button'&&matchMedia('(min-width:861px)').matches) shelf.querySelector('[aria-current=true]').scrollIntoView({block:'nearest'})
  if(source==='list'&&matchMedia('(max-width:860px)').matches)window.scrollTo(0,0)
  present(d)
}
for(const label of new Set(dishes.map(d=>d.section))){
  const section=document.createElement('section')
  section.className='group'
  const title=document.createElement('h3')
  title.textContent=label
  const grid=document.createElement('div')
  grid.className='grid'
  dishes.forEach((d,i)=>{
    if(d.section!==label)return
    const b=document.createElement('button'),box=document.createElement('span')
    b.className='entry';b.dataset.id=d.slug
    box.className='photo'
    const img=new Image()
    img.alt='';img.src='data:image/jpeg;base64,'+d.picture
    box.append(img)
    const text=document.createElement('strong')
    text.textContent=d.name
    b.append(box,text)
    b.onclick=()=>choose(i,'list')
    grid.append(b)
  })
  section.append(title,grid)
  shelf.append(section)
}
hero.onload=()=>{
  const c=document.createElement('canvas')
  c.width=6;c.height=6
  const ctx=c.getContext('2d')
  ctx.drawImage(hero,0,0,6,6)
  const [r,g,b]=ctx.getImageData(0,0,1,1).data
  stage.style.setProperty('--photo','rgb('+[r,g,b].join(',')+')')
}
$('photo').onclick=()=>{spin=false;present(dishes[focus])}
$('spin').onclick=()=>{if(!spin){spin=true;present(dishes[focus])}}
$('prev').onclick=()=>choose(focus-1)
$('next').onclick=()=>choose(focus+1)
$('reset').onclick=resetCamera
window.addEventListener('keydown',e=>{
  if(e.altKey || e.ctrlKey || e.metaKey)return
  if(e.key==='ArrowLeft')choose(focus-1)
  if(e.key==='ArrowRight')choose(focus+1)
})
choose(0,'initial')
