import os,json,pygame
os.environ['SDL_VIDEODRIVER']='dummy';os.environ['SDL_AUDIODRIVER']='dummy'
pygame.init();pygame.display.set_mode((800,600))
from content.games.home_room_art import HomeRoomArt
from content.games.light_targets_game import LightTargetsGame
art=HomeRoomArt((800,600));art.rooms=json.loads(open('assets/props/home_rooms/layouts.json').read())['rooms'];game=LightTargetsGame(None,pygame.Rect(0,0,800,600));game.art=art
out={}
from pathlib import Path
curated_path=Path('assets/props/home_rooms/photo_placements.json')
curated=json.loads(curated_path.read_text()) if curated_path.exists() else {}
try:
 for index,r in enumerate(art.rooms):
  if r['template']=='living':continue
  art.select_room(r);game.rng.seed(index+33);initial=game._choose_layout()
  candidates=[dict(kind=i['kind'],anchor=i['anchor']) for i in initial]
  for kind in r['kinds']:
   for anchor in art.manifest['anchors']:
    if anchor['support'] not in art.objects[kind]['supports']:continue
    a=art.placement_anchor(kind,anchor)
    if a is not None:candidates.append(dict(kind=kind,anchor=a))
  if r['template']=='study':
   for c in candidates:
    a=c['anchor']
    if a['id'].startswith(('back','shelf')):
     a['world'][0]=1.8+a['world'][0]*.45
     if a.get('support_bounds'):a['support_bounds'][:2]=[1.8+x*.45 for x in a['support_bounds'][:2]]
  overrides=[i for i in curated.get(r['template'],{}).get('items',[]) if i['anchor'].get('curated')]
  out[r['template']]=dict(items=overrides+candidates,surfaces=r['surfaces'])
 open('assets/props/home_rooms/photo_placements.json','w').write(json.dumps(out))
 print({k:len(v['items']) for k,v in out.items()})
finally:game.on_exit();pygame.quit()
