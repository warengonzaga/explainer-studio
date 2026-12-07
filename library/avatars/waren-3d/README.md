# Waren 3D avatar pack

Waren is Waren Gonzaga's official Explainer Studio avatar: a soft painted 3D-look chibi with low-poly faceted shading, short spiky black hair, thick black rectangular glasses, warm skin, a black T-shirt, dark navy cuffed jeans, and black sneakers. It matches the character used in Waren's social posts.

## Creator and version

- Creator: Waren Gonzaga
- Version: 1.0.0
- License or terms: [`LICENSE`](LICENSE)
- Pack ID: `waren-3d`

## Included animation frames

This pack follows Explainer Studio Avatar Pack Format v2. It includes talking, pointing, and emotion poses; talking and emotion eye sprites; and talking and emotion mouth sprites. The frame names and image placement are defined in `manifest.json`.

- `poses/talking.png`: idle, present, like, thinking, idea, celebrate.
- `poses/pointing.png`: top_left, left, bottom_left, top_right, right, bottom_right, viewer (index finger at the camera, eye contact), up, down.
- `poses/emotion.png`: smile, grin, laugh, sad, worried, surprised, angry.
- `eyes/talking.png`: open, closed, six diagonal/horizontal gaze directions, up, down. `eyes/emotion.png`: the seven emotions.
- `mouth/talking.png`: rest, closed, small, open, wide. `mouth/emotion.png`: the seven emotions.

Pose frames are 512 x 512 cells on a shared baseline, with no eyes or mouth drawn in; glasses are part of the pose. Eye frames are 256 x 128 and mouth frames 192 x 128, placed by `face.eyes` and `face.mouth`.

## Vertical gaze and pointing

Pointing poses `up` and `down` are in `poses/pointing.png` at `[1536,512,512,512]` and `[0,1024,512,512]`. Eye frames `up` and `down` are in `eyes/talking.png` at `[0,256,256,128]` and `[256,256,256,128]`. Both eyes move together on the vertical axis. Head and face placement stay the same as the other frames. Studio uses these frames for content above or below the presenter, not for the presenter's own speech bubble.

## Use

Run `explainer avatar-preview-pack <pack-folder> --output <pack-folder>/preview.png`, review the generated image, then run `explainer avatar-validate <pack-folder>`. Attach the folder to an Explainer Studio project after it passes validation.

## Credits and usage terms

Created by Waren Gonzaga. Licensed under the MIT License in [`LICENSE`](LICENSE). The character depicts Waren Gonzaga; the license covers the artwork files.
