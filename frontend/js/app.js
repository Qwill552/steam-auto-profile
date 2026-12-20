const state = {
  presets: {},
  currentPresetId: "artwork_2",
  compositionMode: "unified", // unified | per_slot
  activeSlotId: "main",
  isPlaying: true,
  heightCustomizedByUser: false,
  profileTheme: "transparent", // transparent (Dying Light) | default
  hubTheme: localStorage.getItem("sap_hub_theme") === "teto" ? "teto" : "miku", // miku | teto (ТОЛЬКО для хаба)
  inHub: false,
  profileImported: false,
  defaultOutputDir: "",

  height: 550,
  workshopSlotWidth: 150,

  snapGuides: { x: [], y: [] },

  renderJob: {
    jobId: null,
    pollTimer: null,
    status: "idle", // idle | running | done | error
    progress: 0,
    result: null,
  },

  bg: {
    enabled: false,
    asset: null,
    mediaEl: null,
  },

  avatar: {
    avatarUrl: "",
    avatarKind: "image",
    avatarTitle: "",
    frameUrl: "",
    frameTitle: "",
    activeTab: "avatar", // avatar | frame
    pending: null,
    selectedCatalogUrl: "",
  },

  layers: [],
  activeLayer: 0,
  get unified() {
    return this.layers[this.activeLayer] || { asset: null };
  },

  slots: {},

  loopFinder: {
    assetId: null,
    candidates: [],
    selectedIdx: -1,
    loading: false,
  },

  pointsCatalog: {
    query: "",
    nextCursor: "",
    animatedOnly: false,
    loading: false,
  },

  avatarPointsCatalog: {
    query: "",
    nextCursor: "",
    animatedOnly: false,
    loading: false,
    loadedTab: "",
  },
};

const PENCIL_SVG = `
  <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
    <path d="M12.146.854a.5.5 0 0 1 .708 0l2.292 2.292a.5.5 0 0 1 0 .708l-9.5 9.5a.5.5 0 0 1-.168.11l-4 1.5a.5.5 0 0 1-.65-.65l1.5-4a.5.5 0 0 1 .11-.168l9.5-9.5zM11.207 2.5 13.5 4.793 14.793 3.5 12.5 1.207 11.207 2.5zm1.586 3L10.5 3.207 3.7 10.007V11h1.5v1.5h1.007L12.793 5.5z"/>
  </svg>
`;

const els = {
  hubView: document.getElementById("hub-view"),
  hubFluidCanvas: document.getElementById("hub-fluid-canvas"),
  btnHubTheme: document.getElementById("btn-hub-theme"),
  editorView: document.getElementById("editor-view"),
  hubCards: document.getElementById("hub-cards"),
  presetSwitcher: document.getElementById("preset-switcher"),
  tabHoverPreview: document.getElementById("tab-hover-preview"),
  btnBackHub: document.getElementById("btn-back-hub"),
  btnOpenProfileImport: document.getElementById("btn-open-profile-import"),
  btnThemeToggle: document.getElementById("btn-theme-toggle"),
  btnRender: document.getElementById("btn-render"),
  renderMiniStatus: document.getElementById("render-mini-status"),
  miniProgFill: document.getElementById("mini-prog-fill"),
  miniProgText: document.getElementById("mini-prog-text"),
  btnSettingsToggle: document.getElementById("btn-settings-toggle"),
  settingsPopover: document.getElementById("settings-popover"),
  chkSkipHub: document.getElementById("chk-skip-hub"),
  healthDot: document.getElementById("health-dot"),

  profileAvatarTrigger: document.getElementById("profile-avatar-trigger"),
  profileAvatarImg: document.getElementById("profile-avatar-img"),
  profileAvatarVideo: document.getElementById("profile-avatar-video"),
  profileAvatarPlaceholder: document.getElementById("profile-avatar-placeholder"),
  profileAvatarFrameWrap: document.getElementById("profile-avatar-frame-wrap"),
  profileAvatarFrame: document.getElementById("profile-avatar-frame"),
  profileName: document.getElementById("profile-name"),
  profileLocation: document.getElementById("profile-location"),
  profileSummary: document.getElementById("profile-summary"),
  profileLevelNum: document.getElementById("profile-level-num"),
  profileFavBadgeImg: document.getElementById("profile-fav-badge-img"),
  profileFavBadgeFake: document.getElementById("profile-fav-badge-fake"),
  profileFavBadgeName: document.getElementById("profile-fav-badge-name"),
  profileFavBadgeXp: document.getElementById("profile-fav-badge-xp"),
  profileAwardsWrap: document.getElementById("profile-awards-wrap"),
  profileAwardsRow: document.getElementById("profile-awards-row"),
  profileBadgesRow: document.getElementById("profile-badges-row"),
  profileCountsList: document.getElementById("profile-counts-list"),

  showcaseCard: document.getElementById("showcase-card"),
  showcaseStage: document.getElementById("showcase-stage"),
  showcaseTitle: document.getElementById("showcase-title"),
  sideDimsHint: document.getElementById("side-dims-hint"),
  previewCanvas: document.getElementById("preview-canvas"),
  slotsDomLayer: document.getElementById("slots-dom-layer"),
  unifiedEmptyDrop: document.getElementById("unified-empty-drop"),
  stepBgBlock: document.getElementById("step-bg-block"),
  unifiedDropText: document.getElementById("unified-drop-text"),
  layerTools: document.getElementById("layer-tools"),
  layerList: document.getElementById("layer-list"),
  layerUp: document.getElementById("layer-up"),
  layerDown: document.getElementById("layer-down"),
  fileUnifiedUpload: document.getElementById("file-unified-upload"),
  fileSlotUpload: document.getElementById("file-slot-upload"),
  fileStageBg: document.getElementById("file-stage-bg"),
  btnStagePickBg: document.getElementById("btn-stage-pick-bg"),
  bgMissingBanner: document.getElementById("bg-missing-banner"),
  btnBannerPickBg: document.getElementById("btn-banner-pick-bg"),

  compModeTabs: document.getElementById("comp-mode-tabs"),
  btnFitOverlay: document.getElementById("btn-fit-overlay"),
  btnClearMedia: document.getElementById("btn-clear-media"),
  heightResizer: document.getElementById("height-resizer"),
  resizerLabel: document.getElementById("resizer-label"),

  btnOpenBgModal: document.getElementById("btn-open-bg-modal"),
  bgModal: document.getElementById("bg-modal"),
  btnCloseBgModal: document.getElementById("btn-close-bg-modal"),
  btnCancelBgModal: document.getElementById("btn-cancel-bg-modal"),
  btnApplyBgModal: document.getElementById("btn-apply-bg-modal"),
  btnClearBg: document.getElementById("btn-clear-bg"),
  bgImgEl: document.getElementById("bg-img-el"),
  bgVideoEl: document.getElementById("bg-video-el"),
  inputBgQuery: document.getElementById("input-bg-query"),
  btnFetchBg: document.getElementById("btn-fetch-bg"),
  fileBgUpload: document.getElementById("file-bg-upload"),
  btnLoadPointsGallery: document.getElementById("btn-load-points-gallery"),
  pointsGalleryPanel: document.getElementById("points-gallery-panel"),
  inputPointsSearch: document.getElementById("input-points-search"),
  chkPointsAnimOnly: document.getElementById("chk-points-anim-only"),
  btnPointsSearch: document.getElementById("btn-points-search"),
  pointsGalleryStatus: document.getElementById("points-gallery-status"),
  pointsGallery: document.getElementById("points-gallery"),
  btnPointsMore: document.getElementById("btn-points-more"),
  bgStatus: document.getElementById("bg-status"),
  bgModalCard: document.querySelector("#bg-modal .modal-bg-card"),
  bgPreviewStage: document.getElementById("bg-preview-stage"),
  bgPreviewEmpty: document.getElementById("bg-preview-empty"),
  bgPreviewImg: document.getElementById("bg-preview-img"),
  bgPreviewVideo: document.getElementById("bg-preview-video"),
  bgPreviewMeta: document.getElementById("bg-preview-meta"),

  avatarModal: document.getElementById("avatar-modal"),
  avatarModalCard: document.getElementById("avatar-modal-card"),
  avatarTabSwitcher: document.getElementById("avatar-tab-switcher"),
  btnCloseAvatarModal: document.getElementById("btn-close-avatar-modal"),
  inputAvatarQuery: document.getElementById("input-avatar-query"),
  btnFetchAvatar: document.getElementById("btn-fetch-avatar"),
  fileAvatarUpload: document.getElementById("file-avatar-upload"),
  btnLoadAvatarGallery: document.getElementById("btn-load-avatar-gallery"),
  btnClearAvatarItem: document.getElementById("btn-clear-avatar-item"),
  avatarStatus: document.getElementById("avatar-status"),
  avatarPointsGalleryPanel: document.getElementById("avatar-points-gallery-panel"),
  inputAvatarPointsSearch: document.getElementById("input-avatar-points-search"),
  chkAvatarPointsAnimOnly: document.getElementById("chk-avatar-points-anim-only"),
  btnAvatarPointsSearch: document.getElementById("btn-avatar-points-search"),
  avatarPointsGalleryStatus: document.getElementById("avatar-points-gallery-status"),
  avatarPointsGallery: document.getElementById("avatar-points-gallery"),
  btnAvatarPointsMore: document.getElementById("btn-avatar-points-more"),
  avatarPreviewStage: document.getElementById("avatar-preview-stage"),
  avatarPreviewFrameWrap: document.getElementById("avatar-preview-frame-wrap"),
  avatarPreviewFrame: document.getElementById("avatar-preview-frame"),
  avatarPreviewImg: document.getElementById("avatar-preview-img"),
  avatarPreviewVideo: document.getElementById("avatar-preview-video"),
  avatarPreviewPlaceholder: document.getElementById("avatar-preview-placeholder"),
  avatarPreviewAvaName: document.getElementById("avatar-preview-ava-name"),
  avatarPreviewFrameName: document.getElementById("avatar-preview-frame-name"),
  avatarPreviewMeta: document.getElementById("avatar-preview-meta"),
  btnCancelAvatarModal: document.getElementById("btn-cancel-avatar-modal"),
  btnApplyAvatarModal: document.getElementById("btn-apply-avatar-modal"),

  profileImportModal: document.getElementById("profile-import-modal"),
  btnCloseImportModal: document.getElementById("btn-close-import-modal"),
  inputProfileUrl: document.getElementById("input-profile-url"),
  btnDoProfileImport: document.getElementById("btn-do-profile-import"),
  importProfileStatus: document.getElementById("import-profile-status"),
  chkNoImportPrompt: document.getElementById("chk-no-import-prompt"),
  btnSkipProfileImport: document.getElementById("btn-skip-profile-import"),

  // Save Dir Modal before render
  saveDirModal: document.getElementById("save-dir-modal"),
  btnCloseSaveModal: document.getElementById("btn-close-save-modal"),
  btnCancelSaveModal: document.getElementById("btn-cancel-save-modal"),
  inputSaveDir: document.getElementById("input-save-dir"),
  btnBrowseSaveDir: document.getElementById("btn-browse-save-dir"),
  btnConfirmRender: document.getElementById("btn-confirm-render"),

  selectFormat: document.getElementById("select-format"),
  numFps: document.getElementById("num-fps"),
  numMaxMb: document.getElementById("num-max-mb"),
  numWorkshopW: document.getElementById("num-workshop-w"),
  wrapWorkshopW: document.getElementById("wrap-workshop-w"),

  floatingBar: document.getElementById("floating-media-bar"),
  btnTogglePlay: document.getElementById("btn-toggle-play"),
  rangeActiveScale: document.getElementById("range-active-scale"),
  lblScalePct: document.getElementById("lbl-scale-pct"),
  wrapRotCtrl: document.getElementById("wrap-rot-ctrl"),
  rangeActiveRot: document.getElementById("range-active-rot"),
  lblRotDeg: document.getElementById("lbl-rot-deg"),
  wrapFitCtrl: document.getElementById("wrap-fit-ctrl"),
  selectSlotFit: document.getElementById("select-slot-fit"),
  btnOpenFx: document.getElementById("btn-open-fx"),
  fxPopover: document.getElementById("fx-popover"),
  btnCloseFx: document.getElementById("btn-close-fx"),
  rangeFxShadow: document.getElementById("range-fx-shadow"),
  lblFxShadow: document.getElementById("lbl-fx-shadow"),
  colorFxShadow: document.getElementById("color-fx-shadow"),
  rangeFxGlow: document.getElementById("range-fx-glow"),
  lblFxGlow: document.getElementById("lbl-fx-glow"),
  colorFxGlow: document.getElementById("color-fx-glow"),
  btnResetFx: document.getElementById("btn-reset-fx"),
  fbarAnimDivider: document.getElementById("fbar-anim-divider"),
  fbarAnimGroup: document.getElementById("fbar-anim-group"),
  numTrimStart: document.getElementById("num-trim-start"),
  numTrimEnd: document.getElementById("num-trim-end"),
  selectLoopMode: document.getElementById("select-loop-mode"),
  wrapCrossfadeSec: document.getElementById("wrap-crossfade-sec"),
  numCrossfadeSec: document.getElementById("num-crossfade-sec"),
  lblMediaDur: document.getElementById("lbl-media-dur"),
  btnOpenLoopFinder: document.getElementById("btn-open-loop-finder"),
  loopFinderPanel: document.getElementById("loop-finder-panel"),
  btnCloseLoopFinder: document.getElementById("btn-close-loop-finder"),
  lfMinDur: document.getElementById("lf-min-dur"),
  lfMaxDur: document.getElementById("lf-max-dur"),
  btnRunLoopFinder: document.getElementById("btn-run-loop-finder"),
  lfModePills: document.getElementById("lf-mode-pills"),
  lfStatus: document.getElementById("lf-status"),
  lfCandidatesList: document.getElementById("lf-candidates-list"),

  exportModal: document.getElementById("export-modal"),
  modalTitle: document.getElementById("modal-title"),
  modalBody: document.getElementById("modal-body"),
  btnCloseModal: document.getElementById("btn-close-modal"),
};

// ---------------- GIF / WEBP ANIMATOR VIA ImageDecoder ----------------
async function createAnimatedCanvasPlayer(url, mimeType = "image/gif", fallbackW = 480, fallbackH = 270) {
  const offscreen = document.createElement("canvas");
  offscreen.width = fallbackW;
  offscreen.height = fallbackH;
  const octx = offscreen.getContext("2d");

  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const buf = await res.arrayBuffer();
  const decoder = new ImageDecoder({ data: buf, type: mimeType });
  await decoder.tracks.ready;
  const count = decoder.tracks.selectedTrack.frameCount || 1;

  const frames = [];
  let totalMs = 0;
  for (let i = 0; i < count; i++) {
    const decoded = await decoder.decode({ frameIndex: i });
    if (i === 0) {
      offscreen.width = decoded.image.displayWidth || fallbackW;
      offscreen.height = decoded.image.displayHeight || fallbackH;
    }
    const durMs = Math.max(20, Math.round((decoded.image.duration || 41667) / 1000));
    const bmp = await createImageBitmap(decoded.image);
    decoded.image.close();
    frames.push({ bmp, durMs, startMs: totalMs });
    totalMs += durMs;
  }
  decoder.close();

  if (frames.length > 0) {
    octx.drawImage(frames[0].bmp, 0, 0);
  }

  let curKey = "";
  let elapsed = 0;
  let lastTs = performance.now();

  const findFrameIdx = (targetMs) => {
    for (let i = frames.length - 1; i >= 0; i--) {
      if (targetMs >= frames[i].startMs) return i;
    }
    return 0;
  };

  offscreen._totalSec = totalMs / 1000;
  offscreen._tickGif = (
    now,
    trimStartSec = 0,
    trimEndSec = totalMs / 1000,
    loopMode = "direct",
    crossfadeSec = 0.5
  ) => {
    if (!state.isPlaying || frames.length <= 1) {
      lastTs = now;
      return;
    }
    const dt = Math.min(100, now - lastTs);
    lastTs = now;

    const minMs = Math.max(0, (trimStartSec || 0) * 1000);
    const maxMs = Math.min(totalMs, Math.max(minMs + 80, (trimEndSec || totalMs / 1000) * 1000));
    const span = Math.max(80, maxMs - minMs);

    if (loopMode === "boomerang" && span >= 350) {
      const cycle = span * 2;
      elapsed = (elapsed + dt) % cycle;
      const offset = elapsed <= span ? elapsed : cycle - elapsed;
      const idx = findFrameIdx(minMs + offset);
      const key = `b:${idx}`;
      if (key !== curKey) {
        curKey = key;
        octx.clearRect(0, 0, offscreen.width, offscreen.height);
        octx.drawImage(frames[idx].bmp, 0, 0);
      }
      return;
    }

    if (loopMode === "crossfade" && span > 700) {
      const cfMs = Math.min(Math.max(200, (crossfadeSec || 0.5) * 1000), span * 0.42);
      const bodySpan = Math.max(120, span - cfMs);
      elapsed = (elapsed + dt) % bodySpan;
      const mainIdx = findFrameIdx(minMs + cfMs + elapsed);

      if (elapsed >= bodySpan - cfMs) {
        const t = Math.max(0, Math.min(1, (elapsed - (bodySpan - cfMs)) / cfMs));
        const alpha = 0.5 - 0.5 * Math.cos(Math.PI * t);
        const headIdx = findFrameIdx(minMs + t * cfMs);
        octx.clearRect(0, 0, offscreen.width, offscreen.height);
        octx.globalAlpha = 1;
        octx.drawImage(frames[mainIdx].bmp, 0, 0);
        octx.globalAlpha = alpha;
        octx.drawImage(frames[headIdx].bmp, 0, 0);
        octx.globalAlpha = 1;
        curKey = `c:${mainIdx}:${headIdx}:${Math.round(alpha * 40)}`;
      } else {
        const key = `d:${mainIdx}`;
        if (key !== curKey) {
          curKey = key;
          octx.clearRect(0, 0, offscreen.width, offscreen.height);
          octx.drawImage(frames[mainIdx].bmp, 0, 0);
        }
      }
      return;
    }

    elapsed = (elapsed + dt) % span;
    const idx = findFrameIdx(minMs + elapsed);
    const key = `d:${idx}`;
    if (key !== curKey) {
      curKey = key;
      octx.clearRect(0, 0, offscreen.width, offscreen.height);
      octx.drawImage(frames[idx].bmp, 0, 0);
    }
  };

  return offscreen;
}

