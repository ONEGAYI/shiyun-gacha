// V17.3 朱砂拓印。星与字均按笔画制版，不取系统字体。
const paper = '#fff7dc'
const mud = '#ffc46b'
const stop = t => Math.max(0, Math.min(1, t))
const ease = t => stop(t) ** 2 * (3 - 2 * stop(t))

function ink(c, d, color) {
  c.fillStyle = color
  c.fill(new Path2D(d))
}

// 干笔丝与砂眼固定在版上；随意跳帧时也不会闪烁。
function grain(c, seed, count, x, y, width, height) {
  const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647
  c.save()
  c.globalCompositeOperation = 'destination-out'
  for (let i = 0; i < count; i++) {
    const r = .2 + rand() ** 6 * 1.2
    c.globalAlpha = .25 + rand() * .7
    c.beginPath()
    c.ellipse(x + rand() * width, y + rand() * height, r, r * (.25 + rand()), -.25, 0, 2 * Math.PI)
    c.fill()
  }
  c.restore()
}

function plate(x, y, w, h, paint) {
  const canvas = new OffscreenCanvas(w * 2, h * 2)
  const c = canvas.getContext('2d')
  c.scale(2, 2)
  c.translate(-x, -y)
  paint(c)
  return ctx => ctx.drawImage(canvas, x, y, w, h)
}

// 一笔朱砂，入纸时散锋，转腕后向右上提走。
function vermilion(c) {
  const red = c.createLinearGradient(325, 137, 351, 239)
  red.addColorStop(0, '#fa6940')
  red.addColorStop(.38, '#eb3a23')
  red.addColorStop(.82, '#c61a13')
  red.addColorStop(1, '#931d1a')
  ink(c, `M79 253 Q111 227 143 214 L121 220 Q177 190 261 174
    L248 173 C371 144 500 153 630 111 L598 130 L609 127
    L583 142 L591 142 Q565 174 513 186 L534 184
    Q454 207 357 221 L371 216 C267 230 168 271 97 278
    L128 263 L91 275 L96 268 L75 274 L101 255 L86 261 L93 251Z`, red)
  ink(c, `M68 250 Q146 179 350 150 Q174 184 91 240 L117 222 Z
    M82 288 Q154 272 219 251 Q133 272 82 288
    M382 155 C508 136 583 129 648 102 Q578 144 382 155
    M477 203 Q549 184 605 148 Q565 185 477 203`, '#f24a2e')
  ink(c, `M92 250 Q178 204 274 179 Q162 217 92 250
    M263 176 Q360 145 545 139 Q391 151 263 176
    M354 214 Q506 178 566 152 Q519 184 354 214`, '#ff825549')
  c.globalCompositeOperation = 'destination-out'
  ink(c, `M67 269 Q134 225 199 212 Q117 238 67 278
    M62 284 Q126 249 174 242 Q121 252 62 290
    M90 241 Q131 210 171 203 Q130 217 90 248
    M644 106 Q568 142 413 151 Q556 141 636 103
    M659 97 Q608 149 535 163 Q615 142 665 98
    M324 231 Q461 191 515 187 Q444 202 324 239`, '#000')
  c.globalCompositeOperation = 'source-over'
  grain(c, 31, 7200, 76, 113, 556, 166)
  ink(c, `M116 209 Q175 167 297 157 Q188 169 116 209
    M436 221 Q563 193 613 159 Q553 200 436 221
    M146 199 l4 -6 7 2 -3 4 -6 4Z M159 192 l4 -5 2 5Z
    M551 194 l5 -7 7 -1 -2 6 -8 5Z M567 186 l4 -4 2 3 -4 3Z`, mud)
}

// 剔出四道长锋，斜角留短芒。红心里的金泥取自漆筷上的金箍。
function cut(c) {
  ink(c, `M1 -41 Q3 -22 9 -12 L21 -21 L14 -7
    Q19 -4 38 -2 L15 5 L21 17 L9 12 L2 39 L-7 14 L-22 23
    L-13 8 L-37 4 L-12 -4 L-18 -16 L-7 -11Z`, '#971b16')
  ink(c, `M2 -41 L5 -21 L9 -11 L20 -20 L14 -7 L37 -3
    Q25 0 13 5 L19 15 L9 10 Q5 18 1 39 L-2 25 L-7 11
    L-21 21 L-13 7 L-37 3 Q-22 0 -12 -5 L-18 -17 L-7 -11
    L-3 -20Z`, paper)
  ink(c, 'M1 -17 L5 -6 L15 -1 L5 5 L0 17 L-5 6 L-15 1 L-5 -5Z', '#db291b')
  ink(c, 'M0 -7 L6 0 L0 7 L-6 1Z', mud)
  grain(c, 129, 130, -35, -33, 70, 66)
}

// 三字横势逐字抬高；茶的捺锋承叶，蛋的末横回收。
function tea(c) {
  ink(c, `M132 318 Q153 320 231 299 C248 293 267 299 260 306
    Q257 308 234 309 Q204 311 154 327 Q142 332 132 318
    M154 293 Q176 290 175 304 L177 335 Q169 338 164 315 Q162 301 154 293
    M207 283 Q230 280 230 291 Q219 317 202 326 Q214 295 207 283
    M188 319 Q208 323 202 333 C179 365 137 394 93 400
    Q148 375 184 330 L180 334Z
    M194 334 Q226 350 276 351 Q268 362 249 365
    Q237 367 194 334
    M153 384 Q172 381 216 367 Q232 363 237 372
    L231 376 Q201 379 170 392 Q161 395 153 384
    M183 356 C195 355 206 359 204 366 L202 423
    Q202 437 192 445 Q186 446 166 421 L184 426
    Q190 426 188 398 L189 371Z
    M163 396 Q164 413 149 423 C134 433 131 418 142 410Z
    M213 388 Q250 394 246 412 Q241 422 231 411Z`, paper)
  ink(c, 'M93 404 Q121 395 138 385 Q116 400 93 404 M207 369 L205 416 L205 374Z', paper)
}

