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

  function checkBleed(result) {
    const { bleed, frame, artwork } = result;
    if (!fitsBleed(bleed, frame) || !fitsBleed(bleed, artwork)) {
      throw new Error("Frame or artwork does not reach the expected bleed. Inspect this frame before continuing.");
    }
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
      for (const filename of filenames) {
        if (!document.querySelector(frameControl)) {
          required(document.querySelector('button[title="Fotofläche hinzufügen und Fotos finden"]'),
            "Fotos").click();
        }
        await waitFor(() => document.querySelector(frameControl), "Fotofläche");
        await waitFor(() => thumbnail(filename), filename);
        const previousImage = svg.querySelector("svg.sg-cw-avatar image");
        this.place(filename);
        await waitFor(() => svg.querySelector("rect.hit-area.bottomRight"), "resize handle");
        if (fast) {
          await waitFor(() => {
            const image = svg.querySelector("svg.sg-cw-avatar image");
            const url = image?.getAttribute("href") || image?.getAttribute("xlink:href");
            return url?.startsWith("https:") && image !== previousImage && !url.includes("default-image");
          }, filename + " uploaded in selected frame", 15000);
        } else {
          await waitForEditor();
        }
        await this.fitBleed({ fast });
        required(document.querySelector('button[title="Vergrößern, Ausschnitt wählen"]'),
          "crop button").click();
        const slider = await waitFor(() => document.querySelector('input[type="range"].slider-light'),
          "Zoomstufe einstellen");
        slider.value = slider.min;
        for (const type of ["input", "change"]) slider.dispatchEvent(new Event(type, { bubbles: true }));
        if (fast) {
          await waitFor(() => {
            const image = svg.querySelector("svg.sg-cw-avatar image");
            return image && fitsBleed(bleedBox(), box(image));
          }, "minimum crop geometry");
        }
        required(document.querySelector('button[title="Übernehmen und Modus verlassen"]'),
          "apply crop").click();
        // dm can overwrite the crop after the dialog closes. Let it commit before selecting another frame.
        await waitForEditor();
        if (fast) {
          await waitFor(() => !document.querySelector('button[title="Übernehmen und Modus verlassen"]'),
            "crop mode to close");
          checkBleed(this.inspect());
          const placed = sheetArtworks(svg);
          if (!placed.every(image => fitsBleed(bleedBox(), box(image)))) {
            throw new Error("An earlier frame lost its crop. Inspect existing frames before continuing.");
          }
        }
      }
      if (fast) {
        await waitFor(() => this.inspect().contours >= filenames.length, "dm cut contours", 10000);
        const placed = sheetArtworks(svg);
        if (placed.length !== filenames.length || !placed.every(image => fitsBleed(bleedBox(), box(image)))) {
          throw new Error("Sheet artwork changed while dm generated the contours. Inspect before preview.");
        }
      }
      return this.inspect();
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