async function createGifCanvasPlayer(asset) {
  return createAnimatedCanvasPlayer(asset.preview_url, "image/gif", asset.width, asset.height);
}

function createPreviewMediaEl(asset) {
  return new Promise(async (resolve) => {
    if (asset.media_kind === "video") {
      const v = document.createElement("video");
      v.src = asset.preview_url;
      v.loop = true;
      v.muted = true;
      v.playsInline = true;
      v.autoplay = state.isPlaying;
      v.onloadeddata = () => {
        if (state.isPlaying) v.play().catch(() => {});
        resolve(v);
      };
      v.onerror = () => resolve(null);
      return;
    }

    if (asset.is_animated && asset.media_kind === "gif" && "ImageDecoder" in window) {
      try {
        const gifCanvas = await createGifCanvasPlayer(asset);
        resolve(gifCanvas);
        return;
      } catch {
        // fallback
      }
    }

    const img = new Image();
    img.src = asset.preview_url;
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
  });
}

// Геометрия использует реальные зазоры Steam, измеренные в presets.py
function getActiveGeometry() {
  const p = state.presets[state.currentPresetId];
  if (!p) return null;
  const h = Number(state.height) || p.default_height;
  const wSlot = Number(state.workshopSlotWidth) || 150;
  const gx = p.id === "workshop_5" ? Math.round(4 * wSlot / 122.4) : p.gap_x;
  const gy = p.gap_y;

  if (p.id === "workshop_5") {
    const slots = Array.from({ length: 5 }, (_, i) => ({
      id: `slot_${i + 1}`,
      label: `Полоса ${i + 1}`,
      x: i * (wSlot + gx),
      y: 0,
      width: wSlot,
      height: h,
    }));
    return { ...p, totalWidth: wSlot * 5 + gx * 4, height: h, slots };
  }
  if (p.id === "featured_1") {
    return {
      ...p,
      totalWidth: p.total_width,
      height: h,
      slots: [{ ...p.slots[0], height: h }],
    };
  }
  if (p.id === "artwork_2") {
    return {
      ...p,
      totalWidth: 506 + gx + 100,
      height: h,
      slots: [
        { id: "main", label: "506 px", x: 0, y: 0, width: 506, height: h },
        { id: "side_1", label: "100 px", x: 506 + gx, y: 0, width: 100, height: h },
      ],
    };
  }

  const smallH = Math.max(60, Math.floor((h - 2 * gy) / 3));
  const totalH = smallH * 3 + 2 * gy;
  return {
    ...p,
    totalWidth: 506 + gx + 100,
    height: totalH,
    slots: [
      { id: "main", label: "506 px", x: 0, y: 0, width: 506, height: totalH },
      { id: "side_1", label: "100 px", x: 506 + gx, y: 0, width: 100, height: smallH },
      { id: "side_2", label: "100 px", x: 506 + gx, y: smallH + gy, width: 100, height: smallH },
      { id: "side_3", label: "100 px", x: 506 + gx, y: (smallH + gy) * 2, width: 100, height: smallH },
    ],
  };
}

async function uploadMediaFile(file) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch("/api/upload", { method: "POST", body: fd });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Ошибка загрузки файла");
  return data;
}

function getBackgroundGeometry() {
  const asset = state.bg.asset;
  // Первая витрина Steam: центр фона − 465, шапка 224 + 16 + 15 + рамка 1.
  // Размер окна, прокрутка и переносы текста в редакторе не влияют на экспорт.
  const workshop = state.currentPresetId === "workshop_5";
  // В Steam 5 полос занимают 628 px с четырьмя промежутками по 4 px.
  const scale = workshop ? getActiveGeometry().totalWidth / 628 : 1;
  const scaledW = Math.round(1920 * scale);
  return {
    scale, scaledW,
    scaledH: asset ? Math.round(scaledW * asset.height / asset.width) : 1080,
    offsetX: workshop ? Math.round(496 * scale) : 495,
    offsetY: workshop ? Math.round(380 * scale) : 256,
  };
}

function getBgBottomHeightLimit() {
  if (!state.bg.enabled || !state.bg.asset) return null;
  const align = getBackgroundGeometry();
  return Math.max(200, Math.round(align.scaledH - align.offsetY));
}

function autoAdjustHeightForContent(asset) {
  if (state.heightCustomizedByUser) return;
  const geom = getActiveGeometry();
  if (!geom) return;

  const bgBottom = getBgBottomHeightLimit();
  const maxBgH = bgBottom ? Math.min(1400, bgBottom) : 960;

  if (bgBottom && geom.prefers_background) {
    state.height = maxBgH;
  } else if (asset) {
    const naturalH = Math.round(geom.totalWidth * (asset.height / Math.max(1, asset.width)));
    if (state.bg.enabled && state.bg.asset) {
      state.height = Math.max(320, Math.min(maxBgH, naturalH));
    } else {
      state.height = Math.max(240, Math.min(960, naturalH));
    }
  } else if (state.bg.enabled && state.bg.asset) {
    state.height = state.currentPresetId === "workshop_5" ? Math.min(520, maxBgH) : maxBgH;
  }
}

function fitUnifiedToShowcase() {
  const geom = getActiveGeometry();
  const asset = state.unified.asset;
  if (!geom || !asset) return;

  const scale = Math.max(geom.totalWidth / asset.width, geom.height / asset.height);
  state.unified.scale = Number(scale.toFixed(4));
  state.unified.x = Math.round((geom.totalWidth - asset.width * state.unified.scale) / 2);
  state.unified.y = Math.round((geom.height - asset.height * state.unified.scale) / 2);
  state.unified.rotation = 0;
  syncFloatingBar();
}

function promoteUnifiedToSlotsIfNeeded() {
  const geom = getActiveGeometry();
  if (!geom || state.layers.length !== 1) return;
  const alreadyHasAny = geom.slots.some((s) => Boolean(state.slots[s.id]?.asset));
  if (alreadyHasAny) return;

  const u = state.unified;
  geom.slots.forEach((s) => {
    const iw = u.asset.width;
    const ih = u.asset.height;
    const baseCover = Math.max(s.width / iw, s.height / ih);
    const relScale = u.scale / Math.max(baseCover, 0.001);
    const drawnW = iw * u.scale;
    const drawnH = ih * u.scale;
    const defaultLeft = s.x + (s.width - drawnW) / 2;
    const defaultTop = s.y + (s.height - drawnH) / 2;

    state.slots[s.id] = {
      asset: u.asset,
      mediaEl: u.mediaEl,
      fit: "cover",
      scale: Number(Math.max(0.15, Math.min(4, relScale)).toFixed(3)),
      offsetX: Math.round(u.x - defaultLeft),
      offsetY: Math.round(u.y - defaultTop),
      trimStart: u.trimStart,
      trimEnd: u.trimEnd,
      loopMode: u.loopMode,
      crossfadeSec: u.crossfadeSec ?? 0.5,
      fxShadow: u.fxShadow || 0,
      fxShadowColor: u.fxShadowColor || "#000000",
      fxGlow: u.fxGlow || 0,
      fxGlowColor: u.fxGlowColor || "#67c1f5",
    };
  });
}

// ---------------- ПРЕВЬЮ ПРИ НАВЕДЕНИИ НА ВКЛАДКУ ----------------
function buildPresetSimulationSvg(presetId) {
  const bg = `
    <defs>
      <linearGradient id="gbg_${presetId}" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#3c1b4d"/>
        <stop offset="50%" stop-color="#193b68"/>
        <stop offset="100%" stop-color="#0e1b2c"/>
      </linearGradient>
    </defs>
    <rect width="290" height="158" fill="url(#gbg_${presetId})"/>
  `;
  const char = `
    <circle cx="135" cy="52" r="22" fill="#8eeaff" opacity="0.92"/>
    <path d="M98,154 Q135,72 172,154 Z" fill="#52c7f7" opacity="0.88"/>
  `;
  if (presetId === "workshop_5") {
    const bars = [0, 1, 2, 3, 4]
      .map((i) => `<rect x="${18 + i * 52}" y="12" width="46" height="134" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.65" stroke-width="1.5"/>`)
      .join("");
    return `<svg viewBox="0 0 290 158" width="100%" height="100%">${bg}${char}${bars}</svg>`;
  }
  if (presetId === "featured_1") {
    return `<svg viewBox="0 0 290 158" width="100%" height="100%">${bg}${char}<rect x="18" y="10" width="254" height="138" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/></svg>`;
  }
  if (presetId === "artwork_2") {
    return `<svg viewBox="0 0 290 158" width="100%" height="100%">${bg}${char}
      <rect x="20" y="10" width="204" height="138" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
      <rect x="228" y="10" width="42" height="138" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
    </svg>`;
  }
  return `<svg viewBox="0 0 290 158" width="100%" height="100%">${bg}${char}
    <rect x="20" y="10" width="204" height="138" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
    <rect x="228" y="10" width="42" height="42" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
    <rect x="228" y="58" width="42" height="42" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
    <rect x="228" y="106" width="42" height="42" rx="2" fill="none" stroke="#67c1f5" stroke-opacity="0.7" stroke-width="1.5"/>
  </svg>`;
}

function showTabHoverPreview(preset, anchorEl) {
  const rect = anchorEl.getBoundingClientRect();
  els.tabHoverPreview.innerHTML = `
    <div class="hover-preview-img">
      <img src="/static/assets/previews/${preset.id}.gif" alt="${preset.title}" />
    </div>
    <div class="hover-preview-title">${preset.title} (${preset.subtitle})</div>
    <div class="hover-preview-desc">${preset.description}</div>
  `;
  const img = els.tabHoverPreview.querySelector(".hover-preview-img img");
  if (img) {
    img.onerror = () => {
      img.parentElement.innerHTML = buildPresetSimulationSvg(preset.id);
    };
  }
  const left = Math.max(12, Math.min(window.innerWidth - 322, rect.left + rect.width / 2 - 155));
  els.tabHoverPreview.style.left = `${left}px`;
  els.tabHoverPreview.classList.remove("hidden");
}

function hideTabHoverPreview() {
  els.tabHoverPreview.classList.add("hidden");
}

// ---------------- HUB ----------------
function buildHubMiniBody(p) {
  if (p.id === "workshop_5") {
    return Array.from({ length: 5 }, () =>
      `<div class="mini-slot-box" style="flex:1"><div class="mini-pencil">✎</div></div>`
    ).join("");
  }
  if (p.id === "featured_1") {
    return `<div class="mini-slot-box" style="flex:1"><div class="mini-pencil">✎</div></div>`;
  }
  if (p.id === "artwork_2") {
    return `
      <div class="mini-slot-box" style="flex:1"><div class="mini-pencil">✎</div></div>
      <div class="mini-slot-box" style="width:30px"><div class="mini-pencil">✎</div></div>
    `;
  }
  return `
    <div class="mini-slot-box" style="flex:1"><div class="mini-pencil">✎</div></div>
    <div class="mini-right-col-3">
      <div class="mini-slot-box"><div class="mini-pencil" style="width:11px;height:11px;font-size:7px">✎</div></div>
      <div class="mini-slot-box"><div class="mini-pencil" style="width:11px;height:11px;font-size:7px">✎</div></div>
      <div class="mini-slot-box"><div class="mini-pencil" style="width:11px;height:11px;font-size:7px">✎</div></div>
      <div class="mini-count-32">+ 32</div>
    </div>
  `;
}

const HUB_THEMES_CFG = {
  miku: {
    hueMin: 212,
    hueMax: 236,
    hueCenter: 224,
    hueAmp: 12,
    sat: 88,
    lightDesktop: "38%",
    lightMobile: "52%",
    trailFn: (a) => `rgba(${Math.floor(a * 255)}, ${Math.floor(191 + a * 64)}, 255, ${a})`,
  },
  teto: {
    hueMin: 320,
    hueMax: 350,
    hueCenter: 335,
    hueAmp: 15,
    sat: 85,
    lightDesktop: "32%",
    lightMobile: "48%",
    trailFn: (a) => `rgba(${Math.floor(200 + a * 55)}, ${Math.floor(a * 40)}, ${Math.floor(100 + a * 60)}, ${a})`,
  },
};

const hubCanvasState = {
  initialized: false,
  rafId: null,
  ctx: null,
  width: 0,
  height: 0,
  cols: 0,
  rows: 0,
  step: 14,
  cellSize: 12,
  pixelGrid: [],
  time: 0,
  isMobile: false,
  trailColorCache: [],
  hslCache: {},
  cachedThemeKey: "",
};

function rebuildHubCanvasCaches() {
  const cfg = HUB_THEMES_CFG[state.hubTheme] || HUB_THEMES_CFG.miku;
  hubCanvasState.isMobile = window.innerWidth <= 768;
  hubCanvasState.cachedThemeKey = `${state.hubTheme}:${hubCanvasState.isMobile ? "m" : "d"}`;

  hubCanvasState.trailColorCache = [];
  for (let i = 0; i <= 40; i++) {
    hubCanvasState.trailColorCache[i] = cfg.trailFn(i / 40);
  }

  hubCanvasState.hslCache = {};
  const lightness = hubCanvasState.isMobile ? cfg.lightMobile : cfg.lightDesktop;
  for (let h = cfg.hueMin; h <= cfg.hueMax; h++) {
    hubCanvasState.hslCache[h] = `hsl(${h}, ${cfg.sat}%, ${lightness})`;
  }
}

function resizeHubCanvas() {
  const canvas = els.hubFluidCanvas;
  if (!canvas) return;
  const step = hubCanvasState.step;
  hubCanvasState.width = canvas.width = window.innerWidth;
  hubCanvasState.height = canvas.height = window.innerHeight;
  hubCanvasState.ctx.imageSmoothingEnabled = false;
  rebuildHubCanvasCaches();

  const cols = Math.ceil(hubCanvasState.width / step);
  const rows = Math.ceil(hubCanvasState.height / step);
  hubCanvasState.cols = cols;
  hubCanvasState.rows = rows;

  const nextGrid = [];
  for (let x = 0; x < cols; x++) {
    const oldCol = hubCanvasState.pixelGrid[x];
    const col = new Float32Array(rows);
    if (oldCol) {
      for (let y = 0; y < Math.min(oldCol.length, rows); y++) col[y] = oldCol[y];
    }
    nextGrid[x] = col;
  }
  hubCanvasState.pixelGrid = nextGrid;
}

function drawOnHubCanvas(clientX, clientY) {
  if (!state.inHub) return;
  const step = hubCanvasState.step;
  const brushRadius = 6;
  const gx = Math.floor(clientX / step);
  const gy = Math.floor(clientY / step);
  for (let i = -brushRadius; i <= brushRadius; i++) {
    for (let j = -brushRadius; j <= brushRadius; j++) {
      const nx = gx + i;
      const ny = gy + j;
      if (nx >= 0 && nx < hubCanvasState.cols && ny >= 0 && ny < hubCanvasState.rows) {
        const dist = Math.sqrt(i * i + j * j);
        if (dist <= brushRadius) {
          const falloff = Math.min(1.0, (1 - dist / brushRadius) * 2.0);
          hubCanvasState.pixelGrid[nx][ny] = Math.max(hubCanvasState.pixelGrid[nx][ny], falloff);
        }
      }
    }
  }
}

