// Optional browser-console helper for the dm Foto Freiform Sticker editor.
window.dmSticker = (() => {
  const page = () => document.querySelector("svg.product-svg");

  function required(element, label) {
    if (!element) throw new Error(`Missing ${label}. Check the active editor panel and selection.`);
    return element;
  }

  function box(element) {
    const { left, top, right, bottom } = element.getBoundingClientRect();
    return { left, top, right, bottom };
  }

  function bleedBox() {
    const svg = required(page(), "product page");
    return box(required(svg.querySelector(".sg-cw-editor-design-area-transform > rect[fill='none']"),
      "bleed boundary"));
  }

  function drag(name, targetX, targetY) {
    const handle = required(page().querySelector(`rect.hit-area.${name}`), name);
    const frame = box(required(page().querySelector(".sg-cw-tool-frame-item-box"), "photo frame"));
    const bounds = box(handle);
    const x = (bounds.left + bounds.right) / 2;
    const y = (bounds.top + bounds.bottom) / 2;
    const topLeft = name === "topLeft";
    const dx = targetX - (topLeft ? frame.left : frame.right);
    const dy = targetY - (topLeft ? frame.top : frame.bottom);
    const pointer = (type, clientX, clientY) => handle.dispatchEvent(new PointerEvent(type, {
      bubbles: true, cancelable: true, clientX, clientY,
      pointerId: 1, pointerType: "mouse", isPrimary: true,
      buttons: type === "pointerup" ? 0 : 1, button: 0,
    }));
    pointer("pointerdown", x, y);
    for (let step = 1; step <= 12; step++) {
      pointer("pointermove", x + dx * step / 12, y + dy * step / 12);
    }
    pointer("pointerup", x + dx, y + dy);
  }

  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  const waitForEditor = () => pause(650);
  const photosButton = 'button[title="Fotofläche hinzufügen und Fotos finden"]';
  const panelButtons = [
    'button[title="Seitenlayout wählen"]',
    'button[title="Text hinzufügen und Texteinstellungen ändern"]',
    'button[title="Cliparts (Sticker) finden"]',
  ];
  const uploadInput = "input[type=file]";
  const frameControl = '[title="Leere Fotofläche hinzufügen"], [aria-label="Leere Fotofläche hinzufügen"]';
  const thumbnail = filename => [...document.querySelectorAll("[role=option] img")]
    .reverse().find(image => image.alt.endsWith(` ${filename}.`));

  async function waitFor(getElement, label, timeout = 5000) {
    const deadline = performance.now() + timeout;
    while (performance.now() < deadline) {
      const element = getElement();
      if (element) return element;
      await pause(125);
    }
    return required(null, label);
  }

  const frameBox = () => box(required(page()?.querySelector(".sg-cw-tool-frame-item-box"), "photo frame"));
  const edges = ["left", "top", "right", "bottom"];
  const maxDelta = (a, b) => Math.max(...edges.map(edge => Math.abs(a[edge] - b[edge])));

  async function settleGeometry(previous) {
    const start = performance.now();
    let last = frameBox();
    let stable = 0;
    while (performance.now() - start < 650) {
      // A timer also runs in background tabs, where animation frames can be suspended.
      await pause(25);
      const current = frameBox();
      if (maxDelta(current, last) <= 0.1) stable++;
      else stable = 0;
      if (stable >= 2 && maxDelta(current, previous) > 0.1) return;
      last = current;
    }
  }

  function fitsBleed(bleed, bounds) {
    const tolerance = Math.max(2, (bleed.right - bleed.left) * 0.01);
    return bounds && maxDelta(bleed, bounds) <= tolerance;
  }

  function sheetArtworks(svg) {
    return [...svg.querySelectorAll(".sg-cw-select-photo-itembox image")];
  }

  const cropButton = 'button[title="Vergrößern, Ausschnitt wählen"]';
  const cropSlider = 'input[type="range"].slider-light';
  const applyCrop = 'button[title="Übernehmen und Modus verlassen"]';
  const selectedPhoto = svg => svg.querySelector("svg.sg-cw-avatar image");

  async function resetCrop(svg, fast) {
    if (!document.querySelector(applyCrop)) {
      required(document.querySelector(cropButton), "crop button").click();
    }
    const slider = await waitFor(() => document.querySelector(cropSlider), "Zoomstufe einstellen");
    slider.value = slider.min;
    for (const type of ["input", "change"]) slider.dispatchEvent(new Event(type, { bubbles: true }));
    if (fast) {
      await waitFor(() => {
        const image = selectedPhoto(svg);
        return image && fitsBleed(bleedBox(), box(image));
      }, "minimum crop geometry");
    }
    required(document.querySelector(applyCrop), "apply crop").click();
    // The closed dialog can precede dm's crop commit.
    await waitForEditor();
    await waitFor(() => !document.querySelector(applyCrop), "crop mode to close");
  }

  function cropMatches(result) {
    return fitsBleed(result.bleed, result.frame) && fitsBleed(result.bleed, result.artwork);
  }

  function alignmentDetails(result) {
    const delta = bounds => bounds && Object.fromEntries(
      edges.map(edge => [edge, Math.round((bounds[edge] - result.bleed[edge]) * 10) / 10]),
    );
    return {
      frames: result.frames,
      placeholders: result.placeholders,
      contours: result.contours,
      frameDeltaPx: delta(result.frame),
      artworkDeltaPx: delta(result.artwork),
    };
  }

  return {
    async preflight() {
      const { missing: stateMissing } = await inspectEditorState();
      await openPhotosPanel();
      const pointerMissing = missingPointerControls();
      const method = !stateMissing.length ? "state" : !pointerMissing.length ? "pointer" : "accessibility";
      return { method, stateMissing, pointerMissing };
    },

    place(filename) {
      const photo = required(thumbnail(filename), filename);
      required(document.querySelector(frameControl), "Leere Fotofläche hinzufügen").click();
      photo.click();
    },

    async placeSheet(filenames, { method = "auto", artwork = "cutout", fast = true } = {}) {
      if (!["auto", "state", "pointer"].includes(method)) {
        throw new Error("Choose method auto, state or pointer.");
      }
      if (!["cutout", "original"].includes(artwork)) {
        throw new Error("Choose artwork cutout or original.");
      }
      if (artwork === "original" && method === "pointer") {
        throw new Error("Original artwork needs the state method.");
      }
      checkBlankSheet(filenames);
      let fallbackReason;
      if (method !== "pointer") {
        let editor;
        try {
          editor = await findEditorState();
        } catch (error) {
          if (method === "state" || artwork === "original") throw error;
          fallbackReason = error.message;
        }
        if (editor) return placeWithState(editor, filenames, artwork);
      }
      const result = await this.placeSheetWithPointer(filenames, { fast });
      return { ...result, method: "pointer", fallbackReason };
    },

    async placeSheetWithPointer(filenames, { fast = true } = {}) {
      checkBlankSheet(filenames);
      const svg = required(page(), "product page");
      const timings = [];
      const started = performance.now();
      for (const [index, filename] of filenames.entries()) {
        const timing = { filename, frame: index + 1, cropRetry: false };
        const frameStart = performance.now();
        try {
          if (!document.querySelector(frameControl)) {
            required(document.querySelector(photosButton), "Fotos").click();
          }
          await waitFor(() => document.querySelector(frameControl), "Fotofläche");
          await waitFor(() => thumbnail(filename), filename);
          const previousImage = selectedPhoto(svg);
          this.place(filename);
          await waitFor(() => svg.querySelector("rect.hit-area.bottomRight"), "resize handle");
          if (fast) {
            await waitFor(() => {
              const image = selectedPhoto(svg);
              const url = image?.getAttribute("href") || image?.getAttribute("xlink:href");
              return url?.startsWith("https:") && image !== previousImage && !url.includes("default-image");
            }, filename + " uploaded in selected frame", 15000);
          } else {
            await waitForEditor();
          }
          timing.photoReadyMs = Math.round(performance.now() - frameStart);
          const fitStart = performance.now();
          await this.fitBleed({ fast });
          timing.alignMs = Math.round(performance.now() - fitStart);
          const cropStart = performance.now();
          try {
            await resetCrop(svg, fast);
            if (!cropMatches(this.inspect())) throw new Error("Committed crop misses bleed");
          } catch (error) {
            const state = this.inspect();
            if (!selectedPhoto(svg) || !fitsBleed(state.bleed, state.frame) ||
                state.frames !== index + 1 || state.placeholders) throw error;
            timing.cropRetry = true;
            await resetCrop(svg, false);
            if (!cropMatches(this.inspect())) throw new Error("Crop retry misses bleed", { cause: error });
          }
          timing.cropMs = Math.round(performance.now() - cropStart);
          const placed = sheetArtworks(svg);
          if (placed.length !== index + 1 || !placed.every(image => fitsBleed(bleedBox(), box(image)))) {
            throw new Error("An earlier frame lost its crop");
          }
        } catch (error) {
          const details = JSON.stringify(alignmentDetails(this.inspect()));
          throw new Error(`Frame ${index + 1} (${filename}): ${error.message}. ${details}`, { cause: error });
        }
        timings.push(timing);
      }

      const contourStart = performance.now();
      await waitFor(() => this.inspect().contours >= filenames.length, "dm cut contours", 10000);
      const placed = sheetArtworks(svg);
      if (placed.length !== filenames.length || !placed.every(image => fitsBleed(bleedBox(), box(image)))) {
        throw new Error("Sheet artwork changed while dm generated the contours. Inspect before preview.");
      }
      const result = this.inspect();
      return {
        ...result,
        expectedContours: filenames.length,
        contourCountMatches: result.contours === filenames.length,
        timings,
        contourWaitMs: Math.round(performance.now() - contourStart),
        elapsedMs: Math.round(performance.now() - started),
      };
    },

    async fitBleed({ fast = false } = {}) {
      let bleed = bleedBox();
      const width = bleed.right - bleed.left;
      const height = bleed.bottom - bleed.top;
      // Grow first so the editor accepts the top-left snap. Correct the opposite corner last.
      const resize = async (corner, x, y, final = false) => {
        const previous = frameBox();
        drag(corner, x, y);
        // Let the final drag commit before opening crop mode.
        if (fast && !final) await settleGeometry(previous);
        else await waitForEditor();
      };
      await resize("bottomRight", bleed.right + width * 0.1, bleed.bottom + height * 0.1);
      bleed = bleedBox();
      await resize("topLeft", bleed.left, bleed.top);
      bleed = bleedBox();
      await resize("bottomRight", bleed.right, bleed.bottom, true);
      return this.inspect();
    },

    measureCuts({ widthMm = 152.125, heightMm = 100.987, bleedMm = 2, sampleMm = 0.25 } = {}) {
      if (![widthMm, heightMm, sampleMm].every(value => Number.isFinite(value) && value > 0) ||
          !Number.isFinite(bleedMm) || bleedMm < 0) {
        throw new Error("Provide positive trim dimensions and sample spacing, and nonnegative bleed.");
      }
      const bleed = bleedBox();
      const xMm = (widthMm + 2 * bleedMm) / (bleed.right - bleed.left);
      const yMm = (heightMm + 2 * bleedMm) / (bleed.bottom - bleed.top);
      const round = value => Math.round(value * 1000) / 1000;
      const paths = [...page().querySelectorAll('path[stroke="#FF00FF" i]')];
      const contours = paths.flatMap(path => {
        const transform = required(path.getScreenCTM(), "cut path screen transform");
        return (path.getAttribute("d")?.match(/[Mm][^Mm]+/g) || []).map((commands) => {
          const subpath = document.createElementNS("http://www.w3.org/2000/svg", "path");
          subpath.setAttribute("d", commands);
          const length = subpath.getTotalLength();
          // Bound sampling by the largest physical scale of the transformed path.
          const scale = Math.hypot(transform.a * xMm, transform.b * yMm,
            transform.c * xMm, transform.d * yMm);
          const count = Math.max(12, Math.ceil(length * scale / sampleMm));
          if (length <= 0 || !Number.isFinite(count) || count > 10000) {
            throw new Error("Cut path cannot be sampled at the requested spacing.");
          }
          return Array.from({ length: count }, (_, index) => {
            const point = subpath.getPointAtLength(length * index / count).matrixTransform(transform);
            return [
              round((point.x - bleed.left) * xMm - bleedMm),
              round((point.y - bleed.top) * yMm - bleedMm),
            ];
          });
        });
      });
      return { trimMm: [widthMm, heightMm], sampleMm, contours };
    },

    inspect() {
      const svg = required(page(), "product page");
      const frame = svg.querySelector(".sg-cw-tool-frame-item-box");
      const artworks = [...svg.querySelectorAll("svg.sg-cw-avatar image")].filter(element => {
        const bounds = element.getBoundingClientRect();
        return bounds.width > 0 && bounds.height > 0;
      });
      const cuts = [...svg.querySelectorAll('path[stroke="#FF00FF" i]')];
      return {
        bleed: bleedBox(),
        frame: frame && box(frame),
        artwork: artworks.length ? box(artworks[0]) : null,
        artworkCount: artworks.length,
        frames: svg.querySelectorAll(".sg-cw-select-photo-itembox").length,
        placeholders: [...svg.querySelectorAll(".sg-cw-select-photo-itembox image")].filter(element =>
          (element.getAttribute("href") || element.getAttribute("xlink:href") || "").includes("default-image")
        ).length,
        contours: cuts.reduce((count, path) => count + (path.getAttribute("d")?.match(/[Mm]/g)?.length || 0), 0),
      };
    },
  };

  function checkBlankSheet(filenames) {
    if (required(page(), "product page").querySelector(".sg-cw-select-photo-itembox")) {
      throw new Error("Open a blank project before placing a sheet.");
    }
    if (!filenames.length || new Set(filenames).size !== filenames.length) {
      throw new Error("Supply distinct uploaded filenames for one sheet.");
    }
  }

  function missingPointerControls() {
    const controls = {
      "product page": () => page(),
      "bleed boundary": () => bleedBox(),
      "Fotos button": () => document.querySelector(photosButton),
      "photo upload input": () => document.querySelector(uploadInput),
    };
    return missingFrom(controls);
  }

  async function findEditorState() {
    const { editor, missing } = await inspectEditorState();
    if (missing.length) throw new Error(`dm's editor state has changed. Missing: ${missing.join(", ")}`);
    return editor;
  }

  async function inspectEditorState() {
    let objects;
    try {
      const host = required(document.querySelector("cw-design-area"), "design area");
      const views = await captureAngularViews(host.__ngContext__);
      objects = [...views.values()].filter(Array.isArray).flat()
        .filter(value => value && typeof value === "object");
    } catch (error) {
      return { editor: null, missing: [error.message] };
    }
    const area = objects.find(value => value.designAreaService && value.printArea && value.productPageInfo);
    const editor = {
      zone: window.getAllAngularTestabilities?.()[0]?._ngZone,
      photos: objects.find(value => value.fileHandleService?.getFileHandles)?.fileHandleService,
      service: area?.designAreaService,
      history: area?.designAreaService?.undoRedoService,
      sheet: area?.printArea,
      pageInfo: area?.productPageInfo,
    };
    const isFunction = value => typeof value === "function";
    const missing = missingFrom({
      "zone.run": () => isFunction(editor.zone.run),
      "getFileHandles": () => isFunction(editor.photos.getFileHandles),
      "addEmptyImageItem": () => isFunction(editor.service.addEmptyImageItem),
      "changeFileHandleForImageItemBox": () => isFunction(editor.service.changeFileHandleForImageItemBox),
      "pushStateToUndoStack": () => isFunction(editor.history.pushStateToUndoStack),
      "sheet items": () => Array.isArray(editor.sheet._items),
      "full-bleed size": () => editor.pageInfo.itemPlacementArea.dimension.width > 0,
      "full-bleed center": () => Number.isFinite(editor.pageInfo.itemPlacementArea.center.x),
    });
    return { editor, missing };
  }

  function missingFrom(checks) {
    return Object.keys(checks).filter(name => {
      try {
        return !checks[name]();
      } catch {
        return true;
      }
    });
  }

  // Production Angular keeps its view registry private and touches it only when a panel first opens.
  // Catch the Map then, and keep it on the page because later openings no longer reveal it.
  async function captureAngularViews(viewId) {
    const known = window.dmStickerAngularViews;
    if (Array.isArray(known?.get(viewId))) return known;
    const { get, set } = Map.prototype;
    let views;
    const inspectMap = map => {
      if (!views && Array.isArray(get.call(map, viewId))) views = map;
    };
    Map.prototype.get = function (key) { inspectMap(this); return get.call(this, key); };
    Map.prototype.set = function (key, value) { inspectMap(this); return set.call(this, key, value); };
    try {
      for (const button of panelButtons) {
        document.querySelector(button)?.click();
        for (let attempt = 0; attempt < 20 && !views; attempt++) await pause(25);
        if (views) break;
      }
    } finally {
      Object.assign(Map.prototype, { get, set });
    }
    window.dmStickerAngularViews = views;
    await openPhotosPanel();
    return required(views, "Angular views");
  }

  async function openPhotosPanel() {
    if (document.querySelector(uploadInput)) return;
    document.querySelector(photosButton)?.click();
    await waitFor(() => document.querySelector(uploadInput), "photo upload input", 3000).catch(() => {});
  }

  async function placeWithState(editor, filenames, artwork) {
    const cutouts = editor.service.smitService;
    if (artwork === "original" && typeof cutouts?.restoreBackgroundOfImage !== "function") {
      throw new Error("dm's editor no longer offers the original artwork. Nothing was placed.");
    }
    const started = performance.now();
    const handles = await Promise.all(filenames.map(filename => waitFor(
      () => editor.photos.getFileHandles().find(photo => photo.clientFileName === filename && photo.isUploaded()),
      `${filename} upload`, 30000)));
    const uploadedAt = performance.now();
    const items = await editor.zone.run(async () => {
      editor.history.pushStateToUndoStack(editor.sheet, "placeSheet");
      const frames = handles.map(() => addFullBleedFrame(editor));
      await Promise.all(frames.map((frame, index) => editor.service.changeFileHandleForImageItemBox(
        editor.sheet, editor.pageInfo, handles[index], frame)));
      if (artwork === "original") {
        await Promise.all(frames.map(frame => cutouts.restoreBackgroundOfImage(frame)));
        const changed = filenames.filter((filename, index) => frames[index].fileHandle.clientFileName !== filename);
        if (changed.length) throw new Error(`dm kept its cutout for ${changed.join(", ")}. Retry in a fresh project.`);
      }
      frames.forEach(showWholePhoto);
      return frames;
    });
    const placedAt = performance.now();
    await waitFor(() => countCuts() >= filenames.length, "dm cut contours", 15000);
    const artworks = sheetArtworks(page());
    if (artworks.length !== items.length || !artworks.every(image => fitsBleed(bleedBox(), box(image)))) {
      throw new Error("Placed artwork misses the bleed. Inspect the draft, then retry in a fresh project.");
    }
    const contours = countCuts();
    return {
      ...window.dmSticker.inspect(),
      method: "state",
      artwork,
      expectedContours: filenames.length,
      contourCountMatches: contours === filenames.length,
      uploadWaitMs: Math.round(uploadedAt - started),
      placeMs: Math.round(placedAt - uploadedAt),
      contourWaitMs: Math.round(performance.now() - placedAt),
      elapsedMs: Math.round(performance.now() - started),
    };
  }

  function addFullBleedFrame({ service, sheet, pageInfo }) {
    const existing = new Set(sheet._items);
    service.addEmptyImageItem(sheet, pageInfo, true);
    const frame = required(sheet._items.find(item => item.type === "IMAGE" && !existing.has(item)), "new frame");
    const { center, dimension } = pageInfo.itemPlacementArea;
    frame.center = new center.constructor(center.x, center.y);
    frame.dimension = new dimension.constructor(dimension.width, dimension.height);
    return frame;
  }

  function showWholePhoto(frame) {
    const photo = frame.fileHandle.dimension;
    const ratio = (frame.width / frame.height) / (photo.width / photo.height);
    const width = Math.min(1, ratio);
    const height = Math.min(1, 1 / ratio);
    const cropping = frame.cropping;
    const { croppingDimension, croppingOffset } = cropping;
    cropping.croppingDimension = new croppingDimension.constructor(width, height);
    cropping.croppingOffset = new croppingOffset.constructor((1 - width) / 2, (1 - height) / 2);
    frame.cropping = cropping;
    frame.onChange.next();
  }

  function countCuts() {
    return window.dmSticker.inspect().contours;
  }
})();
