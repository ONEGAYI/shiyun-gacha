const clamp = (t, max) => Math.min(max, Math.max(0, t));

export function frameTime(time, delta, { fps, duration, pts }) {
  // HTMLMediaElement 的秒数可能只保留到微秒，避免上一格的尾差吞掉下一步。
  const t = time + 0.000001;
  if (pts?.length) {
    // 实录帧间隔不等。找首个晚于当前时刻的显示时间，前一项才是当前帧。
    let lo = 0, hi = pts.length;
    while (lo < hi) {
      const mid = Math.floor((lo + hi) / 2);
      if (pts[mid] <= t) lo = mid + 1;
      else hi = mid;
    }
    const frame = time >= duration ? pts.length : lo - 1;
    return pts[clamp(frame + delta, pts.length - 1)];
  }
  const frame = Math.floor(t * fps);
  return clamp(frame + delta, Math.ceil(duration * fps - 1e-6) - 1) / fps;
}

// 镜头点位用分数秒，浏览器会向下取到微秒。只吸附帧边界上的舍入误差，保留帧内拖动。
export function seekTime(time, clip) {
  if (!clip.pts?.length) return time;
  const stamp = frameTime(time, 0, clip);
  return Math.abs(stamp - time) <= 0.000001 ? stamp : time;
}

export function anchorOffset(a, b) {
  const valid = clip => Number.isFinite(clip?.anchor) && clip.anchor >= 0 && clip.anchor < clip.duration;
  return valid(a) && valid(b) ? b.anchor - a.anchor : null;
}

// 只识别这四支已知构图的试样，不按用户自己填写的标题、版本或关键词裁画面。
export function starStudy(clip) {
  return !!clip && clip.primary === true && clip.managed === false && clip.anchor == null &&
    /^V17\.[1-4]-stars\.mp4$/.test(clip.filename) && clip.duration === 2 && clip.fps === 60 &&
    clip.width === 720 && clip.height === 1600;
}

export function sealTrack(clip) {
  const match = /^(V18(?:\.[12])?)-(morning|skyguest)\.mp4$/.exec(clip.filename);
  if (match) return { version: match[1], label: match[2] === "morning" ? "晨光版" : "云上来客" };
}

export function canMonitor(a, b) {
  if (!b || a.version !== b.version) return false;
  // 调光前后拍点相同、画面不同；文件名中的原版号必须也与片架分组一致。
  const left = sealTrack(a), right = sealTrack(b);
  if (left || right) {
    if (!left || !right || left.version !== a.version || right.version !== b.version ||
        !a.primary || !b.primary || a.managed !== false || b.managed !== false ||
        a.filename === b.filename) return false;
  } else if (a.version !== "V16.1") return false;
  // 版本名可以手改；还需确认两片的显示时间戳和触梁时刻完全一致。
  return a.audio === true && b.audio === true &&
    a.duration === b.duration && a.fps === b.fps && anchorOffset(a, b) === 0 &&
    a.pts?.length > 0 && a.pts.length === b.pts?.length && a.pts.every((t, i) => t === b.pts[i]);
}

export function monitorSeek(time, sideTime, rate, lastSync) {
  // 2× 时，解码 30 ms 就会落后 60 ms。避免一次追帧触发接连的 seek / waiting。
  if (Math.abs(time - sideTime) <= 0.045 * Math.max(1, rate) || time - lastSync < 0.5 * rate) return null;
  return time + 0.03 * rate;
}

export function follow(time, offset, duration, playing) {
  const t = time + offset;
  return { time: clamp(t, duration), play: playing && t >= 0 && t < duration };
}

export function timecode(t) {
  const cs = Math.round(t * 100);
  const two = n => String(n).padStart(2, "0");
  return Math.floor(cs / 6000) + ":" + two(Math.floor(cs / 100) % 60) + "." + two(cs % 100);
}

export function shortcut(event, dialogVisible) {
  const { key, target } = event;
  if (dialogVisible || event.defaultPrevented || event.isComposing ||
      event.altKey || event.metaKey || event.ctrlKey || event.shiftKey ||
      target?.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target?.tagName)) return null;
  if (key === "ArrowLeft") return -1;
  if (key === "ArrowRight") return 1;
  if (key === " " && !event.repeat && target?.tagName !== "BUTTON" && !target?.closest?.("a, [role=button]")) {
    return "toggle";
  }
  return null;
}

