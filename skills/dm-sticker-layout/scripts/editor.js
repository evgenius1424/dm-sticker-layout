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
    place(filename) {
      const photo = required(thumbnail(filename), filename);
      required(document.querySelector(frameControl), "Leere Fotofläche hinzufügen").click();
      photo.click();
    },

    async placeSheet(filenames, { fast = true } = {}) {
      const svg = required(page(), "product page");
      if (svg.querySelector(".sg-cw-select-photo-itembox")) {
        throw new Error("Open a blank project before placing a sheet.");
      }
      if (!filenames.length || new Set(filenames).size !== filenames.length) {
        throw new Error("Supply distinct uploaded filenames for one sheet.");
      }
      const timings = [];
      const started = performance.now();
      for (const [index, filename] of filenames.entries()) {
        const timing = { filename, frame: index + 1, cropRetry: false };
        const frameStart = performance.now();
        try {
          if (!document.querySelector(frameControl)) {
            required(document.querySelector('button[title="Fotofläche hinzufügen und Fotos finden"]'),
              "Fotos").click();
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
})();