function drawHubCanvasFrame() {
  if (!state.inHub) {
    hubCanvasState.rafId = null;
    return;
  }
  const st = hubCanvasState;
  const ctx = st.ctx;
  const cfg = HUB_THEMES_CFG[state.hubTheme] || HUB_THEMES_CFG.miku;
  st.time += 0.015;
  ctx.clearRect(0, 0, st.width, st.height);

  for (let x = 0; x < st.cols; x++) {
    const col = st.pixelGrid[x];
    for (let y = 0; y < st.rows; y++) {
      const alpha = col[y];
      const baseWave = Math.sin(x * 0.07 + st.time) * Math.cos(y * 0.07 + st.time);
      let bgOpacity = 0.04 + Math.max(0, baseWave) * 0.28;
      if (st.isMobile) bgOpacity *= 1.6;

      if (alpha > 0.01) {
        const index = Math.min(40, Math.max(0, Math.round(alpha * 40)));
        ctx.fillStyle = st.trailColorCache[index];
        ctx.globalAlpha = 1.0;
        col[y] -= 0.025;
      } else {
        const dynamicHue = Math.min(
          cfg.hueMax,
          Math.max(cfg.hueMin, Math.floor(cfg.hueCenter + Math.sin(st.time * 0.5 + x * 0.04) * cfg.hueAmp))
        );
        ctx.fillStyle = st.hslCache[dynamicHue];
        ctx.globalAlpha = bgOpacity;
      }
      ctx.fillRect(x * st.step, y * st.step, st.cellSize, st.cellSize);
    }
  }
  ctx.globalAlpha = 1.0;
  st.rafId = requestAnimationFrame(drawHubCanvasFrame);
}

function initHubFluidCanvas() {
  if (hubCanvasState.initialized || !els.hubFluidCanvas) return;
  hubCanvasState.initialized = true;
  hubCanvasState.ctx = els.hubFluidCanvas.getContext("2d");
  resizeHubCanvas();

  document.addEventListener("mousemove", (e) => drawOnHubCanvas(e.clientX, e.clientY));
  document.addEventListener(
    "touchmove",
    (e) => {
      if (e.touches?.[0]) drawOnHubCanvas(e.touches[0].clientX, e.touches[0].clientY);
    },
    { passive: true }
  );
  document.addEventListener(
    "touchstart",
    (e) => {
      if (e.touches?.[0]) drawOnHubCanvas(e.touches[0].clientX, e.touches[0].clientY);
    },
    { passive: true }
  );
  window.addEventListener("resize", () => {
    if (state.inHub) resizeHubCanvas();
  });
}

function syncHubThemeClasses() {
  document.body.classList.toggle("in-hub", state.inHub);
  document.body.classList.toggle("hub-theme-miku", state.inHub && state.hubTheme === "miku");
  document.body.classList.toggle("hub-theme-teto", state.inHub && state.hubTheme === "teto");
  if (els.btnHubTheme) {
    els.btnHubTheme.title = state.hubTheme === "miku" ? "Тема хаба: Miku (нажмите для Teto)" : "Тема хаба: Teto (нажмите для Miku)";
  }
  if (hubCanvasState.initialized) rebuildHubCanvasCaches();
}

function startHubFluidCanvas() {
  initHubFluidCanvas();
  resizeHubCanvas();
  if (!hubCanvasState.rafId) {
    hubCanvasState.rafId = requestAnimationFrame(drawHubCanvasFrame);
  }
}

function stopHubFluidCanvas() {
  if (hubCanvasState.rafId) {
    cancelAnimationFrame(hubCanvasState.rafId);
    hubCanvasState.rafId = null;
  }
}

function buildHubWireframeFallback(p) {
  return `
    <div class="mini-wireframe-fallback">
      <div class="mini-header-bar">
        <div class="mini-ava"></div>
        <div class="mini-nick"></div>
        <div class="mini-lvl">42</div>
      </div>
      <div class="mini-cols">
        <div class="mini-box">
          <div class="mini-box-head">${p.title}</div>
          <div class="mini-box-body">${buildHubMiniBody(p)}</div>
        </div>
        <div class="mini-side-col">
          <div class="mini-line" style="width:70%"></div>
          <div class="mini-line" style="width:45%"></div>
          <div class="mini-line" style="width:85%"></div>
          <div class="mini-line" style="width:55%"></div>
        </div>
      </div>
    </div>
  `;
}

function renderHubCards() {
  els.hubCards.innerHTML = "";
  Object.values(state.presets).forEach((p) => {
    const card = document.createElement("div");
    card.className = "hub-card";
    const metaParts = [p.subtitle];
    metaParts.push(p.requires_gif ? "Обязательно GIF" : "PNG / GIF");
    if (p.supports_unified) metaParts.push("Авто-нарезка");
    if (p.supports_per_slot) metaParts.push("Разные файлы");
    metaParts.push("Hex-патч 3B→21");

    card.innerHTML = `
      <div class="mini-steam-profile">
        <img class="hub-preview-gif" src="/static/assets/previews/${p.id}.gif" alt="${p.title}" loading="eager" />
        <div class="hub-card-tooltip">
          <div class="hub-tooltip-desc">${p.description}</div>
          <div class="hub-tooltip-meta">${metaParts.join(" · ")}</div>
        </div>
      </div>
      <div class="hub-card-foot">
        <h3>${p.title}</h3>
        <span>${p.subtitle}</span>
      </div>
    `;
    const previewImg = card.querySelector(".hub-preview-gif");
    if (previewImg) {
      previewImg.onerror = () => {
        const fallback = document.createElement("div");
        fallback.innerHTML = buildHubWireframeFallback(p);
        previewImg.replaceWith(fallback.firstElementChild);
      };
    }
    card.onclick = () => openEditor(p.id);
    els.hubCards.appendChild(card);
  });
}

function renderPresetTabs() {
  els.presetSwitcher.innerHTML = "";
  Object.values(state.presets).forEach((p) => {
    const btn = document.createElement("button");
    btn.className = `app-tab ${p.id === state.currentPresetId ? "active" : ""}`;
    btn.textContent = p.title;
    btn.onclick = () => {
      hideTabHoverPreview();
      selectPreset(p.id);
      projects.record();
    };
    btn.onmouseenter = () => showTabHoverPreview(p, btn);
    btn.onmouseleave = hideTabHoverPreview;
    els.presetSwitcher.appendChild(btn);
  });
}

function openHub() {
  state.inHub = true;
  syncHubThemeClasses();
  els.hubView.classList.remove("hidden");
  els.editorView.classList.add("hidden");
  els.presetSwitcher.classList.add("hidden");
  els.btnBackHub.classList.add("hidden");
  els.btnOpenProfileImport.classList.add("hidden");
  els.btnThemeToggle.classList.add("hidden");
  els.btnRender.classList.add("hidden");
  els.renderMiniStatus.classList.add("hidden");
  els.btnSettingsToggle.classList.add("hidden");
  hideTabHoverPreview();
  closePopovers();
  startHubFluidCanvas();
}

function openEditor(presetId, restoring = false) {
  state.inHub = false;
  stopHubFluidCanvas();
  syncHubThemeClasses();
  els.hubView.classList.add("hidden");
  els.editorView.classList.remove("hidden");
  els.presetSwitcher.classList.remove("hidden");
  els.btnBackHub.classList.remove("hidden");
  els.btnOpenProfileImport.classList.remove("hidden");
  els.btnThemeToggle.classList.remove("hidden");
  els.btnRender.classList.remove("hidden");
  els.btnSettingsToggle.classList.remove("hidden");
  if (state.renderJob.status === "running" || state.renderJob.status === "done") {
    els.renderMiniStatus.classList.remove("hidden");
  }
  if (restoring) return;
  selectPreset(presetId || state.currentPresetId);
  projects.begin();

  if (!state.profileImported && localStorage.getItem("sap_no_import_prompt") !== "1") {
    setTimeout(() => {
      if (!els.editorView.classList.contains("hidden") && !state.profileImported) {
        openProfileImportModal();
      }
    }, 120);
  }
}

function selectPreset(presetId) {
  state.currentPresetId = presetId;
  const p = state.presets[presetId];
  if (!p) return;

  if (!p.supports_per_slot && state.compositionMode === "per_slot") {
    state.compositionMode = "unified";
  }

  autoAdjustHeightForContent(state.layers[0]?.asset);

  els.wrapWorkshopW.classList.toggle("hidden", presetId !== "workshop_5");

  els.showcaseTitle.textContent = p.title;
  state.activeSlotId = p.slots[0]?.id || "main";

  renderPresetTabs();
  syncModeUI();
  layoutShowcaseDOM();
  syncFloatingBar();
}

function syncModeUI() {
  const p = state.presets[state.currentPresetId];
  els.compModeTabs.querySelectorAll("button").forEach((b) => {
    const mode = b.dataset.mode;
    b.classList.toggle("active", mode === state.compositionMode);
    if (mode === "per_slot") b.disabled = !p.supports_per_slot;
  });
  els.btnFitOverlay.classList.toggle("hidden", state.compositionMode !== "unified");
}

function getCurrentEditableMediaObj() {
  if (state.compositionMode === "unified") return state.layers[state.activeLayer];
  return state.slots[state.activeSlotId] || null;
}

function syncFloatingBar() {
  const item = getCurrentEditableMediaObj();
  const hasMedia = Boolean(item?.asset);
  const bgAnim = Boolean(state.bg.enabled && state.bg.asset?.is_animated);

  els.floatingBar.classList.toggle("hidden", !hasMedia && !bgAnim);

  if (hasMedia) {
    const pct = Math.round((item.scale || 1) * 100);
    els.rangeActiveScale.max = Math.max(400, pct);
    els.rangeActiveScale.value = pct;
    els.lblScalePct.textContent = pct;

    const isUnified = state.compositionMode === "unified";
    els.wrapRotCtrl.classList.toggle("hidden", !isUnified);
    els.wrapFitCtrl.classList.toggle("hidden", isUnified);

    if (isUnified) {
      els.rangeActiveRot.value = item.rotation || 0;
      els.lblRotDeg.textContent = Math.round(item.rotation || 0);
    } else {
      els.selectSlotFit.value = item.fit || "cover";
    }

    const sh = Math.round(item.fxShadow || 0);
    const gl = Math.round(item.fxGlow || 0);
    els.rangeFxShadow.value = sh;
    els.lblFxShadow.textContent = sh;
    els.colorFxShadow.value = item.fxShadowColor || "#000000";
    els.rangeFxGlow.value = gl;
    els.lblFxGlow.textContent = gl;
    els.colorFxGlow.value = item.fxGlowColor || "#67c1f5";
    els.btnOpenFx.classList.toggle("hidden", false);
    els.btnOpenFx.classList.toggle("active", sh > 0 || gl > 0 || !els.fxPopover.classList.contains("hidden"));
  } else {
    els.btnOpenFx.classList.add("hidden");
    els.fxPopover.classList.add("hidden");
  }

  const isAnim = Boolean(item?.asset?.is_animated);
  const animLayer = state.compositionMode === "unified" && state.layers.some(l => l.asset.is_animated);
  els.btnTogglePlay.classList.toggle("hidden", !isAnim && !bgAnim && !animLayer);
  els.fbarAnimDivider.classList.toggle("hidden", !isAnim);
  els.fbarAnimGroup.classList.toggle("hidden", !isAnim);

  if (isAnim) {
    const dur = item.asset.duration || 5;
    els.lblMediaDur.textContent = `${dur.toFixed(1)}s`;
    els.numTrimStart.value = item.trimStart ?? 0;
    els.numTrimEnd.max = dur;
    els.numTrimEnd.value = item.trimEnd ?? Math.min(dur, 6);
    els.selectLoopMode.value = item.loopMode || "direct";
    els.numCrossfadeSec.value = item.crossfadeSec ?? 0.5;
    els.wrapCrossfadeSec.classList.toggle("hidden", (item.loopMode || "direct") !== "crossfade");

    const canFindLoops = dur >= 4.5;
    els.btnOpenLoopFinder.classList.toggle("hidden", !canFindLoops);
    if (!canFindLoops) {
      els.loopFinderPanel.classList.add("hidden");
      els.btnOpenLoopFinder.classList.remove("active");
    }

    if (state.loopFinder.assetId !== item.asset.asset_id) {
      state.loopFinder.assetId = item.asset.asset_id;
      state.loopFinder.candidates = [];
      state.loopFinder.selectedIdx = -1;
      els.lfCandidatesList.innerHTML = "";
      els.lfStatus.textContent = "Выберите диапазон длительности и нажмите «Найти Топ-5»";
      els.lfMaxDur.value = Math.min(6.0, Math.max(2.0, Number((dur - 0.5).toFixed(1))));
    }
    syncLoopModePills(item.loopMode || "direct");
  } else {
    els.btnOpenLoopFinder.classList.add("hidden");
    els.loopFinderPanel.classList.add("hidden");
    els.btnOpenLoopFinder.classList.remove("active");
  }
}

function syncLoopModePills(mode) {
  els.lfModePills.querySelectorAll("button").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
  els.wrapCrossfadeSec.classList.toggle("hidden", mode !== "crossfade");
}

function scheduleBakedLoopPreview(item, immediate = false) {
  if (!item?.asset || item.asset.media_kind !== "video") return;

  const dur = item.asset.duration || 5;
  const start = Math.max(0, Number(item.trimStart) || 0);
  const end = Math.min(dur, Math.max(start + 0.25, Number(item.trimEnd) || dur));
  const mode = item.loopMode || "direct";
  const cf = Math.max(0.2, Math.min(2.0, Number(item.crossfadeSec) || 0.5));

  // Для direct и crossfade используем нативное Dual-<video> в 100% оригинальном качестве!
  // Запекаем на сервере (CRF 15 MP4 / WebP) только boomerang (видео не играет назад само).
  if (mode !== "boomerang") {
    clearTimeout(item._bakeTimer);
    item._bakedKey = "";
    if (item.bakedLoopEl?.tagName === "VIDEO") item.bakedLoopEl.pause();
    item.bakedLoopEl = null;
    return;
  }

  const key = `${item.asset.asset_id}|${start.toFixed(2)}|${end.toFixed(2)}|${mode}|${cf.toFixed(2)}`;
  if (item._bakedKey === key && item.bakedLoopEl) return;

  item._bakedKey = key;
  clearTimeout(item._bakeTimer);
  item._bakeTimer = setTimeout(async () => {
    try {
      const res = await fetch("/api/media/preview-loop", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          asset_id: item.asset.asset_id,
          trim_start: start,
          trim_end: end,
          loop_mode: mode,
          crossfade_sec: cf,
        }),
      });
      if (!res.ok) return;
      const data = await res.json();
      if (item._bakedKey !== key) return;

      let bakedPlayer = null;
      if (data.media_kind === "video") {
        bakedPlayer = await createPreviewMediaEl({
          media_kind: "video",
          is_animated: true,
          preview_url: data.preview_url,
          width: item.asset.width,
          height: item.asset.height,
        });
      } else if ("ImageDecoder" in window) {
        bakedPlayer = await createAnimatedCanvasPlayer(
          data.preview_url,
          "image/webp",
          item.asset.width,
          item.asset.height
        );
      }
      if (item._bakedKey === key && bakedPlayer) {
        item.bakedLoopEl = bakedPlayer;
      }
    } catch {
      // fallback на буфер кадров в канвасе
    }
  }, immediate ? 0 : 160);
}

function _ensureDualVideoState(mediaEl) {
  if (mediaEl._dual) return mediaEl._dual;
  const clone = document.createElement("video");
  clone.src = mediaEl.currentSrc || mediaEl.src;
  clone.muted = true;
  clone.playsInline = true;
  clone.preload = "auto";
  clone.loop = false;
  clone.load();

  mediaEl.loop = false;
  mediaEl._dual = {
    active: mediaEl,
    standby: clone,
    key: "",
    standbyReady: false,
  };
  return mediaEl._dual;
}

