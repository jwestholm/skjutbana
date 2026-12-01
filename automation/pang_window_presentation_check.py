"""Opt-in real SDL window regression; compares presented pixels, not just buffers.

Run on the desktop with --output /tmp/NEW_RUN. No camera/audio hardware capture.
The surface-presenter hint matches App startup; dummy-video tests cannot detect
EGL/SDL context conflicts. Requires the existing PIL/OpenCV dependencies.
"""
import argparse
import json
import os
import time
from pathlib import Path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    os.environ['SDL_FRAMEBUFFER_ACCELERATION']='0'
    os.environ['SDL_AUDIODRIVER']='dummy'
    if os.environ.get('DISPLAY'):os.environ['SDL_VIDEODRIVER']='x11'
    os.environ['SKJUTBANA_PANG_ROOM_HISTORY']=str(out/'history.json')
    import cv2
    import numpy as np
    import pygame
    from PIL import ImageGrab
    from content.games.light_targets_game import LightTargetsGame
    from src.engine.scenes.game import GameScene
    from src.engine.scenes.overlay_scene import OverlayScene
    from src.engine.display_window import display_window
    pygame.init();screen=pygame.display.set_mode((800,600))
    assert pygame.display.get_driver() not in ('dummy','offscreen'), 'real desktop video driver required'
    pygame.display.set_caption('PANG presentation regression')
    window=display_window();window.position=(100,100)
    game=LightTargetsGame(None,screen.get_rect());game.on_enter()
    inner=GameScene('unused','unused');inner.game=game;inner.viewport=screen.get_rect()
    scene=OverlayScene(inner);reports=[]
    def draw():
        scene.update(1/30);scene.render(screen);pygame.display.flip()
        scene.on_frame_presented(time.time());pygame.event.pump()
    def capture(name):
        window.show();window.focus()
        for _ in range(5):draw();time.sleep(.05)
        expected=pygame.surfarray.array3d(screen).transpose(1,0,2).copy()
        actual=np.asarray(ImageGrab.grab())[:,:,:3].copy()
        errors=cv2.matchTemplate(actual,expected,cv2.TM_SQDIFF_NORMED)
        error,_,point,_=cv2.minMaxLoc(errors)
        x,y=point;shown=actual[y:y+600,x:x+800]
        pygame.image.save(screen,out/(name+'_buffer.png'))
        from PIL import Image
        Image.fromarray(shown).save(out/(name+'_presented.png'))
        reports.append(dict(stage=name,phase=game.phase,presented_error=error))
        assert error<.002,(name,'window differs from rendered game',error)
    try:
        capture('intro')
        scene.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(400,300)))
        assert game.phase=='intro' and game.used==[0,0]
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN))
        for event in pygame.event.get():scene.handle_event(event)
        deadline=time.monotonic()+8
        while game.phase!='live' and time.monotonic()<deadline:draw();time.sleep(.03)
        assert game.phase=='live',game.phase
        capture('live')
        (out/'report.json').write_text(json.dumps(reports,indent=2))
        print('PASS: Enter starts PANG; actual desktop pixels match intro and live buffers')
    finally:game.on_exit();pygame.quit()


if __name__=='__main__':main()
