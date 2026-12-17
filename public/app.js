// Lightbox front end: picks a technique, sends the image to /api/enhance,
// and shows before/after with a draggable divider and a luminance histogram.
(() => {
  const MAX_BYTES = 4 * 1024 * 1024;
  const $ = (id) => document.getElementById(id);
  const els = {
    list: $("techniques"), apply: $("apply"), file: $("file"), sample: $("sample"),
    viewer: $("viewer"), before: $("before"), after: $("after"), chain: $("chain"),
    hist: $("histogram"), size: $("statSize"), contrast: $("statContrast"), time: $("statTime"),
    keep: $("keep"), reset: $("reset"), download: $("download"), status: $("status"),
  };

  const state = {
    techniques: [],
    selected: 0,
    original: null,     // { blob, name }
    input: null,        // blob currently fed to the API
    result: null,       // blob of the latest result
    steps: [],          // labels of kept steps
    pending: null,      // label of the unkept latest result
    busy: false,
  };

  // ---------- helpers ----------
  const setStatus = (msg, isError = false) => {
    els.status.textContent = msg;
    els.status.classList.toggle("is-error", isError);
  };

  const urls = new Map();
  const showBlob = (img, blob) => {
    if (urls.has(img)) URL.revokeObjectURL(urls.get(img));
    const url = URL.createObjectURL(blob);
    urls.set(img, url);
    img.src = url;
    return img.decode().catch(() => {});
  };

  function luminanceStats(img) {
    const w = 256, h = Math.max(1, Math.round((img.naturalHeight / img.naturalWidth) * 256)) || 256;
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    const px = ctx.getImageData(0, 0, w, h).data;
    const bins = new Float64Array(256);
    let sum = 0, sumSq = 0, n = 0;
    for (let i = 0; i < px.length; i += 4) {
      const y = Math.round(0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]);
      bins[y]++; sum += y; sumSq += y * y; n++;
    }
    const mean = sum / n;
    return { bins, sd: Math.sqrt(Math.max(0, sumSq / n - mean * mean)) };
  }

  function drawHistogram(before, after) {
    const c = els.hist, ctx = c.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const W = c.clientWidth * dpr, H = c.clientHeight * dpr;
    c.width = W; c.height = H;
    ctx.clearRect(0, 0, W, H);
    const series = [before, after].filter(Boolean);
    // Ignore the tallest bin so a black background doesn't flatten the rest.
    const peak = Math.max(1, ...series.map((s) => [...s.bins].sort((a, b) => b - a)[1] || 1));
    const draw = (s, fill, stroke) => {
      ctx.beginPath(); ctx.moveTo(0, H);
      for (let i = 0; i < 256; i++) ctx.lineTo((i / 255) * W, H - Math.min(1, s.bins[i] / peak) * (H - 4));
      ctx.lineTo(W, H); ctx.closePath();
      ctx.fillStyle = fill; ctx.fill();
      ctx.strokeStyle = stroke; ctx.lineWidth = dpr; ctx.stroke();
    };
    if (before) draw(before, "rgba(89,98,94,.35)", "#59625e");
    if (after) draw(after, "rgba(242,169,59,.18)", "#f2a93b");
  }

  function renderChain() {
    els.chain.innerHTML = "";
    if (!state.original) {
      els.chain.innerHTML = '<span class="chain-step">No image</span>';
      return;
    }
    const parts = [state.original.name, ...state.steps];
    if (state.pending) parts.push(state.pending);
    parts.forEach((label, i) => {
      if (i) {
        const a = document.createElement("span");
        a.className = "chain-arrow"; a.textContent = "→";
        els.chain.append(a);
      }
      const s = document.createElement("span");
      s.className = "chain-step" + (i === parts.length - 1 && state.pending ? " current" : "");
      s.textContent = label;
      els.chain.append(s);
    });
  }

  function syncButtons() {
    const hasImage = !!state.input;
    els.apply.disabled = !hasImage || state.busy;
    els.keep.disabled = !state.result || state.busy;
    els.download.disabled = !state.result;
    els.reset.disabled = !(state.steps.length || state.result) || state.busy;
  }

  async function refreshReadout() {
    const b = els.before.naturalWidth ? luminanceStats(els.before) : null;
    const a = state.result && els.after.naturalWidth ? luminanceStats(els.after) : null;
    drawHistogram(b, a);
    els.size.textContent = els.before.naturalWidth ? `${els.before.naturalWidth}×${els.before.naturalHeight}` : "–";
    els.contrast.textContent = b ? (a ? `${b.sd.toFixed(1)} → ${a.sd.toFixed(1)}` : b.sd.toFixed(1)) : "–";
  }

  // ---------- techniques ----------
  function renderTechniques() {
    els.list.innerHTML = "";
    state.techniques.forEach((t, i) => {
      const li = document.createElement("li");
      li.className = "technique";
      li.id = `t-${t.key}`;
      li.setAttribute("role", "option");
      li.tabIndex = i === state.selected ? 0 : -1;
      li.setAttribute("aria-selected", String(i === state.selected));
      li.innerHTML = `<span class="t-name"></span><span class="t-desc"></span>`;
      li.querySelector(".t-name").textContent = t.label;
      li.querySelector(".t-desc").textContent = t.description;
      li.addEventListener("click", () => select(i));
      li.addEventListener("dblclick", () => enhance());
      els.list.append(li);
    });
  }

  function select(i, focus = false) {
    state.selected = (i + state.techniques.length) % state.techniques.length;
    [...els.list.children].forEach((li, j) => {
      li.setAttribute("aria-selected", String(j === state.selected));
      li.tabIndex = j === state.selected ? 0 : -1;
    });
    const li = els.list.children[state.selected];
    if (focus) li.focus();
    li.scrollIntoView({ block: "nearest", inline: "nearest" });
  }

  els.list.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowRight") { e.preventDefault(); select(state.selected + 1, true); }
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") { e.preventDefault(); select(state.selected - 1, true); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); enhance(); }
  });

  // ---------- loading images ----------
  async function loadImage(blob, name) {
    if (!blob.type.startsWith("image/")) { setStatus("That file is not an image.", true); return; }
    if (blob.size > MAX_BYTES) { setStatus("Image is too large (4 MB max).", true); return; }
    state.original = { blob, name };
    state.input = blob;
    state.result = null;
    state.steps = [];
    state.pending = null;
    els.viewer.classList.remove("is-empty");
    els.viewer.classList.add("no-result");
    await showBlob(els.before, blob);
    els.after.removeAttribute("src");
    renderChain(); syncButtons(); refreshReadout();
    els.time.textContent = "–";
    setStatus("Pick a technique and press Apply.");
  }

  els.file.addEventListener("change", () => {
    const f = els.file.files[0];
    if (f) loadImage(f, f.name.length > 28 ? f.name.slice(0, 25) + "…" : f.name);
    els.file.value = "";
  });

  els.sample.addEventListener("click", async () => {
    const res = await fetch("/sample-phantom.png");
    loadImage(await res.blob(), "sample phantom");
  });

  ["dragenter", "dragover"].forEach((ev) => els.viewer.addEventListener(ev, (e) => {
    e.preventDefault(); els.viewer.classList.add("is-dragover");
  }));
  ["dragleave", "drop"].forEach((ev) => els.viewer.addEventListener(ev, (e) => {
    e.preventDefault(); els.viewer.classList.remove("is-dragover");
  }));
  els.viewer.addEventListener("drop", (e) => {
    const f = e.dataTransfer.files[0];
    if (f) loadImage(f, f.name);
  });

  // ---------- enhance ----------
  async function enhance() {
    if (!state.input || state.busy) return;
    const t = state.techniques[state.selected];
    state.busy = true; syncButtons();
    els.viewer.classList.add("is-busy");
    setStatus(`Applying ${t.label.toLowerCase()}…`);
    const started = performance.now();
    try {
      const body = new FormData();
      body.append("technique", t.key);
      body.append("image", state.input, "image.png");
      const res = await fetch("/api/enhance", { method: "POST", body });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || `Server returned ${res.status}`);
      }
      state.result = await res.blob();
      state.pending = t.label.split(" (")[0];
      await showBlob(els.after, state.result);
      els.viewer.classList.remove("no-result");
      els.time.textContent = `${Math.round(performance.now() - started)} ms`;
      renderChain(); refreshReadout();
      setStatus("Drag the divider to compare. Keep the result to chain another technique.");
    } catch (err) {
      setStatus(err.message || "Something went wrong.", true);
    } finally {
      state.busy = false; syncButtons();
      els.viewer.classList.remove("is-busy");
    }
  }
  els.apply.addEventListener("click", enhance);

  els.keep.addEventListener("click", async () => {
    if (!state.result) return;
    state.steps.push(state.pending);
    state.pending = null;
    state.input = state.result;
    state.result = null;
    await showBlob(els.before, state.input);
    els.viewer.classList.add("no-result");
    renderChain(); syncButtons(); refreshReadout();
    setStatus("Result kept. Apply another technique on top of it.");
  });

  els.reset.addEventListener("click", () => {
    if (state.original) loadImage(state.original.blob, state.original.name);
  });

  els.download.addEventListener("click", () => {
    if (!state.result) return;
    const a = document.createElement("a");
    a.href = urls.get(els.after);
    a.download = `lightbox-${[...state.steps, state.pending].join("-").toLowerCase().replace(/[^a-z0-9-]+/g, "-")}.png`;
    a.click();
  });

  // ---------- divider ----------
  let dragging = false;
  const setPos = (pct) => els.viewer.style.setProperty("--pos", `${Math.min(100, Math.max(0, pct))}%`);
  const posFromEvent = (e) => {
    const r = els.viewer.getBoundingClientRect();
    setPos(((e.clientX - r.left) / r.width) * 100);
  };
  els.viewer.addEventListener("pointerdown", (e) => {
    if (els.viewer.classList.contains("is-empty")) return;
    dragging = true; els.viewer.setPointerCapture(e.pointerId); posFromEvent(e);
  });
  els.viewer.addEventListener("pointermove", (e) => dragging && posFromEvent(e));
  els.viewer.addEventListener("pointerup", () => { dragging = false; });
  els.viewer.addEventListener("keydown", (e) => {
    const cur = parseFloat(getComputedStyle(els.viewer).getPropertyValue("--pos")) || 50;
    if (e.key === "ArrowLeft") { e.preventDefault(); setPos(cur - 5); }
    if (e.key === "ArrowRight") { e.preventDefault(); setPos(cur + 5); }
  });

  window.addEventListener("resize", () => refreshReadout());

  // ---------- start ----------
  fetch("/api/techniques")
    .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
    .then((list) => { state.techniques = list; renderTechniques(); syncButtons(); })
    .catch(() => setStatus("Could not reach the enhancement API.", true));
  drawHistogram(null, null);
})();