function drawLoopingMediaFrame(ctx, mediaEl, dx, dy, dw, dh, now, cfg) {
  if (!mediaEl) return;
  if (mediaEl.tagName !== "VIDEO" || mediaEl.readyState < 2) {
    ctx.drawImage(mediaEl, dx, dy, dw, dh);
    return;
  }

  const dur = mediaEl.duration || 0;
  if (dur <= 0.2) {
    ctx.drawImage(mediaEl, dx, dy, dw, dh);
    return;
  }

  const start = Math.max(0, Number(cfg.trimStart) || 0);
  const end = Math.min(dur, Math.max(start + 0.15, Number(cfg.trimEnd) || dur));
  const segDur = Math.max(0.15, end - start);
  const mode = cfg.loopMode || "direct";
  const cf = Math.min(Math.max(0.2, Number(cfg.crossfadeSec) || 0.5), segDur * 0.42);

  // Если это необрезанный обычный цикл — отдаём нативному <video loop>
  if (mode === "direct" && start <= 0.05 && end >= dur - 0.1) {
    if (!mediaEl.loop) mediaEl.loop = true;
    if (state.isPlaying && mediaEl.paused) mediaEl.play().catch(() => {});
    if (!state.isPlaying && !mediaEl.paused) mediaEl.pause();
    ctx.drawImage(mediaEl, dx, dy, dw, dh);
    return;
  }

  const dual = _ensureDualVideoState(mediaEl);
  const key = `${start.toFixed(2)}|${end.toFixed(2)}|${mode}|${cf.toFixed(2)}`;
  if (dual.key !== key) {
    dual.key = key;
    dual.standbyReady = false;
    dual.standby.pause();
    dual.standby.currentTime = start;
    if (dual.active.currentTime < start || dual.active.currentTime >= end) {
      dual.active.currentTime = start;
    }
  }

  const act = dual.active;
  const stb = dual.standby;

  if (!state.isPlaying) {
    if (!act.paused) act.pause();
    if (!stb.paused) stb.pause();
  } else if (act.paused && !act.seeking) {
    act.play().catch(() => {});
  }

  // Заранее в фоне декодируем стартовый кадр на скрытом standby-<video>
  if (!dual.standbyReady && act.currentTime >= start + 0.08 && act.currentTime < end - cf - 0.05) {
    if (!stb.paused) stb.pause();
    stb.currentTime = start;
    dual.standbyReady = true;
  }

  // Fallback-бумеранг, пока MP4 с сервера ещё не долетел
  if (mode === "boomerang" && segDur >= 0.4) {
    if (act.currentTime < start - 0.04 || act.currentTime >= end) {
      act.currentTime = start;
    }
    ctx.drawImage(act, dx, dy, dw, dh);
    return;
  }

  // Плавный переход (Кроссфейд): Dual-<video> в 100% оригинальном разрешении + Cosine S-Curve
  if (mode === "crossfade" && segDur > 0.7) {
    if (act.currentTime < start - 0.04) {
      act.currentTime = start;
    }
    const ct = act.currentTime;
    const fadeStart = end - cf;

    ctx.drawImage(act, dx, dy, dw, dh);

    if (ct >= fadeStart && dual.standbyReady && !stb.seeking && stb.readyState >= 2) {
      if (state.isPlaying && stb.paused) {
        stb.play().catch(() => {});
      }
      const t = Math.max(0, Math.min(1, (ct - fadeStart) / cf));
      const alpha = 0.5 - 0.5 * Math.cos(Math.PI * t);
      ctx.save();
      ctx.globalAlpha *= alpha;
      ctx.drawImage(stb, dx, dy, dw, dh);
      ctx.restore();
    }

    if (ct >= end - 0.025) {
      if (dual.standbyReady && !stb.seeking && stb.readyState >= 2) {
        if (state.isPlaying && stb.paused) stb.play().catch(() => {});
        act.pause();
        dual.active = stb;
        dual.standby = act;
        dual.standbyReady = false;
      } else {
        act.currentTime = start;
      }
    }
    return;
  }

  // Обычный обрезанный цикл через Dual-<video> без фриза на seek
  if (act.currentTime < start - 0.04) {
    act.currentTime = start;
  }
  ctx.drawImage(act, dx, dy, dw, dh);
  if (act.currentTime >= end - 0.025) {
    if (dual.standbyReady && !stb.seeking && stb.readyState >= 2) {
      if (state.isPlaying) stb.play().catch(() => {});
      act.pause();
      dual.active = stb;
      dual.standby = act;
      dual.standbyReady = false;
    } else {
      act.currentTime = start;
    }
  }
  void now;
}

// ---------------- RENDERING STEAM SLOTS & CANVAS ----------------
function layoutShowcaseDOM(snapNote = "") {
  const geom = getActiveGeometry();
  if (!geom) return;

  if (els.sideDimsHint) els.sideDimsHint.textContent = `${geom.totalWidth}×${geom.height}`;
  els.resizerLabel.textContent = snapNote
    ? `Высота: ${geom.height} px · ${snapNote}`
    : `Высота: ${geom.height} px (потяните)`;
  els.heightResizer.classList.toggle("snapped", Boolean(snapNote));

  const workshop = geom.id === "workshop_5";
  const displayScale = workshop ? 628 / geom.totalWidth : 1;
  document.getElementById("workshop-head").classList.toggle("hidden", !workshop);
  const dispW = Math.round(geom.totalWidth * displayScale);
  const dispH = Math.round(geom.height * displayScale);

  els.previewCanvas.width = geom.totalWidth;
  els.previewCanvas.height = geom.height;
  els.previewCanvas.style.width = `${dispW}px`;
  els.previewCanvas.style.height = `${dispH}px`;

  els.showcaseStage.classList.toggle("artwork", geom.category === "artwork");
  syncLayerTools();
  const isUnified = state.compositionMode === "unified";
  const hasBg = Boolean(state.bg.enabled && state.bg.asset);
  const hasUnifiedAsset = Boolean(state.unified.asset);

  els.previewCanvas.classList.toggle("is-waiting-file", isUnified && !hasUnifiedAsset);

  const needBgBanner = geom.prefers_background && !hasBg && (hasUnifiedAsset || Object.keys(state.slots).length > 0);
  els.bgMissingBanner.classList.toggle("hidden", !needBgBanner);

  const showUnifiedEmpty = isUnified && !hasUnifiedAsset && !hasBg;
  els.unifiedEmptyDrop.classList.toggle("hidden", !showUnifiedEmpty);
  els.stepBgBlock.classList.toggle("hidden", !geom.prefers_background);
  els.unifiedDropText.textContent = geom.prefers_background
    ? "Шаг 2: Нажмите куда угодно или перетащите вырезанный PNG / GIF / видео"
    : "Нажмите по всей области витрины или перетащите видео / GIF";

  els.slotsDomLayer.style.width = `${dispW}px`;
  els.slotsDomLayer.style.height = `${dispH}px`;
  els.slotsDomLayer.innerHTML = "";

  const isFourEmpty =
    !isUnified &&
    geom.id === "artwork_4" &&
    !hasBg &&
    !geom.slots.some((s) => state.slots[s.id]?.asset);

  geom.slots.forEach((s, idx) => {
    const el = document.createElement("div");
    el.dataset.slotId = s.id;
    const assigned = Boolean(state.slots[s.id]?.asset);
    const isEmptySlot = !isUnified && !assigned && !hasBg;

    el.className = `steam-openslot ${geom.id === "workshop_5" ? "is-workshop" : ""} ${
      isEmptySlot ? "is-empty" : "is-filled"
    } ${isUnified ? "is-unified" : ""} ${!isUnified && state.activeSlotId === s.id ? "active" : ""}`;

    let slotY = s.y;
    let slotH = s.height;
    if (isFourEmpty && idx > 0) {
      slotH = 79;
      slotY = (idx - 1) * (79 + 13);
    }

    el.style.left = `${workshop ? idx * 126.4 : s.x}px`;
    el.style.top = `${slotY * displayScale}px`;
    el.style.width = `${workshop ? 122.4 : s.width}px`;
    el.style.height = `${slotH * displayScale}px`;

    if (!isUnified) {
      el.innerHTML = `<span class="steam-pencil-btn" title="Выбрать или заменить файл">${PENCIL_SVG}</span>`;
      el.onclick = (e) => {
        state.activeSlotId = s.id;
        projects.select();
        layoutShowcaseDOM();
        syncFloatingBar();
        if (!state.slots[s.id]?.asset || e.target.closest(".steam-pencil-btn")) {
          els.fileSlotUpload.click();
        }
      };
    } else if (isUnified && hasBg && !hasUnifiedAsset) {
      el.style.pointerEvents = "auto";
      el.style.cursor = "pointer";
      const pencilIdx = geom.id === "workshop_5" ? 2 : 0;
      if (idx === pencilIdx) {
        el.innerHTML = `
          <span class="steam-pencil-btn" style="opacity:1" title="Добавить вырезанный PNG, видео или GIF">${PENCIL_SVG}</span>
        `;
      }
      el.onclick = () => els.fileUnifiedUpload.click();
    }

    els.slotsDomLayer.appendChild(el);
  });

  if (isFourEmpty && geom.slots.length === 4) {
    const countBox = document.createElement("div");
    countBox.className = "steam-screenshot-count";
    const rightX = geom.slots[1].x * displayScale;
    const rightW = geom.slots[1].width * displayScale;
    const topY = 3 * (79 + 13) * displayScale;
    countBox.style.left = `${rightX}px`;
    countBox.style.top = `${topY}px`;
    countBox.style.width = `${rightW}px`;
    countBox.style.height = `${57 * displayScale}px`;
    countBox.textContent = "+ 32";
    els.slotsDomLayer.appendChild(countBox);
  }
}

function drawLayerWithFx(ctx, drawFn, cfg) {
  const sh = Math.max(0, Number(cfg?.fxShadow) || 0);
  const gl = Math.max(0, Number(cfg?.fxGlow) || 0);
  if (sh < 0.2 && gl < 0.2) {
    drawFn();
    return;
  }
  if (gl >= 0.2) {
    ctx.save();
    ctx.shadowColor = cfg.fxGlowColor || "#67c1f5";
    ctx.shadowBlur = gl;
    ctx.shadowOffsetX = 0;
    ctx.shadowOffsetY = 0;
    drawFn();
    ctx.restore();
  }
  if (sh >= 0.2) {
    ctx.save();
    ctx.shadowColor = cfg.fxShadowColor || "#000000";
    ctx.shadowBlur = sh;
    const off = Math.max(2, Math.round(sh * 0.28));
    ctx.shadowOffsetX = off;
    ctx.shadowOffsetY = off;
    drawFn();
    ctx.restore();
  } else {
    drawFn();
  }
}

function drawPreviewFrame(now) {
  const geom = getActiveGeometry();
  if (!geom) {
    requestAnimationFrame(drawPreviewFrame);
    return;
  }

  if (state.bg.mediaEl?._tickGif) {
    state.bg.mediaEl._tickGif(now, 0, state.bg.asset?.duration || 10, "direct", 0.5);
  }
  const visible = state.compositionMode === "unified" ? state.layers : Object.values(state.slots);
  visible.forEach((s) => {
    if (s.bakedLoopEl?._tickGif) {
      s.bakedLoopEl._tickGif(now, 0, s.bakedLoopEl._totalSec || 5, "direct", 0.5);
    } else if (s.mediaEl?._tickGif) {
      s.mediaEl._tickGif(now, s.trimStart, s.trimEnd, s.loopMode, s.crossfadeSec);
    }
  });

  const ctx = els.previewCanvas.getContext("2d");
  ctx.clearRect(0, 0, geom.totalWidth, geom.height);

  const align = getBackgroundGeometry();

  const drawBgInRect = (targetX, targetY, srcOffsetX, srcOffsetY) => {
    if (!state.bg.enabled || !state.bg.mediaEl || !state.bg.asset) return;
    if (state.bg.mediaEl.tagName === "VIDEO" && state.bg.mediaEl.readyState < 2) return;
    ctx.fillStyle = "#1b2838";
    ctx.fillRect(0, 0, geom.totalWidth, geom.height);
    const drawX = targetX - (align.offsetX + srcOffsetX);
    const drawY = targetY - (align.offsetY + srcOffsetY);
    ctx.drawImage(state.bg.mediaEl, drawX, drawY, align.scaledW, align.scaledH);
  };

  if (state.compositionMode === "unified") {
    drawBgInRect(0, 0, 0, 0);
    for (const layer of state.layers) {
      const drawEl = layer.bakedLoopEl || layer.mediaEl;
      const w = layer.asset.width * layer.scale;
      const h = layer.asset.height * layer.scale;
      ctx.save();
      ctx.translate(layer.x + w / 2, layer.y + h / 2);
      ctx.rotate((layer.rotation * Math.PI) / 180);
      drawLayerWithFx(
        ctx,
        () => {
          if (layer.bakedLoopEl) {
            if (drawEl.tagName === "VIDEO") {
              if (state.isPlaying && drawEl.paused) drawEl.play().catch(() => {});
              if (!state.isPlaying && !drawEl.paused) drawEl.pause();
            }
            ctx.drawImage(drawEl, -w / 2, -h / 2, w, h);
          } else {
            drawLoopingMediaFrame(ctx, drawEl, -w / 2, -h / 2, w, h, now, layer);
          }
        },
        layer
      );
      ctx.restore();
    }
  } else {
    geom.slots.forEach((s) => {
      ctx.save();
      ctx.beginPath();
      ctx.rect(s.x, s.y, s.width, s.height);
      ctx.clip();

      drawBgInRect(s.x, s.y, s.x, s.y);

      const assign = state.slots[s.id];
      const drawEl = assign?.bakedLoopEl || assign?.mediaEl;
      if (drawEl && assign?.asset) {
        const iw = assign.asset.width;
        const ih = assign.asset.height;
        const baseScale =
          assign.fit === "contain"
            ? Math.min(s.width / iw, s.height / ih)
            : Math.max(s.width / iw, s.height / ih);
        const effScale = baseScale * (assign.scale || 1);
        const sw = iw * effScale;
        const sh = ih * effScale;
        const dx = s.x + (s.width - sw) / 2 + (assign.offsetX || 0);
        const dy = s.y + (s.height - sh) / 2 + (assign.offsetY || 0);
        drawLayerWithFx(
          ctx,
          () => {
            if (assign.bakedLoopEl) {
              if (drawEl.tagName === "VIDEO") {
                if (state.isPlaying && drawEl.paused) drawEl.play().catch(() => {});
                if (!state.isPlaying && !drawEl.paused) drawEl.pause();
              }
              ctx.drawImage(drawEl, dx, dy, sw, sh);
            } else {
              drawLoopingMediaFrame(ctx, drawEl, dx, dy, sw, sh, now, assign);
            }
          },
          assign
        );
      }
      ctx.restore();
    });
  }

  // Прозрачные реальные зазоры между всеми слотами (включая 5 полос мастерской и 2/4 слотов)
  if (geom.slots.length > 1) {
    if (geom.id === "workshop_5") {
      for (let i = 0; i < geom.slots.length - 1; i++) {
        const gxStart = geom.slots[i].x + geom.slots[i].width;
        const gxW = geom.slots[i + 1].x - gxStart;
        if (gxW > 0) ctx.clearRect(gxStart, 0, gxW, geom.height);
      }
    } else {
      const gxStart = geom.slots[0].x + geom.slots[0].width;
      const gxW = geom.slots[1].x - gxStart;
      if (gxW > 0) ctx.clearRect(gxStart, 0, gxW, geom.height);
      if (geom.slots.length === 4) {
        const sx = geom.slots[1].x;
        const sw = geom.slots[1].width;
        const g1y = geom.slots[1].y + geom.slots[1].height;
        const g1h = geom.slots[2].y - g1y;
        const g2y = geom.slots[2].y + geom.slots[2].height;
        const g2h = geom.slots[3].y - g2y;
        if (g1h > 0) ctx.clearRect(sx, g1y, sw, g1h);
        if (g2h > 0) ctx.clearRect(sx, g2y, sw, g2h);
      }
    }
  }

  if (state.snapGuides.x.length || state.snapGuides.y.length) {
    ctx.save();
    ctx.strokeStyle = "#ff4fd8";
    ctx.lineWidth = 1.5;
    state.snapGuides.x.forEach((gx) => {
      const px = Math.max(1, Math.min(geom.totalWidth - 1, gx));
      ctx.beginPath();
      ctx.moveTo(px, 0);
      ctx.lineTo(px, geom.height);
      ctx.stroke();
    });
    state.snapGuides.y.forEach((gy) => {
      const py = Math.max(1, Math.min(geom.height - 1, gy));
      ctx.beginPath();
      ctx.moveTo(0, py);
      ctx.lineTo(geom.totalWidth, py);
      ctx.stroke();
    });
    ctx.restore();
  }

  requestAnimationFrame(drawPreviewFrame);
}

