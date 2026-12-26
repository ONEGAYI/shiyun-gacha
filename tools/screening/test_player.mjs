import test from "node:test";
import assert from "node:assert/strict";
import { starStudy, frameTime, seekTime, anchorOffset, follow, timecode, shortcut, canMonitor, setupSound, monitorSeek, monitorLabel } from "./static/player.js";

test("星字放大只作用于四个无锚点原版短片，不依赖可编辑的标题", () => {
  const study={primary:true,managed:false,filename:"V17.1-stars.mp4",fps:60,duration:2,width:720,height:1600};
  assert.equal(starStudy({...study, title:"自定义", version:"我的片子"}),true);
  assert.equal(starStudy(null),false);
  for(const changed of [{filename:"V17.5-stars.mp4"},{filename:"V16.1-morning.mp4"},{managed:true},
      {duration:11.4},{height:720},{width:800},{primary:false},{fps:30},{anchor:0}]) {
    assert.equal(starStudy({...study,...changed}),false);
  }
});

const a = { duration: 9, fps: 60, anchor: 3.85 }; // V15 第 231 帧
const b = { duration: 8, fps: 30, anchor: 2.25 };

test("朱砂整片只在两条有声、逐格对齐的原片之间切换配乐", () => {
  const morning = { version: "V18", filename: "V18-morning.mp4", title: "改过的片名",
    primary: true, managed: false, audio: true, duration: 11.4, fps: 60, anchor: 4.5,
    pts: Array.from({ length: 684 }, (_, i) => i / 60) };
  const guest = { ...morning, filename: "V18-skyguest.mp4", pts: [...morning.pts] };
  assert.equal(canMonitor(morning, guest), true);
  assert.equal(canMonitor(guest, morning), true);
  assert.equal(anchorOffset(morning, guest), 0);
  assert.equal(starStudy(morning), false);
  assert.equal(canMonitor(morning, null), false);
  const old = { ...guest, version: "V16.1", filename: "V16.1-skyguest.mp4" };
  assert.equal(canMonitor(old, { ...morning, version: "V16.1", primary: false }), false);
  for (const change of [
    { version: "V16.1" }, { filename: "V16.1-skyguest.mp4" }, { filename: morning.filename },
    { managed: true }, { primary: false }, { audio: false }, { fps: 30 }, { duration: 11.5 },
    { anchor: 4.6 }, { pts: null }, { pts: guest.pts.with(683, 11.39) },
  ]) {
    const other = { ...guest, ...change };
    assert.equal(canMonitor(morning, other), false);
    assert.equal(canMonitor(other, morning), false);
  }
});

for (const [version, old] of [["V18.1", "V18"], ["V18.2", "V18.1"], ["V18.2", "V18"]])
test(version + " 与 " + old + " 可按触梁并排，不因拍点相同或改版本号而跨版对听", () => {
  const morning = { version, filename: version + "-morning.mp4", title: "早饭",
    primary: true, managed: false, audio: true, duration: 11.4, fps: 60, anchor: 4.5,
    pts: Array.from({ length: 684 }, (_, i) => i / 60) };
  const guest = { ...morning, filename: version + "-skyguest.mp4" };
  const previous = { ...guest, version: old, filename: old + "-skyguest.mp4" };
  assert.equal(anchorOffset(morning, previous), 0);
  assert.equal(canMonitor(morning, previous), false);
  assert.equal(canMonitor(morning, { ...previous, version }), false);
  assert.equal(canMonitor({ ...morning, version: old }, previous), false);
  assert.equal(canMonitor(morning, guest), true);
  assert.equal(canMonitor(guest, morning), true);
  assert.equal(monitorLabel(morning), "晨光版");
  assert.equal(monitorLabel(guest), "云上来客");
});

test("监听角标用曲名区分两版朱砂，改显示片名后仍能辨认", () => {
  const cut = { version: "V18", primary: true, managed: false, title: "我的早餐" };
  assert.equal(monitorLabel({ ...cut, filename: "V18-morning.mp4" }), "晨光版");
  assert.equal(monitorLabel({ ...cut, filename: "V18-skyguest.mp4" }), "云上来客");
  assert.equal(monitorLabel({ version: "V16.1", title: "第一筷，给你 · 原声版" }), "原声版");
});

