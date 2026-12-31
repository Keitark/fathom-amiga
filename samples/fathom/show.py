"""Direct the demo in tracker rows; emit control records, never pixel frames.

Register order for the five-plane scenes:
  BPL1,3,5 = three-bit material A; BPL2,4 = two-bit material B.
  A and B use separate source pitches, modulos, phases and scroll nibbles.
"""

import math
import struct
from functools import lru_cache
from math import sin, cos, pi, tau

import numpy as np

import art
import medusa
import score

H, SEA = art.H, art.HORIZON
PATTERN = score.TICKS*64
R = 0x180
NONE = 0x1fe0000


def sat(a):
    return max(0, min(1, a))


def ease(a):
    a = sat(a)
    return a*a*(3-2*a)


@lru_cache(None)
def rgb(word):
    return ((word>>8)&15, (word>>4)&15, word&15)


def mix(a, b, u):
    u = sat(u)
    x,y,z = [round(i+(j-i)*u) for i,j in zip(rgb(a),rgb(b))]
    return (x<<8) + (y<<4) + z


def ramp(colors, t):
    u = sat(t) * (len(colors)-1)
    k = min(math.floor(u),len(colors)-2)
    return mix(colors[k], colors[k+1], u-k)


def tint(a,b):
    r,g,v = [min(15,i+j) for i,j in zip(rgb(a),rgb(b))]
    return r*256+g*16+v


def index(a, b):
    return (a & 1) + ((a & 2)<<1) + ((a & 4)<<2) + ((b & 1)<<1) + ((b & 2)<<2)


def color(idx, word):
    return ((R+idx*2)<<16) | word


def composite(fn):
    out = [0]*32
    for a in range(8):
        for b in range(4):
            out[index(a,b)] = fn(a,b)
    return out


def static(y):
    return y


def constant(y):
    return 0


def fine(n):
    return round(n*256) & 65535


def sprite_data(style):
    # Five scanlines per use. Each channel can reappear eight times.
    if style == 1:
        shapes = [
            [0x0300,0x87c0,0x7fe0,0x87c0,0x0100],
            [0,0x0600,0xbe00,0x0600,0],
            [0x0180,0x43e0,0x3ff0,0x43e0,0x0180],
        ]
    else:
        shapes = [[0,0,0x1000,0,0], [0,0x2000,0x5000,0x2000,0],
                  [0,0,0x4000,0,0], [0,0,0x2000,0,0]]
    data = bytearray()
    for chan in range(6):
        for k in range(8):
            data += bytes(4)
            for row in shapes[(chan+3*k)%len(shapes)]:
                data += struct.pack(">HH", row, 0)
        data += bytes(4)
    return data


def sprites(chip, slow):
    tables = bytearray()
    size = len(sprite_data(1))
    for style in [1,2]:
        address = chip.add(f"sprites_{style}",sprite_data(style)*2)
        path = bytearray()
        for j in range(256):
            u = j*tau/256
            x = 129-14+round(348*j/256)
            y = 7 + round(4.9*sin(u*4)+2*sin(u*11))
            if style == 2:
                x = 129-14+round(348*((j*3)%256)/256)
                y = 7 + round(6.8*sin(u*7))
            path += struct.pack(">HH", y*256+(x>>1),(y+5)*256+(x&1))
        tables += struct.pack(">II",address,slow.add(f"motion_{style}",path))
    slow.add("spr_tables",tables)
    seeds = bytearray()
    rng = np.random.default_rng(649)
    schools = rng.integers(0,256,8)
    for channel in range(6):
        for i in range(8):
            delay = int(schools[i] + channel*14 + rng.integers(0,11))
            seeds += struct.pack(">HI",4*delay, (64+i*24)*0x1000100)
    slow.add("spr_seeds",seeds)
    return size