// ---------------- PHOTOSHOP МАГНИТ И ПЕРЕТАСКИВАНИЕ ----------------
function computeUnifiedSnap(rawX, rawY, drawnW, drawnH, geom) {
  const THRESH = 10;
  const xGuides = [];
  const yGuides = [];

  const xTargets = [
    [0, 0],
    [geom.totalWidth - drawnW, geom.totalWidth],
    [(geom.totalWidth - drawnW) / 2, geom.totalWidth / 2],
  ];
  geom.slots.forEach((s) => {
    xTargets.push([s.x, s.x]);
    xTargets.push([s.x + s.width - drawnW, s.x + s.width]);
  });

  let bestX = rawX;
  let bestDx = THRESH + 1;
  let bestXGuide = null;
  for (const [tx, gx] of xTargets) {
    const d = Math.abs(rawX - tx);
    if (d < bestDx) {
      bestDx = d;
      bestX = tx;
      bestXGuide = gx;
    }
  }
  if (bestDx <= THRESH && bestXGuide !== null) xGuides.push(bestXGuide);

  const yTargets = [
    [0, 0],
    [geom.height - drawnH, geom.height],
    [(geom.height - drawnH) / 2, geom.height / 2],
  ];
  const bgBottom = getBgBottomHeightLimit();
  if (bgBottom && bgBottom <= geom.height + 20) {
    yTargets.push([bgBottom - drawnH, bgBottom]);
  }

  let bestY = rawY;
  let bestDy = THRESH + 1;
  let bestYGuide = null;
  for (const [ty, gy] of yTargets) {
    const d = Math.abs(rawY - ty);
    if (d < bestDy) {
      bestDy = d;
      bestY = ty;
      bestYGuide = gy;
    }
  }
  if (bestDy <= THRESH && bestYGuide !== null) yGuides.push(bestYGuide);

  state.snapGuides = { x: xGuides, y: yGuides };
  return { x: bestX, y: bestY };
}

function setMediaScale(item, scale) {
  if (!item?.asset) return;
  if (state.compositionMode === "unified") {
    item.x += item.asset.width * (item.scale - scale) / 2;
    item.y += item.asset.height * (item.scale - scale) / 2;
  }
  item.scale = scale;
}

function setupDirectManipulation() {
  let dragging = false;
  let lastClientX = 0;
  let lastClientY = 0;
  let freeX = 0;
  let freeY = 0;

  const startDrag = (clientX, clientY) => {
    if (state.compositionMode === "unified" && !state.unified.asset) {
      els.fileUnifiedUpload.click();
      return;
    }
    if (state.compositionMode === "per_slot" && !state.slots[state.activeSlotId]?.asset) {
      return;
    }
    dragging = true;
    lastClientX = clientX;
    lastClientY = clientY;
    if (state.compositionMode === "unified") {
      freeX = state.unified.x;
      freeY = state.unified.y;
    } else {
      const assign = state.slots[state.activeSlotId];
      freeX = assign?.offsetX || 0;
      freeY = assign?.offsetY || 0;
    }
  };

  els.previewCanvas.addEventListener("mousedown", (e) => startDrag(e.clientX, e.clientY));
  els.slotsDomLayer.addEventListener("mousedown", (e) => {
    if (e.target.closest(".steam-pencil-btn")) return;
    if (state.compositionMode !== "per_slot") return;
    const slot = e.target.closest("[data-slot-id]");
    if (!slot || !state.slots[slot.dataset.slotId]?.asset) return;
    state.activeSlotId = slot.dataset.slotId;
    projects.select();
    els.slotsDomLayer.querySelector(".active")?.classList.remove("active");
    slot.classList.add("active");
    syncFloatingBar();
    startDrag(e.clientX, e.clientY);
  });

  window.addEventListener("mousemove", (e) => {
    if (!dragging) return;
    const rect = els.previewCanvas.getBoundingClientRect();
    const k = els.previewCanvas.width / Math.max(rect.width, 1);
    const dx = (e.clientX - lastClientX) * k;
    const dy = (e.clientY - lastClientY) * k;
    lastClientX = e.clientX;
    lastClientY = e.clientY;
    freeX += dx;
    freeY += dy;

    const geom = getActiveGeometry();
    if (!geom) return;

    if (state.compositionMode === "unified" && state.unified.asset) {
      const dw = state.unified.asset.width * state.unified.scale;
      const dh = state.unified.asset.height * state.unified.scale;
      if (e.altKey) {
        state.unified.x = freeX;
        state.unified.y = freeY;
        state.snapGuides = { x: [], y: [] };
      } else {
        const snapped = computeUnifiedSnap(freeX, freeY, dw, dh, geom);
        state.unified.x = snapped.x;
        state.unified.y = snapped.y;
      }
    } else if (state.compositionMode === "per_slot") {
      const assign = state.slots[state.activeSlotId];
      if (assign?.asset) {
        assign.offsetX = Math.abs(freeX) <= 8 ? 0 : freeX;
        assign.offsetY = Math.abs(freeY) <= 8 ? 0 : freeY;
      }
    }
  });

  window.addEventListener("mouseup", () => {
    if (dragging) projects.record();
    dragging = false;
    state.snapGuides = { x: [], y: [] };
  });

  const handleWheel = (e) => {
    const item = getCurrentEditableMediaObj();
    if (!item?.asset) return;
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.05 : 0.95;
    setMediaScale(item, Math.max(0.01, Math.min(Math.max(4, item.scale), item.scale * factor)));
    syncFloatingBar();
    projects.recordWheel(item);
  };
  els.previewCanvas.addEventListener("wheel", handleWheel, { passive: false });
  els.slotsDomLayer.addEventListener("wheel", handleWheel, { passive: false });

  let resizingH = false;
  let startY = 0;
  let startH = 550;

  els.heightResizer.addEventListener("mousedown", (e) => {
    resizingH = true;
    startY = e.clientY;
    startH = state.height;
    e.preventDefault();
  });

  window.addEventListener("mousemove", (e) => {
    if (!resizingH) return;
    state.heightCustomizedByUser = true;
    let nextH = Math.max(150, Math.min(1400, Math.round(startH + (e.clientY - startY) * els.previewCanvas.width / els.previewCanvas.getBoundingClientRect().width)));
    let snapNote = "";

    const bgBottom = getBgBottomHeightLimit();
    if (!e.altKey && bgBottom && Math.abs(nextH - bgBottom) <= 15) {
      nextH = bgBottom;
      snapNote = "край фона";
    } else if (!e.altKey && state.unified.asset) {
      const geom = getActiveGeometry();
      if (geom) {
        const naturalH = Math.round(geom.totalWidth * (state.unified.asset.height / Math.max(1, state.unified.asset.width)));
        if (Math.abs(nextH - naturalH) <= 10) {
          nextH = naturalH;
          snapNote = "пропорции арта";
        }
      }
    }

    state.height = nextH;
    layoutShowcaseDOM(snapNote);
  });

  window.addEventListener("mouseup", () => {
    if (resizingH) {
      resizingH = false;
      projects.record();
      layoutShowcaseDOM("");
    }
  });
}

// ---------------- INTERACTIONS ----------------
function syncLayerTools() {
  const unified = state.compositionMode === "unified";
  els.layerTools.classList.toggle("hidden", !unified);
  els.btnClearMedia.textContent = unified ? "Удалить слой" : "Очистить";
  els.btnClearMedia.disabled = unified && !state.layers.length;
  els.btnFitOverlay.disabled = !state.layers.length;
  els.layerList.replaceChildren(...state.layers.map((layer, i) =>
    new Option(`${i + 1}. ${layer.asset.filename}`, i)
  ).reverse());
  els.layerList.value = state.activeLayer;
  els.layerList.classList.toggle("hidden", !state.layers.length);
  els.layerDown.disabled = state.activeLayer === 0;
  els.layerUp.disabled = state.activeLayer >= state.layers.length - 1;
}

function moveLayer(delta) {
  const index = state.activeLayer + delta;
  if (!state.layers[index]) return;
  const [layer] = state.layers.splice(state.activeLayer, 1);
  state.layers.splice(index, 0, layer);
  state.activeLayer = index;
  syncLayerTools();
  projects.record();
}

async function addLayers(files) {
  for (const file of Array.from(files)) {
    try {
      const asset = await uploadMediaFile(file);
      const mediaEl = await createPreviewMediaEl(asset);
      if (!mediaEl) throw new Error("Не удалось открыть " + file.name);
      const layer = {
        asset, mediaEl, rotation: 0, trimStart: 0, trimEnd: Math.min(asset.duration || 5, 6),
        loopMode: "direct", crossfadeSec: 0.5, fxShadow: 0, fxGlow: 0,
        fxShadowColor: "#000000", fxGlowColor: "#67c1f5",
      };
      if (!state.layers.length) autoAdjustHeightForContent(asset);
      const geom = getActiveGeometry();
      // Дополнительный слой помещается целиком, не перекрывая весь холст.
      const ratio = state.layers.length ? 0.65 : 1;
      layer.scale = ratio * Math.min(geom.totalWidth / asset.width, geom.height / asset.height);
      layer.x = Math.round((geom.totalWidth - asset.width * layer.scale) / 2);
      layer.y = Math.round((geom.height - asset.height * layer.scale) / 2);
      state.activeLayer = state.layers.push(layer) - 1;
      layoutShowcaseDOM();
      syncFloatingBar();
    } catch (err) {
      alert(err.message);
    }
  }
  projects.record();
}

async function fillSlots(slotId, files) {
  const slots = getActiveGeometry().slots;
  const start = slots.findIndex(s => s.id === slotId);
  if (start < 0) return;
  const batch = Array.from(files);
  for (const [i, file] of batch.entries()) {
    if (!slots[start + i]) {
      alert("Не хватило слотов для файлов: " + batch.slice(i).map(f => f.name).join(", "));
      break;
    }
    await handleSlotFile(slots[start + i].id, file);
  }
  projects.record();
}

async function handleSlotFile(slotId, file) {
  try {
    const asset = await uploadMediaFile(file);
    const mediaEl = await createPreviewMediaEl(asset);
    state.activeSlotId = slotId;
    state.slots[slotId] = {
      asset,
      mediaEl,
      bakedLoopEl: null,
      _bakedKey: "",
      fit: "cover",
      offsetX: 0,
      offsetY: 0,
      scale: 1,
      trimStart: 0,
      trimEnd: Math.min(asset.duration || 5, 6),
      loopMode: "direct",
      crossfadeSec: 0.5,
      fxShadow: 0,
      fxShadowColor: "#000000",
      fxGlow: 0,
      fxGlowColor: "#67c1f5",
    };
    layoutShowcaseDOM();
    syncFloatingBar();
    scheduleBakedLoopPreview(state.slots[slotId], true);
  } catch (err) {
    alert(err.message);
  }
}

// ---------------- АВАТАР И РАМКА ПРОФИЛЯ ----------------
function renderAvatarSlotUI(targets, data) {
  const { imgEl, videoEl, placeholderEl, frameWrapEl, frameImgEl } = targets;
  const avaUrl = data?.avatarUrl || "";
  const avaKind = data?.avatarKind || "image";
  const frameUrl = data?.frameUrl || "";

  if (avaUrl) {
    placeholderEl.classList.add("hidden");
    if (avaKind === "video") {
      videoEl.src = avaUrl;
      videoEl.classList.remove("hidden");
      videoEl.play().catch(() => {});
      imgEl.classList.add("hidden");
      imgEl.removeAttribute("src");
    } else {
      imgEl.src = avaUrl;
      imgEl.classList.remove("hidden");
      videoEl.pause();
      videoEl.classList.add("hidden");
      videoEl.removeAttribute("src");
    }
  } else {
    imgEl.classList.add("hidden");
    imgEl.removeAttribute("src");
    videoEl.pause();
    videoEl.classList.add("hidden");
    videoEl.removeAttribute("src");
    placeholderEl.classList.remove("hidden");
  }

  if (frameUrl) {
    frameImgEl.src = frameUrl;
    frameWrapEl.classList.remove("hidden");
  } else {
    frameWrapEl.classList.add("hidden");
    frameImgEl.removeAttribute("src");
  }
}

function applyAvatarStateToProfile() {
  renderAvatarSlotUI(
    {
      imgEl: els.profileAvatarImg,
      videoEl: els.profileAvatarVideo,
      placeholderEl: els.profileAvatarPlaceholder,
      frameWrapEl: els.profileAvatarFrameWrap,
      frameImgEl: els.profileAvatarFrame,
    },
    state.avatar
  );
}

function saveCustomAvatarState() {
  localStorage.setItem(
    "sap_custom_avatar",
    JSON.stringify({
      avatarUrl: state.avatar.avatarUrl || "",
      avatarKind: state.avatar.avatarKind || "image",
      avatarTitle: state.avatar.avatarTitle || "",
      frameUrl: state.avatar.frameUrl || "",
      frameTitle: state.avatar.frameTitle || "",
    })
  );
}

// ---------------- ИМПОРТ ПРОФИЛЯ STEAM ----------------
function applyImportedProfileData(prof, applyBgToo = true, fromFreshImport = false) {
  state.profileImported = true;
  els.profileName.textContent = prof.persona_name || "Профиль Steam";
  const locText = (prof.location || "").trim();
  els.profileLocation.textContent = locText;
  els.profileLocation.parentElement.classList.toggle("hidden", !locText);
  els.profileSummary.textContent = prof.summary || "";
  els.profileLevelNum.textContent = prof.level || 1;

  state.avatar.avatarUrl = prof.avatar_url || "";
  state.avatar.avatarKind = /\.(mp4|webm)(\?|$)/i.test(state.avatar.avatarUrl) ? "video" : "image";
  state.avatar.avatarTitle = prof.avatar_url ? `Аватар ${prof.persona_name || "Steam"}` : "";
  state.avatar.frameUrl = prof.avatar_frame_url || "";
  state.avatar.frameTitle = prof.avatar_frame_url ? `Рамка ${prof.persona_name || "Steam"}` : "";
  applyAvatarStateToProfile();
  if (fromFreshImport) {
    localStorage.removeItem("sap_custom_avatar");
  }

  if (prof.favorite_badge) {
    els.profileFavBadgeName.textContent = prof.favorite_badge.name || "Значок";
    els.profileFavBadgeXp.textContent = prof.favorite_badge.xp || "";
    if (prof.favorite_badge.icon_url) {
      els.profileFavBadgeImg.src = prof.favorite_badge.icon_url;
      els.profileFavBadgeImg.classList.remove("hidden");
      els.profileFavBadgeFake.classList.add("hidden");
    }
  }

  if (prof.awards_icons?.length) {
    els.profileAwardsWrap.classList.remove("hidden");
    els.profileAwardsRow.innerHTML = prof.awards_icons
      .map((u) => `<div class="profile_badges_badge"><img class="real-award-img" src="${u}" alt=""></div>`)
      .join("");
  }

  if (prof.badges_icons?.length) {
    els.profileBadgesRow.innerHTML = prof.badges_icons
      .map((u) => `<div class="profile_badges_badge"><img class="real-badge-img" src="${u}" alt=""></div>`)
      .join("");
  }

  if (prof.counts?.length) {
    els.profileCountsList.innerHTML = prof.counts
      .map(
        (c) => `
      <div class="profile_count_link">
        <span class="count_link_label">${c.label}</span>&nbsp;
        <span class="profile_count_link_total">${c.total}</span>
      </div>`
      )
      .join("");
  }

  if (applyBgToo && prof.background && !state.bg.enabled) {
    applyBackgroundAsset(prof.background, prof.background.title || "Фон профиля");
  } else if (fromFreshImport) {
    projects.record();
  }
}

function openProfileImportModal() {
  els.profileImportModal.classList.remove("hidden");
  const savedUrl = localStorage.getItem("sap_saved_profile_url") || "";
  if (savedUrl && !els.inputProfileUrl.value) els.inputProfileUrl.value = savedUrl;
  els.inputProfileUrl.focus();
}

function closeProfileImportModal() {
  els.profileImportModal.classList.add("hidden");
}

async function runProfileImport() {
  const query = els.inputProfileUrl.value.trim();
  if (!query) return;
  els.btnDoProfileImport.disabled = true;
  els.importProfileStatus.textContent = "Загружаю профиль Steam...";
  try {
    const res = await fetch("/api/profile/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Не удалось импортировать профиль");
    localStorage.setItem("sap_saved_profile_url", query);
    localStorage.setItem("sap_saved_profile_data", JSON.stringify(data));
    applyImportedProfileData(data, true, true);
    closeProfileImportModal();
  } catch (err) {
    els.importProfileStatus.textContent = `Ошибка: ${err.message}`;
  } finally {
    els.btnDoProfileImport.disabled = false;
  }
}

// ---------------- МОДАЛЬНОЕ ОКНО ВЫБОРА ФОНА ----------------
function setPendingBgPreview(asset, labelText) {
  state.bg.pendingAsset = asset;
  els.btnApplyBgModal.disabled = !asset;

  if (!asset) {
    els.bgPreviewEmpty.classList.remove("hidden");
    els.bgPreviewImg.classList.add("hidden");
    els.bgPreviewVideo.classList.add("hidden");
    els.bgPreviewMeta.textContent = "";
    return;
  }

  els.bgPreviewEmpty.classList.add("hidden");
  if (asset.media_kind === "video") {
    els.bgPreviewVideo.src = asset.preview_url;
    els.bgPreviewVideo.classList.remove("hidden");
    els.bgPreviewImg.classList.add("hidden");
  } else {
    els.bgPreviewImg.src = asset.preview_url;
    els.bgPreviewImg.classList.remove("hidden");
    els.bgPreviewVideo.classList.add("hidden");
  }
  els.bgPreviewMeta.textContent = `${labelText || asset.filename} · ${asset.width}×${asset.height}${
    asset.is_animated ? " · Анимированный" : ""
  }`;
}

