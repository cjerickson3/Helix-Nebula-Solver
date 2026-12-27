"""Build a separate, photo-specific Helix reference. Run python -m Scan.dave_reference.
Coordinates are native JPEG pixels ignoring EXIF. Grid is one-based including border.
Manual landmarks constrain approximate photometric seam tracing, not precision cuts.
"""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline

from .holes import describe, inventory
from .rectangular import descriptor

ROOT = Path(__file__).resolve().parents[1]
PHOTO = ROOT.parent / "Dave-3MP.jpg"
DB = ROOT / "resources/dave_reference.db"
INVENTORY = DB.with_name("helix_pieces.db")

# Corner rows, then signed tab centers on horizontal and vertical seams.
# Positive means the seam bulges down or right. Negative means up or left.
TOP = ((1680, 290), (3, 18), [
    [(53,281),(147,279),(232,274),(326,276),(414,282),(512,282),(601,274),(681,276)],
    [(55,369),(142,369),(238,363),(326,369),(421,377),(511,379),(604,374),(683,378)],
    [(51,474),(139,472),(234,480),(327,473),(423,474),(512,477),(600,473),(688,472)],
    [(54,568),(148,574),(236,573),(331,577),(420,581),(512,582),(602,574),(689,573)],
    [(57,673),(149,675),(239,674),(326,676),(424,671),(510,672),(606,672),(688,674)],
    [(54,771),(146,770),(242,766),(327,771),(424,767),(511,768),(605,767),(688,761)]
], [
    [-100,-186,-280,-370,466,558,-641],
    [98,-190,-284,376,-466,557,642],
    [-97,-188,-283,374,469,-558,642],
    [-97,-196,284,-373,468,560,-640],
    [102,195,-283,375,-469,557,644],
    [100,-198,284,-372,466,-555,641]
], [
    [328,-329,315,327,-330,335,330,-328],
    [-421,413,420,-420,427,-428,432,425],
    [521,523,532,-531,537,529,-527,528],
    [623,628,-623,631,-628,626,624,-623],
    [-712,723,722,-724,720,-713,729,-725]
])
BRIDGE = ((2350, 1980), (18, 25), [
    [(22,41),(110,40),(203,42),(290,44),(380,41),(470,40),(557,38)],
    [(20,137),(107,139),(202,132),(288,137),(385,137),(470,137),(555,134)],
    [(19,235),(106,230),(201,226),(288,229),(375,226),(466,226),(550,232)],
    [(20,315),(112,319),(201,321),(290,324),(382,323),(471,327),(553,322)]
], [
    [-60,-150,245,330,-420,-510],
    [-62,152,-240,326,426,-512],
    [61,-152,244,-330,-421,509],
    [-63,155,-241,331,421,-510]
], [
    [84,84,-86,87,-87,81,-79],
    [183,-183,176,-174,-179,181,-174],
    [-270,268,-265,269,-265,-271,-270]
])
CHECKS = {"I12": ("P04-C2",270), "I13": ("T03-G2",180),
          "K12": ("T03-E3",180), "M12": ("T03-C3",180)}

