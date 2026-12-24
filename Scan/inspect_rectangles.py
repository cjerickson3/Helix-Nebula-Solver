from pathlib import Path
import cv2
import numpy as np
from .rectangular import corners, g


def inspect(folder):
    for path in sorted(folder.glob('*')):
        im = cv2.imread(str(path))
        if im is None or path.stem.lower() == 'center':
            continue
        green = path.stem.lower().startswith('green')
        bg = im[:, :, 1 if green else 2].astype(float) - im[:, :, 0]
        _, mask = cv2.threshold(np.clip(bg+100, 0, 255).astype('uint8'), 0, 255,
                                cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        # First magenta sheet has narrow gaps that close at Otsu's threshold.
        if path.name.lower() == 'magenta.png':
            mask = (im[:, :, 2] < 85).astype(np.uint8)*255
        else:
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        big = [c for c in contours if cv2.contourArea(c) > (100000 if path.suffix.lower() == ".png" else 30000)]
        print(path.name, len(big), 'components')
        for c in big:
            if cv2.contourArea(c) > 1.5 * np.median([cv2.contourArea(a) for a in big]):
                cv2.drawContours(im, [c], -1, (0, 0, 255), 10)
                continue
            if path.name.lower() == 'magenta.png':
                # Fill interior colour gaps independently after separating pieces.
                x, y, w, h = cv2.boundingRect(c)
                patch = np.zeros((h+100, w+100), np.uint8)
                origin = np.array([x-50, y-50], np.int32)
                cv2.drawContours(patch, [c-origin], -1, 255, -1)
                patch = cv2.morphologyEx(patch, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
                c = max(cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                        key=cv2.contourArea) + origin
            p = g.smooth_closed(g.resample_closed(c[:, 0]))
            q = p[corners(p)].astype('int32')
            cv2.polylines(im, [q], True, (0, 255, 255), 6)
            for pt in q:
                cv2.circle(im, tuple(pt), 14, (0, 0, 255), -1)
        cv2.imwrite('../'+path.name+'.jpg', cv2.resize(im, (420, int(420*im.shape[0]/im.shape[1]))))


if __name__ == '__main__':
    import sys
    inspect(Path(sys.argv[1]))