function openBgModal() {
  els.bgModal.classList.remove("hidden");
  if (state.bg.asset) {
    setPendingBgPreview(state.bg.asset, state.bg.asset.filename);
    els.btnClearBg.classList.remove("hidden");
  } else {
    setPendingBgPreview(null);
    els.btnClearBg.classList.add("hidden");
  }
  els.inputBgQuery.focus();
}

function closeBgModal() {
  els.bgModal.classList.add("hidden");
  els.bgPreviewVideo.pause();
}

function displayBackground(asset, mediaEl, labelText) {
  state.bg.asset = asset;
  state.bg.enabled = true;
  els.bgStatus.textContent = `${labelText || asset.filename} (${asset.width}×${asset.height})`;

  els.bgVideoEl.pause();
  if (asset.media_kind === "video") {
    state.bg.mediaEl = els.bgVideoEl;
    els.bgVideoEl.autoplay = state.isPlaying;
    els.bgVideoEl.src = asset.preview_url;
    els.bgVideoEl.classList.remove("hidden");
    els.bgImgEl.classList.add("hidden");
  } else {
    state.bg.mediaEl = mediaEl;
    els.bgImgEl.src = asset.preview_url;
    els.bgImgEl.classList.remove("hidden");
    els.bgVideoEl.classList.add("hidden");
  }
}

async function applyBackgroundAsset(asset, labelText) {
  const media = asset.media_kind === "video" ? els.bgVideoEl : await createPreviewMediaEl(asset);
  if (!media) throw new Error("Не удалось открыть фон");
  displayBackground(asset, media, labelText);
  autoAdjustHeightForContent(state.layers[0]?.asset);
  layoutShowcaseDOM();
  syncFloatingBar();
  projects.record();
}

function hideBackground() {
  state.bg.enabled = false;
  state.bg.asset = null;
  els.bgVideoEl.pause();
  state.bg.mediaEl = null;
  state.bg.pendingAsset = null;
  els.bgImgEl.classList.add("hidden");
  els.bgVideoEl.classList.add("hidden");
  els.bgStatus.textContent = "Фон не выбран";
}

function clearBackgroundAsset() {
  hideBackground();
  projects.record();
  layoutShowcaseDOM();
  syncFloatingBar();
  closeBgModal();
}

async function previewBackgroundFromQuery(query) {
  els.btnFetchBg.disabled = true;
  els.bgStatus.textContent = "Загружаю предпросмотр из Steam...";
  try {
    const res = await fetch("/api/backgrounds/fetch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ошибка фетча фона");
    els.bgStatus.textContent = "Предпросмотр загружен — проверьте и нажмите «Применить фон»";
    setPendingBgPreview(data, data.title);
  } catch (err) {
    els.bgStatus.textContent = `Ошибка: ${err.message}`;
  } finally {
    els.btnFetchBg.disabled = false;
  }
}

// ---------------- МОДАЛЬНОЕ ОКНО ВЫБОРА АВАТАРА И РАМКИ ----------------
function hasAvatarPendingChanges() {
  const p = state.avatar.pending;
  if (!p) return false;
  return (
    p.avatarUrl !== state.avatar.avatarUrl ||
    p.avatarKind !== state.avatar.avatarKind ||
    p.frameUrl !== state.avatar.frameUrl
  );
}

function syncAvatarModalUI() {
  const tab = state.avatar.activeTab;
  const p = state.avatar.pending || {
    avatarUrl: state.avatar.avatarUrl,
    avatarKind: state.avatar.avatarKind,
    avatarTitle: state.avatar.avatarTitle,
    frameUrl: state.avatar.frameUrl,
    frameTitle: state.avatar.frameTitle,
  };

  els.avatarTabSwitcher.querySelectorAll("button").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tab);
  });

  els.inputAvatarQuery.placeholder =
    tab === "frame"
      ? "Вставьте ссылку на профиль Steam, Магазин очков (.../reward/...) или прямой URL рамки"
      : "Вставьте ссылку на профиль Steam, Магазин очков (.../reward/...) или прямой URL аватара";

  const hasCurrentItem = tab === "frame" ? Boolean(p.frameUrl) : Boolean(p.avatarUrl);
  els.btnClearAvatarItem.classList.toggle("hidden", !hasCurrentItem);
  els.btnClearAvatarItem.querySelector("span").textContent =
    tab === "frame" ? "Убрать рамку" : "Убрать аватар";

  renderAvatarSlotUI(
    {
      imgEl: els.avatarPreviewImg,
      videoEl: els.avatarPreviewVideo,
      placeholderEl: els.avatarPreviewPlaceholder,
      frameWrapEl: els.avatarPreviewFrameWrap,
      frameImgEl: els.avatarPreviewFrame,
    },
    p
  );

  els.avatarPreviewAvaName.textContent = p.avatarUrl
    ? p.avatarTitle || "Загруженный аватар"
    : "Стандартный";
  els.avatarPreviewFrameName.textContent = p.frameUrl
    ? p.frameTitle || "Выбранная рамка"
    : "Без рамки";

  els.btnApplyAvatarModal.disabled = !hasAvatarPendingChanges();
}

function setAvatarModalTab(tab) {
  const nextTab = tab === "frame" ? "frame" : "avatar";
  if (state.avatar.activeTab === nextTab) return;
  state.avatar.activeTab = nextTab;
  state.avatar.selectedCatalogUrl = "";
  syncAvatarModalUI();

  if (!els.avatarPointsGalleryPanel.classList.contains("hidden")) {
    loadAvatarPointsCatalog(true);
  }
}

function openAvatarModal(initialTab = "avatar") {
  state.avatar.activeTab = initialTab === "frame" ? "frame" : "avatar";
  state.avatar.pending = {
    avatarUrl: state.avatar.avatarUrl,
    avatarKind: state.avatar.avatarKind,
    avatarTitle: state.avatar.avatarTitle,
    frameUrl: state.avatar.frameUrl,
    frameTitle: state.avatar.frameTitle,
  };
  state.avatar.selectedCatalogUrl = "";
  els.avatarPreviewMeta.textContent = "";
  els.avatarStatus.textContent = "Выберите аватар или рамку, чтобы увидеть превью на профиле";
  syncAvatarModalUI();
  els.avatarModal.classList.remove("hidden");
  els.inputAvatarQuery.focus();
}

function closeAvatarModal() {
  els.avatarModal.classList.add("hidden");
  els.avatarPreviewVideo.pause();
  state.avatar.pending = null;
}

function setPendingAvatarAsset(asset, labelText, targetTab = state.avatar.activeTab, catalogUrl = "") {
  if (!state.avatar.pending) {
    state.avatar.pending = {
      avatarUrl: state.avatar.avatarUrl,
      avatarKind: state.avatar.avatarKind,
      avatarTitle: state.avatar.avatarTitle,
      frameUrl: state.avatar.frameUrl,
      frameTitle: state.avatar.frameTitle,
    };
  }
  const title = labelText || asset.title || asset.filename;
  if (targetTab === "frame") {
    state.avatar.pending.frameUrl = asset.preview_url;
    state.avatar.pending.frameTitle = title;
  } else {
    state.avatar.pending.avatarUrl = asset.preview_url;
    state.avatar.pending.avatarKind = asset.media_kind === "video" ? "video" : "image";
    state.avatar.pending.avatarTitle = title;
  }
  state.avatar.activeTab = targetTab;
  state.avatar.selectedCatalogUrl = catalogUrl;
  els.avatarPreviewMeta.textContent = `${title} · ${asset.width}×${asset.height}${
    asset.is_animated ? " · Анимированный" : ""
  }`;
  syncAvatarModalUI();
}

function clearCurrentAvatarItem() {
  if (!state.avatar.pending) return;
  if (state.avatar.activeTab === "frame") {
    state.avatar.pending.frameUrl = "";
    state.avatar.pending.frameTitle = "";
    els.avatarStatus.textContent = "Рамка убрана — нажмите «Применить на профиль»";
  } else {
    state.avatar.pending.avatarUrl = "";
    state.avatar.pending.avatarKind = "image";
    state.avatar.pending.avatarTitle = "";
    els.avatarStatus.textContent = "Аватар сброшен — нажмите «Применить на профиль»";
  }
  state.avatar.selectedCatalogUrl = "";
  els.avatarPreviewMeta.textContent = "";
  syncAvatarModalUI();
}

function applyAvatarModalChanges() {
  if (!state.avatar.pending) return;
  state.avatar.avatarUrl = state.avatar.pending.avatarUrl;
  state.avatar.avatarKind = state.avatar.pending.avatarKind;
  state.avatar.avatarTitle = state.avatar.pending.avatarTitle;
  state.avatar.frameUrl = state.avatar.pending.frameUrl;
  state.avatar.frameTitle = state.avatar.pending.frameTitle;
  applyAvatarStateToProfile();
  saveCustomAvatarState();
  projects.record();
  closeAvatarModal();
}

async function previewAvatarFromQuery(query, explicitType = null, overrideTitle = "", catalogUrl = "") {
  const itemType = explicitType || state.avatar.activeTab;
  els.btnFetchAvatar.disabled = true;
  els.avatarStatus.textContent = "Загружаю предпросмотр из Steam...";
  try {
    const res = await fetch("/api/avatars/fetch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, item_type: itemType }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ошибка загрузки из Steam");
    const targetTab =
      explicitType ||
      (data.resolved_type === "frame" || data.resolved_type === "avatar" ? data.resolved_type : itemType);
    els.avatarStatus.textContent = "Предпросмотр загружен — проверьте и нажмите «Применить на профиль»";
    setPendingAvatarAsset(data, overrideTitle || data.title, targetTab, catalogUrl);
  } catch (err) {
    els.avatarStatus.textContent = `Ошибка: ${err.message}`;
  } finally {
    els.btnFetchAvatar.disabled = false;
  }
}

async function handleAvatarLocalFile(file) {
  try {
    els.avatarStatus.textContent = "Загружаю файл...";
    const asset = await uploadMediaFile(file);
    els.avatarStatus.textContent = "Предпросмотр загружен — нажмите «Применить на профиль»";
    setPendingAvatarAsset(asset, file.name, state.avatar.activeTab);
  } catch (err) {
    els.avatarStatus.textContent = `Ошибка: ${err.message}`;
  }
}

// ---------------- АСИНХРОННАЯ СБОРКА С ПРОГРЕССОМ И ВЫБОРОМ ПАПКИ ----------------
function openSaveDirModal() {
  const remembered = localStorage.getItem("sap_last_output_dir") || state.defaultOutputDir || "";
  els.inputSaveDir.value = remembered;
  els.saveDirModal.classList.remove("hidden");
  els.inputSaveDir.focus();
}

function closeSaveDirModal() {
  els.saveDirModal.classList.add("hidden");
}

function updateMiniProgressUI(status, progress, message) {
  els.renderMiniStatus.classList.remove("hidden");
  els.renderMiniStatus.classList.toggle("done", status === "done");
  els.miniProgFill.style.width = `${progress}%`;
  if (status === "running") {
    els.miniProgText.textContent = `${progress}%`;
    els.renderMiniStatus.title = message || `Сборка: ${progress}%`;
  } else if (status === "done") {
    els.miniProgText.textContent = "Готово ✓";
    els.renderMiniStatus.title = "Нажмите, чтобы открыть готовые файлы";
  } else if (status === "error") {
    els.miniProgText.textContent = "Ошибка";
  }
}

async function startRenderJob(outputDir) {
  const geom = getActiveGeometry();
  if (!geom) return;

  if (outputDir) {
    localStorage.setItem("sap_last_output_dir", outputDir);
  }

  const align = getBackgroundGeometry();
  const payload = {
    preset_id: state.currentPresetId,
    composition_mode: state.compositionMode,
    workshop_slot_width: Number(state.workshopSlotWidth),
    height: Number(state.height),
    background: {
      enabled: state.bg.enabled && Boolean(state.bg.asset),
      asset_id: state.bg.asset?.asset_id || null,
      showcase_x: Number(Math.round(align.offsetX)),
      showcase_y: Number(Math.round(align.offsetY)),
      bg_scale: align.scale,
    },
    layers: state.compositionMode === "unified" ? state.layers.map(layer => ({
      asset_id: layer.asset.asset_id,
      x: layer.x,
      y: layer.y,
      scale: layer.scale,
      rotation: layer.rotation,
      trim_start: Number(layer.trimStart || 0),
      trim_end: Number(layer.trimEnd || 5),
      loop_mode: layer.loopMode || "direct",
      crossfade_sec: Number(layer.crossfadeSec ?? 0.5),
      fx_shadow: Number(layer.fxShadow || 0),
      fx_shadow_color: layer.fxShadowColor || "#000000",
      fx_glow: Number(layer.fxGlow || 0),
      fx_glow_color: layer.fxGlowColor || "#67c1f5",
    })) : [],
    slot_media: {},
    output_format: els.selectFormat.value,
    fps: Number(els.numFps.value),
    max_file_mb: Number(els.numMaxMb.value),
    output_dir: outputDir || null,
  };

  if (state.compositionMode === "per_slot") {
    geom.slots.forEach((s) => {
      const assign = state.slots[s.id];
      if (assign?.asset) {
        payload.slot_media[s.id] = {
          asset_id: assign.asset.asset_id,
          fit: assign.fit || "cover",
          offset_x: assign.offsetX || 0,
          offset_y: assign.offsetY || 0,
          scale: assign.scale || 1,
          trim_start: Number(assign.trimStart || 0),
          trim_end: Number(assign.trimEnd || 5),
          loop_mode: assign.loopMode || "direct",
          crossfade_sec: Number(assign.crossfadeSec ?? 0.5),
          fx_shadow: Number(assign.fxShadow || 0),
          fx_shadow_color: assign.fxShadowColor || "#000000",
          fx_glow: Number(assign.fxGlow || 0),
          fx_glow_color: assign.fxGlowColor || "#67c1f5",
        };
      }
    });
  }

  if (state.renderJob.pollTimer) {
    clearInterval(state.renderJob.pollTimer);
  }

  els.btnRender.disabled = true;
  state.renderJob = { jobId: null, pollTimer: null, status: "running", progress: 2, result: null };
  updateMiniProgressUI("running", 2, "Запуск FFmpeg...");

  els.modalTitle.textContent = "Сборка через FFmpeg (2%)";
  els.modalBody.innerHTML = "<div class='pop-status'>Кодирование, нарезка слотов и проверка лимита 5 МБ... Можно закрыть это окно — прогресс виден под кнопкой.</div>";
  els.exportModal.classList.remove("hidden");

  try {
    const startRes = await fetch("/api/render/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const startData = await startRes.json();
    if (!startRes.ok) throw new Error(startData.detail || "Не удалось запустить сборку");

    state.renderJob.jobId = startData.job_id;
    state.renderJob.pollTimer = setInterval(async () => {
      try {
        const stRes = await fetch(`/api/render/status/${state.renderJob.jobId}`);
        const st = await stRes.json();
        state.renderJob.status = st.status;
        state.renderJob.progress = st.progress;
        updateMiniProgressUI(st.status, st.progress, st.message);

        if (st.status === "running") {
          if (!els.exportModal.classList.contains("hidden")) {
            els.modalTitle.textContent = `Сборка (${st.progress}%)`;
            els.modalBody.innerHTML = `<div class='pop-status'>${st.message} (${st.progress}%)<br>Можно закрыть это окно — индикатор останется под кнопкой.</div>`;
          }
          return;
        }

        clearInterval(state.renderJob.pollTimer);
        state.renderJob.pollTimer = null;
        els.btnRender.disabled = false;

        if (st.status === "done") {
          state.renderJob.result = st.result;
          showExportResult(st.result);
        } else {
          els.modalTitle.textContent = "Ошибка сборки";
          els.modalBody.innerHTML = `<div class="warning-box">${st.error || "Ошибка рендера"}</div>`;
          els.exportModal.classList.remove("hidden");
        }
      } catch {
        // ignore transient poll error
      }
    }, 350);
  } catch (err) {
    els.btnRender.disabled = false;
    state.renderJob.status = "error";
    updateMiniProgressUI("error", 0, err.message);
    els.modalTitle.textContent = "Ошибка сборки";
    els.modalBody.innerHTML = `<div class="warning-box">${err.message}</div>`;
  }
}

function showExportResult(data) {
  els.modalTitle.textContent = "Готово к загрузке в Steam";
  const warningsHtml = (data.warnings || []).map((w) => `<div class="warning-box">${w}</div>`).join("");
  const slotsHtml = data.slots
    .map(
      (s) => `
      <div class="result-slot-row">
        <span><b>${s.filename}</b> (${s.width}×${s.height})</span>
        <span>${s.size_mb} МБ ${s.patched_hex ? "· hex✓" : ""}</span>
      </div>`
    )
    .join("");

  const savedBlock = data.saved_dir
    ? `<div class="pop-status">Сохранено в: <b>${data.saved_dir}</b></div>`
    : "";

  els.modalBody.innerHTML = `
    ${warningsHtml}
    ${savedBlock}
    <div class="pop-row-actions">
      ${
        data.saved_dir
          ? `<button class="btn-export-green" id="btn-open-saved-folder">Открыть папку</button>`
          : ""
      }
      <a class="btn_profile_action btn_medium" style="text-decoration:none" href="${data.zip_url}" download>
        <span>Скачать ZIP (${data.slots.length} файл.)</span>
      </a>
    </div>
    ${slotsHtml}
    <div class="pop-status">Команда для консоли браузера (F12 → Console):</div>
    <div class="result-code-box">${data.console_command}</div>
    <div class="pop-row-actions">
      <button class="btn_profile_action btn_small" id="btn-copy-cmd"><span>Скопировать команду</span></button>
      <button class="btn_profile_action btn_small" id="btn-copy-invis"><span>Символ (ㅤ)</span></button>
      <a class="btn-steam-blue" style="text-decoration:none" href="${data.upload_url}" target="_blank">Открыть Steam</a>
    </div>
  `;

  if (data.saved_dir) {
    document.getElementById("btn-open-saved-folder").onclick = () => {
      fetch("/api/open-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: data.saved_dir }),
      });
    };
  }
  const copyWithFeedback = (btn, text) => {
    navigator.clipboard.writeText(text);
    const span = btn.querySelector("span") || btn;
    const orig = span.textContent;
    span.textContent = "Скопировано!";
    btn.style.filter = "brightness(1.25)";
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(() => {
      span.textContent = orig;
      btn.style.filter = "";
    }, 1600);
  };
  document.getElementById("btn-copy-cmd").onclick = (e) =>
    copyWithFeedback(e.currentTarget, data.console_command);
  document.getElementById("btn-copy-invis").onclick = (e) =>
    copyWithFeedback(e.currentTarget, data.invisible_char);
}