SCHEMA = """
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE pieces(id TEXT PRIMARY KEY,region TEXT, puzzle_row INTEGER,puzzle_col INTEGER,
    corners_json TEXT,nesw TEXT CHECK(length(nesw)=4),mean_lab_json TEXT,
    color_grid_json TEXT, crop_x INTEGER,crop_y INTEGER, rgba_png BLOB,
    UNIQUE(puzzle_row,puzzle_col));
CREATE TABLE edges(piece TEXT REFERENCES pieces, side TEXT,kind TEXT,
    profile_json TEXT, ridge_strength REAL,PRIMARY KEY(piece,side));
CREATE TABLE stars(piece TEXT REFERENCES pieces,x_px REAL,y_px REAL,peak_contrast REAL);
CREATE TABLE candidates(piece TEXT REFERENCES pieces,rank INTEGER,scan_id TEXT,
    clockwise INTEGER,score REAL,shape_error REAL,color_error REAL,
    PRIMARY KEY(piece,rank),UNIQUE(piece,scan_id,clockwise));
CREATE TABLE placements(piece TEXT PRIMARY KEY REFERENCES pieces,scan_id TEXT UNIQUE,
    clockwise INTEGER,status TEXT,source TEXT);
CREATE VIEW neighbors AS SELECT a.id piece,b.id neighbor,
    CASE WHEN a.puzzle_row>b.puzzle_row THEN 'N' WHEN a.puzzle_col<b.puzzle_col THEN 'E'
    WHEN a.puzzle_row<b.puzzle_row THEN 'S' ELSE 'W' END side
    FROM pieces a JOIN pieces b ON abs(a.puzzle_row-b.puzzle_row)+abs(a.puzzle_col-b.puzzle_col)=1;
CREATE VIEW validation AS SELECT p.*,c.rank,c.score FROM placements p LEFT JOIN candidates c
    ON p.piece=c.piece AND p.scan_id=c.scan_id AND p.clockwise=c.clockwise;
CREATE VIEW shortlist AS SELECT * FROM candidates WHERE rank<=5;
CREATE VIEW available AS
    SELECT piece, row_number() OVER(PARTITION BY piece ORDER BY rank) trial_rank,
           scan_id, clockwise, score FROM candidates
    WHERE piece NOT IN (SELECT piece FROM placements)
      AND scan_id NOT IN (SELECT scan_id FROM placements)
      AND substr(scan_id,1,3) NOT IN ('P23','P24','P25','P26','T03')
      AND scan_id NOT GLOB 'T02-?[123]';
"""

def encode(a):
    return json.dumps(np.asarray(a,dtype=float).round(2).tolist(),separators=(',',':'))


def trace(start, end, tip, vertical, ridge):
    # Smooth template with a narrow neck. Seek a continuous dark seam within
    # seven pixels of it, keeping endpoints fixed for adjoining pieces.
    axis = int(vertical)
    sign = np.sign(tip)
    center = abs(tip)-start[axis]
    length = end[axis]-start[axis]
    along = [0, (center-10)/2, center-10,center-11,center-12,center-8,
             center,center+9,center+12,center+10,center+10,(length+center+10)/2,length]
    outward = np.array([0,0,3,11,18,24,26,24,17,9,3,0,0])*sign
    points = start + np.outer(np.array(along)/length,end-start)
    points[:,1-axis] += outward
    # Two shoulders bend left beyond the straight chord in this photograph.
    bend = {(2369,863):-7, (2725,2206):-5}.get(tuple(start),0)
    points[:,1-axis] += bend*np.sin(np.pi*np.array(along)/length)
    t = np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    path = CubicSpline(t,points)(np.linspace(0,t[-1],144))
    norm = np.gradient(path,axis=0)[:,::-1]*[1,-1]
    norm /= np.linalg.norm(norm,axis=1,keepdims=True)
    shifts = np.arange(-7,8)
    samples = path[:,None,:]+norm[:,None,:]*shifts[None,:,None]
    values = cv.remap(ridge,samples.astype('f'),None,cv.INTER_LINEAR)
    cost = 0.003*shifts**2-values
    cost[[0,-1]] += 100*shifts**2
    transition = .035*(shifts[:,None]-shifts)**2
    back = []
    for i in range(1,len(cost)):
        opts = cost[i-1][:,None]+transition
        cost[i] += opts.min(0)
        back.append(opts.argmin(0))
    idx = [cost[-1].argmin()]
    for b in reversed(back):
        idx.append(b[idx[-1]])
    idx.reverse()
    offsets = gaussian_filter1d(shifts[idx].astype(float),1.7)
    offsets[[0,-1]] = 0
    return path+norm*offsets[:,None],float(values[np.arange(len(idx)),idx].mean())


