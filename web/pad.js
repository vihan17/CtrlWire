(() => {
  "use strict";

  const surface = document.getElementById("surface");
  const statusEl = document.getElementById("status");
  const editToggle = document.getElementById("edit-toggle");
  const editor = document.getElementById("editor");
  const sizeLabel = document.getElementById("size-label");

  const LAYOUT_KEY = "pocketpad.layout.v1";
  let editing = false;
  let uiScale = 1;
  const offsets = {
    face: [0, 0],
    dpad: [0, 0],
    shoulderLeft: [0, 0],
    shoulderRight: [0, 0],
    center: [0, 0],
  };
  const buttonOffsets = {};
  const stickLayout = {
    left: { x: 0, y: 0, scale: 1 },
    right: { x: 0, y: 0, scale: 1 },
  };
  const dragTargets = {
    face: document.querySelector(".face"),
    dpad: document.querySelector(".dpad"),
    shoulderLeft: document.querySelector(".shoulder.left"),
    shoulderRight: document.querySelector(".shoulder.right"),
    center: document.querySelector(".shoulder.center"),
  };

  const state = {
    lx: 0,
    ly: 0,
    rx: 0,
    ry: 0,
    lt: 0,
    rt: 0,
    buttons: new Set(),
  };

  let ws = null;
  let connected = false;
  let mode = "unknown";
  let retryDelay = 500;
  let pingTimer = null;

  function setStatus(text, cls) {
    statusEl.textContent = text;
    statusEl.className = "status" + (cls ? " " + cls : "");
  }

  function connect() {
    const proto = location.protocol === "https:" ? "wss://" : "ws://";
    ws = new WebSocket(proto + location.host + "/ws");

    ws.addEventListener("open", () => {
      connected = true;
      retryDelay = 500;
      startPing();
    });

    ws.addEventListener("message", (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      if (msg.t === "hello") {
        mode = msg.mode === "live" ? "live" : "dry";
        setStatus(
          mode === "live" ? "controller live" : "dry run — driver missing",
          mode
        );
      } else if (msg.t === "pong" && typeof msg.ts === "number") {
        const ms = Math.max(1, Math.round(performance.now() - msg.ts));
        setStatus(
          (mode === "live" ? "live" : "dry run") + " · " + ms + " ms",
          mode === "live" ? "live" : "dry"
        );
      }
    });

    ws.addEventListener("close", () => {
      connected = false;
      stopPing();
      setStatus("reconnecting…", "off");
      setTimeout(connect, retryDelay);
      retryDelay = Math.min(Math.round(retryDelay * 1.6), 4000);
    });

    ws.addEventListener("error", () => {
      try {
        ws.close();
      } catch {}
    });
  }

  function startPing() {
    stopPing();
    pingTimer = setInterval(() => {
      if (!connected || ws.readyState !== WebSocket.OPEN) return;
      try {
        ws.send(JSON.stringify({ t: "ping", ts: performance.now() }));
      } catch {}
    }, 2000);
  }

  function stopPing() {
    if (pingTimer) clearInterval(pingTimer);
    pingTimer = null;
  }

  function round(n) {
    return Math.round(n * 1000) / 1000;
  }

  setInterval(() => {
    if (!connected || editing || ws.readyState !== WebSocket.OPEN) return;
    try {
      ws.send(
        JSON.stringify({
          t: "state",
          lx: round(state.lx),
          ly: round(state.ly),
          rx: round(state.rx),
          ry: round(state.ry),
          lt: state.lt,
          rt: state.rt,
          buttons: Array.from(state.buttons),
        })
      );
    } catch {}
  }, 16);

  class Stick {
    constructor(zone, side) {
      this.zone = zone;
      this.side = side;
      this.base = zone.querySelector(".stick");
      this.nub = zone.querySelector(".nub");
      this.pointer = null;
      this.ox = 0;
      this.oy = 0;
      this.radius = 60;

      zone.addEventListener("pointerdown", (event) => this.down(event));
      window.addEventListener("pointermove", (event) => this.move(event), {
        passive: false,
      });
      window.addEventListener("pointerup", (event) => this.up(event));
      window.addEventListener("pointercancel", (event) => this.up(event));
    }

    down(event) {
      if (editing) return;
      if (this.pointer !== null) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      event.preventDefault();

      this.pointer = event.pointerId;
      const rect = this.zone.getBoundingClientRect();
      this.radius = Math.max(16, this.base.offsetWidth / 2);
      this.ox = event.clientX;
      this.oy = event.clientY;

      this.base.style.left = event.clientX - rect.left + "px";
      this.base.style.top = event.clientY - rect.top + "px";
      this.base.classList.add("active");
      this.nub.style.transform = "translate(-50%, -50%)";
      this.set(0, 0);
    }

    move(event) {
      if (event.pointerId !== this.pointer) return;
      event.preventDefault();

      let dx = event.clientX - this.ox;
      let dy = event.clientY - this.oy;
      const distance = Math.hypot(dx, dy);
      if (distance > this.radius) {
        dx *= this.radius / distance;
        dy *= this.radius / distance;
      }

      this.nub.style.transform =
        "translate(calc(-50% + " +
        dx.toFixed(1) +
        "px), calc(-50% + " +
        dy.toFixed(1) +
        "px))";
      this.set(dx / this.radius, -dy / this.radius);
    }

    up(event) {
      if (event.pointerId !== this.pointer) return;
      this.pointer = null;
      this.set(0, 0);
      this.nub.style.transform = "translate(-50%, -50%)";
      this.base.classList.remove("active");
      this.base.style.left = "";
      this.base.style.top = "";
    }

    cancel() {
      if (this.pointer === null) return;
      this.pointer = null;
      this.set(0, 0);
      this.nub.style.transform = "translate(-50%, -50%)";
      this.base.classList.remove("active");
      this.base.style.left = "";
      this.base.style.top = "";
    }

    set(x, y) {
      if (this.side === "left") {
        state.lx = x;
        state.ly = y;
      } else {
        state.rx = x;
        state.ry = y;
      }
    }
  }

  const stickInputs = [
    new Stick(document.getElementById("zone-left"), "left"),
    new Stick(document.getElementById("zone-right"), "right"),
  ];

  const held = new Map();

  function press(el) {
    const key = el.dataset.btn;
    el.classList.add("is-active");
    if (key === "lt") state.lt = 1;
    else if (key === "rt") state.rt = 1;
    else state.buttons.add(key);
    if (navigator.vibrate) navigator.vibrate(8);
  }

  function release(el) {
    const key = el.dataset.btn;
    el.classList.remove("is-active");
    if (key === "lt") state.lt = 0;
    else if (key === "rt") state.rt = 0;
    else state.buttons.delete(key);
  }

  document.querySelectorAll("[data-btn]").forEach((el) => {
    el.addEventListener("pointerdown", (event) => {
      if (editing) return;
      event.preventDefault();
      el.setPointerCapture?.(event.pointerId);
      held.set(event.pointerId, el);
      press(el);
    });

    const end = (event) => {
      const current = held.get(event.pointerId);
      if (!current) return;
      held.delete(event.pointerId);
      release(current);
    };

    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", end);
    el.addEventListener("lostpointercapture", end);
    el.addEventListener("contextmenu", (event) => event.preventDefault());
  });

  const fullscreenBtn = document.getElementById("fs");

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }

  fullscreenBtn.addEventListener("pointerdown", (event) =>
    event.stopPropagation()
  );
  fullscreenBtn.addEventListener("click", (event) => {
    event.preventDefault();
    if (editing) return;
    toggleFullscreen();
  });

  let wakeRequested = false;

  async function keepAwake() {
    if (wakeRequested) return;
    wakeRequested = true;
    try {
      if (navigator.wakeLock) await navigator.wakeLock.request("screen");
    } catch {}
  }

  surface.addEventListener(
    "pointerdown",
    () => {
      keepAwake();
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {});
      }
    },
    { once: true }
  );

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      wakeRequested = false;
      keepAwake();
    }
  });

  window.addEventListener("contextmenu", (event) => event.preventDefault());
  window.addEventListener("beforeunload", () => {
    connected = false;
    try {
      ws.close();
    } catch {}
  });

  function applyScale() {
    document.documentElement.style.setProperty("--ui-scale", String(uiScale));
    sizeLabel.textContent = Math.round(uiScale * 100) + "%";
  }

  function applyOffsets() {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    for (const [key, el] of Object.entries(dragTargets)) {
      const pair = offsets[key] || [0, 0];
      el.style.setProperty("--tx", ((pair[0] / 100) * vw).toFixed(1) + "px");
      el.style.setProperty("--ty", ((pair[1] / 100) * vh).toFixed(1) + "px");
    }
    for (const el of document.querySelectorAll("[data-btn]")) {
      const pair = buttonOffsets[el.dataset.btn] || [0, 0];
      el.style.setProperty("--bx", ((pair[0] / 100) * vw).toFixed(1) + "px");
      el.style.setProperty("--by", ((pair[1] / 100) * vh).toFixed(1) + "px");
    }
    for (const side of ["left", "right"]) {
      const zone = document.getElementById("zone-" + side);
      const base = zone.querySelector(".stick");
      const rect = zone.getBoundingClientRect();
      const layout = stickLayout[side];
      base.style.setProperty(
        "--sx",
        ((layout.x / 100) * rect.width).toFixed(1) + "px"
      );
      base.style.setProperty(
        "--sy",
        ((layout.y / 100) * rect.height).toFixed(1) + "px"
      );
      base.style.setProperty("--stick-scale", String(layout.scale));
    }
  }

  function saveLayout() {
    try {
      localStorage.setItem(
        LAYOUT_KEY,
        JSON.stringify({
          v: 2,
          scale: uiScale,
          offsets,
          buttons: buttonOffsets,
          sticks: stickLayout,
        })
      );
    } catch {}
  }

  function loadLayout() {
    try {
      const raw = localStorage.getItem(LAYOUT_KEY);
      if (raw) {
        const data = JSON.parse(raw);
        if (typeof data.scale === "number") {
          uiScale = Math.min(1.3, Math.max(0.8, data.scale));
        }
        if (data.offsets && typeof data.offsets === "object") {
          for (const key of Object.keys(offsets)) {
            const pair = data.offsets[key];
            if (
              Array.isArray(pair) &&
              pair.length === 2 &&
              pair.every((n) => Number.isFinite(n))
            ) {
              offsets[key] = pair;
            }
          }
        }
        if (data.buttons && typeof data.buttons === "object") {
          for (const [key, pair] of Object.entries(data.buttons)) {
            if (
              Array.isArray(pair) &&
              pair.length === 2 &&
              pair.every((n) => Number.isFinite(n))
            ) {
              buttonOffsets[key] = pair;
            }
          }
        }
        if (data.sticks && typeof data.sticks === "object") {
          for (const side of ["left", "right"]) {
            const saved = data.sticks[side];
            if (!saved) continue;
            if (Number.isFinite(saved.x)) stickLayout[side].x = saved.x;
            if (Number.isFinite(saved.y)) stickLayout[side].y = saved.y;
            if (Number.isFinite(saved.scale)) {
              stickLayout[side].scale = Math.min(
                1.5,
                Math.max(0.6, saved.scale)
              );
            }
          }
        }
      }
    } catch {}
    applyScale();
    applyOffsets();
  }

  function clearInputs() {
    stickInputs.forEach((stick) => stick.cancel());
    state.lx = 0;
    state.ly = 0;
    state.rx = 0;
    state.ry = 0;
    state.lt = 0;
    state.rt = 0;
    state.buttons.clear();
    held.forEach((el) => el.classList.remove("is-active"));
    held.clear();
    document
      .querySelectorAll(".btn.is-active")
      .forEach((el) => el.classList.remove("is-active"));
    if (connected && ws.readyState === WebSocket.OPEN) {
      try {
        ws.send(
          JSON.stringify({
            t: "state",
            lx: 0,
            ly: 0,
            rx: 0,
            ry: 0,
            lt: 0,
            rt: 0,
            buttons: [],
          })
        );
      } catch {}
    }
  }

  function bindDrag(key, el) {
    el.addEventListener("pointerdown", (event) => {
      if (!editing) return;
      if (event.target.closest("#edit-toggle, #editor")) return;
      event.preventDefault();
      event.stopPropagation();
      el.setPointerCapture?.(event.pointerId);

      const rect = el.getBoundingClientRect();
      const startX = event.clientX;
      const startY = event.clientY;
      let dx = 0;
      let dy = 0;

      const move = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        ev.preventDefault();

        const margin = 8;
        dx = Math.max(
          margin - rect.left,
          Math.min(
            window.innerWidth - margin - rect.right,
            ev.clientX - startX
          )
        );
        dy = Math.max(
          margin - rect.top,
          Math.min(
            window.innerHeight - margin - rect.bottom,
            ev.clientY - startY
          )
        );

        const baseX = (offsets[key][0] / 100) * window.innerWidth;
        const baseY = (offsets[key][1] / 100) * window.innerHeight;
        el.style.setProperty("--tx", (baseX + dx).toFixed(1) + "px");
        el.style.setProperty("--ty", (baseY + dy).toFixed(1) + "px");
      };

      const end = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerup", end);
        el.removeEventListener("pointercancel", end);
        offsets[key][0] += (dx / window.innerWidth) * 100;
        offsets[key][1] += (dy / window.innerHeight) * 100;
        saveLayout();
        applyOffsets();
      };

      el.addEventListener("pointermove", move);
      el.addEventListener("pointerup", end);
      el.addEventListener("pointercancel", end);
    });
  }

  for (const [key, el] of Object.entries(dragTargets)) {
    bindDrag(key, el);
  }

  function bindButtonDrag(el) {
    el.addEventListener("pointerdown", (event) => {
      if (!editing) return;
      event.preventDefault();
      event.stopPropagation();
      el.setPointerCapture?.(event.pointerId);

      const key = el.dataset.btn;
      const rect = el.getBoundingClientRect();
      const startX = event.clientX;
      const startY = event.clientY;
      const pair = buttonOffsets[key] || [0, 0];
      const baseLeft = (pair[0] / 100) * window.innerWidth;
      const baseTop = (pair[1] / 100) * window.innerHeight;
      let left = baseLeft;
      let top = baseTop;

      const move = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        ev.preventDefault();

        const margin = 8;
        const dx = Math.max(
          margin - rect.left,
          Math.min(
            window.innerWidth - margin - rect.right,
            ev.clientX - startX
          )
        );
        const dy = Math.max(
          margin - rect.top,
          Math.min(
            window.innerHeight - margin - rect.bottom,
            ev.clientY - startY
          )
        );

        left = baseLeft + dx;
        top = baseTop + dy;
        el.style.setProperty("--bx", left.toFixed(1) + "px");
        el.style.setProperty("--by", top.toFixed(1) + "px");
      };

      const end = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerup", end);
        el.removeEventListener("pointercancel", end);
        buttonOffsets[key] = [
          (left / window.innerWidth) * 100,
          (top / window.innerHeight) * 100,
        ];
        saveLayout();
        applyOffsets();
      };

      el.addEventListener("pointermove", move);
      el.addEventListener("pointerup", end);
      el.addEventListener("pointercancel", end);
    });
  }

  document.querySelectorAll("[data-btn]").forEach(bindButtonDrag);

  function bindStickDrag(side) {
    const zone = document.getElementById("zone-" + side);
    const base = zone.querySelector(".stick");
    const grip = base.querySelector(".stick-grip");
    const layout = stickLayout[side];

    base.addEventListener("pointerdown", (event) => {
      if (!editing) return;
      if (event.target.closest(".stick-grip")) return;
      event.preventDefault();
      event.stopPropagation();
      base.setPointerCapture?.(event.pointerId);

      const zoneRect = zone.getBoundingClientRect();
      const rect = base.getBoundingClientRect();
      const startX = event.clientX;
      const startY = event.clientY;
      const startSx = (layout.x / 100) * zoneRect.width;
      const startSy = (layout.y / 100) * zoneRect.height;
      let sx = startSx;
      let sy = startSy;

      const move = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        ev.preventDefault();

        const margin = 6;
        const minDx = zoneRect.left + margin - rect.left;
        const maxDx = zoneRect.right - margin - rect.right;
        const minDy = zoneRect.top + margin - rect.top;
        const maxDy = zoneRect.bottom - margin - rect.bottom;
        const dx =
          minDx > maxDx
            ? (minDx + maxDx) / 2
            : Math.max(minDx, Math.min(maxDx, ev.clientX - startX));
        const dy =
          minDy > maxDy
            ? (minDy + maxDy) / 2
            : Math.max(minDy, Math.min(maxDy, ev.clientY - startY));

        sx = startSx + dx;
        sy = startSy + dy;
        base.style.setProperty("--sx", sx.toFixed(1) + "px");
        base.style.setProperty("--sy", sy.toFixed(1) + "px");
      };

      const end = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        base.removeEventListener("pointermove", move);
        base.removeEventListener("pointerup", end);
        base.removeEventListener("pointercancel", end);
        layout.x = (sx / zoneRect.width) * 100;
        layout.y = (sy / zoneRect.height) * 100;
        saveLayout();
        applyOffsets();
      };

      base.addEventListener("pointermove", move);
      base.addEventListener("pointerup", end);
      base.addEventListener("pointercancel", end);
    });

    grip.addEventListener("pointerdown", (event) => {
      if (!editing) return;
      event.preventDefault();
      event.stopPropagation();
      grip.setPointerCapture?.(event.pointerId);

      const rect = base.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const startDist = Math.max(
        1,
        Math.hypot(event.clientX - cx, event.clientY - cy)
      );
      const startScale = layout.scale;
      let scale = startScale;

      const move = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        ev.preventDefault();
        const dist = Math.hypot(ev.clientX - cx, ev.clientY - cy);
        scale = Math.min(1.5, Math.max(0.6, startScale * (dist / startDist)));
        base.style.setProperty("--stick-scale", scale.toFixed(2));
      };

      const end = (ev) => {
        if (ev.pointerId !== event.pointerId) return;
        grip.removeEventListener("pointermove", move);
        grip.removeEventListener("pointerup", end);
        grip.removeEventListener("pointercancel", end);
        layout.scale = Math.round(scale * 100) / 100;
        saveLayout();
        applyOffsets();
      };

      grip.addEventListener("pointermove", move);
      grip.addEventListener("pointerup", end);
      grip.addEventListener("pointercancel", end);
    });
  }

  bindStickDrag("left");
  bindStickDrag("right");

  function setEditing(next) {
    editing = next;
    document.body.classList.toggle("editing", editing);
    editor.hidden = !editing;
    editToggle.classList.toggle("is-active", editing);
    editToggle.setAttribute("aria-pressed", String(editing));
    if (editing) {
      clearInputs();
    } else {
      saveLayout();
    }
  }

  editToggle.addEventListener("click", (event) => {
    event.preventDefault();
    setEditing(!editing);
  });

  document
    .getElementById("layout-done")
    .addEventListener("click", () => setEditing(false));

  document.getElementById("layout-reset").addEventListener("click", () => {
    uiScale = 1;
    for (const key of Object.keys(offsets)) offsets[key] = [0, 0];
    for (const key of Object.keys(buttonOffsets)) delete buttonOffsets[key];
    for (const side of ["left", "right"]) {
      stickLayout[side].x = 0;
      stickLayout[side].y = 0;
      stickLayout[side].scale = 1;
    }
    applyScale();
    applyOffsets();
    saveLayout();
  });

  function changeScale(delta) {
    uiScale =
      Math.round(Math.min(1.3, Math.max(0.8, uiScale + delta)) * 100) / 100;
    applyScale();
    applyOffsets();
    saveLayout();
  }

  document
    .getElementById("size-down")
    .addEventListener("click", () => changeScale(-0.05));

  document
    .getElementById("size-up")
    .addEventListener("click", () => changeScale(0.05));

  window.addEventListener("resize", applyOffsets);
  window.addEventListener("orientationchange", () =>
    setTimeout(applyOffsets, 150)
  );

  loadLayout();

  setStatus("connecting…", "off");
  connect();
})();
