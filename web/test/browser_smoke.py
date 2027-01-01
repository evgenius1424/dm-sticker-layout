"""Browser smoke test against an already-running production preview."""
import os
import time
import tempfile
import zipfile
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

BASE='http://127.0.0.1:4173'
for _ in range(30):
    try:
        urllib.request.urlopen(BASE,timeout=2).close()
        break
    except OSError:
        time.sleep(1)
else:
    raise RuntimeError('Preview server did not start')

with sync_playwright() as p, tempfile.TemporaryDirectory() as temp:
    browser=p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'),args=['--no-sandbox','--no-zygote'])
    page=browser.new_page(viewport={'width':1440,'height':1000})
    errors=[]
    page.on('pageerror',lambda error: errors.append(str(error)))
    page.goto(BASE,wait_until='networkidle')
    assert page.get_by_role('heading',name='Make it stick.').count()==1
    page.locator('.run-area button').click()
    page.get_by_text('Print pack ready').wait_for(timeout=120_000)
    assert page.get_by_text('5 stickers placed').count()==1
    with page.expect_download() as downloaded:
        page.get_by_role('button',name='Download ZIP').click()
    archive=Path(temp)/'pack.zip';downloaded.value.save_as(archive)
    with zipfile.ZipFile(archive) as z:
        layers=[n for n in z.namelist() if '-layers/' in n and n.endswith('.png')]
        assert len(layers)==5
        for layer in layers:
            with z.open(layer) as image:
                with Image.open(image) as png:
                    assert png.size==(1844,1240) and abs(png.info['dpi'][0]-300)<0.1
    page.get_by_role('button',name='Artwork',exact=True).click()
    page.get_by_role('button',name='Cut contours').click()
    page.get_by_role('button',name='pizza.png Example').click()
    page.get_by_text('Prepared artwork').wait_for()
    page.get_by_role('button',name='Close artwork preview').click()
    # Real upload replaces the demonstration project.
    source=Path(temp)/'test.webp'
    Image.new('RGBA',(100,100),'#dca03a').save(source,format='WEBP')
    page.locator('input[type=file]').set_input_files(source)
    page.locator('.run-area button').click()
    page.get_by_text('Print pack ready').wait_for(timeout=60_000)
    assert page.get_by_text('1 sticker placed').count()==1
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth')==390
    assert not errors,errors
    browser.close()
    print('Browser smoke test passed: real engine, download, artwork comparison, WebP upload, mobile width.')
