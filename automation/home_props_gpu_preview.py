"""Draw every household GLB through the real trench prop GPU adapter, offscreen."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    repo=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(repo/'assets/games/infinite_trench/3d'))
    import moderngl
    from field_props import FieldProps
    from trench_3d_test import perspective,view_from
    from src.engine.game_objects.props import prop_definition
    kinds=list(json.loads((repo/'assets/props/home_rooms/catalog.json').read_text())['props'])
    ctx=moderngl.create_standalone_context(backend='egl',require=330)
    fbo=ctx.simple_framebuffer((192,192));fbo.use();ctx.enable(moderngl.DEPTH_TEST)
    props=FieldProps(ctx,lambda a,b:())
    sheet=Image.new('RGB',(1920,218*((len(kinds)+9)//10)),(225,230,226));draw=ImageDraw.Draw(sheet);report=[]
    try:
        for i,kind in enumerate(kinds):
            spec=prop_definition(kind);size=max(spec['height_m'],*spec['footprint_m'])
            props.layout=lambda a,b,k=kind:((f'gpu:{k}:0.000000',k,(0.,0.,0.),0.,1.,0.),)
            props.reset();props.sync(-1,1)
            eye=np.array((size*1.4,size*1.0,size*2.7));target=(0,spec['height_m']*.48,0)
            vp=perspective(45.,1.,.002,30.)@view_from(eye,target)
            fbo.clear(.88,.90,.88,1.);props.draw(vp,eye,0.,[], -1,1)
            pixels=np.frombuffer(fbo.read(components=3),dtype='uint8').reshape(192,192,3)[::-1]
            self_difference=np.max(abs(pixels.astype(int)-np.array((224,230,224))),axis=2)
            assert np.count_nonzero(self_difference>8)>150,kind
            frozen=props.freeze(-1,1);assert frozen,kind
            if spec.get('damaged_model_3d'):assert props._model(kind,True).draws,kind
            image=Image.fromarray(pixels);x=(i%10)*192;y=(i//10)*218;sheet.paste(image,(x,y));draw.text((x+3,y+193),kind.removeprefix('home_')[:24],fill=(20,30,25))
            report.append(dict(kind=kind,parts=len(frozen),draws=len(props._model(kind).draws)))
        sheet.save(out/'gpu_catalog.png')
        (out/'report.json').write_text(json.dumps(dict(validation='real offscreen GLB GPU draw, NOT physical hit accuracy',renderer=ctx.info.get('GL_RENDERER'),props=report),indent=2))
        print('GPU household models:',len(report),ctx.info.get('GL_RENDERER'))
    finally:props.release();fbo.release();ctx.release()

if __name__=='__main__':main()
