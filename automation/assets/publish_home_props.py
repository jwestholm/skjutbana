"""Publish a complete household build after its software checks have passed."""
import hashlib
import json
from pathlib import Path

def publish(root):
    root=Path(root);raw=(root/'catalog.json').read_bytes();room_raw=(root/'rooms.json').read_bytes()
    props=json.loads(raw)['props'];rooms=json.loads(room_raw)['rooms']
    assert len(props)>=100 and len(rooms)==7
    assert set(props)=={k for room in rooms for k in room['kinds']}
    for room in rooms:
        assert (root/room['image']).is_file()
        assert (root/room['depth_map']).is_file()
        if room.get('camera'):
            assert len(room['items']) >= 10
            assert room['camera']['range_depth_ratio'] > 0
            assert all(len(room['camera'][key]) == 3 for key in ('eye','right','up','forward'))
    for spec in props.values():
        assert set(spec['views'])=={'iso_left','iso_right','front'}
        for view in spec['views'].values():
            for part in view['parts'].values():
                assert (root/part['sprite']).is_file() and (root/part['depth_map']).is_file()
    marker=dict(schema='shared-home-rooms-1',props=len(props),rooms=len(rooms),
                manifest_sha256=hashlib.sha256(raw+room_raw).hexdigest(),
                validation='software assets/gameplay/physics only; physical camera accuracy is not certified')
    temporary=root/'ready.json.tmp';temporary.write_text(json.dumps(marker,indent=2));temporary.replace(root/'ready.json')
    print('Published complete household pack:',len(props),'props,',len(rooms),'rooms')

if __name__=='__main__':
    import sys
    publish(sys.argv[1])
