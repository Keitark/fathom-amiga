"""Original indexed graphics and cross-sections. No rendered animation frames."""

import math
import numpy as np
from PIL import Image, ImageDraw

W, H = 320, 192
HORIZON = 112
TAU = math.tau
X0 = 32
# Thresholds give the different copies of Denise's bitplanes a common grain.
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


def grain(h, w):
    return np.tile(BAYER, ((h+3)//4, (w+3)//4))[:h, :w]


def planes(indices, count):
    assert indices.ndim == 2 and indices.shape[1] % 16 == 0
    assert indices.min() >= 0 and indices.max() < 1 << count
    return [np.packbits((indices >> i) & 1, axis=1).tobytes() for i in range(count)]


def wordmark():
    # Bespoke split strokes with a diamond counter and flared terminals.
    img = Image.new("L", (384, HORIZON))
    draw = ImageDraw.Draw(img)
    paths = [
        [[(0, 24), (0, 1), (24, 1)], [(0, 12), (17, 12)]],
        [[(0, 24), (12, 0), (24, 24)], [(7, 17), (17, 17)]],
        [[(0, 1), (24, 1)], [(12, 1), (12, 24)]],
        [[(1, 0), (1, 24)], [(23, 0), (23, 24)], [(1, 12), (23, 12)]],
        [[(8, 0), (16, 0), (23, 7), (23, 17), (16, 24), (8, 24),
          (1, 17), (1, 7), (8, 0)]],
        [[(0, 24), (0, 0), (12, 13), (24, 0), (24, 24)]]
    ]
    for j, glyph in enumerate(paths):
        for line in glyph:
            draw.line([(87+37*j+x, 19+y) for x, y in line], fill=1, width=3)
    # The craft and its wake become the recurring symbol on the scope.
    draw.line((173, 53, 188, 53, 192, 57, 196, 53, 211, 53), 1, 1)
    draw.line((186, 50, 192, 53, 198, 50), 1, 1)
    return np.array(img)


def coast():
    """A coastal lantern, stacked cliffs, crescent halo and wind-sheared clouds."""
    rng = np.random.default_rng(407)
    w, h = 384, HORIZON
    y, x = np.indices((h, w))
    x -= X0
    dith = grain(h, w)
    a = np.ones((h, w), np.uint8)
    # High air, nearly horizontal brush strokes.
    for _ in range(74):
        u, v = rng.integers(-25, 340), rng.integers(5, 81)
        if not (38 < u < 275 and v < 49):
            a[v, u+X0] = rng.choice([2, 2, 3, 14])
    for cx, cy, rx, ry in [(22, 48, 91, 6), (298, 39, 49, 4),
                            (282, 59, 80, 9), (27, 70, 84, 8), (122, 78, 44, 2)]:
        for _ in range(210):
            z = rng.uniform(-1, 1)
            u = int(cx+X0+rx*z)
            v = int(cy+rng.normal()*ry*(1-z*z)*.58 - 2*z)
            length = int(rng.integers(3, 26))
            if 0 <= v < h:
                a[v, max(0, u-length):max(0, u+length)] = 14 if v > cy+ry*.43 else 2
    r = np.hypot(x-183, y-97)
    a[(abs(r-49) < .42) & (dith > .08)] = 14
    a[(r < 47) & (r > 44) & (dith > (r-44)*.32)] = 14
    a[r < 44] = 12
    a[(r <= 44) & (r > 42.9)] = 11
    for k in range(52):
        u, v = int(rng.integers(5, 364)), int(rng.integers(67, 108))
        a[v, max(0,u-rng.integers(6,44)):u] = rng.choice([14, 14, 13])
    # Terrain profiles with hand-placed saddles and thin sunward edges.
    for line, col, light in [
        ([(0,82), (66,87), (86,90), (108,85), (121,89), (140,101), (161,104),
          (184,109), (206,106), (224,96), (235,98), (263,82), (282,91), (323,64)], 4, 13),
        ([(0,62), (42,87), (83,90), (103,101), (133,104), (150,108),
          (182,115), (218,106), (242,100), (270,86), (280,88), (302,74), (320,78)], 5, 6),
        ([(0,70), (42,94), (73,96), (106,105), (134,114), (226,114),
          (255,105), (277,94), (292,97), (319,80)], 8, 9)]:
        level = np.interp(x[0], *zip(*line))
        for per, amp in [(3, 1.5), (7, 2.7), (22, 3)]:
            level += np.interp(x[0], np.arange(-32,353,per),
                               rng.uniform(-amp, amp, len(np.arange(-32,353,per))))
        a[y >= level] = col
        a[(y >= level) & (y < level+1.3) & (dith < .53)] = light
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)

    def poly(coords, fill):
        d.polygon([(px+X0, py) for px, py in coords], fill)

    def line(coords, fill, weight=1):
        d.line([(px+X0, py) for px, py in coords], fill, weight)

    # A black headland. Vertical striations run to the tide line.
    poly([(-32,58), (6,70), (17,84), (32,87), (37,90), (55,82),
          (64,83), (70,88), (79,89), (84,99), (99,102), (105,109),
          (121,110), (126,112), (-32,112)], 7)
    for x0, y0, x1, y1 in [(6,70,16,84),(37,90,54,82),(64,83,77,89),
                            (79,89,84,99),(85,101,97,102),(99,102,104,109)]:
        line([(x0, y0),(x1,y1)],9)
        for _ in range(12):
            t = rng.random()
            u = round(x0 + (x1-x0)*t)
            v = round(y0 + (y1-y0)*t)
            line([(u,v+1),(u-int(rng.integers(1,7)),v+int(rng.integers(2,19)))],8)
    poly([(258,112),(271,109),(288,107),(294,98),(308,95),(328,72),(352,70),(352,112)],7)
    line([(276,109),(291,106),(295,98),(309,95),(314,88)],9)
    # Fresnel lantern, keeper's cottage and a fine mast.
    poly([(53,84),(56,60),(61,60),(64,85)],7)
    poly([(60,62),(62,62),(64,83),(62,83)],10)
    line([(54,61),(63,61)],7,2)
    poly([(55,60),(55,55),(62,55),(62,60)],7)
    poly([(56,59),(56,56),(61,56),(61,59)],11)
    poly([(53,55),(58,51),(64,55)],7)
    line([(58,51),(58,48)],7)
    line([(57,69),(58,69)],10)
    poly([(65,87),(65,78),(69,75),(73,79),(73,88)],7)
    line([(70,81),(70,82)],11)
    line([(58,58),(97,58)],14)
    line([(57,57),(60,57)],11,2)
    for i in range(17):
        u, v = rng.integers(234,301), rng.integers(104,111)
        line([(u,v),(u+int(rng.integers(2)),v)],10)
    # A lone skiff, with two gulls far above it.
    poly([(159,108),(168,108),(166,110),(161,110)],7)
    line([(164,101),(164,108)],7)
    poly([(163,102),(159,107),(163,107)],7)
    for u,v in [(127,61),(136,57),(235,70),(239,66)]:
        line([(u-3,v-1),(u,v+1),(u+2,v-1)],7)
    return np.array(im)


def medallion():
    """Three-bit anatomical drawing of a moon jelly in its inflated pose."""
    rng = np.random.default_rng(3960)
    h, w = 224, 384
    y, x = np.indices((h, w), dtype=float)
    x -= w / 2
    y -= 16
    th = grain(h, w)
    a = np.zeros((h, w), float)
    c, s = np.cos, np.sin
    # Long stinging threads and ruffled oral arms. Thicker filaments carry
    # two highlights with a dark lumen in between them.
    for i in range(35):
        v = i/34*2-1
        t = (y - 63 + 6*np.cos(6*v)) / rng.uniform(93, 169)
        phase = rng.uniform(0, TAU)
        path = (v*(74-47*t) + (5+6*t)*s(t*10+phase) +
                8*s(7*t) + 8*t*c(t*12+3*v) + t*13)
        r = abs(x-path)
        width = rng.uniform(.28,1.32)
        thread = (1-np.clip(t,0,1)**3)*((i%5)*.52+2.8)
        thread *= (.77 + .23*c(t*65 + phase)) * np.exp(-r*r/(width**2))
        a = np.maximum(a, np.where((t > 0) & (t < 1), thread, 0))
    for i in range(6):
        t = (y-55) / (95+24*math.sin(5*i))
        wv = (i-2.5)*12 + 12*s(t*9+3*i) + 6*t*s(t*14+i)
        radius = 1+6*np.maximum(0, 1-t) * (1+.48*s(47*t+i))
        u = (x - wv + 1.8*s(125*t+i)) / radius
        cord = 1.2 + 3*(.5+.5*c(8*u+13*t+i)) + (abs(u) > .84)*1.3
        cord *= .78+.22*s(75*t+u*2)
        a = np.maximum(a, np.where((abs(u)<1) & (t>0) & (t<1), cord, 0))
    # Ellipsoidal normals, radial pleats, a glass rim and four luminous lobes.
    u = x/85
    rim = 70-7*u*u+2.4*s(30*u)+1.8*c(14*u)
    v = (y-67)/53
    r = np.hypot(u,v)
    angle = np.arctan2(u,-v)
    flutes = .55+.45*c(angle*16 + .64*s(1.8*r))
    r += (flutes-.5)*.017
    mask = (r < 1) & (y < rim)
    n = np.sqrt(np.maximum(0,1-r*r))
    shine = np.maximum(0, -.52*u-.71*v+.46*n)
    lum = (1.5 + 2.6*r*r + .61*c(v*12+u*2) + 1.4*flutes**5
           + 2.5*shine**14 + 3*np.exp(-((r-.97)/.016)**2))
    lum += 1.7*np.exp(-((r-.77-.033*s(11*angle))/.021)**2) * (flutes > .3)
    for i in range(4):
        x0, y0 = (-29,-11,11,29)[i], (49,40,40,49)[i]
        d = np.hypot((x-x0)/10, (y-y0)/10)
        lum += 2.7*np.exp(-((d-.84)/.17)**2)
    a = np.where(mask, lum, a)
    a = np.where((abs(u)<1) & (abs(y-rim) < 2.1), 5.6+1.36*c(49*u), a)
    for j in range(180):
        xx, yy = rng.integers(110,275),rng.integers(33,82)
        if mask[yy,xx]:
            a[yy,xx] += rng.uniform(1,3.7)
    return np.clip(np.floor(a + th), 0, 7).astype(np.uint8)


def rays():
    """A second, independently addressed field of caustics and water shafts."""
    y, x = np.indices((240, 416), dtype=float)
    x = (x-209)/(175+y*.64)
    light = (.45 + .33*np.cos(12*x) + .16*np.sin(35*x) +
             .22*np.sin(78*x) + .074*np.sin(183*x+1))
    fog = (1-y/282) * (.46 + 2.4*light) + .14
    return np.clip(np.floor(fog+grain(*y.shape)), 0, 3).astype(np.uint8)


def ruins():
    """Sunken observatory. Clear air is index 7, rock occludes the light field."""
    w, h = 416, 272
    im = Image.new("L", (w,h), 7)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(952)

    def buttress(cx, base, top, r, k):
        d.polygon([(cx-r-4,base),(cx-r,top+9),(cx-r-2,top),
                   (cx+r+3,top-2),(cx+r,top+10),(cx+r+3,base)], k)
        side = -1 if cx > w/2 else 1
        d.line((cx+side*r,top+7,cx+side*(r+3),base),k+2,2)
        for x in range(cx-r+2,cx+r-2,4):
            d.line((x,top+8,x-1,base),k+1,1)
        for y in range(top,base,23):
            d.line((cx-r-2,y,cx+r+2,y),k+1,2)
            d.line((cx-r-2,y+2,cx+r+2,y+2),k,1)
        for _ in range(r*3):
            x = cx+int(rng.integers(-r,r))
            d.line((x,top,x+int(rng.integers(-4,4)),top-int(rng.integers(0,8))),k,1)

    # Concentric, broken transit rings suspended behind the nearer arcade.
    for radius, c in [(72,6),(64,5),(59,6),(36,6),(30,6)]:
        box = (204-radius,120-radius,204+radius,120+radius)
        d.arc(box,188,321,c,3 if radius == 64 else 1)
        d.arc(box,346,512,c,3 if radius == 64 else 1)
    for k in range(48):
        a = k*TAU/48
        p = [(round(204+math.cos(a)*r),round(120+math.sin(a)*r))
             for r in [63, 76 if k%6==0 else 70]]
        d.line(p,5 if k%6==0 else 6,2 if k%6==0 else 1)
    for cx, top, r in [(15,60,12),(65,27,11),(91,110,8),(127,83,8),(157,148,7),
                       (242,155,6),(258,174,7),(289,66,10),(351,20,14),(380,70,10)]:
        buttress(cx,241,top,r,4)
    for level in (4,3,2):
        a = 202 + (4-level)*18
        for i in range(0,416):
            ridge = int(a-abs(i-200)*.27-10*math.sin(i/25+level)-rng.uniform(0,7))
            d.line((i,ridge,i,h),level)
    for cx, top, r in [(16,18,20),(78,67,15),(310,34,17),(360,110,14),(404,15,22)]:
        buttress(cx,261,top,r,1)
    # Steps converging on the space beneath the observatory.
    for j in range(10):
        y = 187+j*4+j*j//4
        rw = 22+5*j
        d.rectangle((202-rw,y,202+rw,y+2+j//3),1)
        d.line((202-rw,y,202+rw,y),4)
    for side in [-1,1]:
        def kelp(x,y,bend,length,width):
            p = [(x,y)]
            for j in range(1,length):
                p.append((x+int(4*math.sin(j/8+bend)+.21*j*bend), y-j))
            d.line(p,0,width)
            for k in range(4,len(p),6):
                x1,y1=p[k]
                d.line((x1,y1,x1+int(rng.integers(-6,8)),y1-5),1)
        for j in range(166):
            x = 207 + side*int(rng.integers(55,210))
            y = int(248 - abs(206-x)*.48 + 10*math.sin(x/19))
            d.ellipse((x-14,y-4,x+16,h+70),0)
            if j%4 == 0:
                kelp(x,y,rng.uniform(-2,2),int(rng.integers(9,53)),int(rng.integers(1,4)))
    return np.array(im)


def apparition(jelly):
    """The same bell seen above the water on the return journey."""
    out = np.zeros((HORIZON,384),np.uint8)
    small = jelly[16:208:2, 94:290:2]
    out[1:97,166:264] = (small > 2).astype(np.uint8)
    return out


def type_line(draw, left, top, text, scale=1):
    # Five hand-inked columns. Bit zero is the bottom of the character.
    glyphs = {
        "0":"3e4549513e", "1":"00217f0100", "2":"2345494931",
        "3":"2241494936", "4":"0c14247f04", "5":"7249494946",
        "6":"3e49494926", "7":"4047485060", "8":"3649494936",
        "9":"324949493e", "A":"3f4848483f", "B":"7f49494936",
        "C":"3e41414122", "D":"7f4141413e", "E":"7f49494941",
        "F":"7f48484840", "G":"3e4141492e", "H":"7f0808087f",
        "I":"00417f4100", "J":"020101017e", "K":"7f08142241",
        "L":"7f01010101", "M":"7f2010207f", "N":"7f2010087f",
        "O":"3e4141413e", "P":"7f48484830", "Q":"3e4145423d",
        "R":"7f484c4a31", "S":"3249494926", "T":"40407f4040",
        "U":"7e0101017e", "V":"7c0201027c", "W":"7e0106017e",
        "X":"6314081463", "Y":"60100f1060", "Z":"4345495161",
        " ":"0000000000", "/":"0106083040", ".":"0003030000",
        "+":"08083e0808", "-":"0808080808"
    }
    for char in text:
        for i, column in enumerate(bytes.fromhex(glyphs[char])):
            for j in range(7):
                if column & (64 >> j):
                    u, v = left+i*scale,top+j*scale
                    draw.rectangle((u,v,u+scale-1,v+scale-1),1)
        left += scale*7


def scope():
    # One still plane. The other three exposures are made by the 68000.
    im = Image.new("L",(384,H))
    d = ImageDraw.Draw(im)
    type_line(d, 48, 17, "SAMPLE 01", 1)
    type_line(d, 296, 17, "MEDUSA", 1)
    type_line(d, 99, 163, "16384 BYTES  /  1024 LIGHTS", 1)
    for x in range(48,337,6):
        k = 5 if x%24 == 0 else 1
        d.line((x,36,x,36+k),1)
        d.line((x,148,x,148-k),1)
        if x%24 == 0:
            for y in range(48,140,9):
                d.point((x,y),1)
    for x in (48,336):
        d.line((x-3,92,x+3,92),1)
        d.line((x,89,x,95),1)
    d.line((177,19,186,19,192,25,198,19,207,19),1)
    d.line((186,16,192,19,198,16),1)
    return np.array(im)


def ribbon():
    """128 views of a fluted, polished S-shaped glass extrusion.

    The surface rows are the source of two opposing scanline-addressed solids.
    Intersections in the final picture are real palette lookups on the OCS.
    """
    h, w = 128, 544
    y, x = np.indices((h, w))
    a = y * TAU/h
    lum = np.zeros_like(x, dtype=float)
    zbuf = np.full_like(x, -400, dtype=float)
    # Rotate the profile around its centre. Resolve the front skin per texel.
    for k in range(5):
        t = a + TAU*k/5
        r = 41 + 7 * math.sin(k*4.2)
        cx = r*np.cos(t)
        z = r*np.sin(t)
        rad = 19 + 6*math.cos(k*2.1)
        u = (x - w/2 - cx)/rad
        v = np.sqrt(np.maximum(0,1-u*u))
        z = z + rad * v
        cover = (abs(u)<1) & (z>zbuf)
        n = np.maximum(0, -.74*u + .66*v)
        value = (1.33 + .012*z + 1.6*v + 3.4*n**10 +
                 1.65*(u > .64) + 2*(abs(u)>.92) +
                 1.5*np.exp(-((u-.36)/.065)**2) + .38*np.sin(t*3+u*6))
        lum[cover] = value[cover]
        zbuf[cover] = z[cover]
    x = np.clip(np.floor(lum+grain(h,w)*.57), 0, 7).astype(np.uint8)
    return x, np.where(x, np.maximum(1,(x+1)*3//8), 0).astype(np.uint8)


def spiral():
    """Two coordinates of a corrugated polar field, no stored tunnel frames."""
    y, x = np.indices((256, 448), dtype=float)
    x, y = x-224, y-128
    r = np.hypot(x,y)
    phi = np.arctan2(y,x)
    z = np.log(1+r*.084)
    fac = np.minimum(1,r/18)
    depth = (z*13.5 + 1.1*np.cos(9*phi+3*z) + 1.2*np.sin(4*phi-z*5))
    az = phi*7/TAU + z*.53 + .035*np.sin(17*z+3*phi)
    a = np.floor(depth*fac+.3*grain(*y.shape)).astype(int) & 7
    b = np.floor((4*az+.2*grain(*y.shape))).astype(int) & 3
    return a.astype(np.uint8),b.astype(np.uint8)
