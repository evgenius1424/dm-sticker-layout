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

  const waitForEditor = () => new Promise(resolve => setTimeout(resolve, 650));

  return {
    place(filename) {
      const thumbnail = required([...document.querySelectorAll("[role=option] img")]
        .reverse().find(image => image.alt.endsWith(` ${filename}.`)), filename);
      const frameButton = required(document.querySelector(
        '[title="Leere Fotofläche hinzufügen"], [aria-label="Leere Fotofläche hinzufügen"]'),
      "Leere Fotofläche hinzufügen");
      frameButton.click();
      thumbnail.click();
    },

    async fitBleed() {
      let bleed = bleedBox();
      const width = bleed.right - bleed.left;
      const height = bleed.bottom - bleed.top;
      // Grow first so the editor accepts the top-left snap. Correct the opposite corner last.
      drag("bottomRight", bleed.right + width * 0.1, bleed.bottom + height * 0.1);
      await waitForEditor();
      bleed = bleedBox();
      drag("topLeft", bleed.left, bleed.top);
      await waitForEditor();
      bleed = bleedBox();
      drag("bottomRight", bleed.right, bleed.bottom);
      await waitForEditor();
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
        contours: cuts.reduce((count, path) => count + (path.getAttribute("d")?.match(/[Mm]/g)?.length || 0), 0),
      };
    },
  };
})();
