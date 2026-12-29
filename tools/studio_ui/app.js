(() => {
  const SCENE_W = 426;
  const SCENE_H = 174;

  const state = {
    games: [],
    themes: {},
    pack: null,
    dirty: false,
    activeSceneId: null,
    activeLayerIdx: 0,
    layerHidden: {},
    selectedTile: 5,
    tool: "brush",
    zoom: 2,
    showGrid: true,
    showHotspots: true,
    showCollision: false,
    selectedHotspotIdx: -1,
    activeDialogueId: null,
    imgCache: {},
    undoStack: [],
    isPainting: false,
    paintButton: 0,
    dragHotspotStart: null,
    hoverPx: { x: 0, y: 0 },
  };

  const $ = (id) => document.getElementById(id);
  const canvas = $("sceneCanvas");
  const ctx = canvas.getContext("2d");

  function toast(msg, isError = false) {
    const el = $("toast");
    el.textContent = msg;
    el.className = "toast" + (isError ? " error" : "");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 3200);
  }

  function markDirty(val = true) {
    state.dirty = val;
    $("dirtyBadge").classList.toggle("hidden", !val);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, opts);
    const data = await res.json();
    if (!res.ok || data.error) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return data;
  }

  function loadImage(filename) {
    if (!filename || !state.pack) return null;
    const key = `${state.pack.id}/${filename}`;
    if (state.imgCache[key]) return state.imgCache[key];
    const img = new Image();
    img.src = `/api/vimg/${encodeURIComponent(state.pack.id)}/${encodeURIComponent(filename)}?t=${Date.now()}`;
    img.onload = () => {
      renderCanvas();
      renderTilePalette();
    };
    state.imgCache[key] = img;
    return img;
  }

  function getActiveScene() {
    if (!state.pack || !state.activeSceneId) return null;
    return state.pack.scenes[state.activeSceneId]?.data || null;
  }

  function getActiveLayer() {
    const sc = getActiveScene();
    if (!sc || !sc.tileLayers || !sc.tileLayers.length) return null;
    if (state.activeLayerIdx >= sc.tileLayers.length) state.activeLayerIdx = 0;
    return sc.tileLayers[state.activeLayerIdx];
  }

  function getTileset(tsId) {
    if (!state.pack?.tilesets?.tilesets) return null;
    return state.pack.tilesets.tilesets.find((t) => t.id === tsId) || state.pack.tilesets.tilesets[0] || null;
  }

  function ensureLayerRows(layer, ts) {
    const tw = ts?.tileW || 16;
    const th = ts?.tileH || 16;
    const cols = layer.width || Math.ceil(SCENE_W / tw);
    const rows = layer.height || Math.ceil(SCENE_H / th);
    if (!Array.isArray(layer.rows)) {
      layer.rows = [];
      for (let y = 0; y < rows; y++) {
        const r = [];
        for (let x = 0; x < cols; x++) {
          const v = Array.isArray(layer.data) ? (layer.data[y * cols + x] || 0) : 0;
          r.push(v);
        }
        layer.rows.push(r);
      }
      delete layer.data;
    }
    return layer.rows;
  }

  function pushUndo() {
    const sc = getActiveScene();
    if (!sc) return;
    state.undoStack.push(JSON.stringify(sc.tileLayers || []));
    if (state.undoStack.length > 40) state.undoStack.shift();
  }

  function doUndo() {
    const sc = getActiveScene();
    if (!sc || !state.undoStack.length) return;
    sc.tileLayers = JSON.parse(state.undoStack.pop());
    markDirty(true);
    renderCanvas();
    toast("Undid last tile edit");
  }

  // =========================================================================
  // GAME LOADING & TOP BAR
  // =========================================================================
  async function refreshGamesList(selectId = null) {
    const data = await api("/api/games");
    state.games = data.games;
    state.themes = data.themes;

    const sel = $("gameSelect");
    sel.innerHTML = "";
    for (const g of state.games) {
      const opt = document.createElement("option");
      opt.value = g.id;
      opt.textContent = `${g.id} (${g.scenes} scenes)`;
      sel.appendChild(opt);
    }

    const ngTheme = $("ngTheme");
    ngTheme.innerHTML = "";
    for (const [k, v] of Object.entries(state.themes)) {
      const opt = document.createElement("option");
      opt.value = k;
      opt.textContent = `${v.label} (${k})`;
      ngTheme.appendChild(opt);
    }

    const target = selectId || (state.games.find((g) => g.id === "starter_template")?.id) || state.games[0]?.id;
    if (target) {
      sel.value = target;
      await loadGame(target);
    }
  }

  async function loadGame(gameId) {
    state.pack = await api(`/api/game/${encodeURIComponent(gameId)}`);
    state.imgCache = {};
    state.undoStack = [];
    state.layerHidden = {};
    markDirty(false);

    const sceneIds = Object.keys(state.pack.scenes);
    state.activeSceneId = state.pack.manifest.startScene && state.pack.scenes[state.pack.manifest.startScene]
      ? state.pack.manifest.startScene
      : sceneIds[0] || null;
    state.activeLayerIdx = 0;
    state.selectedHotspotIdx = -1;

    const dlgIds = Object.keys(state.pack.dialogues);
    state.activeDialogueId = dlgIds[0] || null;

    renderAll();
  }

  function renderAll() {
    renderSceneList();
    renderLayerList();
    renderTilePalette();
    renderSceneInspector();
    renderHotspotList();
    renderCanvas();
    renderDialoguesTab();
    renderItemsTab();
    renderActorsTab();
    renderSettingsTab();
  }

  // =========================================================================
  // SCENE LIST, LAYERS & TILESET PALETTE
  // =========================================================================
  function renderSceneList() {
    const el = $("sceneList");
    el.innerHTML = "";
    if (!state.pack) return;
    for (const [sid, entry] of Object.entries(state.pack.scenes)) {
      const row = document.createElement("div");
      row.className = "list-row" + (sid === state.activeSceneId ? " active" : "");
      const hasTiles = (entry.data.tileLayers || []).length > 0;
      row.innerHTML = `<span>${sid}</span><span class="pill">${hasTiles ? "TILES" : "BG"}</span>`;
      row.onclick = () => {
        state.activeSceneId = sid;
        state.activeLayerIdx = 0;
        state.selectedHotspotIdx = -1;
        state.undoStack = [];
        renderSceneList();
        renderLayerList();
        renderTilePalette();
        renderSceneInspector();
        renderHotspotList();
        renderCanvas();
      };
      el.appendChild(row);
    }
  }

  function renderLayerList() {
    const el = $("layerList");
    el.innerHTML = "";
    const sc = getActiveScene();
    const layers = sc?.tileLayers || [];
    layers.forEach((layer, idx) => {
      const row = document.createElement("div");
      row.className = "list-row" + (idx === state.activeLayerIdx ? " active" : "");
      const vis = !state.layerHidden[`${sc.id}:${idx}`];
      const badges = `${layer.foreground ? '<span class="pill">FG</span>' : ""}${layer.collision ? '<span class="pill">COL</span>' : ""}`;
      row.innerHTML = `<span><input type="checkbox" ${vis ? "checked" : ""} /> ${layer.name || `layer_${idx}`}</span><span>${badges}</span>`;
      row.querySelector("input").onclick = (ev) => {
        ev.stopPropagation();
        state.layerHidden[`${sc.id}:${idx}`] = !ev.target.checked;
        renderCanvas();
      };
      row.onclick = () => {
        state.activeLayerIdx = idx;
        renderLayerList();
        renderTilePalette();
      };
      el.appendChild(row);
    });

    const active = getActiveLayer();
    const opts = $("layerOptions");
    opts.classList.toggle("hidden", !active);
    if (active) {
      const tsSel = $("layerTileset");
      tsSel.innerHTML = "";
      for (const ts of state.pack.tilesets?.tilesets || []) {
        const o = document.createElement("option");
        o.value = ts.id;
        o.textContent = `${ts.id} (${ts.tileW}x${ts.tileH})`;
        tsSel.appendChild(o);
      }
      tsSel.value = active.tileset || "";
      $("layerFg").checked = !!active.foreground;
      $("layerCol").checked = !!active.collision;
    }
  }

  function renderTilePalette() {
    const el = $("tilePalette");
    el.innerHTML = "";
    const layer = getActiveLayer();
    const ts = getTileset(layer?.tileset);
    if (!ts) {
      el.innerHTML = '<p class="muted" style="grid-column:1/-1">No tileset in this pack yet. Click "+ Theme Tiles" to generate one!</p>';
      $("tileMetaBox").classList.add("hidden");
      return;
    }

    const img = loadImage(ts.image);
    const cols = ts.columns || (img && img.naturalWidth ? Math.floor(img.naturalWidth / ts.tileW) : 8);
    const rows = img && img.naturalHeight ? Math.floor(img.naturalHeight / ts.tileH) : 2;
    const total = Math.max(16, cols * rows);

    for (let gid = 1; gid <= total; gid++) {
      const sw = document.createElement("div");
      sw.className = "tile-swatch" + (gid === state.selectedTile ? " active" : "");
      const c = document.createElement("canvas");
      c.width = ts.tileW;
      c.height = ts.tileH;
      if (img && img.complete && img.naturalWidth) {
        const z = gid - 1;
        const sx = (z % cols) * ts.tileW;
        const sy = Math.floor(z / cols) * ts.tileH;
        c.getContext("2d").drawImage(img, sx, sy, ts.tileW, ts.tileH, 0, 0, ts.tileW, ts.tileH);
      }
      sw.appendChild(c);

      const meta = (ts.tiles && ts.tiles[String(gid)]) || {};
      const flags = `${meta.solid ? "S" : ""}${meta.water ? "W" : ""}${meta.animated?.frames?.length ? "A" : ""}`;
      sw.insertAdjacentHTML("beforeend", `<span class="tnum">${gid}</span>${flags ? `<span class="tflags">${flags}</span>` : ""}`);

      sw.onclick = () => {
        state.selectedTile = gid;
        if (state.tool === "eraser" || state.tool === "hotspot" || state.tool === "walkto") {
          setTool("brush");
        }
        renderTilePalette();
      };
      el.appendChild(sw);
    }

    const metaBox = $("tileMetaBox");
    metaBox.classList.remove("hidden");
    $("selTileId").textContent = String(state.selectedTile);
    const curMeta = (ts.tiles && ts.tiles[String(state.selectedTile)]) || {};
    $("tileSolid").checked = !!curMeta.solid;
    $("tileWater").checked = !!curMeta.water;
    $("tileAnim").value = curMeta.animated?.frames ? curMeta.animated.frames.join(",") : "";
  }

  // =========================================================================
  // CANVAS RENDERING & TILE PAINTING / HOTSPOT DRAWING
  // =========================================================================
  function updateCanvasZoom() {
    canvas.style.width = `${SCENE_W * state.zoom}px`;
    canvas.style.height = `${SCENE_H * state.zoom}px`;
  }

  function renderCanvas() {
    updateCanvasZoom();
    ctx.imageSmoothingEnabled = false;
    const sc = getActiveScene();
    if (!sc) {
      ctx.fillStyle = "#120d26";
      ctx.fillRect(0, 0, SCENE_W, SCENE_H);
      return;
    }

    // 1. Background color or painted .vimg background
    const bgc = sc.backgroundColor || [18, 14, 38];
    ctx.fillStyle = `rgb(${bgc[0]},${bgc[1]},${bgc[2]})`;
    ctx.fillRect(0, 0, SCENE_W, SCENE_H);

    if (sc.background) {
      const bgImg = loadImage(sc.background);
      if (bgImg && bgImg.complete && bgImg.naturalWidth) {
        ctx.drawImage(bgImg, 0, 0, SCENE_W, SCENE_H);
      }
    }

    // Helper to draw tile layers
    const drawLayers = (fg) => {
      (sc.tileLayers || []).forEach((layer, idx) => {
        if (!!layer.foreground !== fg) return;
        if (state.layerHidden[`${sc.id}:${idx}`]) return;
        const ts = getTileset(layer.tileset);
        if (!ts) return;
        const img = loadImage(ts.image);
        const rows = ensureLayerRows(layer, ts);
        const cols = ts.columns || (img && img.naturalWidth ? Math.floor(img.naturalWidth / ts.tileW) : 8);
        const ox = layer.offsetX || 0;
        const oy = layer.offsetY || 0;

        for (let y = 0; y < rows.length; y++) {
          for (let x = 0; x < rows[y].length; x++) {
            const gid = rows[y][x];
            if (!gid) continue;
            const dx = ox + x * ts.tileW;
            const dy = oy + y * ts.tileH;
            if (img && img.complete && img.naturalWidth) {
              const z = gid - 1;
              const sx = (z % cols) * ts.tileW;
              const sy = Math.floor(z / cols) * ts.tileH;
              ctx.drawImage(img, sx, sy, ts.tileW, ts.tileH, dx, dy, ts.tileW, ts.tileH);
            }
            if (state.showCollision) {
              const meta = ts.tiles?.[String(gid)];
              if (layer.collision || meta?.solid) {
                ctx.fillStyle = "rgba(238, 64, 96, 0.34)";
                ctx.fillRect(dx, dy, ts.tileW, ts.tileH);
              }
            }
          }
        }
      });
    };

    drawLayers(false);

    // 2. Actors preview
    for (const placement of sc.actors || []) {
      const def = (state.pack.actors?.actors || []).find((a) => a.id === placement.actor);
      if (!def) continue;
      const img = loadImage(def.sprite);
      if (img && img.complete && img.naturalWidth) {
        const fw = def.frameW || 28;
        const fh = def.frameH || 48;
        ctx.drawImage(img, 0, 0, fw, fh, Math.round(placement.x - fw / 2), Math.round(placement.y - fh), fw, fh);
      }
    }

    drawLayers(true);

    // 3. Tile Grid overlay
    if (state.showGrid) {
      const ts = getTileset(getActiveLayer()?.tileset);
      const tw = ts?.tileW || 16;
      const th = ts?.tileH || 16;
      ctx.strokeStyle = "rgba(255, 255, 255, 0.12)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = 0; x <= SCENE_W; x += tw) {
        ctx.moveTo(x + 0.5, 0);
        ctx.lineTo(x + 0.5, SCENE_H);
      }
      for (let y = 0; y <= SCENE_H; y += th) {
        ctx.moveTo(0, y + 0.5);
        ctx.lineTo(SCENE_W, y + 0.5);
      }
      ctx.stroke();
    }

    // 4. Walkbox polygon & hotspots overlay
    if (state.showCollision && sc.walkPoly && sc.walkPoly.length >= 3) {
      ctx.strokeStyle = "rgba(102, 240, 222, 0.8)";
      ctx.fillStyle = "rgba(102, 240, 222, 0.12)";
      ctx.beginPath();
      sc.walkPoly.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt[0], pt[1]) : ctx.lineTo(pt[0], pt[1])));
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }

    if (state.showHotspots) {
      (sc.hotspots || []).forEach((hs, idx) => {
        const [x, y, w, h] = hs.box || [0, 0, 20, 20];
        const sel = idx === state.selectedHotspotIdx;
        ctx.strokeStyle = sel ? "#f4c65c" : hs.isExit ? "#66f0de" : "#ee6088";
        ctx.fillStyle = sel ? "rgba(244, 198, 92, 0.22)" : "rgba(238, 96, 136, 0.12)";
        ctx.lineWidth = sel ? 1.5 : 1;
        ctx.fillRect(x, y, w, h);
        ctx.strokeRect(x + 0.5, y + 0.5, Math.max(1, w - 1), Math.max(1, h - 1));

        if (sel && Array.isArray(hs.walkTo)) {
          ctx.fillStyle = "#66f0de";
          ctx.beginPath();
          ctx.arc(hs.walkTo[0], hs.walkTo[1], 3, 0, Math.PI * 2);
          ctx.fill();
        }
      });
    }
  }

  function eventToSceneCoords(ev) {
    const rect = canvas.getBoundingClientRect();
    const x = Math.floor(((ev.clientX - rect.left) / rect.width) * SCENE_W);
    const y = Math.floor(((ev.clientY - rect.top) / rect.height) * SCENE_H);
    return {
      x: Math.max(0, Math.min(SCENE_W - 1, x)),
      y: Math.max(0, Math.min(SCENE_H - 1, y)),
    };
  }

  function paintTileAt(px, py, tileVal) {
    const layer = getActiveLayer();
    if (!layer) {
      toast("Add a Tile Layer first (+ Layer)!", true);
      return;
    }
    const ts = getTileset(layer.tileset);
    const tw = ts?.tileW || 16;
    const th = ts?.tileH || 16;
    const rows = ensureLayerRows(layer, ts);
    const tx = Math.floor((px - (layer.offsetX || 0)) / tw);
    const ty = Math.floor((py - (layer.offsetY || 0)) / th);
    if (ty < 0 || ty >= rows.length || tx < 0 || tx >= rows[ty].length) return;
    if (rows[ty][tx] !== tileVal) {
      rows[ty][tx] = tileVal;
      markDirty(true);
      renderCanvas();
    }
  }

  function floodFillAt(px, py, newVal) {
    const layer = getActiveLayer();
    if (!layer) return;
    const ts = getTileset(layer.tileset);
    const rows = ensureLayerRows(layer, ts);
    const tx = Math.floor((px - (layer.offsetX || 0)) / (ts?.tileW || 16));
    const ty = Math.floor((py - (layer.offsetY || 0)) / (ts?.tileH || 16));
    if (ty < 0 || ty >= rows.length || tx < 0 || tx >= rows[ty].length) return;
    const target = rows[ty][tx];
    if (target === newVal) return;

    pushUndo();
    const stack = [[tx, ty]];
    while (stack.length) {
      const [cx, cy] = stack.pop();
      if (cy < 0 || cy >= rows.length || cx < 0 || cx >= rows[cy].length) continue;
      if (rows[cy][cx] !== target) continue;
      rows[cy][cx] = newVal;
      stack.push([cx + 1, cy], [cx - 1, cy], [cx, cy + 1], [cx, cy - 1]);
    }
    markDirty(true);
    renderCanvas();
  }

  function setTool(t) {
    state.tool = t;
    document.querySelectorAll(".tool").forEach((b) => b.classList.toggle("active", b.dataset.tool === t));
    const hints = {
      brush: "Left-drag to paint tile, Right-click to erase",
      fill: "Click an area to flood-fill with selected tile",
      eraser: "Click or drag to clear tiles on active layer",
      eyedropper: "Click any tile on active layer to pick it",
      hotspot: "Click a hotspot to select it, or drag to draw/resize box",
      walkto: "Click on the floor to set the selected hotspot's walkTo point",
    };
    $("toolHint").textContent = hints[t] || "";
  }

  canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  canvas.addEventListener("mousedown", (ev) => {
    const pt = eventToSceneCoords(ev);
    state.hoverPx = pt;
    const sc = getActiveScene();
    if (!sc) return;

    if (ev.button === 2 && (state.tool === "brush" || state.tool === "fill")) {
      pushUndo();
      state.isPainting = true;
      state.paintButton = 2;
      paintTileAt(pt.x, pt.y, 0);
      return;
    }

    if (state.tool === "brush" || state.tool === "eraser") {
      pushUndo();
      state.isPainting = true;
      state.paintButton = 0;
      paintTileAt(pt.x, pt.y, state.tool === "eraser" ? 0 : state.selectedTile);
    } else if (state.tool === "fill") {
      floodFillAt(pt.x, pt.y, state.selectedTile);
    } else if (state.tool === "eyedropper") {
      const layer = getActiveLayer();
      if (!layer) return;
      const ts = getTileset(layer.tileset);
      const rows = ensureLayerRows(layer, ts);
      const tx = Math.floor(pt.x / (ts?.tileW || 16));
      const ty = Math.floor(pt.y / (ts?.tileH || 16));
      const v = rows[ty]?.[tx] || 0;
      if (v > 0) {
        state.selectedTile = v;
        setTool("brush");
        renderTilePalette();
      }
    } else if (state.tool === "hotspot") {
      // Check if clicking an existing hotspot
      const hitIdx = (sc.hotspots || []).findIndex((hs) => {
        const [x, y, w, h] = hs.box || [0, 0, 0, 0];
        return pt.x >= x && pt.x < x + w && pt.y >= y && pt.y < y + h;
      });
      if (hitIdx >= 0 && !ev.shiftKey) {
        state.selectedHotspotIdx = hitIdx;
        renderHotspotList();
        renderCanvas();
      }
      state.dragHotspotStart = pt;
    } else if (state.tool === "walkto") {
      const hs = sc.hotspots?.[state.selectedHotspotIdx];
      if (!hs) {
        toast("Select a hotspot first to set its WalkTo point", true);
        return;
      }
      hs.walkTo = [pt.x, pt.y];
      markDirty(true);
      renderHotspotList();
      renderCanvas();
    }
  });

  window.addEventListener("mousemove", (ev) => {
    if (ev.target === canvas) {
      const pt = eventToSceneCoords(ev);
      state.hoverPx = pt;
      const ts = getTileset(getActiveLayer()?.tileset);
      const tx = Math.floor(pt.x / (ts?.tileW || 16));
      const ty = Math.floor(pt.y / (ts?.tileH || 16));
      $("cursorStatus").textContent = `Pos: ${pt.x}, ${pt.y} | Tile: ${tx}, ${ty}`;

      if (state.isPainting) {
        const val = (state.paintButton === 2 || state.tool === "eraser") ? 0 : state.selectedTile;
        paintTileAt(pt.x, pt.y, val);
      } else if (state.dragHotspotStart && state.tool === "hotspot") {
        const sc = getActiveScene();
        const hs = sc?.hotspots?.[state.selectedHotspotIdx];
        if (hs) {
          const x = Math.min(state.dragHotspotStart.x, pt.x);
          const y = Math.min(state.dragHotspotStart.y, pt.y);
          const w = Math.max(6, Math.abs(pt.x - state.dragHotspotStart.x));
          const h = Math.max(6, Math.abs(pt.y - state.dragHotspotStart.y));
          if (w > 8 || h > 8) {
            hs.box = [x, y, w, h];
            markDirty(true);
            renderHotspotList();
            renderCanvas();
          }
        }
      }
    }
  });

  window.addEventListener("mouseup", () => {
    state.isPainting = false;
    state.dragHotspotStart = null;
  });

  // =========================================================================
  // SCENE INSPECTOR & HOTSPOTS
  // =========================================================================
  function renderSceneInspector() {
    const sc = getActiveScene();
    if (!sc) return;
    $("scTitle").value = sc.title || "";
    $("scMusic").value = sc.music || "overlook";

    const bgSel = $("scBg");
    bgSel.innerHTML = '<option value="">(None / Tilemap only)</option>';
    for (const a of state.pack.assets || []) {
      const o = document.createElement("option");
      o.value = a;
      o.textContent = a;
      bgSel.appendChild(o);
    }
    bgSel.value = sc.background || "";

    const wb = sc.walkBounds || { minX: 20, maxX: 406, minY: 116, maxY: 166 };
    $("scMinX").value = wb.minX;
    $("scMaxX").value = wb.maxX;
    $("scMinY").value = wb.minY;
    $("scMaxY").value = wb.maxY;
  }

  function renderHotspotList() {
    const sc = getActiveScene();
    const list = $("hotspotList");
    list.innerHTML = "";
    if (!sc) return;
    (sc.hotspots || []).forEach((hs, idx) => {
      const row = document.createElement("div");
      row.className = "list-row" + (idx === state.selectedHotspotIdx ? " active" : "");
      row.innerHTML = `<span>${hs.name || hs.id}</span><span class="pill">${hs.isExit ? "EXIT" : hs.defaultVerb || "look"}</span>`;
      row.onclick = () => {
        state.selectedHotspotIdx = idx;
        renderHotspotList();
        renderCanvas();
      };
      list.appendChild(row);
    });

    const ed = $("hotspotEditor");
    const hs = sc.hotspots?.[state.selectedHotspotIdx];
    ed.classList.toggle("hidden", !hs);
    if (!hs) return;

    $("hsId").value = hs.id || "";
    $("hsName").value = hs.name || "";
    const [x, y, w, h] = hs.box || [20, 80, 32, 32];
    $("hsX").value = x; $("hsY").value = y; $("hsW").value = w; $("hsH").value = h;
    const [wx, wy] = hs.walkTo || [120, 144];
    $("hsWalkX").value = wx; $("hsWalkY").value = wy;
    $("hsVerb").value = hs.defaultVerb || "look_at";
    $("hsIsExit").checked = !!hs.isExit;
    $("hsIsNpc").checked = !!hs.isNpc;

    const exFields = $("hsExitFields");
    exFields.classList.toggle("hidden", !hs.isExit);
    const tSel = $("hsTargetScene");
    tSel.innerHTML = "";
    for (const sid of Object.keys(state.pack.scenes)) {
      const o = document.createElement("option");
      o.value = sid;
      o.textContent = sid;
      tSel.appendChild(o);
    }
    if (hs.exit) {
      tSel.value = hs.exit.targetScene || "";
      $("hsSpawnX").value = hs.exit.spawn?.[0] ?? 120;
      $("hsSpawnY").value = hs.exit.spawn?.[1] ?? 144;
    }
    $("hsInteractions").value = JSON.stringify(hs.interactions || [], null, 2);
  }

  // =========================================================================
  // DIALOGUES TAB
  // =========================================================================
  function renderDialoguesTab() {
    const list = $("dialogueList");
    list.innerHTML = "";
    if (!state.pack) return;
    for (const did of Object.keys(state.pack.dialogues)) {
      const row = document.createElement("div");
      row.className = "list-row" + (did === state.activeDialogueId ? " active" : "");
      row.textContent = did;
      row.onclick = () => {
        state.activeDialogueId = did;
        renderDialoguesTab();
      };
      list.appendChild(row);
    }

    const pane = $("dialogueEditorPane");
    const entry = state.pack.dialogues[state.activeDialogueId];
    if (!entry) {
      pane.innerHTML = '<p class="muted">Select or create a dialogue.</p>';
      return;
    }
    const dlg = entry.data;
    pane.innerHTML = "";

    const header = document.createElement("div");
    header.className = "grid3";
    header.innerHTML = `
      <label class="field"><span>Dialogue ID</span><input type="text" value="${dlg.id}" disabled /></label>
      <label class="field"><span>Speaker Actor</span><input type="text" id="dlgSpeaker" value="${dlg.speaker || ""}" /></label>
      <label class="field"><span>Root Node</span><input type="text" id="dlgRoot" value="${dlg.rootNode || "root"}" /></label>
    `;
    pane.appendChild(header);
    header.querySelector("#dlgSpeaker").oninput = (e) => { dlg.speaker = e.target.value; markDirty(true); };
    header.querySelector("#dlgRoot").oninput = (e) => { dlg.rootNode = e.target.value; markDirty(true); };

    const addNodeBar = document.createElement("div");
    addNodeBar.className = "section-head";
    addNodeBar.innerHTML = `<h3>Dialogue Nodes</h3><button class="btn sm accent" id="btnAddDlgNode">+ Add Node</button>`;
    pane.appendChild(addNodeBar);
    addNodeBar.querySelector("#btnAddDlgNode").onclick = () => {
      const nid = prompt("New node ID (e.g. lore_branch):", "branch_1");
      if (!nid) return;
      dlg.nodes = dlg.nodes || {};
      dlg.nodes[nid.trim()] = { choices: [{ label: "Back", nextNode: dlg.rootNode || "root", actions: [] }] };
      markDirty(true);
      renderDialoguesTab();
    };

    for (const [nid, node] of Object.entries(dlg.nodes || {})) {
      const box = document.createElement("div");
      box.className = "node-box";
      box.innerHTML = `
        <div class="section-head">
          <strong>Node: ${nid}</strong>
          <button class="btn sm">+ Add Choice</button>
        </div>
      `;
      box.querySelector("button").onclick = () => {
        node.choices = node.choices || [];
        node.choices.push({
          label: "New reply...",
          nextNode: nid,
          actions: [{ say: { speaker: dlg.speaker || "guide", text: "Interesting question!" } }],
        });
        markDirty(true);
        renderDialoguesTab();
      };

      (node.choices || []).forEach((ch, ci) => {
        const cb = document.createElement("div");
        cb.className = "choice-box";
        const firstSay = (ch.actions || []).find((a) => a.say)?.say?.text || "";
        cb.innerHTML = `
          <div class="grid2">
            <label class="field"><span>Player Choice Label</span><input type="text" class="ch-label" value="${escapeAttr(ch.label || "")}" /></label>
            <label class="field"><span>Next Node (empty = close)</span><input type="text" class="ch-next" value="${escapeAttr(ch.nextNode || "")}" /></label>
          </div>
          <label class="field"><span>Quick NPC Reply</span><input type="text" class="ch-reply" value="${escapeAttr(firstSay)}" /></label>
          <div class="row">
            <span class="muted">Conditions: ${JSON.stringify(ch.when || [])}</span>
            <button class="btn sm danger">Remove Choice</button>
          </div>
        `;
        cb.querySelector(".ch-label").oninput = (e) => { ch.label = e.target.value; markDirty(true); };
        cb.querySelector(".ch-next").oninput = (e) => {
          if (e.target.value.trim()) ch.nextNode = e.target.value.trim();
          else delete ch.nextNode;
          markDirty(true);
        };
        cb.querySelector(".ch-reply").oninput = (e) => {
          ch.actions = ch.actions || [];
          let sa = ch.actions.find((a) => a.say);
          if (!sa) {
            sa = { say: { speaker: dlg.speaker || "guide", text: "" } };
            ch.actions.push(sa);
          }
          sa.say.text = e.target.value;
          markDirty(true);
        };
        cb.querySelector("button").onclick = () => {
          node.choices.splice(ci, 1);
          markDirty(true);
          renderDialoguesTab();
        };
        box.appendChild(cb);
      });
      pane.appendChild(box);
    }
  }

  // =========================================================================
  // OBJECTS & ITEMS TAB
  // =========================================================================
  function renderItemsTab() {
    const grid = $("itemsGrid");
    grid.innerHTML = "";
    if (!state.pack) return;
    const items = state.pack.items?.items || [];
    items.forEach((it, idx) => {
      const card = document.createElement("div");
      card.className = "card";
      const iconUrl = it.icon ? `/api/vimg/${encodeURIComponent(state.pack.id)}/${encodeURIComponent(it.icon)}` : "";
      card.innerHTML = `
        <div class="card-head">
          <div class="preview-box">${iconUrl ? `<img src="${iconUrl}" />` : "?"}</div>
          <div style="flex:1">
            <label class="field"><span>ID</span><input type="text" class="it-id" value="${escapeAttr(it.id)}" /></label>
          </div>
        </div>
        <label class="field"><span>Name</span><input type="text" class="it-name" value="${escapeAttr(it.name || "")}" /></label>
        <label class="field"><span>Icon (.vimg)</span><input type="text" class="it-icon" value="${escapeAttr(it.icon || "")}" /></label>
        <label class="field"><span>Look Description</span><input type="text" class="it-desc" value="${escapeAttr(it.lookDesc || "")}" /></label>
        <button class="btn sm danger">Remove</button>
      `;
      card.querySelector(".it-id").oninput = (e) => { it.id = e.target.value; markDirty(true); };
      card.querySelector(".it-name").oninput = (e) => { it.name = e.target.value; markDirty(true); };
      card.querySelector(".it-icon").oninput = (e) => { it.icon = e.target.value; markDirty(true); };
      card.querySelector(".it-desc").oninput = (e) => { it.lookDesc = e.target.value; markDirty(true); };
      card.querySelector("button").onclick = () => {
        items.splice(idx, 1);
        markDirty(true);
        renderItemsTab();
      };
      grid.appendChild(card);
    });

    const combosEl = $("combosList");
    combosEl.innerHTML = "";
    const combos = state.pack.items?.combinations || [];
    combos.forEach((c, idx) => {
      const box = document.createElement("div");
      box.className = "choice-box";
      box.innerHTML = `
        <div class="grid2">
          <label class="field"><span>Item A</span><input type="text" class="c-a" value="${escapeAttr(c.items?.[0] || "")}" /></label>
          <label class="field"><span>Item B</span><input type="text" class="c-b" value="${escapeAttr(c.items?.[1] || "")}" /></label>
        </div>
        <textarea class="c-act" rows="3" spellcheck="false">${JSON.stringify(c.actions || [], null, 2)}</textarea>
        <button class="btn sm danger" style="margin-top:4px">Remove Combination</button>
      `;
      box.querySelector(".c-a").oninput = (e) => { c.items = [e.target.value, c.items?.[1] || ""]; markDirty(true); };
      box.querySelector(".c-b").oninput = (e) => { c.items = [c.items?.[0] || "", e.target.value]; markDirty(true); };
      box.querySelector(".c-act").onchange = (e) => {
        try { c.actions = JSON.parse(e.target.value); markDirty(true); }
        catch (err) { toast("Invalid combination JSON: " + err.message, true); }
      };
      box.querySelector("button").onclick = () => { combos.splice(idx, 1); markDirty(true); renderItemsTab(); };
      combosEl.appendChild(box);
    });
  }

  // =========================================================================
  // ACTORS & ASSETS TAB
  // =========================================================================
  function renderActorsTab() {
    const el = $("actorsList");
    el.innerHTML = "";
    if (!state.pack) return;
    const actors = state.pack.actors?.actors || [];
    actors.forEach((a, idx) => {
      const card = document.createElement("div");
      card.className = "card";
      const portUrl = a.portrait ? `/api/vimg/${encodeURIComponent(state.pack.id)}/${encodeURIComponent(a.portrait)}` : "";
      card.innerHTML = `
        <div class="card-head">
          <div class="preview-box">${portUrl ? `<img src="${portUrl}" />` : "?"}</div>
          <div style="flex:1">
            <label class="field"><span>Actor ID</span><input type="text" class="a-id" value="${escapeAttr(a.id)}" /></label>
          </div>
        </div>
        <div class="grid2">
          <label class="field"><span>Display Name</span><input type="text" class="a-name" value="${escapeAttr(a.name || "")}" /></label>
          <label class="field"><span>Sprite (.vimg)</span><input type="text" class="a-spr" value="${escapeAttr(a.sprite || "")}" /></label>
        </div>
        <div class="grid3">
          <label class="field"><span>Frame W</span><input type="number" class="a-fw" value="${a.frameW || 28}" /></label>
          <label class="field"><span>Frame H</span><input type="number" class="a-fh" value="${a.frameH || 48}" /></label>
          <label class="field"><span>Portrait</span><input type="text" class="a-port" value="${escapeAttr(a.portrait || "")}" /></label>
        </div>
        <button class="btn sm danger">Remove Actor</button>
      `;
      card.querySelector(".a-id").oninput = (e) => { a.id = e.target.value; markDirty(true); };
      card.querySelector(".a-name").oninput = (e) => { a.name = e.target.value; markDirty(true); };
      card.querySelector(".a-spr").oninput = (e) => { a.sprite = e.target.value; markDirty(true); };
      card.querySelector(".a-fw").oninput = (e) => { a.frameW = +e.target.value || 28; markDirty(true); };
      card.querySelector(".a-fh").oninput = (e) => { a.frameH = +e.target.value || 48; markDirty(true); };
      card.querySelector(".a-port").oninput = (e) => { a.portrait = e.target.value; markDirty(true); };
      card.querySelector("button").onclick = () => { actors.splice(idx, 1); markDirty(true); renderActorsTab(); };
      el.appendChild(card);
    });

    const aList = $("assetsList");
    aList.innerHTML = "";
    for (const file of state.pack.assets || []) {
      const row = document.createElement("div");
      row.className = "asset-row";
      row.innerHTML = `<img src="/api/vimg/${encodeURIComponent(state.pack.id)}/${encodeURIComponent(file)}" /><span>${file}</span>`;
      aList.appendChild(row);
    }
  }

  // =========================================================================
  // GAME & UI SETTINGS TAB
  // =========================================================================
  function renderSettingsTab() {
    const pane = $("settingsPane");
    if (!state.pack) return;
    const m = state.pack.manifest;
    m.titleScreen = m.titleScreen || {};
    m.endingScreen = m.endingScreen || {};
    m.ui = m.ui || {};
    m.ui.verbs = m.ui.verbs || {};

    pane.innerHTML = `
      <h3>Game Manifest &amp; Title Screen</h3>
      <div class="grid3" style="margin-top:8px">
        <label class="field"><span>Window Title</span><input type="text" id="stWinTitle" value="${escapeAttr(m.windowTitle || "")}" /></label>
        <label class="field"><span>Start Scene</span><input type="text" id="stStartScene" value="${escapeAttr(m.startScene || "")}" /></label>
        <label class="field"><span>Player Actor</span><input type="text" id="stPlayer" value="${escapeAttr(m.playerActor || "")}" /></label>
      </div>
      <div class="grid2">
        <label class="field"><span>Title Screen Headline</span><input type="text" id="stTitle" value="${escapeAttr(m.titleScreen.title || "")}" /></label>
        <label class="field"><span>Title Subtitle</span><input type="text" id="stSub" value="${escapeAttr(m.titleScreen.subtitle || "")}" /></label>
      </div>
      <div class="grid2">
        <label class="field"><span>Ending Headline</span><input type="text" id="stEndTitle" value="${escapeAttr(m.endingScreen.title || "")}" /></label>
        <label class="field"><span>Ending Body</span><input type="text" id="stEndBody" value="${escapeAttr(m.endingScreen.body || "")}" /></label>
      </div>
      <div class="divider"></div>
      <h3>Localized Verbs (SCUMM Panel)</h3>
      <div class="grid4" id="verbsGrid" style="margin-top:8px"></div>
    `;

    $("stWinTitle").oninput = (e) => { m.windowTitle = e.target.value; markDirty(true); };
    $("stStartScene").oninput = (e) => { m.startScene = e.target.value; markDirty(true); };
    $("stPlayer").oninput = (e) => { m.playerActor = e.target.value; markDirty(true); };
    $("stTitle").oninput = (e) => { m.titleScreen.title = e.target.value; markDirty(true); };
    $("stSub").oninput = (e) => { m.titleScreen.subtitle = e.target.value; markDirty(true); };
    $("stEndTitle").oninput = (e) => { m.endingScreen.title = e.target.value; markDirty(true); };
    $("stEndBody").oninput = (e) => { m.endingScreen.body = e.target.value; markDirty(true); };

    const vg = $("verbsGrid");
    for (const k of ["walk_to", "give", "open", "close", "pick_up", "look_at", "talk_to", "use", "push", "pull"]) {
      const lbl = document.createElement("label");
      lbl.className = "field";
      lbl.innerHTML = `<span>${k}</span><input type="text" value="${escapeAttr(m.ui.verbs[k] || k)}" />`;
      lbl.querySelector("input").oninput = (e) => { m.ui.verbs[k] = e.target.value; markDirty(true); };
      vg.appendChild(lbl);
    }
  }

  function escapeAttr(s) {
    return String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  }

  // =========================================================================
  // WIRE EVENTS & BUTTONS
  // =========================================================================
  $("gameSelect").onchange = (e) => loadGame(e.target.value);

  document.querySelectorAll("#mainTabs .tab").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#mainTabs .tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
      if (btn.dataset.tab === "scene") renderCanvas();
    };
  });

  document.querySelectorAll(".tool").forEach((btn) => {
    btn.onclick = () => setTool(btn.dataset.tool);
  });

  $("btnUndo").onclick = doUndo;
  $("chkGrid").onchange = (e) => { state.showGrid = e.target.checked; renderCanvas(); };
  $("chkHotspots").onchange = (e) => { state.showHotspots = e.target.checked; renderCanvas(); };
  $("chkSolid").onchange = (e) => { state.showCollision = e.target.checked; renderCanvas(); };
  $("zoomSelect").onchange = (e) => { state.zoom = +e.target.value; updateCanvasZoom(); };

  // Layer option bindings
  $("layerTileset").onchange = (e) => {
    const l = getActiveLayer();
    if (l) { l.tileset = e.target.value; markDirty(true); renderTilePalette(); renderCanvas(); }
  };
  $("layerFg").onchange = (e) => {
    const l = getActiveLayer();
    if (l) { l.foreground = e.target.checked; markDirty(true); renderLayerList(); renderCanvas(); }
  };
  $("layerCol").onchange = (e) => {
    const l = getActiveLayer();
    if (l) { l.collision = e.target.checked; markDirty(true); renderLayerList(); renderCanvas(); }
  };
  $("btnAddLayer").onclick = () => {
    const sc = getActiveScene();
    if (!sc) return;
    const name = prompt("New layer name (e.g. decor, foreground):", "decor");
    if (!name) return;
    const ts = getTileset();
    sc.tileLayers = sc.tileLayers || [];
    const cols = Math.ceil(SCENE_W / (ts?.tileW || 16));
    const rows = Math.ceil(SCENE_H / (ts?.tileH || 16));
    sc.tileLayers.push({
      name: name.trim(),
      tileset: ts?.id || "main_tiles",
      offsetX: 0,
      offsetY: 0,
      foreground: name.toLowerCase().includes("fg") || name.toLowerCase().includes("fore"),
      collision: false,
      rows: Array.from({ length: rows }, () => Array(cols).fill(0)),
    });
    state.activeLayerIdx = sc.tileLayers.length - 1;
    markDirty(true);
    renderLayerList();
    renderTilePalette();
    renderCanvas();
  };
  $("btnDeleteLayer").onclick = () => {
    const sc = getActiveScene();
    if (!sc || !sc.tileLayers?.length) return;
    sc.tileLayers.splice(state.activeLayerIdx, 1);
    state.activeLayerIdx = Math.max(0, state.activeLayerIdx - 1);
    markDirty(true);
    renderLayerList();
    renderCanvas();
  };

  // Tile metadata bindings
  const updateTileMeta = () => {
    const ts = getTileset(getActiveLayer()?.tileset);
    if (!ts) return;
    ts.tiles = ts.tiles || {};
    const key = String(state.selectedTile);
    const meta = ts.tiles[key] || {};
    meta.solid = $("tileSolid").checked;
    meta.water = $("tileWater").checked;
    const frames = $("tileAnim").value.split(",").map((s) => parseInt(s.trim(), 10)).filter((n) => n > 0);
    if (frames.length > 1) meta.animated = { frames, fps: 2.5 };
    else delete meta.animated;
    ts.tiles[key] = meta;
    markDirty(true);
    renderTilePalette();
    renderCanvas();
  };
  $("tileSolid").onchange = updateTileMeta;
  $("tileWater").onchange = updateTileMeta;
  $("tileAnim").onchange = updateTileMeta;

  // Scene property bindings
  $("scTitle").oninput = (e) => { const sc = getActiveScene(); if (sc) { sc.title = e.target.value; markDirty(true); } };
  $("scMusic").onchange = (e) => { const sc = getActiveScene(); if (sc) { sc.music = e.target.value; markDirty(true); } };
  $("scBg").onchange = (e) => { const sc = getActiveScene(); if (sc) { sc.background = e.target.value; markDirty(true); renderCanvas(); } };
  for (const [id, key] of [["scMinX", "minX"], ["scMaxX", "maxX"], ["scMinY", "minY"], ["scMaxY", "maxY"]]) {
    $(id).oninput = (e) => {
      const sc = getActiveScene();
      if (!sc) return;
      sc.walkBounds = sc.walkBounds || { minX: 20, maxX: 406, minY: 116, maxY: 166 };
      sc.walkBounds[key] = +e.target.value || 0;
      markDirty(true);
    };
  }

  // Hotspot editor bindings
  const syncHotspotFromForm = () => {
    const sc = getActiveScene();
    const hs = sc?.hotspots?.[state.selectedHotspotIdx];
    if (!hs) return;
    hs.id = $("hsId").value.trim() || hs.id;
    hs.name = $("hsName").value;
    hs.box = [+$("hsX").value || 0, +$("hsY").value || 0, +$("hsW").value || 16, +$("hsH").value || 16];
    hs.walkTo = [+$("hsWalkX").value || 120, +$("hsWalkY").value || 144];
    hs.defaultVerb = $("hsVerb").value;
    hs.isExit = $("hsIsExit").checked;
    hs.isNpc = $("hsIsNpc").checked;
    if (hs.isExit) {
      hs.exit = hs.exit || { targetScene: Object.keys(state.pack.scenes)[0] || "", spawn: [120, 144], facingLeft: false, lookText: "An exit." };
      hs.exit.targetScene = $("hsTargetScene").value;
      hs.exit.spawn = [+$("hsSpawnX").value || 120, +$("hsSpawnY").value || 144];
    } else {
      delete hs.exit;
    }
    $("hsExitFields").classList.toggle("hidden", !hs.isExit);
    markDirty(true);
    renderCanvas();
  };
  ["hsId", "hsName", "hsX", "hsY", "hsW", "hsH", "hsWalkX", "hsWalkY", "hsVerb", "hsIsExit", "hsIsNpc", "hsTargetScene", "hsSpawnX", "hsSpawnY"]
    .forEach((id) => { $(id).oninput = syncHotspotFromForm; $(id).onchange = syncHotspotFromForm; });

  $("hsInteractions").onchange = (e) => {
    const sc = getActiveScene();
    const hs = sc?.hotspots?.[state.selectedHotspotIdx];
    if (!hs) return;
    try {
      hs.interactions = JSON.parse(e.target.value);
      markDirty(true);
    } catch (err) {
      toast("Invalid interactions JSON: " + err.message, true);
    }
  };

  $("hsQuickTemplate").onchange = (e) => {
    const kind = e.target.value;
    e.target.value = "";
    const sc = getActiveScene();
    const hs = sc?.hotspots?.[state.selectedHotspotIdx];
    if (!hs || !kind) return;
    const player = state.pack.manifest.playerActor || "hero";
    const firstItem = state.pack.items?.items?.[0]?.id || "access_key";
    const firstDlg = Object.keys(state.pack.dialogues || {})[0] || "guide";
    const presets = {
      look: [{ actions: [{ say: { speaker: player, text: `That's a fine ${hs.name}.` } }] }],
      pickup: [
        { verbs: ["pick_up", "use"], when: [{ notFlag: `picked_${hs.id}` }], actions: [{ setFlag: `picked_${hs.id}` }, { addItem: firstItem }, { say: { speaker: player, text: `Picked up ${firstItem}!` } }] },
        { actions: [{ say: { speaker: player, text: "Nothing else left here." } }] },
      ],
      dialogue: [{ actions: [{ startDialogue: firstDlg }] }],
      use_item: [{ verbs: ["use"], items: [firstItem], actions: [{ removeItem: firstItem }, { playSfx: "fanfare" }, { say: { speaker: player, text: "It worked!" } }, { triggerEnding: true }] }],
    };
    hs.interactions = presets[kind];
    markDirty(true);
    renderHotspotList();
  };

  $("btnAddHotspot").onclick = () => {
    const sc = getActiveScene();
    if (!sc) return;
    sc.hotspots = sc.hotspots || [];
    const n = sc.hotspots.length + 1;
    sc.hotspots.push({
      id: `object_${n}`,
      name: `Custom Object ${n}`,
      box: [180, 96, 32, 32],
      walkTo: [196, 144],
      defaultVerb: "look_at",
      interactions: [{ actions: [{ say: { speaker: state.pack.manifest.playerActor || "hero", text: "Looks interesting!" } }] }],
    });
    state.selectedHotspotIdx = sc.hotspots.length - 1;
    setTool("hotspot");
    markDirty(true);
    renderHotspotList();
    renderCanvas();
  };

  $("btnDeleteHotspot").onclick = () => {
    const sc = getActiveScene();
    if (!sc || state.selectedHotspotIdx < 0) return;
    sc.hotspots.splice(state.selectedHotspotIdx, 1);
    state.selectedHotspotIdx = -1;
    markDirty(true);
    renderHotspotList();
    renderCanvas();
  };

  // Add Scene / Dialogue / Item / Actor / Combo / Tileset
  $("btnAddScene").onclick = async () => {
    if (!state.pack) return;
    const id = prompt("New scene ID (e.g. secret_cave):");
    if (!id) return;
    const style = confirm("Use Interior layout? (OK = Interior, Cancel = Exterior)") ? "interior" : "exterior";
    try {
      await saveCurrentPack(true);
      state.pack = await api(`/api/game/${encodeURIComponent(state.pack.id)}/add-scene`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, style }),
      });
      state.activeSceneId = id.trim().toLowerCase().replace(/[^a-z0-9_]+/g, "_");
      renderAll();
      toast(`Added scene '${state.activeSceneId}'`);
    } catch (err) { toast(err.message, true); }
  };

  $("btnAddDialogue").onclick = async () => {
    if (!state.pack) return;
    const id = prompt("New dialogue ID (e.g. merchant):");
    if (!id) return;
    const speaker = prompt("Speaker actor ID:", state.pack.actors?.actors?.[1]?.id || "guide") || "guide";
    try {
      await saveCurrentPack(true);
      state.pack = await api(`/api/game/${encodeURIComponent(state.pack.id)}/add-dialogue`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, speaker }),
      });
      state.activeDialogueId = id.trim().toLowerCase().replace(/[^a-z0-9_]+/g, "_");
      renderDialoguesTab();
      toast(`Added dialogue '${state.activeDialogueId}'`);
    } catch (err) { toast(err.message, true); }
  };

  $("btnAddItem").onclick = () => {
    if (!state.pack) return;
    state.pack.items.items = state.pack.items.items || [];
    const n = state.pack.items.items.length + 1;
    state.pack.items.items.push({ id: `item_${n}`, name: `New Item ${n}`, icon: "icon_ring.vimg", lookDesc: "A mysterious item." });
    markDirty(true);
    renderItemsTab();
  };

  $("btnAddCombo").onclick = () => {
    if (!state.pack) return;
    state.pack.items.combinations = state.pack.items.combinations || [];
    state.pack.items.combinations.push({
      items: ["item_a", "item_b"],
      actions: [{ say: { speaker: state.pack.manifest.playerActor || "hero", text: "Combined!" } }],
    });
    markDirty(true);
    renderItemsTab();
  };

  $("btnAddActor").onclick = () => {
    if (!state.pack) return;
    state.pack.actors.actors = state.pack.actors.actors || [];
    const n = state.pack.actors.actors.length + 1;
    state.pack.actors.actors.push({
      id: `npc_${n}`,
      name: `NPC ${n}`,
      sprite: "spr_isolde.vimg",
      frameW: 28,
      frameH: 48,
      portrait: "port_isolde.vimg",
      speechColor: [102, 240, 222],
      borderColor: [244, 198, 92],
      portraitRight: true,
    });
    markDirty(true);
    renderActorsTab();
  };

  $("btnGenTileset").onclick = async () => {
    if (!state.pack) return;
    const theme = prompt(`Choose theme (${Object.keys(state.themes).join(", ")}):`, "island_harbor");
    if (!theme) return;
    try {
      await saveCurrentPack(true);
      state.pack = await api(`/api/game/${encodeURIComponent(state.pack.id)}/generate-tileset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ theme, id: `tiles_${theme}` }),
      });
      state.imgCache = {};
      renderLayerList();
      renderTilePalette();
      renderCanvas();
      toast(`Generated themed tileset 'tiles_${theme}'`);
    } catch (err) { toast(err.message, true); }
  };

  $("btnUploadAsset").onclick = async () => {
    const file = $("uploadFile").files?.[0];
    if (!file || !state.pack) {
      toast("Choose a PNG or JPG image first!", true);
      return;
    }
    const name = $("uploadName").value.trim() || file.name;
    const kind = $("uploadKind").value;
    try {
      const buf = await file.arrayBuffer();
      const res = await api(
        `/api/game/${encodeURIComponent(state.pack.id)}/upload-asset?name=${encodeURIComponent(name)}&kind=${encodeURIComponent(kind)}`,
        { method: "POST", body: buf }
      );
      state.pack.assets = res.assets;
      state.imgCache = {};
      renderSceneInspector();
      renderActorsTab();
      toast(`Baked ${res.filename} (${res.width}x${res.height}, ${res.bytes} bytes)`);
    } catch (err) { toast(err.message, true); }
  };

  // New Game Modal
  $("btnNewGame").onclick = () => $("newGameModal").classList.remove("hidden");
  $("ngCancel").onclick = () => $("newGameModal").classList.add("hidden");
  $("ngCreate").onclick = async () => {
    const id = $("ngId").value.trim();
    if (!id) { toast("Please enter a Game ID", true); return; }
    try {
      const created = await api("/api/games/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id,
          title: $("ngTitle").value.trim() || null,
          theme: $("ngTheme").value,
          lang: $("ngLang").value,
        }),
      });
      $("newGameModal").classList.add("hidden");
      await refreshGamesList(created.id);
      toast(`Created playable game pack '${created.id}'!`);
    } catch (err) { toast(err.message, true); }
  };

  // Save / Validate / Sync / Play
  async function saveCurrentPack(silent = false) {
    if (!state.pack) return;
    const res = await api(`/api/game/${encodeURIComponent(state.pack.id)}/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state.pack),
    });
    markDirty(false);
    if (!silent) toast(res.message);
  }

  $("btnSave").onclick = () => saveCurrentPack(false).catch((e) => toast(e.message, true));
  $("btnValidate").onclick = async () => {
    try {
      await saveCurrentPack(true);
      const res = await api(`/api/game/${encodeURIComponent(state.pack.id)}/validate`, { method: "POST" });
      toast(res.message);
    } catch (e) { toast(e.message, true); }
  };
  $("btnSync").onclick = async () => {
    try {
      await saveCurrentPack(true);
      const res = await api(`/api/game/${encodeURIComponent(state.pack.id)}/sync`, { method: "POST" });
      toast(res.message);
    } catch (e) { toast(e.message, true); }
  };
  $("btnPlay").onclick = async () => {
    try {
      await saveCurrentPack(true);
      const res = await api(`/api/game/${encodeURIComponent(state.pack.id)}/launch`, { method: "POST" });
      toast(res.message);
    } catch (e) { toast(e.message, true); }
  };

  // Keyboard shortcuts
  window.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      saveCurrentPack(false).catch((err) => toast(err.message, true));
    } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      doUndo();
    } else if (e.key.toLowerCase() === "b") setTool("brush");
    else if (e.key.toLowerCase() === "g") setTool("fill");
    else if (e.key.toLowerCase() === "e") setTool("eraser");
    else if (e.key.toLowerCase() === "i") setTool("eyedropper");
    else if (e.key.toLowerCase() === "h") setTool("hotspot");
    else if (e.key.toLowerCase() === "w") setTool("walkto");
  });

  refreshGamesList().catch((e) => toast(e.message, true));
})();