function closePopovers() {
  els.settingsPopover.classList.add("hidden");
  if (els.fxPopover) els.fxPopover.classList.add("hidden");
}

function syncThemeUI() {
  const isTrans = state.profileTheme === "transparent";
  els.editorView.classList.toggle("TransparentTheme", isTrans);
  els.btnThemeToggle.textContent = isTrans
    ? "Тема: Прозрачная (Dying Light)"
    : "Тема: Стандартная";
}

async function fetchAndRenderPointsCatalog({
  catalogState,
  endpoint,
  extraParams = {},
  inputEl,
  animChkEl,
  galleryEl,
  statusEl,
  moreBtnEl,
  itemNounPlural,
  itemNounNotFound,
  onSelect,
  reset = true,
}) {
  if (catalogState.loading) return;
  catalogState.loading = true;

  const query = inputEl.value.trim();
  const animatedOnly = Boolean(animChkEl.checked);
  const cursor = reset ? "" : catalogState.nextCursor;

  if (reset) {
    catalogState.query = query;
    catalogState.animatedOnly = animatedOnly;
    catalogState.nextCursor = "";
    galleryEl.innerHTML = "";
    moreBtnEl.classList.add("hidden");
    statusEl.textContent = query
      ? `Поиск ${itemNounPlural} Steam для «${query}»...`
      : "Загрузка каталога Магазина очков...";
  } else {
    moreBtnEl.disabled = true;
  }

  try {
    const params = new URLSearchParams({
      ...extraParams,
      q: query,
      cursor,
      count: "24",
      animated_only: animatedOnly ? "1" : "0",
    });
    const res = await fetch(`${endpoint}?${params.toString()}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ошибка каталога");

    const items = data.items || [];
    catalogState.nextCursor = data.next_cursor || "";

    if (reset && items.length === 0) {
      statusEl.textContent = query
        ? `По запросу «${query}» ${itemNounNotFound} не найдены. Попробуйте название игры на английском или её AppID.`
        : "Ничего не найдено.";
    } else {
      const games = (data.matched_games || []).map((g) => g.name).slice(0, 3);
      if (games.length > 0) {
        statusEl.textContent = `Игры: ${games.join(", ")} · Найдено: ${galleryEl.children.length + items.length}`;
      } else {
        statusEl.textContent = `Показано ${itemNounPlural}: ${galleryEl.children.length + items.length}`;
      }
    }

    items.forEach((item) => {
      const div = document.createElement("div");
      div.className = "points-item";
      const titleLabel =
        item.english_title && item.english_title !== item.title
          ? `${item.title} / ${item.english_title}`
          : item.title;
      div.title = item.game_name ? `${titleLabel} (${item.game_name})` : titleLabel;
      div.innerHTML = `
        <img src="${item.thumb_url}" alt="" loading="lazy" />
        ${item.animated ? '<b class="points-anim-badge">▶ Аним.</b>' : ""}
        <span>${item.title}</span>
      `;
      div.onclick = () => onSelect(item, div);
      galleryEl.appendChild(div);
    });

    moreBtnEl.classList.toggle("hidden", !catalogState.nextCursor);
  } catch (err) {
    statusEl.textContent = err.message;
  } finally {
    catalogState.loading = false;
    moreBtnEl.disabled = false;
  }
}

async function loadPointsShopCatalog(reset = true) {
  return fetchAndRenderPointsCatalog({
    catalogState: state.pointsCatalog,
    endpoint: "/api/backgrounds/featured",
    inputEl: els.inputPointsSearch,
    animChkEl: els.chkPointsAnimOnly,
    galleryEl: els.pointsGallery,
    statusEl: els.pointsGalleryStatus,
    moreBtnEl: els.btnPointsMore,
    itemNounPlural: "фонов",
    itemNounNotFound: "фоны",
    onSelect: (item) => previewBackgroundFromQuery(item.media_url),
    reset,
  });
}

async function loadAvatarPointsCatalog(reset = true) {
  const tab = state.avatar.activeTab === "frame" ? "frame" : "avatar";
  state.avatarPointsCatalog.loadedTab = tab;
  return fetchAndRenderPointsCatalog({
    catalogState: state.avatarPointsCatalog,
    endpoint: "/api/avatars/featured",
    extraParams: { item_type: tab },
    inputEl: els.inputAvatarPointsSearch,
    animChkEl: els.chkAvatarPointsAnimOnly,
    galleryEl: els.avatarPointsGallery,
    statusEl: els.avatarPointsGalleryStatus,
    moreBtnEl: els.btnAvatarPointsMore,
    itemNounPlural: tab === "frame" ? "рамок" : "аватаров",
    itemNounNotFound: tab === "frame" ? "рамки" : "аватары",
    onSelect: (item, el) => {
      els.avatarPointsGallery.querySelectorAll(".points-item.selected").forEach((n) => n.classList.remove("selected"));
      el.classList.add("selected");
      previewAvatarFromQuery(item.media_url, tab, item.title, item.media_url);
    },
    reset,
  });
}

function applyLoopCandidate(cand, idx) {
  const item = getCurrentEditableMediaObj();
  if (!item) return;

  item.trimStart = cand.start;
  item.trimEnd = cand.end;
  els.numTrimStart.value = cand.start;
  els.numTrimEnd.value = cand.end;

  if (item.mediaEl?.tagName === "VIDEO") {
    const targetVid = item.mediaEl._dual ? item.mediaEl._dual.active : item.mediaEl;
    if (item.mediaEl._dual) item.mediaEl._dual.key = "";
    targetVid.currentTime = cand.start;
    if (!state.isPlaying) {
      state.isPlaying = true;
      els.btnTogglePlay.textContent = "⏸";
    }
    targetVid.play().catch(() => {});
  }

  state.loopFinder.selectedIdx = idx;
  renderLoopCandidates();
  scheduleBakedLoopPreview(item, true);
  projects.record();
}

function renderLoopCandidates() {
  const list = els.lfCandidatesList;
  list.innerHTML = "";
  const modeLabels = {
    direct: "Обычный цикл",
    crossfade: "Плавный переход",
    boomerang: "Бумеранг",
  };

  state.loopFinder.candidates.forEach((cand, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "lf-candidate" + (idx === state.loopFinder.selectedIdx ? " active" : "");
    const badgeCls =
      cand.match_percent >= 88 ? "" : cand.match_percent >= 74 ? "mid" : "low";
    btn.innerHTML = `
      <span class="lf-cand-left">
        <span class="lf-cand-rank">#${cand.rank}</span>
        <span class="lf-cand-time">${cand.start.toFixed(2)}s – ${cand.end.toFixed(2)}s</span>
        <span class="lf-cand-dur">(${cand.duration.toFixed(2)}s)</span>
      </span>
      <span class="lf-cand-right">
        <span class="lf-cand-dur">${modeLabels[cand.recommended_mode] || ""}</span>
        <span class="lf-match-badge ${badgeCls}">${cand.match_percent.toFixed(1)}%</span>
      </span>
    `;
    btn.onclick = () => applyLoopCandidate(cand, idx);
    list.appendChild(btn);
  });
}

async function runLoopFinder() {
  const item = getCurrentEditableMediaObj();
  if (!item?.asset?.asset_id || state.loopFinder.loading) return;

  const minDur = Math.max(0.8, Number(els.lfMinDur.value) || 2.0);
  const maxDur = Math.max(minDur + 0.3, Number(els.lfMaxDur.value) || 6.0);
  els.lfMinDur.value = minDur;
  els.lfMaxDur.value = maxDur;

  state.loopFinder.loading = true;
  els.btnRunLoopFinder.disabled = true;
  els.lfStatus.textContent = "Анализ кадров (FFmpeg + NumPy)...";
  els.lfCandidatesList.innerHTML = "";

  try {
    const res = await fetch("/api/media/find-loops", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        asset_id: item.asset.asset_id,
        min_dur: minDur,
        max_dur: maxDur,
        top_k: 5,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Не удалось найти петли");

    state.loopFinder.assetId = item.asset.asset_id;
    state.loopFinder.candidates = data.candidates || [];
    state.loopFinder.selectedIdx = -1;

    if (state.loopFinder.candidates.length === 0) {
      els.lfStatus.textContent = "Подходящие петли не найдены. Попробуйте расширить диапазон.";
      return;
    }

    els.lfStatus.textContent = `Найдено кандидатов: ${state.loopFinder.candidates.length}. Клик переключает предпросмотр.`;
    applyLoopCandidate(state.loopFinder.candidates[0], 0);
  } catch (err) {
    els.lfStatus.textContent = err.message;
  } finally {
    state.loopFinder.loading = false;
    els.btnRunLoopFinder.disabled = false;
  }
}

function hasDragFiles(e) {
  const types = e.dataTransfer?.types;
  return Boolean(types && Array.from(types).includes("Files"));
}

function isPointOutsideElement(e, el) {
  if (!el) return true;
  if (e.clientX <= 0 && e.clientY <= 0) return true;
  const r = el.getBoundingClientRect();
  return e.clientX <= r.left || e.clientX >= r.right || e.clientY <= r.top || e.clientY >= r.bottom;
}

function findNearestSlotEl(clientX, clientY) {
  const slotEls = els.slotsDomLayer?.querySelectorAll(".steam-openslot[data-slot-id]") || [];
  let bestEl = null;
  let bestDist = Infinity;
  slotEls.forEach((slotEl) => {
    const r = slotEl.getBoundingClientRect();
    const dx = Math.max(r.left - clientX, 0, clientX - r.right);
    const dy = Math.max(r.top - clientY, 0, clientY - r.bottom);
    const dist = dx * dx + dy * dy;
    if (dist < bestDist) {
      bestDist = dist;
      bestEl = slotEl;
    }
  });
  return bestEl;
}

function getShowcaseTargetSlotEl(e) {
  const direct = e.target?.closest?.(".steam-openslot[data-slot-id]");
  if (direct && els.slotsDomLayer.contains(direct)) return direct;
  return findNearestSlotEl(e.clientX, e.clientY);
}

function clearShowcaseDragState() {
  els.unifiedEmptyDrop?.classList.remove("dragover");
  els.showcaseStage?.classList.remove("is-dragover-unified");
  els.slotsDomLayer?.querySelectorAll(".steam-openslot.dragover").forEach((el) => {
    el.classList.remove("dragover");
  });
}

function setupDragAndDrop() {
  if (els.showcaseCard) {
    const handleShowcaseDragOver = (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";

      if (state.compositionMode === "unified") {
        const emptyVisible = els.unifiedEmptyDrop && !els.unifiedEmptyDrop.classList.contains("hidden");
        if (emptyVisible) {
          els.unifiedEmptyDrop.classList.add("dragover");
          els.showcaseStage?.classList.remove("is-dragover-unified");
        } else {
          els.showcaseStage?.classList.add("is-dragover-unified");
          if (!state.unified.asset) {
            els.slotsDomLayer?.querySelectorAll(".steam-openslot").forEach((el) => el.classList.add("dragover"));
          }
        }
      } else {
        els.unifiedEmptyDrop?.classList.remove("dragover");
        els.showcaseStage?.classList.remove("is-dragover-unified");
        const targetSlot = getShowcaseTargetSlotEl(e);
        els.slotsDomLayer?.querySelectorAll(".steam-openslot.dragover").forEach((el) => {
          if (el !== targetSlot) el.classList.remove("dragover");
        });
        if (targetSlot) targetSlot.classList.add("dragover");
      }
    };

    els.showcaseCard.addEventListener("dragenter", handleShowcaseDragOver);
    els.showcaseCard.addEventListener("dragover", handleShowcaseDragOver);
    els.showcaseCard.addEventListener("dragleave", (e) => {
      if (isPointOutsideElement(e, els.showcaseCard)) {
        clearShowcaseDragState();
      }
    });
    els.showcaseCard.addEventListener("drop", (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      const file = e.dataTransfer?.files?.[0];
      const targetSlotEl = state.compositionMode === "per_slot" ? getShowcaseTargetSlotEl(e) : null;
      clearShowcaseDragState();
      if (!file) return;

      if (state.compositionMode === "unified") {
        addLayers(e.dataTransfer.files);
      } else if (targetSlotEl?.dataset.slotId) {
        fillSlots(targetSlotEl.dataset.slotId, e.dataTransfer.files);
      }
    });
  }

  if (els.bgModalCard) {
    const handleBgDragOver = (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
      els.bgPreviewStage?.classList.add("dragover");
    };

    els.bgModalCard.addEventListener("dragenter", handleBgDragOver);
    els.bgModalCard.addEventListener("dragover", handleBgDragOver);
    els.bgModalCard.addEventListener("dragleave", (e) => {
      if (isPointOutsideElement(e, els.bgModalCard)) {
        els.bgPreviewStage?.classList.remove("dragover");
      }
    });
    els.bgModalCard.addEventListener("drop", async (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      els.bgPreviewStage?.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (!file) return;
      try {
        els.bgStatus.textContent = "Загружаю фон...";
        const asset = await uploadMediaFile(file);
        els.bgStatus.textContent = "Предпросмотр загружен — нажмите «Применить фон»";
        setPendingBgPreview(asset, file.name);
      } catch (err) {
        els.bgStatus.textContent = `Ошибка: ${err.message}`;
      }
    });
  }

  if (els.avatarModalCard) {
    const handleAvatarDragOver = (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
      els.avatarPreviewStage?.classList.add("dragover");
    };

    els.avatarModalCard.addEventListener("dragenter", handleAvatarDragOver);
    els.avatarModalCard.addEventListener("dragover", handleAvatarDragOver);
    els.avatarModalCard.addEventListener("dragleave", (e) => {
      if (isPointOutsideElement(e, els.avatarModalCard)) {
        els.avatarPreviewStage?.classList.remove("dragover");
      }
    });
    els.avatarModalCard.addEventListener("drop", async (e) => {
      if (!hasDragFiles(e)) return;
      e.preventDefault();
      e.stopPropagation();
      els.avatarPreviewStage?.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) await handleAvatarLocalFile(file);
    });
  }

  window.addEventListener("dragover", (e) => {
    if (hasDragFiles(e)) e.preventDefault();
  });
  window.addEventListener("drop", (e) => {
    if (hasDragFiles(e)) e.preventDefault();
    clearShowcaseDragState();
    els.bgPreviewStage?.classList.remove("dragover");
    els.avatarPreviewStage?.classList.remove("dragover");
  });
  window.addEventListener("dragend", () => {
    clearShowcaseDragState();
    els.bgPreviewStage?.classList.remove("dragover");
    els.avatarPreviewStage?.classList.remove("dragover");
  });
}

function bindEvents() {
  els.btnBackHub.onclick = openHub;
  els.btnRender.onclick = openSaveDirModal;
  els.btnCloseModal.onclick = () => els.exportModal.classList.add("hidden");

  els.renderMiniStatus.onclick = () => {
    if (state.renderJob.status === "done" && state.renderJob.result) {
      showExportResult(state.renderJob.result);
    }
    els.exportModal.classList.remove("hidden");
  };

  // Save Dir Modal
  els.btnCloseSaveModal.onclick = closeSaveDirModal;
  els.btnCancelSaveModal.onclick = closeSaveDirModal;
  els.btnBrowseSaveDir.onclick = async () => {
    els.btnBrowseSaveDir.disabled = true;
    try {
      const initial = encodeURIComponent(els.inputSaveDir.value || state.defaultOutputDir || "");
      const res = await fetch(`/api/dialog/pick-folder?initial=${initial}`);
      const data = await res.json();
      if (data.path) els.inputSaveDir.value = data.path;
    } finally {
      els.btnBrowseSaveDir.disabled = false;
    }
  };
  els.btnConfirmRender.onclick = () => {
    const dir = els.inputSaveDir.value.trim();
    closeSaveDirModal();
    startRenderJob(dir);
  };

  els.btnThemeToggle.onclick = () => {
    state.profileTheme = state.profileTheme === "transparent" ? "default" : "transparent";
    syncThemeUI();
    projects.record();
  };

  if (els.btnHubTheme) {
    els.btnHubTheme.onclick = () => {
      state.hubTheme = state.hubTheme === "miku" ? "teto" : "miku";
      localStorage.setItem("sap_hub_theme", state.hubTheme);
      syncHubThemeClasses();
    };
  }

  // FX popover (тень / свечение)
  els.btnOpenFx.onclick = (e) => {
    e.stopPropagation();
    const willOpen = els.fxPopover.classList.contains("hidden");
    els.fxPopover.classList.toggle("hidden", !willOpen);
    els.loopFinderPanel.classList.add("hidden");
    els.btnOpenLoopFinder.classList.remove("active");
    syncFloatingBar();
  };
  els.btnCloseFx.onclick = () => {
    els.fxPopover.classList.add("hidden");
    syncFloatingBar();
  };
  els.fxPopover.addEventListener("click", (e) => e.stopPropagation());

  const updateActiveFx = (patch) => {
    const item = getCurrentEditableMediaObj();
    if (!item) return;
    Object.assign(item, patch);
    syncFloatingBar();
  };
  els.rangeFxShadow.oninput = () => updateActiveFx({ fxShadow: Number(els.rangeFxShadow.value) });
  els.colorFxShadow.oninput = () => updateActiveFx({ fxShadowColor: els.colorFxShadow.value });
  els.rangeFxGlow.oninput = () => updateActiveFx({ fxGlow: Number(els.rangeFxGlow.value) });
  els.colorFxGlow.oninput = () => updateActiveFx({ fxGlowColor: els.colorFxGlow.value });
  els.btnResetFx.onclick = () => {
    updateActiveFx({ fxShadow: 0, fxShadowColor: "#000000", fxGlow: 0, fxGlowColor: "#67c1f5" });
    projects.record();
  };

  els.chkSkipHub.checked = localStorage.getItem("sap_skip_hub") === "1";
  els.chkSkipHub.onchange = () => {
    localStorage.setItem("sap_skip_hub", els.chkSkipHub.checked ? "1" : "0");
  };

  els.btnSettingsToggle.onclick = (e) => {
    e.stopPropagation();
    els.settingsPopover.classList.toggle("hidden");
  };
  els.settingsPopover.addEventListener("click", (e) => e.stopPropagation());
  document.addEventListener("click", closePopovers);

  // Profile Import Modal
  els.btnOpenProfileImport.onclick = openProfileImportModal;
  els.btnCloseImportModal.onclick = closeProfileImportModal;
  els.btnSkipProfileImport.onclick = closeProfileImportModal;
  els.btnDoProfileImport.onclick = runProfileImport;
  els.inputProfileUrl.addEventListener("keydown", (e) => {
    if (e.key === "Enter") runProfileImport();
  });
  els.chkNoImportPrompt.checked = localStorage.getItem("sap_no_import_prompt") === "1";
  els.chkNoImportPrompt.onchange = () => {
    localStorage.setItem("sap_no_import_prompt", els.chkNoImportPrompt.checked ? "1" : "0");
  };

  // Background Modal
  els.btnOpenBgModal.onclick = openBgModal;
  els.btnStagePickBg.onclick = openBgModal;
  els.btnBannerPickBg.onclick = openBgModal;
  els.btnCloseBgModal.onclick = closeBgModal;
  els.btnCancelBgModal.onclick = closeBgModal;
  els.btnClearBg.onclick = clearBackgroundAsset;

  els.btnApplyBgModal.onclick = async () => {
    if (!state.bg.pendingAsset) return;
    await applyBackgroundAsset(state.bg.pendingAsset, state.bg.pendingAsset.title || state.bg.pendingAsset.filename);
    closeBgModal();
  };

  els.btnFetchBg.onclick = () => previewBackgroundFromQuery(els.inputBgQuery.value);
  els.inputBgQuery.addEventListener("keydown", (e) => {
    if (e.key === "Enter") previewBackgroundFromQuery(els.inputBgQuery.value);
  });

  els.fileBgUpload.onchange = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const asset = await uploadMediaFile(f);
    els.bgStatus.textContent = "Предпросмотр загружен — нажмите «Применить фон»";
    setPendingBgPreview(asset, f.name);
    e.target.value = "";
  };

  els.fileStageBg.onchange = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const asset = await uploadMediaFile(f);
    await applyBackgroundAsset(asset, f.name);
    e.target.value = "";
  };

  els.btnLoadPointsGallery.onclick = () => {
    const isHidden = els.pointsGalleryPanel.classList.contains("hidden");
    els.pointsGalleryPanel.classList.toggle("hidden", !isHidden);
    if (isHidden && els.pointsGallery.children.length === 0) {
      loadPointsShopCatalog(true);
    }
  };
  els.btnPointsSearch.onclick = () => loadPointsShopCatalog(true);
  els.inputPointsSearch.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadPointsShopCatalog(true);
  });
  els.chkPointsAnimOnly.onchange = () => loadPointsShopCatalog(true);
  els.btnPointsMore.onclick = () => loadPointsShopCatalog(false);

  // Avatar & Frame Modal
  if (els.profileAvatarTrigger) {
    els.profileAvatarTrigger.onclick = () => openAvatarModal("avatar");
    els.profileAvatarTrigger.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openAvatarModal("avatar");
      }
    });
  }
  els.btnCloseAvatarModal.onclick = closeAvatarModal;
  els.btnCancelAvatarModal.onclick = closeAvatarModal;
  els.btnApplyAvatarModal.onclick = applyAvatarModalChanges;
  els.btnClearAvatarItem.onclick = clearCurrentAvatarItem;

  els.avatarTabSwitcher.querySelectorAll("button").forEach((b) => {
    b.onclick = () => setAvatarModalTab(b.dataset.tab);
  });

  els.btnFetchAvatar.onclick = () => previewAvatarFromQuery(els.inputAvatarQuery.value);
  els.inputAvatarQuery.addEventListener("keydown", (e) => {
    if (e.key === "Enter") previewAvatarFromQuery(els.inputAvatarQuery.value);
  });

  els.fileAvatarUpload.onchange = async (e) => {
    const f = e.target.files?.[0];
    if (f) await handleAvatarLocalFile(f);
    e.target.value = "";
  };

  els.btnLoadAvatarGallery.onclick = () => {
    const isHidden = els.avatarPointsGalleryPanel.classList.contains("hidden");
    els.avatarPointsGalleryPanel.classList.toggle("hidden", !isHidden);
    if (
      isHidden &&
      (els.avatarPointsGallery.children.length === 0 ||
        state.avatarPointsCatalog.loadedTab !== state.avatar.activeTab)
    ) {
      loadAvatarPointsCatalog(true);
    }
  };
  els.btnAvatarPointsSearch.onclick = () => loadAvatarPointsCatalog(true);
  els.inputAvatarPointsSearch.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadAvatarPointsCatalog(true);
  });
  els.chkAvatarPointsAnimOnly.onchange = () => loadAvatarPointsCatalog(true);
  els.btnAvatarPointsMore.onclick = () => loadAvatarPointsCatalog(false);

  // Loop Finder events
  els.btnOpenLoopFinder.onclick = () => {
    const willOpen = els.loopFinderPanel.classList.contains("hidden");
    els.loopFinderPanel.classList.toggle("hidden", !willOpen);
    els.btnOpenLoopFinder.classList.toggle("active", willOpen);
    if (willOpen && state.loopFinder.candidates.length === 0) {
      runLoopFinder();
    }
  };
  els.btnCloseLoopFinder.onclick = () => {
    els.loopFinderPanel.classList.add("hidden");
    els.btnOpenLoopFinder.classList.remove("active");
  };
  els.btnRunLoopFinder.onclick = runLoopFinder;
  els.lfModePills.querySelectorAll("button").forEach((b) => {
    b.onclick = () => {
      const item = getCurrentEditableMediaObj();
      if (!item) return;
      item.loopMode = b.dataset.mode;
      els.selectLoopMode.value = item.loopMode;
      syncLoopModePills(item.loopMode);
      scheduleBakedLoopPreview(item, true);
      projects.record();
    };
  });

  els.compModeTabs.querySelectorAll("button").forEach((b) => {
    b.onclick = () => {
      if (b.disabled) return;
      const nextMode = b.dataset.mode;
      if (nextMode === "per_slot" && state.compositionMode === "unified") {
        promoteUnifiedToSlotsIfNeeded();
      }
      state.compositionMode = nextMode;
      syncModeUI();
      projects.record();
      layoutShowcaseDOM();
      syncFloatingBar();
    };
  });

  document.getElementById("add-layer").onclick = () => els.fileUnifiedUpload.click();
  els.layerList.onchange = () => {
    state.activeLayer = Number(els.layerList.value);
    projects.select();
    syncLayerTools();
    syncFloatingBar();
  };
  els.layerDown.onclick = () => moveLayer(-1);
  els.layerUp.onclick = () => moveLayer(1);
  els.btnFitOverlay.onclick = () => {
    fitUnifiedToShowcase();
    projects.record();
    layoutShowcaseDOM();
  };
  els.btnClearMedia.onclick = () => {
    if (state.compositionMode === "unified") {
      const [removed] = state.layers.splice(state.activeLayer, 1);
      if (!removed) return;
      clearTimeout(removed._bakeTimer);
      removed.mediaEl.pause?.();
      removed.mediaEl._dual?.active.pause();
      removed.mediaEl._dual?.standby.pause();
      removed.bakedLoopEl?.pause?.();
      state.activeLayer = Math.max(0, Math.min(state.activeLayer, state.layers.length - 1));
    } else {
      delete state.slots[state.activeSlotId];
    }
    projects.record();
    layoutShowcaseDOM();
    syncFloatingBar();
  };

  // Клик по ВСЕЙ области пустой витрины открывает выбор файла (кроме блока Шага 1)
  els.unifiedEmptyDrop.addEventListener("click", (e) => {
    if (e.target.closest("#step-bg-block") || e.target.closest("#lbl-unified-upload")) return;
    els.fileUnifiedUpload.click();
  });

  els.fileUnifiedUpload.onchange = (e) => {
    addLayers(e.target.files);
    e.target.value = "";
  };

  els.fileSlotUpload.onchange = (e) => {
    fillSlots(state.activeSlotId, e.target.files);
    e.target.value = "";
  };

  setupDragAndDrop();

  els.btnTogglePlay.onclick = () => {
    state.isPlaying = !state.isPlaying;
    els.btnTogglePlay.textContent = state.isPlaying ? "⏸" : "▶";
    [
      ...state.layers.flatMap((s) => [s.mediaEl, s.bakedLoopEl]),
      ...Object.values(state.slots).flatMap((s) => [s.mediaEl, s.bakedLoopEl]),
    ].forEach((el) => {
      if (el?.tagName === "VIDEO") {
        const activeVid = el._dual ? el._dual.active : el;
        if (state.isPlaying) {
          activeVid.play().catch(() => {});
        } else {
          activeVid.pause();
          if (el._dual) el._dual.standby.pause();
        }
      }
    });
    if (state.bg.asset?.media_kind === "video") {
      if (state.isPlaying) els.bgVideoEl.play().catch(() => {});
      else els.bgVideoEl.pause();
    }
  };

  els.rangeActiveScale.oninput = () => {
    const item = getCurrentEditableMediaObj();
    if (!item) return;
    setMediaScale(item, Number(els.rangeActiveScale.value) / 100);
    els.lblScalePct.textContent = els.rangeActiveScale.value;
  };
  els.rangeActiveRot.oninput = () => {
    if (state.compositionMode !== "unified") return;
    state.unified.rotation = Number(els.rangeActiveRot.value);
    els.lblRotDeg.textContent = els.rangeActiveRot.value;
  };
  els.selectSlotFit.onchange = () => {
    const item = state.slots[state.activeSlotId];
    if (item) item.fit = els.selectSlotFit.value;
  };

  els.numTrimStart.onchange = () => {
    const item = getCurrentEditableMediaObj();
    if (item) {
      item.trimStart = Number(els.numTrimStart.value);
      if (item.mediaEl?.tagName === "VIDEO") {
        const targetVid = item.mediaEl._dual ? item.mediaEl._dual.active : item.mediaEl;
        if (item.mediaEl._dual) item.mediaEl._dual.key = "";
        targetVid.currentTime = item.trimStart;
      }
      scheduleBakedLoopPreview(item);
    }
  };
  els.numTrimEnd.onchange = () => {
    const item = getCurrentEditableMediaObj();
    if (item) {
      item.trimEnd = Number(els.numTrimEnd.value);
      scheduleBakedLoopPreview(item);
    }
  };
  els.selectLoopMode.onchange = () => {
    const item = getCurrentEditableMediaObj();
    if (item) {
      item.loopMode = els.selectLoopMode.value;
      syncLoopModePills(item.loopMode);
      scheduleBakedLoopPreview(item, true);
    }
  };
  els.numCrossfadeSec.onchange = () => {
    const item = getCurrentEditableMediaObj();
    if (item) {
      const val = Math.max(0.2, Math.min(2.0, Number(els.numCrossfadeSec.value) || 0.5));
      els.numCrossfadeSec.value = val;
      item.crossfadeSec = val;
      scheduleBakedLoopPreview(item);
    }
  };

  els.numWorkshopW.oninput = () => {
    if (!els.numWorkshopW.validity.valid || !els.numWorkshopW.value) return;
    state.workshopSlotWidth = Number(els.numWorkshopW.value);
    layoutShowcaseDOM();
  };

  window.addEventListener("resize", () => layoutShowcaseDOM());
}

async function init() {
  try {
    const [healthRes, presetsRes] = await Promise.all([
      fetch("/api/health").then((r) => r.json()),
      fetch("/api/presets").then((r) => r.json()),
    ]);
    state.presets = presetsRes;
    state.defaultOutputDir = healthRes.default_output_dir || "";
    els.healthDot.classList.add(healthRes.ffmpeg && healthRes.ffprobe ? "ok" : "err");
  } catch {
    els.healthDot.classList.add("err");
  }

  const savedProfRaw = localStorage.getItem("sap_saved_profile_data");
  if (savedProfRaw) {
    try {
      applyImportedProfileData(JSON.parse(savedProfRaw), false);
    } catch {
      // ignore
    }
  }

  const savedCustomAvatarRaw = localStorage.getItem("sap_custom_avatar");
  if (savedCustomAvatarRaw) {
    try {
      const savedAva = JSON.parse(savedCustomAvatarRaw);
      Object.assign(state.avatar, {
        avatarUrl: savedAva.avatarUrl || "",
        avatarKind: savedAva.avatarKind || "image",
        avatarTitle: savedAva.avatarTitle || "",
        frameUrl: savedAva.frameUrl || "",
        frameTitle: savedAva.frameTitle || "",
      });
      applyAvatarStateToProfile();
    } catch {
      // ignore
    }
  }

  renderHubCards();
  bindEvents();
  projects.init();
  syncThemeUI();
  setupDirectManipulation();
  requestAnimationFrame(drawPreviewFrame);

  if (localStorage.getItem("sap_skip_hub") === "1") {
    openEditor("artwork_2");
  } else {
    openHub();
  }
}

init();
