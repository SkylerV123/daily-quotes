"""Tools for daily-quotes: one new picture and one new quote for every day, never repeated.

  python3 studio.py search "HiRISE dunes" [page]     contact sheet of NASA photos not used yet -> /tmp/dq/search.jpg
  python3 studio.py check "quote" ["quote" ...]       is each quote word for word in one of the books, and still unused?
  python3 studio.py try batch.json                    make every picture of a batch in /tmp/dq, with a sheet to look at
  python3 studio.py add batch.json                    the same, and save them as the next days in days/ and index.json
  python3 studio.py status                            how far ahead the pictures reach
"""
import sys, os, re, io, json, glob, itertools, subprocess, datetime, urllib.parse as U
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = '/tmp/dq'; os.makedirs(TMP, exist_ok=True)
f = np.float32; S = 10; W, H = 342 * S, 162 * S
yy, xx = np.mgrid[0:H, 0:W].astype(f) / S
SE, SA = HERE + '/fonts/quote.ttf', HERE + '/fonts/name.ttf'

# dark, deep, main, light, highlight. No cream, beige or mustard.
INKS = dict(
 blue=['020617','0a1f8f','1f4df0','7fb2ff','f2f8ff'], coral=['12030f','7a1030','ff4a2e','ffa58c','fff1ee'],
 teal=['01100f','035650','08a596','7be8da','f0fffc'], violet=['0b0618','3b1a7a','8b5cf6','d3b8ff','fbf7ff'],
 magenta=['0a0214','4a0f6b','d0227f','ff8fae','fff3f6'], orange=['120402','6b1a08','f0561f','ffab73','fff2ea'],
 green=['010d07','07482a','17a35a','8cf0b4','f3fff7'], red=['120206','6e0720','e0203a','ff8b8b','fff0f0'],
 ice=['03131f','0d4a6e','4aa6d6','b9e6fa','fbfeff'], silver=['06080f','2a3246','76839c','c4cede','ffffff'],
 pink=['1a0516','7c1f5c','f0609f','ffb7d2','fff4f9'], indigo=['040414','1c1a66','4b46d8','a7a6ff','f6f6ff'])
BOOKS = [205,16643,2944,1322,15877,2680,45109,10661,64576,43855,20203,216,100,2376,23,202,145,652,3330,2017,3600,575,5500,
         58821,34901,16287,8438,1497,1998,135,1184,1260,1342,98,1400,12242,514,3420,5827]

def curl(url, out=None, t=90):
    r = subprocess.run(['curl','-s','-L','-m',str(t)] + (['-o',out] if out else []) + [url], capture_output=True)
    return r.stdout.decode('utf-8','ignore')
def index(): return json.load(open(HERE + '/index.json'))
def plain(s): return re.sub(r'[^a-z0-9]+',' ',re.sub(r'\[\d+\]|\[\w\]','',s).replace('’',"'").lower()).strip()

# ---------- quotes
def library():
    os.makedirs(TMP + '/books', exist_ok=True); t = {}
    for i in BOOKS:
        p = f'{TMP}/books/{i}.txt'
        if not os.path.exists(p) or os.path.getsize(p) < 5000: curl(f'https://www.gutenberg.org/cache/epub/{i}/pg{i}.txt', p, 60)
        t[i] = open(p, errors='ignore').read()
    return t
def check(quotes):
    lib = library(); pl = {i: plain(x) for i, x in lib.items()}; used = {plain(d['quote']) for d in index()['days'].values()}; ok = True
    for q in quotes:
        k = plain(q); hit = [i for i, x in pl.items() if k in x]
        dup = any(k in u or u in k for u in used); good = bool(hit) and not dup; ok &= good; used.add(k)
        title = re.search(r'Title: (.*)', lib[hit[0]]).group(1).strip() if hit else 'NOT FOUND IN ANY BOOK'
        print(('ok       ' if good else 'NO       ') + q + '  <' + title + '>' + ('  ALREADY USED' if dup else ''))
    return ok