test("V16.1 保留同时间轴、有声的配乐对听", () => {
  const left = { version: "V16.1", audio: true, duration: 11.4, fps: 60, anchor: 4.5,
    pts: [0, 0.016667, 0.033333] };
  const right = { ...left, pts: [...left.pts] };
  assert.equal(canMonitor(left, right), true);
  assert.equal(canMonitor(left, null), false);
  for (const change of [
    { version: "V16.2" }, { audio: false }, { duration: 11.5 }, { fps: 30 }, { anchor: 4.6 },
    { pts: null }, { pts: [0.01, 0.016667, 0.033333] }, { pts: [0, 0.02, 0.033333] },
  ]) {
    assert.equal(canMonitor(left, { ...right, ...change }), false);
    assert.equal(canMonitor({ ...left, ...change }, right), false);
  }
  const other = { ...left, version: "V15" };
  assert.equal(canMonitor(other, { ...other }), false);
});

test("对听先关后开，不跳时间；音量、静音随监听切换，B 故障退回 A", () => {
  const video = muted => ({
    get muted() { return muted; },
    set muted(value) {
      muted = value;
      assert.ok(left.muted || right.muted, "不能同时出声");
    },
    volume: 1,
    set currentTime(_) { assert.fail("切换监听不应定位"); },
  });
  const left = video(false), right = video(true);
  const button = () => ({
    setAttribute(k, v) { this[k] = v; },
    querySelector() { return this; },
  });
  const a = button(), b = button(), mute = button(), gain = {};
  const fallback = setupSound([left, right], [a, b], mute, gain, { volume: 0.6, muted: false });
  const state = () => [left.muted, right.muted, a["aria-pressed"], b["aria-pressed"]];
  const event = { stopPropagation() {} };
  assert.deepEqual(state(), [false, true, "true", "false"]);
  b.onclick(event);
  assert.deepEqual(state(), [true, false, "false", "true"]);
  assert.equal(right.volume, 0.6);
  gain.valueAsNumber = 0.3;
  gain.oninput();
  assert.equal(right.volume, 0.3);
  mute.onclick();
  a.onclick(event);
  assert.deepEqual(state(), [true, true, "true", "false"]);
  mute.onclick();
  assert.equal(left.volume, 0.3);
  b.onclick(event);
  fallback();
  assert.deepEqual(state(), [false, true, "true", "false"]);
  assert.equal(b.disabled, true);
  gain.valueAsNumber = 0;
  gain.oninput();
  assert.equal(left.muted, true);
  mute.onclick();
  assert.equal(left.volume, 1);
  assert.equal(left.muted, false);
});

test("对听倍速下按实际耗时判断漂移，校时后留出解码时间", () => {
  assert.equal(monitorSeek(3, 2.94, 2, -Infinity), null);
  assert.equal(monitorSeek(3, 2.80, 2, -Infinity), 3.06);
  assert.equal(monitorSeek(3.12, 3, 2, 3), null);
  assert.equal(monitorSeek(3.12, 3.06, 0.75, 3), null);
  assert.equal(monitorSeek(4.2, 4.08, 2, 3), 4.26);
});

test("分镜跳转对准微秒时间戳，不能在第 208 格或撞镜时多停在前一帧", () => {
  const clip = { duration: 11.4, fps: 60, pts: Array.from({ length: 684 }, (_, i) => +(i/60).toFixed(6)) };
  for (const f of [140, 194, 208, 214, 240, 270, 334, 464, 589, 683]) {
    assert.equal(seekTime(f/60, clip), clip.pts[f]);
  }
  assert.equal(seekTime(3.466, clip), 3.466);
  assert.equal(seekTime(11.4, clip), 11.4);
  assert.equal(seekTime(208/60, a), 208/60);
  assert.equal(seekTime(.032, { ...clip, pts: [0, .01, .052] }), .032);
});