def copper():
    # Only the changing words are filled in by the 68000. The dummy group
    # permits the arithmetic loop to write y-1, even for scanline zero.
    values = [0x1005200,0x1020000,0x1080006,0x10a0006]
    values += [color(i,0) for i in range(32)]
    values += [r<<16 for r in range(0xe0,0xf4,2)]
    values += [r<<16 for r in range(0x120,0x140,2)]
    values += [0x08e4081,0x2001fffe]+[NONE]*8
    assert len(values)*4 == 288
    for y in range(64,256):
        values += [y<<24 | 0x05fffe,0x1020000,0x1080000,0x10a0000]+[NONE]*4
    return struct.pack(">"+str(len(values)+1)+"I", *values, 0xfffffffe)


class Show:
    def __init__(self, chip, slow, split):
        self.slow = slow
        self.palettes = {}
        self.frames = bytearray()
        self.max_point = np.zeros(2)
        self.model = medusa.vertices().astype(float)
        self.ray = medusa.manta().astype(float)
        self.split = split
        self.pictures(chip)
        self.maps()

    def pictures(self, chip):
        def add(name, data, n):
            return [chip.add(name+str(i),p) for i,p in enumerate(art.planes(data,n))]
        bell = art.medallion()
        self.sky = add("coast",art.coast(),4)
        self.logo = add("title",np.pad(art.wordmark(),((0,64),(0,0))),1)
        self.ghost = add("ghost",np.pad(art.apparition(bell),((112,30),(0,0))),1)
        self.jelly = add("medusa",bell,3)
        self.shafts = add("light",art.rays(),2)
        self.ruin = add("gate",art.ruins(),3)
        a,b = art.ribbon()
        self.glass_a = add("helix",a,3)
        self.glass_b = add("prism",b,2)
        a,b = art.spiral()
        self.throat = add("spiral",a,3)
        self.reflex = add("angular",b,2)
        chip.add("scope_card",art.planes(art.scope(),1)[0])

    def wave(self,name,side,fn):
        """Table of signed whole words and the complementary fine delay."""
        data = bytearray()
        for i in range(256):
            dx, displacement = fn(i*tau/256)
            dx = round(dx)
            data += struct.pack(">hH",displacement-2*(dx//16),(dx&15) << (4*side))
        return self.slow.add(name,data)

    def path(self,name,w1,w2,fn1,fn2,paint,mask=lambda y:True):
        data = bytearray()
        for y in range(H):
            a = (w1-320)//16-2+fn1(y)*(w1//8)
            b = (w2-320)//16-2+fn2(y)*(w2//8)
            data += struct.pack(">hhIII",a,b,0xffffffff if mask(y) else 0,*paint(y))
        return self.slow.add(name,data)

    def light(self,name,fn,fixed=False):
        return self.slow.add(name,b"".join(struct.pack(">II",*fn(i)) for i in range(H if fixed else H+255)))

    def pair(self,name,planes,path,curve_a,curve_b):
        return self.slow.add(name,struct.pack(">8I",*planes,path,curve_a,curve_b))

    def maps(self):
        def water(t):
            return (7.2*sin(7*t)+4.7*sin(31*t)+2.8*sin(73*t),
                    48*round(1.3*sin(21*t)+1.2*cos(8*t)))
        wa = self.wave("tide_a",0,water)
        wb = self.wave("tide_b",1,water)
        self.horizons = {}
        for night in (0,1):
            air = [0x112,0x224,0x635,0xc55,0xfa6] if not night else [0x001,0x013,0x136,0x278,0x5bc]
            clouds = [0x213,0x335,0x845,0xe76,0xfda] if not night else [0x013,0x124,0x247,0x468,0x8cf]
            sun = [0xffb,0xfd6,0xfb4,0xf83] if not night else [0x387,0x245,0x123,0x013]
            def reflect(y):
                if y < SEA:
                    return y
                return SEA-4-round((y-SEA)*.82+1.3*sin(y*.81))
            def painted(y):
                t = reflect(y)/SEA
                light = 0 if y < SEA else .28+.42*(y-SEA)/(H-SEA)+.1*sin(4.9*y)
                return (color(1,mix(ramp(air,t),0x012,light)),
                        color(2,mix(ramp(clouds,t),0x023,light)))
            def lit(y):
                t = (reflect(y)-52)/60
                amt = 0 if y<SEA else .27+.33*(y-SEA)/(H-SEA)+.2*cos(1.7*y)
                return (color(12,mix(ramp(sun,t),0x125,amt)),
                        color(14,mix(ramp(clouds,.26+.74*reflect(y)/SEA),0x025,amt)))
            path = self.path(f"sea_rows{night}",384,384,reflect,reflect,painted,lambda y:y>=SEA)
            light = self.light(f"horizon{night}",lit,True)
            # Physically move the fifth plane past the top of the viewport.
            # Its reflection follows the same curve, even during a transition.
            for dy in range(0,143 if night else 65):
                for key,ptr in [("word",self.logo[0]),("dream",self.ghost[0])]:
                    if (key=="word" and dy>64) or (key=="dream" and not night):
                        continue
                    desc = self.pair(None,self.sky+[ptr+dy*48],path,wa,wb)
                    self.horizons[(night,key,dy)] = (desc,light)

        def interleave(a,b):
            return [a[0],b[0],a[1],b[1],a[2]]
        def sea_light(y):
            return (color(index(7,2),ramp([0x7ee,0x4bc,0x167,0x025,0x013],y/H)),
                    color(index(7,3),ramp([0xffd,0x8fe,0x5bd,0x168,0x024],y/H)))
        g = self.path("gate_path",416,416,static,static,sea_light)
        self.gate_glow = self.light("gate_sun",lambda i:(
            color(index(7,1),mix(0x046,0x28a,.5+.46*sin(i*tau/256))),
            color(index(6,2),mix(0x035,0x279,.5+.45*cos(i*tau/256)))))
        a = self.wave("gate_a",0,lambda t:(2*sin(t)+sin(t*5),0))
        b = self.wave("gate_b",1,lambda t:(29*sin(t)+7*sin(t*3), 3*52*round(sin(t*2))))
        self.gate_desc = self.pair("gate",interleave(self.ruin,self.shafts),g,a,b)

        self.tendril = []
        for hot in [0,1]:
            def background(y):
                return (color(2,ramp([0x045,0x024,0x013,0x012],y/H)),
                        color(8,ramp([0x08a,0x058,0x025,0x013],y/H)))
            def highlight(y):
                k = .5+.5*cos(y*tau/128)
                return (color(21,mix(0xffd if hot else 0xbff,0xfab if hot else 0xffe,k)),
                        color(20,mix(0xf86 if hot else 0x4ed,0xffa if hot else 0xe9f,k)))
            l = self.light(f"bell_glow{hot}",highlight)
            j = self.path(f"bell_path{hot}",384,416,static,static,background)
            a = self.wave(f"bell_a{hot}",0,lambda t:(
                (8+5*hot)*sin(t)+3*sin(2*t+.6)+1.8*sin(t*3),
                48*round(4.5*sin(t)+1.5*sin(t*2))))
            self.tendril.append((self.pair(f"bell{hot}", interleave(self.jelly,self.shafts),j,a,b),l))

        self.curls = []
        for k in range(3):
            def coil(t,side):
                if k==0:
                    x = 79*sin(t)+11*sin(3*t+.3)
                    u = t*3+.65*cos(t*2)
                elif k==1:
                    x = 83*cos(2*t)+14*cos(t*5)
                    u = t*5+.9*sin(4*t)
                else:
                    x = 68*sin(t)+27*cos(t*3+.4)
                    u = t*2+.83*sin(5*t)
                y = round(128*u/tau+side*19) & 127
                return x, y*68
            a = self.wave(f"coil_a{k}",0,lambda t:coil(t,0))
            b = self.wave(f"coil_b{k}",1,lambda t:coil(t,1))
            def shade(i):
                return (color(index(1,0),mix(0x113,0x146,.5+.5*cos(i/42))),
                        color(index(0,1),mix(0x313,0x833,.5+.5*sin(i/30))))
            if k==0:
                path = self.path("glass_path",544,544,constant,constant,shade)
            self.curls.append(self.pair(f"cord{k}",interleave(self.glass_a,self.glass_b),path,a,b))
        self.curl_glow = self.light("glass_glow",lambda y:(
            color(index(7,0),ramp([0xbff,0xffb,0xdff],.5+.5*sin(y*pi/32))),
            color(index(0,3),ramp([0xf57,0xfc7,0xffd],.5+.5*cos(y*pi/64)))))
        self.vortices = []
        for k in [0,1]:
            if k == 0:
                p = self.path("depth_path",448,448,static,static,lambda y:(NONE,NONE))
            def field(t,v):
                return ((11+v*9)*sin(t)+k*9*cos(t*3), 56*round((5+v*3)*cos(t)+3*k*sin(4*t)))
            a = self.wave(f"depth_a{k}",0,lambda t:field(t,0))
            b = self.wave(f"depth_b{k}",1,lambda t:field(t,1))
            self.vortices.append(self.pair(f"vortex{k}",interleave(self.throat,self.reflex),p,a,b))
        self.unlit = self.light("no_lights",lambda i:(NONE,NONE),True)

    def palette(self,values):
        key = struct.pack(">32H",*values)
        if key not in self.palettes:
            self.palettes[key] = self.slow.add(None,key)
        return self.palettes[key]

    def raster(self,desc,lights,palette,pa,pb,da,db,a=0,b=0,shutter=0,sprites=0):
        top = min(95,round(ease(shutter)*96))
        self.frames += struct.pack(">BBHIII4HhhHh",sprites,0,0,self.palette(palette),desc,lights,
            fine(pa),fine(pb),fine(da),fine(db),a,b,H-1-top,-top*32+28 if top else 0)

    def horizon(self,k,t):
        night = k >= 14
        local = k%2 * PATTERN + t
        apparition = night and local < 320
        if not night:
            cols = [0,0x224,0x335,0xffb,0xc64,0x835,0xe85,0x101,0x323,0x643,
                    0xfb5,0xffd,0xfd8,0xf96,0xfba,0x113]
            opacity = ease((local-38)/77)*ease((506-local)/72)
        else:
            cols = [0,0x024,0x147,0xcff,0x157,0x146,0x298,0x001,0x012,0x124,
                    0xfd7,0xbfe,0x4bd,0x269,0x4aa,0x113]
            opacity = (ease((local-15)/55)*ease((312-local)/45) if apparition
                       else ease((local-325)/58)*ease((600-local)/49))
        dy = (round(143*ease(local/312)) if apparition else round(64*(1-opacity)**2))
        desc,l = self.horizons[(night,"dream" if apparition else "word",min(dy,142))]
        glow = 0xffe if not night else 0xaff
        if apparition:
            glow = mix(0x5ce,0xeff,.5+.5*sin(local*pi/40))
        overlay = [mix(c,glow,opacity**.55) for c in cols]
        p = cols+overlay
        pos = local*1.37+8*sin(local*.032)
        rate = 1.72 + .15*sin(local*.03)
        self.raster(desc,l,p,pos,pos,rate,rate,shutter=max(1-local/58,(local-593)/46))

    def descent(self,t):
        p = composite(lambda a,b: mix(
            [0x001,0x012,0x023,0x035,0x046,0x057,0x068,0x047][a],
            [0x001,0x012,0x034,0x047,0x069,0x18a,0x29b,0xafe][a],b/3))
        p[17]=p[21]=p[25]=0x012
        p[10] = 0x023
        u = ease(t/639)
        # Independently address the doorway and the caustic layer behind it.
        self.raster(self.gate_desc,self.gate_glow+(round(t*.53)&255)*8,p,t*1.18,-t*.6,
                    2.9,.4+.17*sin(t*.02),52*round(80*u),52*round(10+21*(1-u)),
                    shutter=max(1-t/43,(t-614)/26),sprites=1)

    def bell(self,t,hot):
        a = ([0,0x422,0x724,0xb43,0xe73,0xf95,0xfd9,0xffe] if hot else
             [0,0x037,0x079,0x0bc,0x4ed,0x9fe,0xffa,0xfff])
        p = composite(lambda i,j: tint(a[i],[0,0x012,0x025,0x048][j]))
        p[17],p[21],p[25]=0x7ce,0xbff,0x6bd
        p[10]=0x179
        desc,l = self.tendril[hot]
        phase = t*tau/80
        self.raster(desc,l+8*((t*2)&255),p,t*1.71,110-t*.68,
                    .83+.41*sin(phase*.5),.46+.22*sin(phase*.11),
                    48*round(16+8*sin(phase))+2*round(sin(phase*.35)),
                    52*round(19-10*cos(phase*.15)),sprites=2)

    def braid(self,k,t,beat):
        u = (k%2)*320+t
        rev = k==11
        mode = (2 if rev else (0 if k==4 else 1))
        if rev and t>=160:
            mode=0
        blues = [0,0x124,0x057,0x079,0x0bc,0x4ec,0x9ff,0xfff]
        if rev:
            blues = [0,0x103,0x326,0x53b,0x86f,0xe8f,0xfbc,0xffe]
        flame = [0,0x413,0xc36,0xfc6]
        def combine(a,b):
            m = tint(blues[a],flame[b])
            if a and b:
                m = mix(m,0xffe,.21*b)
            return mix(m,0xffe,.13*beat) if a+b else m
        p = composite(combine)
        if mode==1:
            speed = .92+.59*sin(u*.015)
        else:
            speed = 1.84+1.10*sin(u*.015)
        self.raster(self.curls[mode],self.curl_glow+8*((u*2)&255), p,
            u*1.52+31*sin(u*.021), 116-u*1.01+26*cos(u*.033),
            speed,-speed*.74+.48*cos(.025*u),shutter=max(0,1-u/18) if not rev else 0)

    def vortex(self,t):
        mode = int(t>=160)
        palette = [0x001,0x114,0x435,0xc36,0xf84,0xffa,0xf55,0x413,0x001]
        if mode:
            palette = [0,0x114,0x339,0x389,0x4ff,0xffe,0xe8c,0x414,0]
        def light(i,j):
            z = ((i*4 - t + 2*j)&31)/32
            return mix(0x001,ramp(palette,z),[.38,.68,1,.72][j])
        p=composite(light)
        p[0]=0
        self.raster(self.vortices[mode],self.unlit,p,t*2,90-t*1.4,
                    .86+.65*cos(t*.023),1.1-.61*sin(t*.04),
                    56*round(32+18*cos(t*.02)),56*round(32+16*sin(t*.019)))

    def oscilloscope(self,t,sample):
        p = [0,0xffd,0x4fc,0xffe,0x27a,0xffe,0x5bd,0xffe]+[0x598]+[0xdff]*7+[0]*16
        pos = int((t%80)/80*(medusa.SAMPLE_BYTES-320))
        # Follow the decay into the last two signal bits. The final pass
        # exposes the same low-level data that drives the projection.
        gain = min(7,(t%80)//10)
        self.frames += struct.pack(">BBHIIH18x",0,1,0,self.palette(p),sample+pos,512*gain)

    def project(self,t,reprise):
        if not t%2:
            u=t/50
            blend = ease((t-80)/60)*ease((320-t)/47) if reprise else 0
            self.splice = round(blend*medusa.COUNT)
            model = np.vstack((self.ray[:self.splice],self.model[self.splice:]))
            ang = u*.86+.33*sin(2.4*u)
            roll = .31*sin(u*.68)
            tilt = .47*sin(u*1.2)+.17
            breathing = .90+.115*cos(t*tau/80)
            c,s = cos(ang),sin(ang)
            cp,sp = cos(tilt),sin(tilt)
            cr,sr = cos(roll),sin(roll)
            # Rz(roll) Rx(tilt) Ry(ang), then a non-rigid fourth projection.
            projection = np.array([[c*breathing,0,s*breathing,.38*sin(u*3.1)],
                             [s*sp,cp*(1.82-breathing),-c*sp,.17*cos(3.1*u)]])
            rot = np.array([[cr,-sr],[sr,cr]])
            mat = rot @ projection
            center = np.array([26*sin(u*.7),6*cos(u*2.1)])
            if not reprise:
                f = ease(t/108)
                mat *= .11+.89*f
                mat[0,3] += 2.21*(1-f)
                center[0] *= f
            else:
                bank = .34*cos(u*2)
                flap = .71*sin(t*tau/80)
                flight = np.array([[1.42*cos(bank),-.26*sin(bank),sin(bank),.1*flap],
                                   [.28*sin(bank),.89,.25,flap]])
                mat = mat*(1-blend) + flight*blend
                center = np.array([12*sin(u*1.7),-6+6*cos(u*2)])
            # Fit the individual pose, keeping the tentacles inside the guard.
            ext = np.abs(model@mat.T).max(axis=0)
            mat *= min(1,*((np.array([151,89])-abs(center))/ext))
            disp = model@mat.T+center
            self.max_point = np.maximum(self.max_point, np.abs(disp).max(axis=0))
            self.camera = self.slow.pos
            values=[]
            for axis,(x,y) in enumerate(mat.T):
                xx,yy = round(x*65536),round(y*4*65536)
                origin = center if axis==0 else [0,0]
                values.extend([round((origin[0]+.5)*65536)-80*xx,
                               round((origin[1]+.5)*4*65536)-80*yy,xx,yy])
            self.slow.add(None,struct.pack(">16i",*values))
        p = [0,0xdff,0x3ec,0xfff,0x19e,0xfff,0x7ff,0xfff,
             0x249,0xffe,0x7ff,0xfff,0x6ad,0xfff,0xaff,0xfff]
        if reprise:
            p = [0,0xffb,0xf86,0xffe,0xe47,0xffd,0xfc9,0xfff,
                 0x72a,0xffa,0xfd6,0xfff,0xf77,0xffe,0xfcc,0xfff]
        f = min(1,t/12)
        p = [mix(0,c,f) for c in p]+[0]*16
        self.frames += struct.pack(">BBHIIHH16x",0,2,0,self.palette(p),self.camera,
            26*min(self.split,self.splice),26*max(0,self.splice-self.split))

    def direct(self,sample):
        music = score.arrange()
        beat = 0
        for f in range(score.FRAMES):
            k,t = divmod(f,PATTERN)
            # Accent impulses read the percussion cells of the actual score.
            if not f%score.TICKS:
                n = f//score.TICKS*16
                instrument = (music[n]&240) | (music[n+2]>>4)
                if instrument in [11,12,13,14]:
                    beat = 1
            if k in (0,1,14,15):
                self.horizon(k,t)
            elif k in (2,3):
                self.descent(f-2*PATTERN)
            elif k in (4,5,11):
                self.braid(k,t,beat)
            elif k==6:
                self.oscilloscope(t,sample)
            elif k in (7,8,12):
                self.project(t if k==12 else f-7*PATTERN,k==12)
            elif k in (9,13):
                self.bell(t,int(k==13))
            elif k==10:
                self.vortex(t)
            beat *= .76
        assert len(self.frames)==score.FRAMES*32
        self.slow.add("cues",self.frames)
