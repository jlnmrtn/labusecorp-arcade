(() => {
  'use strict';

  const MODE_LABELS = {
    '-1': 'IDLE',
    0: 'TITLE',
    1: 'PLAYING',
    2: 'DIALOGUE',
    3: 'DUEL',
    4: 'PAUSED',
    5: 'ENDING',
  };

  const state = {
    catalog: [],
    module: null,
    modulePromise: null,
    engineReady: false,
    loadedPacks: new Set(),
    activeGame: null,
    mode: -1,
    muted: false,
    crt: false,
    hasSave: false,
    touchBarOpen: false,
    isFullscreen: false,
    pseudoFullscreen: false,
    nativeFullscreenActive: false,
    fsEnteredAt: 0,
    stretchFill: false,
    fsHudTimer: null,
    toastTimer: null,
  };

  // DOM refs
  const el = {
    launcherView: document.getElementById('launcher-view'),
    playerView: document.getElementById('player-view'),
    launcherError: document.getElementById('launcher-error'),
    gameGrid: document.getElementById('game-grid'),
    canvas: document.getElementById('canvas'),
    canvasFrame: document.querySelector('.canvas-frame'),
    stageContainer: document.getElementById('stage-container'),
    activeTitle: document.getElementById('active-game-title'),
    modePill: document.getElementById('active-mode-pill'),
    loadingOverlay: document.getElementById('loading-overlay'),
    loadingCover: document.getElementById('loading-cover'),
    loadingTitle: document.getElementById('loading-title'),
    loadingBar: document.getElementById('loading-bar'),
    loadingStatus: document.getElementById('loading-status'),
    loadingPercent: document.getElementById('loading-percent'),
    webToast: document.getElementById('web-toast'),
    touchBar: document.getElementById('touch-bar'),
    btnBack: document.getElementById('btn-back'),
    btnSave: document.getElementById('btn-save'),
    btnLoad: document.getElementById('btn-load'),
    btnSaveIo: document.getElementById('btn-save-io'),
    btnHint: document.getElementById('btn-hint'),
    btnCrt: document.getElementById('btn-crt'),
    btnMute: document.getElementById('btn-mute'),
    muteIcon: document.getElementById('mute-icon'),
    btnTouchToggle: document.getElementById('btn-touch-toggle'),
    btnControls: document.getElementById('btn-controls'),
    btnFullscreen: document.getElementById('btn-fullscreen'),
    btnHudMenu: document.getElementById('btn-hud-menu'),
    btnFillToggle: document.getElementById('btn-fill-toggle'),
    btnExitFs: document.getElementById('btn-exit-fs'),
    fsHoverZone: document.getElementById('fs-hover-zone'),
    iosScrollPill: document.getElementById('ios-scroll-pill'),
    playerBar: document.querySelector('.player-bar'),
    modalControls: document.getElementById('modal-controls'),
    modalSave: document.getElementById('modal-save'),
    saveModalStatus: document.getElementById('save-modal-status'),
    btnExportSave: document.getElementById('btn-export-save'),
    inputImportSave: document.getElementById('input-import-save'),
    btnDeleteSave: document.getElementById('btn-delete-save'),
  };

  function saveKey(gameId) {
    return 'vc_save_' + gameId;
  }

  function getLocalSave(gameId) {
    try {
      return localStorage.getItem(saveKey(gameId));
    } catch {
      return null;
    }
  }

  function setLocalSave(gameId, content) {
    try {
      localStorage.setItem(saveKey(gameId), content);
      return true;
    } catch {
      return false;
    }
  }

  function deleteLocalSave(gameId) {
    try {
      localStorage.removeItem(saveKey(gameId));
    } catch {
      // ignore
    }
  }

  function formatSize(bytes) {
    if (bytes >= 1024 * 1024) {
      return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    }
    return Math.max(1, Math.round(bytes / 1024)) + ' KB';
  }

  function showToast(message, durationMs = 2400) {
    el.webToast.textContent = message;
    el.webToast.classList.remove('hidden');
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      el.webToast.classList.add('hidden');
    }, durationMs);
  }

  function ensureFsDir(FS, dirPath) {
    const parts = dirPath.split('/').filter(Boolean);
    let current = '';
    for (const part of parts) {
      current += '/' + part;
      try {
        FS.mkdir(current);
      } catch (e) {
        // already exists
      }
    }
  }

  function hydrateSaveIntoFs(gameId) {
    if (!state.module || !state.module.FS) return false;
    const FS = state.module.FS;
    ensureFsDir(FS, '/saves');
    const path = `/saves/${gameId}.json`;
    const saved = getLocalSave(gameId);
    if (saved) {
      FS.writeFile(path, saved);
      return true;
    }
    try {
      FS.unlink(path);
    } catch {
      // didn't exist
    }
    return false;
  }

  function resumeWebAudio() {
    try {
      const m = state.module;
      const ctx =
        (m && m.SDL2 && m.SDL2.audioContext) ||
        (window.SDL2 && window.SDL2.audioContext);
      if (ctx && ctx.state === 'suspended') {
        ctx.resume().catch(() => {});
      }
    } catch {
      // ignore
    }
  }

  // Callbacks invoked from C++ EM_JS
  window.vcOnEngineReady = () => {
    state.engineReady = true;
  };

  window.vcOnEngineState = (mode, muted, crt, hasSave) => {
    state.mode = mode;
    state.muted = muted;
    state.crt = crt;
    state.hasSave = hasSave;
    syncToolbarState();
  };

  window.vcOnSaveUpdated = (gameId, exists) => {
    if (state.activeGame && state.activeGame.id === gameId) {
      state.hasSave = !!exists;
      syncToolbarState();
    }
  };

  window.vcOnGameQuit = () => {
    returnToLibrary();
  };

  function syncToolbarState() {
    el.modePill.textContent = MODE_LABELS[state.mode] || 'READY';
    el.btnCrt.classList.toggle('is-active', !!state.crt);
    el.btnMute.classList.toggle('is-active', !!state.muted);
    el.muteIcon.textContent = state.muted ? '🔇' : '🔊';

    const canSave = state.mode === 1 || state.mode === 4;
    const canLoad = state.hasSave && (state.mode === 0 || state.mode === 1 || state.mode === 4);
    el.btnSave.disabled = !canSave;
    el.btnLoad.disabled = !canLoad;
    el.canvas.classList.toggle('is-playing', state.mode >= 0);
  }

  async function ensureEngineModule() {
    if (state.module) return state.module;
    if (state.modulePromise) return state.modulePromise;

    if (typeof window.createVelvetEngine !== 'function') {
      throw new Error(
        'WebAssembly engine (engine.js / engine.wasm) is missing. Run `python3 tools/build_web.py` to compile it.'
      );
    }

    state.modulePromise = window.createVelvetEngine({
      canvas: el.canvas,
      locateFile: (path) => path,
      print: (txt) => console.log('[labusecorp]', txt),
      printErr: (txt) => console.warn('[labusecorp]', txt),
    }).then((mod) => {
      state.module = mod;
      return mod;
    });

    return state.modulePromise;
  }

  async function fetchPackIntoFs(game, onProgress) {
    const mod = await ensureEngineModule();
    const FS = mod.FS;
    const mountRoot = `/packs/${game.dir}`;

    if (state.loadedPacks.has(game.dir)) {
      onProgress(1, 'Loaded from session cache');
      return mountRoot;
    }

    onProgress(0.02, 'Fetching pack manifest…');
    const manifestRes = await fetch(game.manifest);
    if (!manifestRes.ok) {
      throw new Error(`Failed to fetch ${game.manifest} (${manifestRes.status})`);
    }
    const manifest = await manifestRes.json();
    const files = manifest.files || [];
    const totalBytes = Math.max(1, manifest.totalBytes || files.reduce((a, f) => a + (f.size || 1), 0));

    ensureFsDir(FS, mountRoot);

    let loadedBytes = 0;
    let completed = 0;
    let cursor = 0;
    const concurrency = 6;

    async function worker() {
      while (cursor < files.length) {
        const idx = cursor++;
        const f = files[idx];
        const url = `packs/${game.dir}/${f.path}`;
        const res = await fetch(url);
        if (!res.ok) {
          throw new Error(`Failed to fetch asset ${url} (${res.status})`);
        }
        const buf = new Uint8Array(await res.arrayBuffer());
        const targetPath = `${mountRoot}/${f.path}`;
        const parentDir = targetPath.slice(0, targetPath.lastIndexOf('/'));
        ensureFsDir(FS, parentDir);
        FS.writeFile(targetPath, buf);

        completed++;
        loadedBytes += buf.byteLength;
        const ratio = Math.min(0.99, loadedBytes / totalBytes);
        onProgress(
          ratio,
          `${completed} / ${files.length} files (${formatSize(loadedBytes)} / ${formatSize(totalBytes)})`
        );
      }
    }

    await Promise.all(Array.from({ length: Math.min(concurrency, Math.max(1, files.length)) }, worker));
    state.loadedPacks.add(game.dir);
    onProgress(1, 'Ready!');
    return mountRoot;
  }

  function setUrlGameParam(gameId) {
    try {
      const url = new URL(window.location.href);
      if (gameId) url.searchParams.set('game', gameId);
      else url.searchParams.delete('game');
      window.history.replaceState({}, '', url.toString());
    } catch {
      // ignore
    }
  }

  async function launchGame(game) {
    state.activeGame = game;
    el.activeTitle.textContent = game.title;
    el.launcherView.classList.add('hidden');
    el.playerView.classList.remove('hidden');

    el.loadingCover.src = game.cover;
    el.loadingTitle.textContent = game.title;
    el.loadingBar.style.width = '4%';
    el.loadingPercent.textContent = '4%';
    el.loadingStatus.textContent = 'Starting WebAssembly engine…';
    el.loadingOverlay.classList.remove('hidden');

    setUrlGameParam(game.id);

    try {
      const mountRoot = await fetchPackIntoFs(game, (ratio, status) => {
        const pct = Math.round(ratio * 100);
        el.loadingBar.style.width = `${pct}%`;
        el.loadingPercent.textContent = `${pct}%`;
        el.loadingStatus.textContent = status;
      });

      hydrateSaveIntoFs(game.id);

      const ok = state.module.ccall('web_load_game', 'number', ['string'], [mountRoot]);
      if (!ok) {
        throw new Error(`Engine failed to initialize game pack "${game.id}".`);
      }

      document.title = `${game.title} — LabuseCorp`;
      el.loadingOverlay.classList.add('hidden');
      syncIosScrollMode(true);
      resumeWebAudio();
      fitCanvasToStage();
      el.canvas.focus();
      syncToolbarState();
    } catch (err) {
      console.error(err);
      el.loadingOverlay.classList.add('hidden');
      returnToLibrary(err.message || String(err));
    }
  }

  function returnToLibrary(errorMsg = '') {
    if (state.module) {
      try {
        state.module._web_unload_game();
      } catch {
        // ignore
      }
    }
    if (getFullscreenElement() || state.pseudoFullscreen) {
      exitFullscreenMode();
    }
    state.activeGame = null;
    state.mode = -1;
    syncIosScrollMode(false);
    setUrlGameParam(null);
    document.title = 'LabuseCorp — Point & Click Adventures';
    el.playerView.classList.add('hidden');
    el.launcherView.classList.remove('hidden');
    renderCatalog();
    if (errorMsg) {
      el.launcherError.textContent = errorMsg;
      el.launcherError.classList.remove('hidden');
    }
  }

  function renderCatalog() {
    el.gameGrid.innerHTML = '';
    if (!state.catalog.length) {
      el.gameGrid.innerHTML =
        '<p class="muted">No game packs found. Run <code>python3 tools/build_web.py</code> to bundle games.</p>';
      return;
    }

    for (const game of state.catalog) {
      const hasSave = !!getLocalSave(game.id);
      const card = document.createElement('article');
      card.className = 'game-card';
      card.style.setProperty('--card-accent', game.accent || '#f5b841');

      card.innerHTML = `
        <div class="game-card__media" role="button" tabindex="0" aria-label="Play ${escapeHtml(game.title)}">
          <img class="game-card__cover" src="${escapeHtml(game.cover)}" alt="${escapeHtml(game.title)}" loading="lazy" />
          <div class="game-card__badges">
            <span class="badge">${escapeHtml(game.language || 'EN')}</span>
            ${hasSave ? '<span class="badge badge--save">● SAVED GAME</span>' : ''}
          </div>
        </div>
        <div class="game-card__body">
          <div class="game-card__eyebrow">${escapeHtml(game.eyebrow || 'ADVENTURE PACK')}</div>
          <h2 class="game-card__title">${escapeHtml(game.title)}</h2>
          ${game.subtitle ? `<p class="game-card__subtitle">${escapeHtml(game.subtitle)}</p>` : ''}
          ${game.tagline ? `<p class="game-card__tagline">${escapeHtml(game.tagline)}</p>` : '<p class="game-card__tagline"></p>'}
          <div class="game-card__stats">
            <span class="stat-chip">${game.sceneCount} scenes</span>
            <span class="stat-chip">${game.dialogueCount} dialogues</span>
            ${game.hasDuel ? '<span class="stat-chip">⚔ Duel</span>' : ''}
            <span class="stat-chip">${formatSize(game.totalBytes)}</span>
          </div>
          <div class="game-card__actions">
            <button class="btn game-card__play" type="button">
              ${hasSave ? '▶ Continue / Play' : '▶ Play Adventure'}
            </button>
          </div>
        </div>
      `;

      const start = () => {
        el.launcherError.classList.add('hidden');
        launchGame(game);
      };
      card.querySelector('.game-card__play').addEventListener('click', start);
      const media = card.querySelector('.game-card__media');
      media.addEventListener('click', start);
      media.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          start();
        }
      });

      el.gameGrid.appendChild(card);
    }
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  // Modal helpers
  function openModal(modalEl) {
    modalEl.classList.remove('hidden');
    if (state.module) state.module._web_set_input_enabled(0);
  }

  function closeAllModals() {
    el.modalControls.classList.add('hidden');
    el.modalSave.classList.add('hidden');
    if (state.module) state.module._web_set_input_enabled(1);
    if (state.activeGame) el.canvas.focus();
  }

  function refreshSaveModal() {
    if (!state.activeGame) return;
    const raw = getLocalSave(state.activeGame.id);
    if (raw) {
      let info = 'Saved progress stored in this browser.';
      try {
        const parsed = JSON.parse(raw);
        const scene = parsed.scene || '?';
        const items = Array.isArray(parsed.inventory) ? parsed.inventory.length : 0;
        info = `Saved at scene "${scene}" · ${items} inventory item(s).`;
      } catch {
        // fallback text
      }
      el.saveModalStatus.textContent = info;
      el.btnExportSave.disabled = false;
      el.btnDeleteSave.disabled = false;
    } else {
      el.saveModalStatus.textContent = 'No saved progress yet for this game.';
      el.btnExportSave.disabled = true;
      el.btnDeleteSave.disabled = true;
    }
  }

  function fitCanvasToStage() {
    if (!el.canvasFrame || !el.canvas) return;
    const rect = el.canvasFrame.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    if (state.stretchFill && (state.isFullscreen || isCompactLandscape())) {
      el.canvas.style.width = `${Math.floor(rect.width)}px`;
      el.canvas.style.height = `${Math.floor(rect.height)}px`;
      return;
    }
    const aspect = 16 / 9;
    let w = rect.width;
    let h = w / aspect;
    if (h > rect.height) {
      h = rect.height;
      w = h * aspect;
    }
    el.canvas.style.width = `${Math.floor(w)}px`;
    el.canvas.style.height = `${Math.floor(h)}px`;
  }

  function isCompactLandscape() {
    return window.matchMedia && window.matchMedia('(max-height: 500px) and (orientation: landscape)').matches;
  }

  function isIosBrowser() {
    const ua = navigator.userAgent || '';
    const isIos = /iP(hone|ad|od)/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    const isStandalone = window.navigator.standalone === true || (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || (window.matchMedia && window.matchMedia('(display-mode: fullscreen)').matches);
    return isIos && !isStandalone;
  }

  function updateIosScrollPill() {
    if (!el.iosScrollPill) return;
    if (!state.activeGame || !isIosBrowser()) {
      el.iosScrollPill.classList.add('hidden');
      return;
    }
    const landscape = window.innerWidth > window.innerHeight;
    // On iPhone Safari/Chrome landscape, if innerHeight is significantly smaller than screen short side,
    // browser bars are expanded; show the swipe-up pill to collapse them!
    const shortScreen = Math.min(window.screen.width || 0, window.screen.height || 0);
    const barsExpanded = landscape && shortScreen > 0 && window.innerHeight < shortScreen - 42 && window.scrollY < 30;
    el.iosScrollPill.classList.toggle('hidden', !barsExpanded);
  }

  function syncIosScrollMode(active) {
    const enable = !!active && isIosBrowser();
    document.documentElement.classList.toggle('ios-browser-playing', enable);
    document.body.classList.toggle('ios-browser-playing', enable);
    if (!enable) {
      window.scrollTo(0, 0);
    }
    updateIosScrollPill();
  }

  function getFullscreenElement() {
    return document.fullscreenElement || document.webkitFullscreenElement || null;
  }

  function showFsHudTemporarily(ms = 3200) {
    if (!state.isFullscreen && !isCompactLandscape()) return;
    el.playerView.classList.add('is-fs-hud-visible');
    clearTimeout(state.fsHudTimer);
    state.fsHudTimer = setTimeout(() => {
      if (!el.playerBar.matches(':hover')) {
        el.playerView.classList.remove('is-fs-hud-visible');
      }
    }, ms);
  }

  function toggleFloatingHud() {
    const open = el.playerView.classList.toggle('is-fs-hud-visible');
    clearTimeout(state.fsHudTimer);
    if (open) {
      state.fsHudTimer = setTimeout(() => {
        if (!el.playerBar.matches(':hover')) {
          el.playerView.classList.remove('is-fs-hud-visible');
        }
      }, 5000);
    }
  }

  function syncFullscreenUi() {
    const active = !!getFullscreenElement() || state.pseudoFullscreen;
    state.isFullscreen = active;
    el.playerView.classList.toggle('is-fullscreen', active);
    el.btnFullscreen.classList.toggle('is-active', active);
    el.fsHoverZone.classList.toggle('hidden', !active);
    el.btnExitFs.classList.toggle('hidden', !active);
    if (!active) {
      el.playerView.classList.remove('is-fs-hud-visible');
      clearTimeout(state.fsHudTimer);
    }
    requestAnimationFrame(fitCanvasToStage);
    setTimeout(fitCanvasToStage, 120);
    if (state.activeGame) {
      el.canvas.focus();
    }
  }

  function onNativeFullscreenChange() {
    const fsEl = getFullscreenElement();
    if (fsEl) {
      state.nativeFullscreenActive = true;
      state.pseudoFullscreen = false;
      syncFullscreenUi();
      return;
    }
    if (Date.now() - state.fsEnteredAt < 500) {
      // Browser immediately rejected/cancelled native fullscreen -> fall back cleanly to pseudo-fullscreen
      state.nativeFullscreenActive = false;
      state.pseudoFullscreen = true;
    } else {
      // User exited native fullscreen (e.g. Esc)
      state.nativeFullscreenActive = false;
      state.pseudoFullscreen = false;
    }
    syncFullscreenUi();
  }

  function enterFullscreenMode() {
    const target = el.playerView;
    const useTarget = !!(target.requestFullscreen || target.webkitRequestFullscreen);
    const reqTarget = useTarget ? target : document.documentElement;
    const req = reqTarget.requestFullscreen || reqTarget.webkitRequestFullscreen;

    state.fsEnteredAt = Date.now();
    state.nativeFullscreenActive = false;
    state.pseudoFullscreen = true;
    el.playerView.classList.remove('is-fs-hud-visible');
    clearTimeout(state.fsHudTimer);
    setTouchBar(false);
    syncFullscreenUi();

    if (req) {
      try {
        const res = req.call(reqTarget);
        if (res && typeof res.then === 'function') {
          res
            .then(() => {
              if (getFullscreenElement()) {
                state.nativeFullscreenActive = true;
                state.pseudoFullscreen = false;
                syncFullscreenUi();
              }
            })
            .catch(() => {
              syncFullscreenUi();
            });
        }
      } catch {
        syncFullscreenUi();
      }
    }

    if (isIosBrowser()) {
      showToast('iPhone tip: Share → Add to Home Screen for fullscreen without browser bars', 3600);
    } else {
      showToast('Fullscreen — tap ☰ or hover top edge for menu (Esc to exit)', 2400);
    }
  }

  async function exitFullscreenMode() {
    state.pseudoFullscreen = false;
    state.nativeFullscreenActive = false;
    const exit = document.exitFullscreen || document.webkitExitFullscreen;
    if (getFullscreenElement() && exit) {
      try {
        const res = exit.call(document);
        if (res && typeof res.then === 'function') await res;
      } catch {
        // ignore
      }
    }
    syncFullscreenUi();
  }

  function toggleFullscreenMode() {
    if (state.isFullscreen) {
      exitFullscreenMode();
    } else {
      enterFullscreenMode();
    }
  }

  function setTouchBar(open) {
    state.touchBarOpen = open;
    el.touchBar.classList.toggle('hidden', !open);
    el.btnTouchToggle.classList.toggle('is-active', open);
    requestAnimationFrame(fitCanvasToStage);
  }

  function bindEvents() {
    // Prevent browser context menu on right-click so SCUMM secondary verb works
    el.canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    el.canvas.addEventListener('pointerdown', () => {
      resumeWebAudio();
      el.canvas.focus();
      if (el.playerView.classList.contains('is-fs-hud-visible')) {
        el.playerView.classList.remove('is-fs-hud-visible');
      }
    });

    // Two-finger tap on canvas -> SCUMM Secondary Action (Right-Click / Smart Action / Cancel)
    let twoFingerStart = 0;
    el.canvas.addEventListener(
      'touchstart',
      (e) => {
        if (e.touches.length === 2) {
          twoFingerStart = Date.now();
        }
      },
      { passive: true }
    );
    el.canvas.addEventListener(
      'touchend',
      (e) => {
        resumeWebAudio();
        if (twoFingerStart && e.touches.length === 0 && Date.now() - twoFingerStart < 350) {
          twoFingerStart = 0;
          if (state.module) state.module._web_secondary_action();
        }
      },
      { passive: true }
    );

    window.addEventListener('click', () => resumeWebAudio(), { passive: true });
    window.addEventListener('keydown', () => resumeWebAudio(), { passive: true });

    el.btnBack.addEventListener('click', () => returnToLibrary());

    el.btnSave.addEventListener('click', () => {
      if (!state.module) return;
      resumeWebAudio();
      const ok = state.module._web_save_game();
      if (ok) showToast('Game saved to browser storage!');
      el.canvas.focus();
    });

    el.btnLoad.addEventListener('click', () => {
      if (!state.module) return;
      resumeWebAudio();
      state.module._web_load_save();
      el.canvas.focus();
    });

    el.btnHint.addEventListener('click', () => {
      if (!state.module) return;
      resumeWebAudio();
      state.module._web_trigger_hint();
      el.canvas.focus();
    });

    el.btnCrt.addEventListener('click', () => {
      if (!state.module) return;
      state.module._web_toggle_crt();
      el.canvas.focus();
    });

    el.btnMute.addEventListener('click', () => {
      if (!state.module) return;
      resumeWebAudio();
      state.module._web_toggle_mute();
      el.canvas.focus();
    });

    el.btnTouchToggle.addEventListener('click', () => {
      setTouchBar(!state.touchBarOpen);
      el.canvas.focus();
    });

    el.btnControls.addEventListener('click', () => openModal(el.modalControls));

    el.btnSaveIo.addEventListener('click', () => {
      refreshSaveModal();
      openModal(el.modalSave);
    });

    el.btnFullscreen.addEventListener('click', () => {
      toggleFullscreenMode();
    });

    el.btnHudMenu.addEventListener('click', (e) => {
      e.stopPropagation();
      toggleFloatingHud();
    });

    el.btnFillToggle.addEventListener('click', (e) => {
      e.stopPropagation();
      state.stretchFill = !state.stretchFill;
      el.btnFillToggle.classList.toggle('is-active', state.stretchFill);
      fitCanvasToStage();
      showToast(state.stretchFill ? 'Fill screen (stretched)' : '16:9 original aspect', 1600);
    });

    el.btnExitFs.addEventListener('click', () => {
      exitFullscreenMode();
    });

    el.fsHoverZone.addEventListener('mouseenter', () => {
      showFsHudTemporarily(3200);
    });

    el.playerBar.addEventListener('mouseenter', () => {
      if (state.isFullscreen) {
        clearTimeout(state.fsHudTimer);
        el.playerView.classList.add('is-fs-hud-visible');
      }
    });

    el.playerBar.addEventListener('mouseleave', () => {
      if (state.isFullscreen) {
        showFsHudTemporarily(900);
      }
    });

    document.addEventListener('fullscreenchange', onNativeFullscreenChange);
    document.addEventListener('webkitfullscreenchange', onNativeFullscreenChange);

    window.addEventListener('keydown', (e) => {
      if (state.activeGame && e.altKey && e.key === 'Enter') {
        e.preventDefault();
        toggleFullscreenMode();
      } else if (state.pseudoFullscreen && e.key === 'Escape') {
        exitFullscreenMode();
      }
    });

    // Save export / import / delete
    el.btnExportSave.addEventListener('click', () => {
      if (!state.activeGame) return;
      const raw = getLocalSave(state.activeGame.id);
      if (!raw) return;
      const blob = new Blob([raw], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${state.activeGame.id}_save.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('Save exported!');
    });

    el.inputImportSave.addEventListener('change', async (e) => {
      const file = e.target.files?.[0];
      e.target.value = '';
      if (!file || !state.activeGame) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        if (!parsed || typeof parsed !== 'object' || !parsed.scene) {
          throw new Error('Invalid save JSON format.');
        }
        setLocalSave(state.activeGame.id, text);
        hydrateSaveIntoFs(state.activeGame.id);
        if (state.module) {
          state.module._web_refresh_save_status();
          state.module._web_load_save();
        }
        refreshSaveModal();
        closeAllModals();
        showToast('Save imported and loaded!');
      } catch (err) {
        showToast('Invalid save file: ' + (err.message || err), 3200);
      }
    });

    el.btnDeleteSave.addEventListener('click', () => {
      if (!state.activeGame) return;
      deleteLocalSave(state.activeGame.id);
      hydrateSaveIntoFs(state.activeGame.id);
      if (state.module) state.module._web_refresh_save_status();
      refreshSaveModal();
      showToast('Local save deleted.');
    });

    // Touch bar buttons
    el.touchBar.addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (!btn || !state.module) return;
      resumeWebAudio();
      if (btn.dataset.verb !== undefined) {
        state.module._web_quick_verb(Number(btn.dataset.verb));
      } else if (btn.dataset.action === 'secondary') {
        state.module._web_secondary_action();
      } else if (btn.dataset.action === 'skip') {
        state.module._web_skip_speech();
      } else if (btn.dataset.action === 'pause') {
        state.module._web_toggle_pause();
      }
    });

    // Close modals
    document.querySelectorAll('[data-close-modal]').forEach((node) => {
      node.addEventListener('click', closeAllModals);
    });
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && (!el.modalControls.classList.contains('hidden') || !el.modalSave.classList.contains('hidden'))) {
        closeAllModals();
      }
    });

    // Auto-manage touch bar on mobile: visible in portrait, hidden in compact landscape (accessible via ☰ → 📱)
    function syncMobileTouchBar() {
      const coarse = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
      if (coarse) {
        setTouchBar(!isCompactLandscape() && !state.isFullscreen);
      }
      fitCanvasToStage();
    }
    syncMobileTouchBar();
    window.addEventListener('orientationchange', () => setTimeout(() => {
      syncMobileTouchBar();
      updateIosScrollPill();
    }, 160));
    window.addEventListener('resize', () => {
      if (isCompactLandscape()) {
        el.playerView.classList.remove('is-fs-hud-visible');
      }
      fitCanvasToStage();
      updateIosScrollPill();
    });
    window.addEventListener('scroll', () => {
      fitCanvasToStage();
      updateIosScrollPill();
    }, { passive: true });
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', () => {
        fitCanvasToStage();
        updateIosScrollPill();
      });
    }
    if (typeof ResizeObserver !== 'undefined' && el.canvasFrame) {
      new ResizeObserver(() => fitCanvasToStage()).observe(el.canvasFrame);
    }
  }

  async function init() {
    bindEvents();
    try {
      const res = await fetch('packs/catalog.json');
      if (!res.ok) throw new Error(`Failed to load packs/catalog.json (${res.status})`);
      const data = await res.json();
      state.catalog = data.games || [];
      renderCatalog();

      // Deep-link support: ?game=<id>
      const params = new URLSearchParams(window.location.search);
      const requested = params.get('game');
      if (requested) {
        const match = state.catalog.find((g) => g.id === requested || g.dir === requested);
        if (match) {
          launchGame(match);
        }
      }
    } catch (err) {
      console.error(err);
      el.gameGrid.innerHTML = '';
      el.launcherError.textContent =
        'Could not load game catalog. Serve this folder via HTTP (e.g. `python3 tools/serve_web.py`) after running `python3 tools/build_web.py`.';
      el.launcherError.classList.remove('hidden');
    }
  }

  init();
})();