test("逐帧从正在显示的那一格起算，片头片尾不越界", () => {
  assert.equal(frameTime(0, -1, a), 0);
  assert.equal(frameTime(3.849, 1, a), a.anchor);
  assert.equal(frameTime(a.anchor, -1, a), 230 / 60);
  assert.equal(frameTime(539 / 60, 1, a), 539 / 60);
  assert.equal(frameTime(9, -1, a), 539 / 60);
});

test("连续单步不累积舍入误差，按各片帧率走", () => {
  for (const clip of [a, b, { duration: 10.01, fps: 30000 / 1001 }]) {
    let t = 0;
    for (let i = 1; i <= 200; i++) {
      t = frameTime(t, 1, clip);
      assert.equal(t, i / clip.fps);
    }
    for (let i = 199; i >= 0; i--) {
      t = frameTime(t, -1, clip);
      assert.equal(t, i / clip.fps);
    }
  }
});

test("V14 实录按相邻显示时间戳往返，触梁附近长短帧都不漏不重", () => {
  // 截取 V14-simulator.mp4 的第 170–181 格，触梁点落在第 171 格内。
  const pts = [4.855, 4.886, 4.917, 4.949, 4.98, 5.01, 5.041, 5.073, 5.103, 5.135, 5.151, 5.181];
  const clip = { duration: 5.212, fps: 34.92692593510032, pts };
  let t = 4.90933;
  assert.equal(frameTime(t, -1, clip), 4.855);
  for (const expected of pts.slice(2)) {
    t = frameTime(t, 1, clip);
    assert.equal(t, expected);
  }
  assert.equal(frameTime(t, 1, clip), pts.at(-1));
  t = clip.duration;
  for (const expected of pts.toReversed()) {
    t = frameTime(t, -1, clip);
    assert.equal(t, expected);
  }
  assert.equal(frameTime(t, -1, clip), pts[0]);
  assert.equal(frameTime(5.151 - 0.0000005, 1, clip), 5.181);
});

test("共始时按秒比较，触梁对齐可正向或反向，缺拍点时不提供对齐", () => {
  assert.deepEqual(follow(2, 0, b.duration, true), { time: 2, play: true });
  assert.equal(follow(a.anchor, anchorOffset(a, b), b.duration, false).time, b.anchor);
  assert.equal(follow(b.anchor, anchorOffset(b, a), a.duration, false).time, a.anchor);
  assert.equal(anchorOffset(a, { ...b, anchor: 0 }), -a.anchor);
  assert.equal(anchorOffset(a, { ...b, anchor: null }), null);
  assert.equal(anchorOffset({ ...a, anchor: 9.5 }, b), null);
});

test("B 片未起或提前结束时停帧，回拖到重合区可以重新跟片", () => {
  assert.deepEqual(follow(1, -1.5, 8, true), { time: 0, play: false });
  assert.deepEqual(follow(1.5, -1.5, 8, true), { time: 0, play: true });
  assert.deepEqual(follow(8.8, 1, 8, true), { time: 8, play: false });
  assert.deepEqual(follow(4, 1, 8, false), { time: 5, play: false });
  assert.deepEqual(follow(4, 1, 8, true), { time: 5, play: true });
});

test("时间码百分秒进位不过界", () => {
  assert.equal(timecode(3.85), "0:03.85");
  assert.equal(timecode(59.999), "1:00.00");
});

test("空格和方向键让位于表单、管理弹窗、组合键及其他按钮的原生激活", () => {
  const key = { key: "ArrowLeft" };
  assert.equal(shortcut(key, false), -1);
  assert.equal(shortcut({ key: "ArrowRight" }, false), 1);
  assert.equal(shortcut({ key: " " }, false), "toggle");
  assert.equal(shortcut(key, true), null);
  assert.equal(shortcut({ ...key, altKey: true }, false), null);
  assert.equal(shortcut({ ...key, target: { isContentEditable: true } }, false), null);
  for (const tagName of ["INPUT", "SELECT", "TEXTAREA", "BUTTON"]) {
    assert.equal(shortcut({ key: " ", target: { tagName } }, false), null);
  }
  assert.equal(shortcut({ key: " ", repeat: true }, false), null);
});