function leaf(c) {
  ink(c, `M278 321 Q296 317 299 330 L304 374 Q294 381 288 366
    L285 336Z M292 325 Q309 319 322 311 Q328 308 342 318
    Q345 321 340 326 L328 350 Q344 357 329 360 L298 368
    L297 360 L315 352 L321 326 Q310 327 296 334Z
    M343 336 Q359 333 407 316 Q425 311 436 325
    Q436 328 425 328 Q391 328 358 344 Q350 346 343 336
    M364 274 C375 269 396 278 392 286 Q387 305 386 359
    Q384 411 373 433 Q367 430 369 384 L371 303 Q373 285 364 274`, paper)
  ink(c, 'M388 341 L389 350 L384 400Z M276 333 L286 367 L282 344Z', paper)
}

function egg(c) {
  ink(c, `M461 278 Q503 273 542 259 Q552 256 568 271
    Q571 276 561 277 L533 290 L544 271 L482 288 Q471 292 461 278
    M495 281 Q516 278 513 289 L511 318 L499 313 L501 295Z
    M505 300 L538 289 Q550 287 552 296 Q552 299 508 307Z
    M469 293 Q493 292 487 305 C474 330 446 350 417 358 Q458 330 470 302Z
    M479 303 Q531 322 611 316 L632 315 Q591 334 566 335
    Q548 339 479 303
    M451 351 Q468 346 471 358 L478 382 Q470 391 463 381Z
    M466 352 Q505 341 538 335 Q549 332 561 344 L544 362
    Q553 367 544 370 Q500 373 473 382 L471 374 L531 362 L537 347
    Q496 352 466 363Z
    M489 329 Q506 325 513 336 L507 395 L495 397 Q501 338 489 329
    M437 401 Q450 406 551 384 L555 392 Q486 406 461 418 Q451 422 437 401
    M529 374 Q582 384 575 410 Q570 418 561 409 Q550 389 529 374`, paper)
  ink(c, 'M560 339 L605 329 Q581 339 560 339 M471 420 L525 401 Q505 411 471 420', paper)
}

function type(x, width, paint, scratches) {
  return plate(x, 245, width, 215, c => {
    paint(c)
    c.globalCompositeOperation = 'destination-out'
    ink(c, scratches, '#000a')
    c.globalCompositeOperation = 'source-over'
    grain(c, x, 2100, x, 260, width, 190)
  })
}

function carve() {
  return {
    swipe: plate(55, 95, 610, 202, vermilion),
    star: plate(-45, -45, 90, 90, cut),
    letters: [
      type(85, 220, tea, 'M121 389 Q161 368 191 329 Q166 366 121 389 M193 381 L192 419 L191 416Z M218 348 L268 356 L239 354Z'),
      type(270, 175, leaf, 'M375 295 L372 413 L375 385Z M346 341 L402 322 L369 335Z'),
      type(411, 230, egg, 'M481 309 L446 343 L458 330Z M541 325 L600 322 L561 326Z M451 409 L504 398 L459 410Z')
    ]
  }
}

const stars = [
  // 落印帧、横纵坐标、印模大小、偏转
  [510, 169, 231, .73, -.24], [518, 254, 206, .86, -.10],
  [526, 347, 188, 1, -.03], [534, 441, 173, .86, -.07],
  [542, 524, 157, .73, .09]
]
let blocks

export function draw(ctx, frame) {
  if (frame <= 503) return
  blocks ??= carve()
  ctx.save()
  const breath = Math.sin(Math.max(0, frame - 570) * Math.PI / 52)
  ctx.translate(0, -1.6 * breath)
  if (frame < 549) {
    ctx.save()
    // 推锋随朱痕向上走，几束长短不一的笔毫先后蘸上纸面。
    const x = 62 + (frame - 503) * 14.4
    const y = 266 - (x - 62) * .24
    ctx.clip(new Path2D(`M0 0 H${x + 27} V${y - 55}
      l-26 15 31 -6 -23 12 16 -2 -12 9 28 -6 -30 16
      q23 -4 11 5 l-14 8 18 -4 -29 15 10 -2 -23 14 19 -5
      l-31 15 7 -1 -21 11 V400 H0Z`))
    blocks.swipe(ctx)
    ctx.restore()
  } else {
    blocks.swipe(ctx)
  }
  for (const [beat, x, y, size, angle] of stars) {
    const f = frame - beat
    if (f < 0) continue
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(angle)
    const scale = size * (1 + .32 * (1 - ease(f / 4)) - .07 * (1 - ease((f - 4) / 6)))
    ctx.scale(scale, scale)
    ctx.globalAlpha *= ease((f + 1) / 4)
    blocks.star(ctx)
    ctx.restore()
  }
  blocks.letters.forEach((paint, i) => {
    const f = frame - 550 - 4 * i
    if (f <= 0) return
    ctx.save()
    const p = 1 - ease(f / 12)
    ctx.translate(-10 * p, -14 * p)
    ctx.globalAlpha *= ease(f / 8)
    paint(ctx)
    ctx.restore()
  })
  ctx.restore()
}
