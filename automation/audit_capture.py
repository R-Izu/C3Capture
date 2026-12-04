"""Audit recorded render dimensions, loop endpoint images and encoded frame counts."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def audit(folder):
    folder=Path(folder)
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8-sig'))
    if manifest['status']!='complete':
        raise ValueError('Run is not complete: '+manifest['status'])
    results=[]
    for group in manifest['groups']:
        directory=folder/group['name']
        path=json.loads((directory/'camera_path.json').read_text())
        loop=manifest['config'].get('loop',True)
        source=next(g for g in manifest['config']['groups'] if g['name']==group['name'])
        loop=source.get('loop',loop)
        if loop and path['frames'][0]!=path['frames'][-1]:
            raise AssertionError('Camera endpoints differ')
        if len(group['videos'])!=len(source['inputs']):
            raise AssertionError('Missing videos')
        for video in group['videos']:
            label=video['label']
            first=(directory/(label+'_view_000000.png')).read_bytes()
            last=(directory/(label+f'_view_{len(path["frames"])-1:06d}.png')).read_bytes()
            for image in (first,last):
                if image[:8]!=b'\x89PNG\r\n\x1a\n':
                    raise AssertionError('Invalid PNG')
                if list(struct.unpack('>II',image[16:24]))!=group['resolution']:
                    raise AssertionError('Wrong actual render size')
            if loop and first!=last:
                raise AssertionError('First and last source images differ')
            if hashlib.sha256(first).hexdigest()!=video['first_source_sha256']:
                raise AssertionError('Source image hash mismatch')
            stream=video['verification']['streams'][0]
            if int(stream['nb_read_frames'])!=group['frame_count']:
                raise AssertionError('Encoded frame count mismatch')
            if [stream['width'],stream['height']]!=group['resolution']:
                raise AssertionError('Wrong encoded size')
            results.append({'group':group['name'],'label':label,'frames':group['frame_count'],
                            'resolution':group['resolution'],'loop_source_equal':first==last})
    (folder/'audit.json').write_text(json.dumps(results,indent=2))
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder')
    args=parser.parse_args()
    print(json.dumps(audit(args.folder),indent=2))