const paths = {
  play: "M6.5 4.5 19 12 6.5 19.5Z",
  pause: "M6.5 5h3v14h-3zM14.5 5h3v14h-3z",
  previous: "M5 5v14M18.5 5 8 12l10.5 7Z",
  next: "M19 5v14M5.5 5 16 12 5.5 19Z",
  volume: "M3 9v6h4l5 4V5L7 9ZM15.5 9a4.5 4.5 0 0 1 0 6M18 6a8 8 0 0 1 0 12",
  mute: "M3 9v6h4l5 4V5L7 9ZM16 10l5 5m0-5-5 5",
  expand: "M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
  collapse: "M9 4v5H4m16 0h-5V4m0 16v-5h5M4 15h5v5",
};

function icon(name) {
  const fill = name === "play" || name === "pause" ? "currentColor" : "none";
  return `<svg viewBox="0 0 24 24" aria-hidden="true" fill="${fill}" stroke="currentColor"
    stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[name]}"/></svg>`;
}

function label(button, name, text) {
  button.innerHTML = icon(name);
  button.title = text;
  button.setAttribute("aria-label", text);
}

export function monitorLabel(clip) {
  // 手机下栏会截断同名主片，全屏则只有这两个标签。
  return sealTrack(clip)?.label || clip.title.match(/^第一筷，给你 · (云上来客|晨光版|原声版)$/)?.[1] || edition(clip);
}

function screen(clip, slot, monitor) {
  const pane = document.createElement("div");
  pane.className = "pj-pane";
  pane.innerHTML = `<img class="pj-light" alt=""><video playsinline preload="metadata"></video>
    <img class="pj-cover" alt="">`;
  const video = pane.querySelector("video");
  video.muted = slot === "B";
  video.src = clip.url;
  video.setAttribute("aria-label", edition(clip) + " " + clip.title);
  const id = document.createElement(monitor ? "button" : "span");
  id.className = "pj-id";
  if (monitor) {
    id.type = "button";
    label(id, "volume", "监听 " + slot + "：" + clip.title);
    id.append(slot + " " + monitorLabel(clip));
  } else {
    id.append(slot + "　" + edition(clip));
  }
  pane.append(id);
  for (const img of pane.querySelectorAll("img")) {
    img.onerror = () => img.hidden = true;
    img.src = clip.posterUrl;
  }
  return pane;
}

export function edition(clip) {
  return clip.series ? clip.series + " " + clip.version : clip.version;
}