# ---------- photos
def nasa(q, page=1):
    try: items = json.loads(curl(f'https://images-api.nasa.gov/search?media_type=image&page_size=48&page={page}&q=' + U.quote(q)))['collection']['items']
    except Exception: return []
    used = {d['photo'] for d in index()['days'].values()}
    return [(x['data'][0]['nasa_id'], x['data'][0]['title'], x['links'][0]['href'].replace('http:','https:')) for x in items if x['data'][0]['nasa_id'] not in used]
def search(q, page=1):
    R = nasa(q, page); s = 220; o = Image.new('RGB', (6*s, max(1,(len(R)+5)//6)*(s+22))); d = ImageDraw.Draw(o)
    for k, (i, t, u) in enumerate(R):
        curl(U.quote(u, safe=':/~'), TMP + '/th.jpg', 30)
        try: im = Image.open(TMP + '/th.jpg').convert('RGB')
        except Exception: continue
        im.thumbnail((s-4, s-4)); x, y = k%6*s, k//6*(s+22); o.paste(im, (x, y)); d.text((x, y+s-3), i, fill='white')
        print(i, '|', t)
    o.save(TMP + '/search.jpg'); print(TMP + '/search.jpg')
def photo(src):
    """src is a NASA id, or an https address of another free-to-use photo."""
    p = TMP + '/src_' + re.sub(r'\W','_',src)[-60:] + '.jpg'
    if not os.path.exists(p):
        u = src
        if not src.startswith('https:'):
            it = [x['href'] for x in json.loads(curl('https://images-api.nasa.gov/asset/' + U.quote(src)))['collection']['items']]
            u = U.quote([x for k in ('~large.jpg','~orig.jpg','~medium.jpg') for x in it if x.endswith(k)][0].replace('http:','https:'), safe=':/~')
        curl(u, p, 180)
    return Image.open(p).convert('RGB')

# ---------- the picture
def lum(a): return a @ np.array([.25,.62,.13], f)
def blur(a, s, q=6): return cv2.resize(cv2.GaussianBlur(cv2.resize(a,(a.shape[1]//q,a.shape[0]//q),interpolation=cv2.INTER_AREA),(0,0),s*S/q),(a.shape[1],a.shape[0]))
def ramp(v, cs, ps):
    o = np.zeros(v.shape+(3,), f); c = [(np.array([int(x[i:i+2],16) for i in (0,2,4)],f)/255)**2.2 for x in cs]
    for k in range(3): o[...,k] = np.interp(v, ps, [q[k] for q in c])
    return o
def ink(src, cool='blue', warm=None, box=(0,.1,1), flip=False, turn=0, gam=1.15, keep=0, dark=.6, seed=1):
    """box is (left, top, right) as shares of the photo; the height follows. cool and warm are INKS for its two colours.
    gam over 1 is darker. keep (0 to 1) lets the photo's own colour through. dark is how much the middle is calmed for the words."""
    im = photo(src)
    if turn: im = im.rotate(turn, expand=True)
    if flip: im = im.transpose(0)
    w, h = im.size; x0, x1 = box[0]*w, box[2]*w; hh = (x1-x0)*H/W; y0 = min(box[1]*h, h-hh)
    if y0 < 0: raise SystemExit(f'{src}: box is too tall for this photo ({w}x{h}); use a narrower one')
    im = im.crop((x0,y0,x1,y0+hh)); a = np.asarray(im.resize((W,H),Image.LANCZOS)).astype(f)/255; L = a @ np.array([.3,.59,.11],f)
    lo, hi = np.percentile(L,[1.5,99.3]); v = np.clip((L-lo)/(hi-lo+1e-4),0,1)
    v = np.clip(v**gam + (L-blur(L,W/14/S))*.55,0,1); v = np.clip(v + (L-cv2.GaussianBlur(L,(0,0),S*.5)),0,1)
    t = cv2.GaussianBlur(a[...,0]-a[...,2],(0,0),S*.35); q = np.percentile(t,[15,92]); t = np.clip((t-q[0])/(q[1]-q[0]+1e-4),0,1); t = (t*t*(3-2*t))[...,None]
    ps = [0,.28,.55,.8,1]; o = ramp(v,INKS[cool],ps)*(1-t) + ramp(v,INKS[warm or cool],ps)*t
    if keep:
        l = a**2.2; g = lum(l)[...,None]; o = o*(1-keep) + np.maximum(g+(l-g)*1.6,0)*keep
    o = o*.9 + blur(o,1)*.14; m = np.exp(-((np.abs(xx-171)/152)**4+(np.abs(yy-80)/48)**4)**.6)
    o = o*((1-dark*.55*m)/(1+6.4*dark*lum(o)*m))[...,None]
    o = np.clip(o,0,1)**(1/2.2); n = cv2.GaussianBlur(np.random.default_rng(seed).normal(0,1,(H,W)).astype(f),(0,0),1.6); n /= n.std()
    o = o + (n*.024*(.45+o.mean(2)))[...,None]; r = o.copy(); r[:,2:,0] = o[:,:-2,0]; r[:,:-2,2] = o[:,2:,2]
    return Image.fromarray((r.clip(0,1)*255).astype('uint8'))

# ---------- the words
F0 = ImageFont.truetype(SE, 1000)
def wid(t): return F0.getlength(t)/1000 - .043*(len(t)-1)
def wrap(q, big, maxn, room, width):
    w = q.split(); best = None
    for n in range(1, min(maxn,len(w))+1):
        for c in itertools.combinations(range(1,len(w)), n-1):
            e = [0,*c,len(w)]; L = [' '.join(w[e[i]:e[i+1]]) for i in range(n)]; ws = [wid(t) for t in L]; z = min(big, width/max(ws), room/(n*.96+.1))
            s = z - (max(ws)-min(ws))*z*.022 + sum(.5 for t in L[:-1] if re.search(r'[,;:!?.]$',t))
            if best is None or s > best[0]: best = (s, L, z)
    return best[1], best[2]
def letter(im, L, who, y, z, cx, col=(250,250,248), small=10.5, gap=17.5):
    d = ImageDraw.Draw(im)
    def line(t, p, z, tr, y):
        F = ImageFont.truetype(p, int(z*S)); g = [F.getlength(t[i:i+2])-F.getlength(t[i+1:i+2])+tr*z*S for i in range(len(t))]; X = cx*S-(sum(g)-tr*z*S)/2
        for c, a in zip(t, g): d.text((X,y*S),c,font=F,fill=col,anchor='ls'); X += a
    for i, t in enumerate(L): line(t, SE, z, -.043, y+z*.96*i)
    line(who, SA, small, -.005, y+z*.96*(len(L)-1)+gap); return im
def wide(art, q, who, top=False, col=(250,250,248)):
    im = art.copy(); L, z = wrap(q, 23 if top else 25, 3, 49 if top else 72, 276); n = len(L)
    if z < 15.5: print('   words are small, pick a shorter quote:', q[:50])
    y = (18+z*.80 if n > 1 else 44) if top else 73-(n-1)*z*.48+z*.30
    return letter(im, L, who, y, z, 171, col)
def square(art, q, who, col=(250,250,248), ribbed=False):
    im = art.crop((int(90*S),0,int(252*S),H)); im = glass(im, 23) if ribbed else im; L, z = wrap(q, 21, 6, 104, 134); n = len(L)
    if col[0] > 50:
        a = np.asarray(im).astype(f)/255; X, Y = np.meshgrid(np.linspace(-1,1,a.shape[1]),np.linspace(-1,1,a.shape[0])); m = np.exp(-((X/.95)**4+(Y/.9)**4))
        im = Image.fromarray((a*(1-.42*m)[...,None]*255).astype('uint8'))
    else:
        im = Image.fromarray((255-(255-np.asarray(im).astype(f))*.35).astype('uint8'))
    return letter(im, L, who, 74-(n-1)*z*.48+z*.30, z, 81, col, 10, 16)

# ---------- the glass: the same day behind ribbed glass. The widget lays it over the clear picture, one pane for each thing to do
def glass(art, ribs=48):
    a = np.asarray(art); h, w = a.shape[:2]; r = w/ribs; x = np.arange(w, dtype=np.float32); c = (np.floor(x/r)+.5)*r; u = (x-c)/(r/2)
    s = np.abs(c+np.sign(u)*np.abs(u)**1.25*r/2*5.5); s = np.where(s > w-1, 2*(w-1)-s, s).astype(np.float32)
    k = S/5; b = cv2.GaussianBlur(a,(0,0),sigmaX=3*k,sigmaY=11*k)
    g = cv2.remap(b,np.tile(s,(h,1)),np.tile(np.arange(h,dtype=np.float32)[:,None],(1,w)),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    g *= (1-.42*np.clip(u,0,1)**2.2-.10*np.clip(-u,0,1)**3)[None,:,None]
    g += (255-g)*(np.exp(-((u+.62)/.13)**2)*.17)[None,:,None]*(.35+.65*g.mean(2,keepdims=True)/255)
    return Image.fromarray(g.clip(0,255).astype('uint8'))

# ---------- days
def save(day, art, q, who, photo_id, top=False, col=(250,250,248), folder=None):
    folder = folder or HERE + '/days'
    wide(art,q,who,top,col).resize((1026,486),Image.LANCZOS).save(f'{folder}/{day}.webp',quality=86,method=6)
    square(art,q,who,col).resize((486,486),Image.LANCZOS).save(f'{folder}/{day}-square.webp',quality=86,method=6)
    wide(glass(art),q,who,top,col).resize((1026,486),Image.LANCZOS).save(f'{folder}/{day}-glass.webp',quality=84,method=6)
    square(art,q,who,col,True).resize((486,486),Image.LANCZOS).save(f'{folder}/{day}-square-glass.webp',quality=84,method=6)
    return dict(quote=q, who=who, photo=photo_id)
def batch(path, really):
    B = json.load(open(path)); I = index(); used = {d['photo'] for d in I['days'].values()}
    if not check([b['quote'] for b in B]): raise SystemExit('Mend the quotes first.')
    P = [b['photo'] for b in B]; twice = [p for i, p in enumerate(P) if p in used or p in P[:i]]
    if twice: raise SystemExit('Photos used before: ' + ', '.join(twice))
    d = datetime.date.fromisoformat(max(I['days'])); out = HERE + '/days' if really else TMP + '/try'; os.makedirs(out, exist_ok=True)
    o = Image.new('RGB',(3*522+9,((len(B)+2)//3)*252+9),(226,229,232))
    for k, b in enumerate(B):
        d += datetime.timedelta(1); art = ink(b['photo'], seed=k+d.toordinal()%97, **b.get('look',{})); e = save(d.isoformat(), art, b['quote'], b['who'], b['photo'], folder=out); I['days'][d.isoformat()] = e
        o.paste(Image.open(f'{out}/{d.isoformat()}.webp').resize((513,243),Image.LANCZOS),(9+k%3*522,9+k//3*252)); print(d, b['who'])
    o.save(TMP + '/sheet.png'); print('Look at', TMP + '/sheet.png')
    if really: json.dump(I, open(HERE + '/index.json','w'), ensure_ascii=False, indent=0)
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['search']: search(a[1], int(a[2]) if a[2:] else 1)
    elif a[:1] == ['check']: check(a[1:])
    elif a[:1] in (['try'],['add']): batch(a[1], a[0] == 'add')
    elif a[:1] == ['status']:
        D = index()['days']; print(len(D), 'days, up to', max(D), '|', (datetime.date.fromisoformat(max(D))-datetime.date.today()).days, 'days ahead')
    else: print(__doc__)
