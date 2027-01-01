"""Browser orchestration only. The existing CLI modules own all image algorithms."""
import contextlib
import io
import json
import sys
import zipfile
from pathlib import Path
from PIL import Image
import clean_stickers
import nest
import compose

def call(module, *args):
    old = sys.argv
    sys.argv = [module.__name__, *map(str, args)]
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            module.main()
    except SystemExit as exc:
        if exc.code:
            raise ValueError(err.getvalue().strip() or f"{module.__name__} failed") from None
    finally:
        sys.argv = old

def run(root, opts, notify=lambda msg: None):
    root = Path(root)
    incoming, cleaned, out = root/'input', root/'cleaned', root/'layout'
    sources = sorted(incoming.iterdir())
    if not sources:
        raise ValueError("Add at least one PNG or WebP.")
    mode = opts['mode']
    cleaned.mkdir()
    reports = []
    for i, source in enumerate(sources):
        notify(f"Checking artwork {i+1} of {len(sources)}")
        with Image.open(source) as image:
            if image.format not in ('PNG', 'WEBP') or image.n_frames != 1:
                raise ValueError(f"{source.name}: upload a single-frame PNG or WebP")
            if image.width * image.height > 16_000_000:
                raise ValueError(f"{source.name}: maximum 16 megapixels per image")
        if mode == 'none':
            # Convert WebP without applying cleanup; retain embedded metadata.
            with Image.open(source) as image:
                options = {k:image.info[k] for k in ('icc_profile','dpi') if k in image.info}
                image.convert('RGBA').save(cleaned/(source.stem+'.png'), **options)
        else:
            call(clean_stickers, source, '--output', cleaned, '--mode', mode)
            report = cleaned/(source.stem+'-diagnostics')/'report.json'
            data = json.loads(report.read_text())
            reports.append({'name':source.name,'changes':data['changes']})
    notify("Searching contour-safe placements")
    args = [cleaned,'--out',out,'--sheet','152.125x100.987','--border',opts['border'],'--gap',opts['gap'],
            '--angles','0,90,180,270' if opts['rotate'] else '0','--budget',opts.get('budget',10),'--tries',opts.get('tries',12)]
    if opts.get('pages'): args += ['--pages',opts['pages']]
    args += ['--maximize-size'] if opts.get('maximize') else ['--short',opts['short']]
    call(nest,*args)
    manifest_path = out/'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        paths = [out/p for p in manifest['sheets']]
    else:
        paths = [out/'layout.json']
        manifest = json.loads(paths[0].read_text())
    sheets = []
    for i, path in enumerate(paths,1):
        notify(f"Rendering sheet {i} of {len(paths)} at 300 DPI")
        data = json.loads(path.read_text())
        target = path.with_name(f'sheet-{i:02d}.png')
        compose.compose(data, target, 300, 2, True)
        sheets.append({'preview':str(path.with_name('preview.png').relative_to(root)),
                       'composite':str(target.relative_to(root)), 'count':len(data['stickers']),
                       'size':data['short_mm'], 'layers':[str(p.relative_to(root)) for p in sorted(target.with_name(target.stem+'-layers').glob('*.png'))]})
    # Make the archived layout portable while rendering used absolute paths.
    for path in paths:
        data = json.loads(path.read_text())
        for s in data['stickers']: s['file'] = 'cleaned/'+Path(s['file']).name
        if 'unplaced' in data: data['unplaced'] = ['cleaned/'+Path(p).name for p in data['unplaced']]
        path.write_text(json.dumps(data,indent=2))
    if manifest_path.exists():
        data = json.loads(manifest_path.read_text())
        data['unplaced'] = ['cleaned/'+Path(p).name for p in data['unplaced']]
        manifest_path.write_text(json.dumps(data,indent=2))
    notify("Preparing your download")
    with zipfile.ZipFile(root/'dm-stickers.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for directory in (cleaned,out):
            for file in sorted(directory.rglob('*')):
                if file.is_file(): archive.write(file, file.relative_to(root))
        archive.writestr('PRINT-ME.txt','DM Express Freiform: 152.125 x 100.987 mm trim, 2 mm bleed, 300 DPI. Upload each sheet’s individual full-bleed layers to a separate project, not its composite. Align and inspect every actual cut contour in dm before checkout. Layout file paths are relative to the extracted archive root.\nhttps://foto.dm.de/express-abholung-foto/sticker.html\nhttps://github.com/evgenius1424/dm-sticker-layout')
    return {'cleaned':[{'name':p.name,'path':str(p.relative_to(root))} for p in sorted(cleaned.glob('*.png'))], 'sheets':sheets,'unplaced':[Path(p).name for p in manifest.get('unplaced',[])], 'reports':reports}