export function createPlayer(root, { onFrame, onError }) {
  root.classList.add("projector");
  const prefs = { rate: 1, volume: 1, muted: false, detail: true };
  let current;

  function keydown(event) {
    if (!current || root.closest("[hidden]") || ![" ", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
    const dialogs = document.querySelectorAll('dialog[open], [role="dialog"], [aria-modal="true"]');
    const blocked = Array.from(dialogs).some(el => el.getClientRects().length > 0);
    const command = shortcut(event, blocked);
    if (command === null) return;
    event.preventDefault();
    if (command === "toggle") current.toggle();
    else current.step(command);
  }

  document.addEventListener("keydown", keydown);
  return {
    load(a, b = null) {
      current?.dispose();
      current = a ? mount(root, a, b, prefs, onFrame, onError) : null;
    },
    seek: t => current?.seek(t),
    toggle: () => current?.toggle(),
    pause: () => current?.pause(),
    step: delta => current?.step(delta),
    destroy() {
      document.removeEventListener("keydown", keydown);
      current?.dispose();
      current = null;
    },
  };
}

export function setupSound(videos, buttons, mute, gain, prefs) {
  let active = 0;
  function volume() {
    const silent = prefs.muted || prefs.volume === 0;
    videos[active].volume = prefs.volume;
    videos[active].muted = silent;
    gain.value = silent ? 0 : prefs.volume;
    label(mute, silent ? "mute" : "volume", silent ? "开启声音" : "静音");
    buttons.forEach((button, i) => {
      button.setAttribute("aria-pressed", String(i === active));
      button.querySelector("path").setAttribute("d", i === active && !silent ? paths.volume : paths.mute);
    });
  }
  function select(index) {
    if (active === index) return;
    videos[active].muted = true;
    active = index;
    volume();
  }
  buttons.forEach((button, i) => {
    button.onclick = event => {
      event.stopPropagation();
      select(i);
    };
  });
  volume();
  mute.onclick = () => {
    prefs.muted = !videos[active].muted;
    if (!prefs.volume) prefs.volume = 1;
    volume();
  };
  gain.oninput = () => {
    prefs.volume = gain.valueAsNumber;
    prefs.muted = false;
    volume();
  };
  return () => {
    select(0);
    if (buttons[1]) buttons[1].disabled = true;
  };
}

function mount(root, a, b, prefs, onFrame, onError) {
  const exact = !!a.pts?.length;
  // 样片名、版本和路径均通过 DOM 属性传入，不拼入模板。
  root.innerHTML = `
    <div class="pj-stage">
      <button type="button" class="pj-start"></button>
      <div class="pj-sync" role="group" aria-label="同步方式">
        <button type="button" class="pj-common" aria-pressed="true" title="两片从片头同步">共始</button>
        <button type="button" class="pj-align" aria-pressed="false" title="跳到各自的触梁时刻并对齐">触梁对齐</button>
      </div>
    </div>
    <div class="pj-bar">
      <div class="pj-track">
        <input type="range" class="pj-time" min="0" step="any" value="0" aria-label="播放进度">
      </div>
      <button type="button" class="pj-play"></button>
      <button type="button" class="pj-prev"></button>
      <button type="button" class="pj-next"></button>
      <div class="pj-counter"><span></span> / ${timecode(a.duration)}
        ${exact ? "" : '<small class="pj-estimate">每步约一帧</small>'}
      </div>
      <div class="pj-sound">
        <button type="button" class="pj-mute"></button>
        <input type="range" class="pj-gain" min="0" max="1" step="0.01" aria-label="音量">
      </div>
      <select class="pj-rate" aria-label="播放速度" title="播放速度">
        ${[0.25, 0.5, 0.75, 1, 1.25, 1.5, 2].map(n => `<option value="${n}">${n}×</option>`).join("")}
      </select>
      <button type="button" class="pj-full"></button>
    </div>`;
  const get = name => root.querySelector(".pj-" + name);
  const stage = get("stage"), start = get("start"), sync = get("sync");
  const play = get("play"), mute = get("mute"), gain = get("gain");
  const rate = get("rate"), full = get("full"), timeline = get("time");
  const counter = get("counter").firstElementChild;
  stage.classList.toggle("pj-pair", !!b);
  const monitor = canMonitor(a, b);
  stage.prepend(screen(a, "A", monitor));
  if (b) stage.append(screen(b, "B", monitor));
  const videos = [...stage.querySelectorAll("video")];
  const [main, side] = videos;
  const fallback = setupSound(videos, stage.querySelectorAll("button.pj-id"), mute, gain, prefs);
  const offset = anchorOffset(a, b);
  let aligned = false, time = 0, running = false, disposed = false;
  let lastSync = -Infinity;
  let raf, scrubbing = false, resume = false, sideFailed = false;

  function render(t) {
    time = clamp(t, a.duration);
    counter.textContent = timecode(time);
    timeline.value = time;
    timeline.style.setProperty("--played", 100 * time / a.duration + "%");
    timeline.setAttribute("aria-valuetext", timecode(time));
    onFrame(time);
  }

  // A 是唯一时钟。播放中容忍解码器的小幅相位差，暂停/单步则精确定位。
  function syncSide(moving) {
    if (!side || sideFailed) return;
    const target = follow(time, aligned ? offset : 0, side.duration || b.duration, moving);
    if (!target.play && !side.paused) side.pause();
    if (!moving) {
      lastSync = -Infinity;
      target.time = seekTime(target.time, b);
    }
    if (monitor && target.play) {
      const next = monitorSeek(target.time, side.currentTime, prefs.rate, lastSync);
      if (next !== null && next < b.duration && !side.seeking) {
        side.currentTime = next;
        lastSync = target.time;
      }
    } else if (Math.abs(side.currentTime - target.time) > (target.play ? 0.045 : 0.00001) &&
               (!moving || !side.seeking)) {
      side.currentTime = target.time;
    }
    if (target.play && side.paused) playVideo(side);
  }

  function tick() {
    if (!running || disposed) return;
    render(main.currentTime);
    syncSide(true);
    raf = requestAnimationFrame(tick);
  }

  function expose() {
    start.hidden = true;
    for (const img of stage.querySelectorAll(".pj-cover")) img.hidden = true;
  }

  function pause() {
    running = false;
    cancelAnimationFrame(raf);
    main.pause();
    label(play, "play", "播放（空格）");
    syncSide(false);
  }

  function failed(video) {
    if (disposed) return;
    if (video === side) {
      if (sideFailed) return;
      sideFailed = true;
      fallback();
      side.pause();
      onError("B 片无法播放，请换一部对照片。");
    } else {
      pause();
      onError("样片无法播放，请检查文件是否可用或更换浏览器。");
    }
  }

  function playVideo(video) {
    video.play().catch(error => {
      if (error.name !== "AbortError" && !video.error) failed(video);
    });
  }

  function seek(t) {
    if (!Number.isFinite(t)) return;
    expose();
    render(seekTime(t, a));
    main.currentTime = time;
    syncSide(false);
  }

  function toggle() {
    if (running) {
      render(main.currentTime);
      pause();
      return;
    }
    expose();
    if (main.ended || time >= a.duration) seek(0);
    running = true;
    label(play, "pause", "暂停（空格）");
    playVideo(main);
  }

  function step(delta) {
    pause();
    seek(frameTime(time, delta, a));
  }

  main.onplaying = () => {
    cancelAnimationFrame(raf);
    tick();
  };
  main.onwaiting = () => {
    cancelAnimationFrame(raf);
    side?.pause();
  };
  main.onpause = () => {
    if (!disposed && running && main.paused) {
      render(main.currentTime);
      pause();
    }
  };
  main.onended = () => {
    if (disposed || !main.ended) return;
    render(a.duration);
    pause();
  };
  for (const video of videos) {
    video.onerror = () => failed(video);
    video.defaultPlaybackRate = video.playbackRate = prefs.rate;
  }

  label(start, "play", "从头播放");
  label(play, "play", "播放（空格）");
  label(get("prev"), "previous", exact ? "上一帧（←）" : "后退约一帧（←）");
  label(get("next"), "next", exact ? "下一帧（→）" : "前进约一帧（→）");
  stage.onclick = event => {
    if (!sync.contains(event.target)) toggle();
  };
  play.onclick = toggle;
  get("prev").onclick = () => step(-1);
  get("next").onclick = () => step(1);
  const common = get("common"), alternate = get("align");
  function choose(second) {
    common.setAttribute("aria-pressed", String(!second));
    alternate.setAttribute("aria-pressed", String(second));
  }
  if (starStudy(a) && starStudy(b)) {
    sync.setAttribute("aria-label", "对比取景");
    common.textContent = common.title = "全画面";
    alternate.textContent = alternate.title = "星字特写";
    function focus(detail) {
      // 只换同一播放器的取景，不重建视频、不重新定位，连播中也可放大。
      prefs.detail = detail;
      choose(detail);
      stage.classList.toggle("pj-detail", detail);
    }
    common.onclick = () => focus(false);
    alternate.onclick = () => focus(true);
    focus(prefs.detail);
  } else {
    sync.hidden = offset === null;
    function align(useAnchor) {
      aligned = useAnchor;
      choose(aligned);
      seek(aligned ? a.anchor : 0);
    }
    common.onclick = () => align(false);
    alternate.onclick = () => align(true);
  }

  timeline.max = a.duration;
  for (const { t } of a.chapters) {
    if (t <= 0 || t >= a.duration) continue;
    const dot = document.createElement("i");
    dot.style.left = 100 * t / a.duration + "%";
    get("track").append(dot);
  }
  timeline.oninput = () => {
    if (!scrubbing) {
      scrubbing = true;
      resume = running;
      pause();
    }
    seek(timeline.valueAsNumber);
  };
  timeline.onchange = timeline.onpointercancel = () => {
    if (scrubbing && resume && time < a.duration) toggle();
    scrubbing = false;
  };

  rate.value = prefs.rate;
  rate.onchange = () => {
    prefs.rate = Number(rate.value);
    for (const video of videos) video.playbackRate = prefs.rate;
  };

  function fullscreen() {
    const active = document.fullscreenElement === root;
    label(full, active ? "collapse" : "expand", active ? "退出全屏" : "全屏");
  }
  fullscreen();
  document.addEventListener("fullscreenchange", fullscreen);
  full.onclick = async () => {
    try {
      if (document.fullscreenElement === root) await document.exitFullscreen();
      else if (root.requestFullscreen) await root.requestFullscreen();
      else if (!side && main.webkitEnterFullscreen) main.webkitEnterFullscreen();
      else onError("当前浏览器不支持全屏。");
    } catch {
      if (!disposed) onError("未能切换全屏，请检查浏览器权限。");
    }
  };

  render(0);
  return {
    seek, step, toggle, pause,
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      document.removeEventListener("fullscreenchange", fullscreen);
      for (const video of videos) {
        video.pause();
        video.removeAttribute("src");
        video.load();
      }
      root.replaceChildren();
    },
  };
}
