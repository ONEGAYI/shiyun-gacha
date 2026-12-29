import test from "node:test"
import assert from "node:assert/strict"
import {edition} from "./static/player.js"
import {shelf} from "./static/menu.js"

test("同号的三餐互不折叠，旧样片保持原来的分组",()=>{
  const rows=["早餐","午餐","晚餐"].map(series=>({series,version:"1.0"}))
  assert.deepEqual(rows.map(edition),["早餐 1.0","午餐 1.0","晚餐 1.0"])
  assert.equal(edition({version:"V19"}),"V19")
})
const foods=[
  {id:"shiyun:food/egg",name:"茶叶蛋",labels:{group:["蛋品"],method:["水煮"],flavor:["咸鲜"]}},
  {id:"shiyun:food/custard",name:"水蒸蛋",labels:{group:["蛋品"],method:["蒸制"],flavor:["清淡","咸鲜"]}},
  {id:"shiyun:food/har_gow",name:"水晶虾饺",labels:{group:["点心"],method:["蒸制"],flavor:["清淡"]}},
]
test("关键词与分栏求交，左侧只统计其他轴，改同轴选项不会锁死",()=>{
  const r=shelf(foods,"method",{group:"蛋品",method:"水煮"},"  蛋  咸鲜  ")
  assert.deepEqual(r.shown,[foods[0]])
  assert.equal(r.total,2)
  assert.equal(r.counts.get("蒸制"),1)
  assert.equal(shelf(foods,"group",{method:"蒸制"},"茶叶").shown.length,0)
  assert.deepEqual(shelf(foods,"group",{}," SHIYUN:FOOD/EgG ").shown,[foods[0]])
  assert.deepEqual(shelf(foods,"group",{},"虾　清淡").shown,[foods[2]])
})