def cells(region, landmarks, ridge):
    origin,(row,col),vertices,h,v = landmarks
    pts = np.array(vertices,float)+origin
    horizontal = [[trace(pts[i,j],pts[i,j+1],np.sign(t)*(abs(t)+origin[0]),False,ridge)
                   for j,t in enumerate(line)] for i,line in enumerate(h)]
    vertical = [[trace(pts[i,j],pts[i+1,j],np.sign(t)*(abs(t)+origin[1]),True,ridge)
                 for j,t in enumerate(line)] for i,line in enumerate(v)]
    for i in range(len(v)):
        for j in range(len(h[0])):
            label = (f'D{j+1}' if i==0 else f'Top-{i+1}-{j+1}') if region=='top' else chr(73+j)+str(11+i)
            sides = [horizontal[i][j],vertical[i][j+1],horizontal[i+1][j],vertical[i][j]]
            pattern = ''.join('T' if t>0 else 'S' for t in (-h[i][j],v[i][j+1],h[i+1][j],-v[i][j]))
            yield label,region,row+i,col+j,pattern,[(p if k<2 else p[::-1],s) for k,(p,s) in enumerate(sides)]

def catalog():
    scans = inventory(INVENTORY)
    grouped = {}
    for name,(p,lab) in scans.items():
        sides = describe(p)
        for r in range(4):
            rotated = sides[-r:]+sides[:-r]
            pattern = ''.join('T' if k=='TAB' else 'S' for k,_,_ in rotated)
            grouped.setdefault(pattern,[]).append((name,r*90,np.array([s[2] for s in rotated]),lab))
    return grouped


def add_piece(c, image, groups, label, region, row, col, pattern, edges):
    corners = np.array([p[0] for p,_ in edges])
    center = corners.mean(0)
    outline = np.rint(np.vstack([p for p,_ in edges])).astype('int32')
    x,y,w,h = cv.boundingRect(outline)
    mask = cv.fillPoly(np.zeros((h,w),np.uint8),[outline-[x,y]],255)
    crop = image[y:y+h,x:x+w]
    tile = np.dstack([crop,mask])
    tile[mask==0] = 0
    ok,png = cv.imencode('.png',tile)
    assert ok
    inside = cv.erode(mask,np.ones((11,11),np.uint8),borderValue=0)
    lab = cv.cvtColor(crop,cv.COLOR_BGR2LAB)
    mean = lab[inside>0].mean(0)
    grid = []
    for band in np.array_split(np.where(inside[:,:,None]>0,lab,np.nan),4):
        grid.append([np.mean(s[np.isfinite(s[:,:,0])],axis=0).round(1).tolist()
                     if np.isfinite(s).any() else None for s in np.array_split(band,4,axis=1)])
    c.execute('INSERT INTO pieces VALUES(?,?,?,?,?,?,?,?,?,?,?)',
              (label,region,row,col,encode(corners),pattern,encode(mean),json.dumps(grid),
               x,y,png.tobytes()))
    # Candidate starlight peaks, not verified astronomical sources.
    blue = crop[:,:,0].astype('f')
    contrast = cv.GaussianBlur(blue,(0,0),1.6)-cv.GaussianBlur(blue,(0,0),6)
    peaks = ((contrast==cv.dilate(contrast,np.ones((11,11),np.uint8))) &
             (contrast>30) & (inside>0) & (blue>crop[:,:,1].astype(float)+10))
    for cy,cx in zip(*np.nonzero(peaks)):
        c.execute('INSERT INTO stars VALUES(?,?,?,?)',
                  (label,float(x+cx),float(y+cy),float(contrast[cy,cx])))
    profiles = []
    for side,kind,(p,strength) in zip('NESW',pattern,edges):
        c.execute('INSERT INTO edges VALUES(?,?,?,?,?)',
                  (label,side,kind,encode(p),strength))
        # Inventory contours traverse each side counterclockwise in image space.
        profiles.append(descriptor(p[::-1],center)[2])
    # Compare profiles at a common scale. Never use placements here.
    profiles = np.array(profiles)
    def normalize(a):
        return a/np.mean(a[:,-1,0]-a[:,0,0])
    target = normalize(profiles)
    results = []
    for name,angle,scan,lab in groups.get(pattern,[]):
        shape = float(np.sqrt(np.mean(np.sum((normalize(scan)-target)**2,axis=2))))
        color = float(np.linalg.norm((mean-lab)*[.5,1,1]))
        results.append((shape+color*.0009,name,angle,shape,color))
    for rank,(score,name,angle,shape,color) in enumerate(sorted(results),1):
        c.execute('INSERT INTO candidates VALUES(?,?,?,?,?,?,?)',
                  (label,rank,name,angle,score,shape,color))


