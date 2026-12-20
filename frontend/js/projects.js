// Снимки содержат только данные редактора. DOM, декодеры и таймеры в историю не попадают.
const projects = (() => {
  const byId = id => document.getElementById(id);
  const dialog = byId("project-dialog");
  const nameInput = byId("project-name");
  const message = byId("project-message");
  const draftKey = "sap_project_draft_v1";
  const fields = [
    "asset", "x", "y", "scale", "rotation", "fit", "offsetX", "offsetY",
    "trimStart", "trimEnd", "loopMode", "crossfadeSec",
    "fxShadow", "fxShadowColor", "fxGlow", "fxGlowColor",
  ];
  const pick = (obj, keys) => Object.fromEntries(keys.map(k => [k, obj[k]]));
  const editKeys = [
    "currentPresetId", "compositionMode", "height", "heightCustomizedByUser",
    "workshopSlotWidth", "profileTheme", "activeLayer", "activeSlotId",
  ];
  const settings = ["selectFormat", "numFps", "numMaxMb"];
  let history = [], cursor = -1, busy = false, wheelItem = null, wheelTime = 0;
  let currentName = "", currentId = "", saved = "";

  function snapshot() {
    return JSON.stringify({
      version: 1,
      ...pick(state, editKeys),
      bg: state.bg.asset,
      avatar: pick(state.avatar, ["avatarUrl", "avatarKind", "avatarTitle", "frameUrl", "frameTitle"]),
      layers: state.layers.map(l => pick(l, fields)),
      slots: Object.fromEntries(Object.entries(state.slots).map(([k, s]) => [k, pick(s, fields)])),
      settings: Object.fromEntries(settings.map(k => [k, els[k].value])),
    });
  }

  function update() {
    byId("undo").disabled = busy || cursor <= 0;
    byId("redo").disabled = busy || cursor >= history.length - 1;
    const btn = byId("save-project");
    btn.textContent = currentName && saved === history[cursor] ? "Сохранено ✓" : "Сохранить";
    btn.title = (currentName || "Сохранить проект") + " (Ctrl+S)";
  }

  function draft() {
    try {
      localStorage.setItem(draftKey, history[cursor]);
    } catch {
      byId("projects").title = "Черновик не сохранён. Используйте «Сохранить».";
    }
  }

  function begin() {
    if (cursor >= 0) return record();
    history = [snapshot()];
    saved = history[0];
    cursor = 0;
    update();
  }

  // Выбор слоя сам по себе не создаёт шаг отмены.
  function select() {
    if (cursor < 0 || busy) return;
    wheelItem = null;
    const previous = history[cursor];
    const data = JSON.parse(previous);
    data.activeLayer = state.activeLayer;
    data.activeSlotId = state.activeSlotId;
    history[cursor] = JSON.stringify(data);
    if (previous === saved) saved = history[cursor];
  }

  function record(wheel = null) {
    if (busy || cursor < 0 || state.inHub) return;
    const next = snapshot();
    if (next === history[cursor]) return;
    history.length = cursor + 1;
    const now = performance.now();
    if (wheel && wheel === wheelItem && now - wheelTime < 400) {
      history[cursor] = next;
    } else {
      history.push(next);
      if (history.length > 101) history.shift();
      cursor = history.length - 1;
    }
    wheelItem = wheel;
    wheelTime = now;
    draft();
    update();
  }

  async function restore(raw) {
    const data = JSON.parse(raw);
    const preset = state.presets[data.currentPresetId];
    if (data.version !== 1 || !preset) throw new Error("Неизвестный формат проекта");
    // Сначала проверяем все файлы, чтобы не потерять текущую работу при ошибке.
    const old = [...state.layers, ...Object.values(state.slots)];
    const used = new Set();
    const created = [];
    async function media(asset) {
      const el = await createPreviewMediaEl(asset);
      if (!el) throw new Error("Не удалось открыть файл «" + asset.filename + "». Проверьте папку workspace.");
      created.push(el);
      return el;
    }
    async function prepare(item) {
      const previous = old.find(o => o.asset.asset_id === item.asset.asset_id && !used.has(o.mediaEl));
      item.mediaEl = previous?.mediaEl || await media(item.asset);
      used.add(item.mediaEl);
    }
    let bg;
    try {
      for (const item of [...data.layers, ...Object.values(data.slots)]) await prepare(item);
      if (data.bg) {
        bg = state.bg.asset?.asset_id === data.bg.asset_id ? state.bg.mediaEl : await media(data.bg);
      }
    } catch (err) {
      created.forEach(el => el.pause?.());
      throw err;
    }
    for (const item of old) {
      clearTimeout(item._bakeTimer);
      item.bakedLoopEl?.pause?.();
      if (!used.has(item.mediaEl)) {
        item.mediaEl?.pause?.();
        item.mediaEl?._dual?.active.pause();
        item.mediaEl?._dual?.standby.pause();
      }
    }
    Object.assign(state, pick(data, editKeys), { layers: data.layers, slots: data.slots });
    Object.assign(state.avatar, data.avatar);
    applyAvatarStateToProfile();
    if (!data.bg) hideBackground();
    else if (bg !== state.bg.mediaEl) {
      bg.pause?.();
      displayBackground(data.bg, bg);
    }
    for (const k of settings) els[k].value = data.settings[k];
    els.numWorkshopW.value = state.workshopSlotWidth;
    els.wrapWorkshopW.classList.toggle("hidden", preset.id !== "workshop_5");
    els.showcaseTitle.textContent = preset.title;
    if (state.inHub) openEditor(preset.id, true);
    syncThemeUI();
    renderPresetTabs();
    syncModeUI();
    layoutShowcaseDOM();
    syncFloatingBar();
    for (const item of [...state.layers, ...Object.values(state.slots)]) scheduleBakedLoopPreview(item, true);
  }

  async function travel(delta) {
    const target = cursor + delta;
    if (busy || !history[target]) return;
    busy = true;
    wheelItem = null;
    update();
    try {
      await restore(history[target]);
      cursor = target;
      draft();
    } catch (err) {
      alert(err.message);
    } finally {
      busy = false;
      update();
    }
  }

  async function request(path = "", options) {
    const response = await fetch("/api/projects" + path, options);
    if (response.status === 409) return { conflict: (await response.json()).detail };
    if (!response.ok) throw new Error("Не удалось прочитать или записать проект. Проверьте локальный сервер.");
    return response.json();
  }

  async function load(id) {
    if (busy) return;
    busy = true;
    message.textContent = "Загрузка…";
    try {
      const project = id ? await request("/" + id) : { name: "", snapshot: JSON.parse(localStorage.getItem(draftKey)) };
      const raw = JSON.stringify(project.snapshot);
      if (cursor >= 0 && saved !== history[cursor] && history[cursor] !== raw &&
          !confirm("Открыть другой проект? Несохранённые изменения и текущий черновик будут заменены.")) {
        message.textContent = "";
        return;
      }
      await restore(raw);
      history = [raw];
      cursor = 0;
      currentId = id || "";
      currentName = project.name;
      saved = id ? raw : "";
      wheelItem = null;
      draft();
      dialog.close();
    } catch (err) {
      message.textContent = err.message;
    } finally {
      busy = false;
      update();
    }
  }

  function entry(label, id, date) {
    const btn = document.createElement("button");
    btn.className = "app-bar-btn";
    btn.textContent = label;
    if (date) {
      const time = document.createElement("small");
      time.textContent = new Date(date * 1000).toLocaleString("ru-RU");
      btn.append(time);
    }
    btn.onclick = () => load(id);
    byId("project-list").append(btn);
  }

  async function show(saveMode = false) {
    nameInput.value = currentName;
    byId("project-form").classList.toggle("hidden", state.inHub);
    byId("project-list").replaceChildren();
    message.textContent = "";
    dialog.showModal();
    if (saveMode) nameInput.select();
    if (localStorage.getItem(draftKey)) entry("Последний черновик этого браузера");
    try {
      const listing = await request();
      for (const item of listing) entry(item.name, item.id, item.updated);
      if (!byId("project-list").children.length) message.textContent = "Сохранённых проектов пока нет.";
    } catch (err) {
      message.textContent = err.message;
    }
  }

  async function save(name) {
    if (busy) return;
    if (!name) return show(true);
    busy = true;
    try {
      const raw = snapshot();
      const write = replace_id => request("", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, replace_id, snapshot: JSON.parse(raw) }),
      });
      let result = await write(name === currentName ? currentId : "");
      if (result.conflict) {
        if (!confirm("Заменить существующий проект «" + name + "»?")) return;
        result = await write(result.conflict);
      }
      currentId = result.id;
      currentName = name;
      saved = raw;
      history[cursor] = raw;
      draft();
      if (dialog.open) dialog.close();
    } catch (err) {
      if (dialog.open) message.textContent = err.message;
      else alert(err.message);
    } finally {
      busy = false;
      update();
    }
  }

  function init() {
    byId("undo").onclick = () => travel(-1);
    byId("redo").onclick = () => travel(1);
    byId("projects").onclick = byId("hub-projects").onclick = () => show();
    byId("save-project").onclick = () => save(currentName);
    byId("close-projects").onclick = () => dialog.close();
    byId("project-form").onsubmit = e => {
      e.preventDefault();
      const name = nameInput.value.trim();
      if (name) save(name);
      else message.textContent = "Введите название проекта.";
    };
    for (const key of [...settings, "numWorkshopW", "rangeActiveScale", "rangeActiveRot",
      "selectSlotFit", "numTrimStart", "numTrimEnd", "selectLoopMode", "numCrossfadeSec",
      "rangeFxShadow", "rangeFxGlow", "colorFxShadow", "colorFxGlow"]) {
      els[key].addEventListener("change", () => record());
    }
    document.addEventListener("keydown", e => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || state.inHub || dialog.open ||
          document.querySelector(".modal-backdrop:not(.hidden)")) return;
      if (e.code === "KeyS") {
        e.preventDefault();
        if (!e.repeat) save(currentName);
        return;
      }
      if (e.target.isContentEditable || e.target.matches("textarea,input:not([type=range]):not([type=color])")) return;
      if (e.code === "KeyZ" || e.code === "KeyY") {
        e.preventDefault();
        travel(e.code === "KeyY" || e.shiftKey ? 1 : -1);
      }
    });
  }
  return { init, begin, select, record, recordWheel: record };
})();
