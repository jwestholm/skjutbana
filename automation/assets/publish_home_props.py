"""Publish a complete household build after its software checks have passed."""
import hashlib
import json
from pathlib import Path

def publish(root):
    root=Path(root);raw=(root/'catalog.json').read_bytes();room_raw=(root/'rooms.json').read_bytes()
    props=json.loads(raw)['props'];rooms=json.loads(room_raw)['rooms']
    assert len(props)>=100 and len(rooms)==7
    packs=[(root,props)]
    furniture=root.parent/'home_furniture'
    if any(room.get('furniture') for room in rooms):packs.append((furniture,json.loads((furniture/'catalog.json').read_text())['props']))
    assert set().union(*(set(p) for _,p in packs))=={k for room in rooms for k in room['kinds']}
    for room in rooms:
        assert (root/room['image']).is_file()
        assert (root/room['depth_map']).is_file()
        if room.get('camera'):
            assert len(room['items']) >= 10
            assert room['camera']['range_depth_ratio'] > 0
            assert all(len(room['camera'][key]) == 3 for key in ('eye','right','up','forward'))
    for base,catalog in packs:
        for spec in catalog.values():
            assert set(spec['views'])=={'iso_left','iso_right','front'}
            for view in spec['views'].values():
                for part in view['parts'].values():
                    assert (base/part['sprite']).is_file() and (base/part['depth_map']).is_file()
    from content.games.home_room_art import asset_digest
    marker=dict(schema='shared-home-rooms-1',props=sum(len(p) for _,p in packs),rooms=len(rooms),
                manifest_sha256=asset_digest(root),
                validation='software assets/gameplay/physics only; physical camera accuracy is not certified')
    temporary=root/'ready.json.tmp';temporary.write_text(json.dumps(marker,indent=2));temporary.replace(root/'ready.json')
    print('Published complete household pack:',sum(len(p) for _,p in packs),'props,',len(rooms),'rooms')

if __name__=='__main__':
    import sys
    publish(sys.argv[1])