def build(path):
    image = cv.imread(str(PHOTO),cv.IMREAD_COLOR | cv.IMREAD_IGNORE_ORIENTATION)
    if image is None or image.shape[:2]!=(3000,4000):
        raise ValueError('Expected Dave-3MP.jpg in native landscape orientation')
    gray = cv.cvtColor(image,cv.COLOR_BGR2GRAY).astype('f')
    blur = cv.GaussianBlur(gray,(0,0),5)
    ridge = (blur-cv.GaussianBlur(gray,(0,0),1))/(blur+20)
    groups = catalog()
    c = sqlite3.connect(path)
    try:
        c.executescript(SCHEMA)
        metadata = {
            'source': PHOTO.name, 'photo_sha256':hashlib.sha256(PHOTO.read_bytes()).hexdigest(),
            'inventory_sha256':hashlib.sha256(INVENTORY.read_bytes()).hexdigest(),
            'scope':'Pilot. Manually seeded corners and tab directions. Approximate seams.',
            'grid':'Estimated one-based from top left including border. Bridge IDs use Chris grid.',
            'pixels':'Raw JPEG 4000x3000 ignoring EXIF. xy from top left. Corners NW NE SE SW. Profiles clockwise.',
            'colors':'OpenCV 8-bit Lab. 4x4 grid over crop, null for empty cells.',
            'stars':'Possible blue light peaks in photo coordinates. Contrast is relative to local blur.',
            'patterns':'NESW: T tab, S socket. Only matching patterns ranked. Scan A rotation clockwise.',
            'score':'Lower is better. Normalized outline RMS + 0.0009 weighted Lab distance. Not a probability.',
            'candidates':'Includes placed records and T02/T03 duplicates for testing. Never automatic placements.',
            'available':'Excludes placements, P23-P26, T03, T02 rows 1-3. Other already used pieces may appear.',
            'ridge_strength':'Mean relative darkness along traced seam, not confidence of identification.'}
        c.executemany('INSERT INTO metadata VALUES(?,?)',metadata.items())
        for region,landmarks in [('top',TOP),('bridge',BRIDGE)]:
            for cell in cells(region,landmarks,ridge):
                add_piece(c,image,groups,*cell)
        for label,(scan,angle) in CHECKS.items():
            c.execute('INSERT INTO placements VALUES(?,?,?,?,?)',
                      (label,scan,angle,'confirmed','Physical placement or connected T03 block'))
        c.commit()
        assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        assert c.execute('SELECT count(*) FROM pieces').fetchone()[0]==53
        assert c.execute('SELECT count(*) FROM edges').fetchone()[0]==212
        assert c.execute('SELECT count(*) FROM neighbors').fetchone()[0]==170
        assert c.execute('SELECT count(*) FROM validation WHERE rank=1').fetchone()[0]==4
        assert not c.execute("""SELECT * FROM neighbors n JOIN edges e USING(piece,side)
            JOIN edges f ON f.piece=n.neighbor AND f.side=substr('SWNE',instr('NESW',n.side),1)
            WHERE e.kind=f.kind OR e.profile_json IS NULL""").fetchall()
        for table in ['pieces','edges','stars','candidates','neighbors']:
            print(table,c.execute('SELECT count(*) FROM '+table).fetchone()[0])
        print(c.execute('SELECT piece,scan_id,rank FROM validation').fetchall())
    finally:
        c.close()


if __name__ == '__main__':
    if DB.exists():
        raise SystemExit('Preserving existing database. Move it aside before rebuilding.')
    with tempfile.TemporaryDirectory(dir=DB.parent) as folder:
        temp = Path(folder)/DB.name
        build(temp)
        temp.rename(DB)

