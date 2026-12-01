"""Readable household contact sheets from the three authored Blender views."""
from pathlib import Path
import json
import textwrap
from PIL import Image,ImageDraw,ImageFont

def build(root):
    root=Path(root);specs=json.loads((root/'catalog.json').read_text())['props']
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',12)
    small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',10)
    room_order=['living','kitchen','bathroom','bedroom','study','hall','utility']
    ordered=sorted(specs,key=lambda k:(room_order.index(specs[k]['room']),specs[k]['label']))
    for view in ('iso_left','iso_right','front'):
        sheet=Image.new('RGB',(1800,50+170*((len(ordered)+9)//10)),(229,234,228));draw=ImageDraw.Draw(sheet)
        draw.text((12,8),f'{len(specs)} hemföremål • {view} • samma modeller för 2D och 3D',font=font,fill=(25,35,30))
        draw.text((12,28),'Miniatyrerna anpassas till rutorna. Angivna mått är verkliga centimeter.',font=small,fill=(40,55,45))
        for i,kind in enumerate(ordered):
            spec=specs[kind];v=spec['views'][view];image=Image.open(root/kind/'views'/view/'preview.png').convert('RGBA')
            image=image.crop(image.getbbox());image.thumbnail((166,118),getattr(Image,'Resampling',Image).LANCZOS)
            x=(i%10)*180;y=50+(i//10)*170
            sheet.paste(image,(x+(180-image.width)//2,y+(118-image.height)//2),image)
            for row,line in enumerate(textwrap.wrap(spec['label'],width=24)[:2]):draw.text((x+5,y+121+row*14),line,font=font,fill=(25,35,30))
            width,depth=spec['footprint_m'];height=spec['height_m']
            draw.text((x+5,y+153),f'B {width*100:.1f} × D {depth*100:.1f} × H {height*100:.1f} cm',font=small,fill=(50,65,55))
        sheet.save(root/('catalog_preview.png' if view=='iso_left' else 'catalog_'+view+'.png'))
    print('Household gallery:',len(ordered),'distinct objects × three views')

if __name__=='__main__':
    import sys
    build(sys.argv[1])
