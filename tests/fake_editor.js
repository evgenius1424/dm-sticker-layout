const { readFileSync } = require("fs");

const [editorPath, scenario] = JSON.parse(readFileSync(0, "utf8"));
const WIDTH = 60;
const HEIGHT = 40;
const CLEAR = [255, 255, 255, 0];
const BROWN = [150, 60, 20, 255];
const upload = draw((x, y) => scenario.rectangle ? inside(x, y, 6) : inside(x, y, 6) && x + y >= 26);
const cutout = scenario.damaged ? draw((x, y) => inside(x, y, 12)) : upload;

const original = { _id: "upload", clientFileName: "a.png", isUploaded: () => true, dimension: size(), pixels: upload };
const processed = { _id: "cutout", dimension: size(), pixels: cutout };
const sheet = { _items: [] };
let shown;
let cuts;

const service = {
  addEmptyImageItem: target => target._items.push(emptyFrame()),
  async changeFileHandleForImageItemBox(target, info, photo, frame) {
    frame.fileHandle = shown = processed;
    cuts = "Mcutout";
  },
  undoRedoService: { pushStateToUndoStack() {} },
  smitService: {
    async restoreBackgroundOfImage(frame) {
      frame.fileHandle = shown = original;
      if (scenario.cutDelay !== null) setTimeout(() => { cuts = "Mupload"; }, scenario.cutDelay);
    },
  },
};
if (scenario.editorChanged) delete service.addEmptyImageItem;
if (scenario.cannotRestore) delete service.smitService.restoreBackgroundOfImage;

const view = [
  { designAreaService: service, printArea: sheet,
    productPageInfo: { itemPlacementArea: { dimension: size(), center: new Point(WIDTH / 2, HEIGHT / 2) } } },
  { fileHandleService: { getFileHandles: () => [original] } },
];
const svg = {
  querySelector: selector => selector.includes("rect[fill") ? element() : null,
  querySelectorAll(selector) {
    if (selector.includes("FF00FF")) return cuts ? [element({ d: cuts })] : [];
    return selector.includes("image") && shown ? [element({ href: `https://dm/photos/${shown._id}.image` })] : [];
  },
};

global.window = {
  dmStickerAngularViews: new Map([[1, view]]),
  getAllAngularTestabilities: () => [{ _ngZone: { run: task => task() } }],
};
global.document = {
  querySelector: selector => ({ "svg.product-svg": svg, "cw-design-area": { __ngContext__: 1 } })[selector] || element(),
  querySelectorAll: () => [],
};
global.fetch = async url => ({
  ok: !scenario.cannotCompare, status: 503, blob: async () => url.includes("/cutout.") ? cutout : upload,
});
global.createImageBitmap = async image => image;
global.OffscreenCanvas = class {
  getContext() {
    return { drawImage: image => { this.image = image; }, getImageData: () => this.image };
  }
};

eval(readFileSync(editorPath, "utf8"));
window.dmSticker.placeSheetWithPointer = async () => {
  shown = processed;
  return {};
};
window.dmSticker.placeSheet(["a.png"], scenario.options)
  .then(result => report({ ...result, shown: shown._id, cuts }))
  .catch(error => report({ error: error.message, placed: sheet._items.length }));

function report(result) {
  console.log(JSON.stringify(result));
}

function Point(x, y) {
  Object.assign(this, { x, y });
}

function Size(width, height) {
  Object.assign(this, { width, height });
}

function size() {
  return new Size(WIDTH, HEIGHT);
}

function inside(x, y, margin) {
  return x >= margin && x < WIDTH - margin && y >= margin && y < HEIGHT - margin;
}

function draw(isArt) {
  const data = new Uint8ClampedArray(WIDTH * HEIGHT * 4);
  for (let pixel = 0; pixel < WIDTH * HEIGHT; pixel++) {
    data.set(isArt(pixel % WIDTH, Math.floor(pixel / WIDTH)) ? BROWN : CLEAR, pixel * 4);
  }
  return { width: WIDTH, height: HEIGHT, data };
}

function emptyFrame() {
  return {
    type: "IMAGE", width: WIDTH, height: HEIGHT, onChange: { next() {} },
    cropping: { croppingDimension: new Size(1, 1), croppingOffset: new Point(0, 0) },
  };
}

function element(attributes = {}) {
  return {
    getBoundingClientRect: () => ({ left: 0, top: 0, right: WIDTH, bottom: HEIGHT }),
    getAttribute: name => attributes[name] ?? null,
    querySelector: () => null,
    querySelectorAll: () => [],
    click() {},
  };
}
