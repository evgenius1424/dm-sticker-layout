from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import sys,math
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'web/src'),str(root/'skills/dm-sticker-layout/scripts')]
from pipeline import run
from tempfile import TemporaryDirectory
import shutil,json
public=root/'web/public/demo'
public.mkdir(exist_ok=True)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def make(name,kind):
    im=Image.new('RGBA',(400,400)); d=ImageDraw.Draw(im)
    ink='#25253a'
    if kind==0:
        d.ellipse((35,35,365,365),fill='#f8b53e',outline=ink,width=11)
        d.ellipse((75,75,325,325),fill='#ffdb76',outline=ink,width=6)
        for x,y in [(98,113),(250,113),(174,230)]: d.ellipse((x,y,x+42,y+55),fill='#ee654b',outline=ink,width=4)
        d.arc((115,162,285,282),15,165,fill=ink,width=9)
        d.ellipse((128,155,146,181),fill=ink); d.ellipse((252,155,270,181),fill=ink)
    elif kind==1:
        d.rounded_rectangle((62,102,338,326),radius=40,fill='#7aa9e8',outline=ink,width=10)
        d.rounded_rectangle((98,68,302,145),radius=28,fill='#bfd9ff',outline=ink,width=10)
        d.ellipse((116,135,284,303),fill='#f2d14c',outline=ink,width=11)
        d.ellipse((143,162,257,276),fill='#4c628e',outline=ink,width=8)
        d.ellipse((162,179,187,203),fill='#d8f6ff')
        d.ellipse((285,127,310,152),fill='#f48b7b',outline=ink,width=4)
    elif kind==2:
        pts=[(200+math.cos(i*math.pi/5-math.pi/2)*(165 if i%2==0 else 76),200+math.sin(i*math.pi/5-math.pi/2)*(165 if i%2==0 else 76)) for i in range(10)]
        d.polygon(pts,fill='#f9cc53',outline=ink,width=9)
        d.ellipse((152,171,168,195),fill=ink);d.ellipse((232,171,248,195),fill=ink);d.arc((166,189,234,242),10,170,fill=ink,width=7)
    elif kind==3:
        d.rounded_rectangle((80,45,320,350),radius=55,fill='#a5d6a7',outline=ink,width=10)
        d.rounded_rectangle((106,70,294,260),radius=24,fill='#324b52',outline=ink,width=7)
        d.rounded_rectangle((123,88,277,242),radius=12,fill='#c5e1b5')
        d.text((200,165),'HI!',font=ImageFont.truetype(font,55),anchor='mm',fill='#45694d')
        d.rectangle((132,287,194,305),fill=ink);d.rectangle((154,265,172,327),fill=ink)
        d.ellipse((232,279,269,316),fill='#ee718c',outline=ink,width=5)
    else:
        d.polygon([(43,200),(175,48),(285,80),(354,260),(222,352),(70,300)],fill='#cb9bed',outline=ink,width=10)
        for x,y in [(118,157),(235,145)]: d.ellipse((x,y,x+19,y+26),fill=ink)
        d.arc((152,174,240,240),5,170,fill=ink,width=8)
        d.line([(220,48),(202,109),(251,96)],fill='#f7e5ff',width=9)
    alpha=im.getchannel('A'); rim=alpha.filter(ImageFilter.MaxFilter(19))
    bg=Image.new('RGBA',im.size,'white');bg.putalpha(rim);bg.alpha_composite(im)
    bg.save(public/(name+'.png'))
for n,k in [('pizza',0),('camera',1),('star',2),('console',3),('crystal',4)]: make(n,k)
with TemporaryDirectory() as temp:
    p=Path(temp); (p/'input').mkdir()
    for f in public.glob('*.png'):
        if f.stem in ('pizza','camera','star','console','crystal'): shutil.copy(f,p/'input'/f.name)
    result=run(p,dict(mode='none',short=37,pages=None,rotate=True,border=4,gap=4,budget=3,tries=3),print)
    for i,s in enumerate(result['sheets'],1): shutil.copy(p/s['preview'],public/f'preview-{i}.png')
