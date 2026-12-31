"""Audit the actual disk. Decode authoring records as a reference, without a CPU.

Useful for verifying every DMA window and projected light and for quickly
inspecting timing changes. The optional proof sheet is not an emulator capture.
"""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import struct
import sys

sys.dont_write_bytecode = True
import numpy as np
from PIL import Image,ImageDraw

import medusa
import score
from build import OUT,TMP,CAP
from disk import ADF_SIZE,BANK,CHIP,SLOW,checkword,decompress

Y=np.arange(192,dtype=np.int32)
X=np.arange(320,dtype=np.int32)
RGB=np.array([[(v>>8)*17,((v>>4)&15)*17,(v&15)*17] for v in range(4096)],np.uint8)


class Reference:
    def __init__(self, folder=OUT):
        self.folder=folder
        adf=(folder/"Fathom.adf").read_bytes()
        mod=(folder/"Fathom.mod").read_bytes()
        self.info=json.loads((TMP/"map.json").read_text(encoding="utf8"))
        self.sy=self.info["symbols"]
        assert len(adf)==ADF_SIZE and adf[:4]==b"DOS\0" and checkword(adf[:1024])==0
        chip,p=decompress(adf,1024)
        loader=self.info["loader"]
        assert loader["packed_top"]<=SLOW+BANK-0x4000
        assert loader["packed_base"]+self.info["loader_buffer"]==loader["packed_top"]
        cpu,end=decompress(adf,p,loader["packed_base"]-SLOW-1024)
        assert end<=1024+self.info["loader_buffer"]
        assert chip==(TMP/"chip.bin").read_bytes()
        assert cpu==(TMP/"cpu.bin").read_bytes()
        assert self.info["chip_end"]<=BANK-4096 and self.info["cpu_end"]<=SLOW+BANK
        self.cpu=cpu
        self.chip=bytes(CHIP)+chip
        self.bits=np.unpackbits(np.frombuffer(self.chip,np.uint8))
        self.bounds={address:size for address,size in self.info["chip"].values()}
        assert mod==self.chip[self.sy["module"]:self.sy["module"]+len(mod)]
        assert mod[1080:1084]==b"M.K." and mod[950]==score.ORDERS
        self.song=mod
        start=1084+score.ORDERS*1024
        self.pcm=np.frombuffer(mod,np.int8,medusa.SAMPLE_BYTES,start)
        self.points=medusa.extract(self.pcm).astype(np.int64)
        assert np.array_equal(self.points,medusa.vertices())
        self.ray=medusa.extract(mod[start+medusa.SAMPLE_BYTES:start+2*medusa.SAMPLE_BYTES]).astype(np.int64)
        assert np.array_equal(self.ray,medusa.manta())
        assert self.info["frames"] == score.FRAMES
        self.worst=0
        # Only a completed draw rotates the hardware's five buffers. The
        # previous exposures survive a change of scene, even during rasters.
        self.exposures=[]
        history=()
        for f in range(score.FRAMES):
            mode=self.cue(f)[1]
            if mode==1 or (mode==2 and f%2):
                history=(f,)+history[:3]
            self.exposures.append(history)

    @lru_cache(None)
    def rows(self,ptr):
        p=np.frombuffer(self.cpu,">u4",192*4,ptr-SLOW).astype(np.int64).reshape(192,4)
        return p[:,0]>>16,p[:,0]&65535,p[:,1],p[:,2:]

    @lru_cache(None)
    def wave(self,ptr):
        return np.frombuffer(self.cpu,">u4",256,ptr-SLOW).astype(np.int64)

    def cue(self,f):
        addr=self.sy["cues"]-SLOW+f*32
        return struct.unpack_from(">BBHIII4HhhHh",self.cpu,addr)

    def surface(self,frame,draw):
        (spr,mode,_,pal,desc,light,pa,pb,da,db,da0,db0,cut,stop)=self.cue(frame)
        *bases,rows,wa,wb=struct.unpack_from(">8I",self.cpu,desc-SLOW)
        top=191-cut
        assert stop==(-top*32+28 if top else 0) and 0<=top<=95
        a,b,mask,pairs=self.rows(rows)
        ia=self.wave(wa)[((pa+da*Y)>>8)&255]&mask
        ib=self.wave(wb)[((pb+db*Y)>>8)&255]&mask
        offsets=[a+da0+((ia>>16).astype(np.int16)),b+db0+((ib>>16).astype(np.int16))]
        assert not any(np.any(m&1) for m in offsets)
        assert np.max(ia&65535)<16 and np.max(ib&65535)<256 and not np.any(ib&15)
        for i,ptr in enumerate(bases):
            o=offsets[i&1]
            base=ptr if ptr in self.bounds else max(k for k in self.bounds if k<ptr)
            if o.min()<0 or o.max()+42+ptr-base > self.bounds[base]:
                raise ValueError(f"frame {frame}, plane {i}, offsets {o.min()}..{o.max()+42}, length {self.bounds[base]}")
            assert abs(np.diff(o)-42).max()<=32767
        if not draw:
            return
        indices=np.zeros((192,320),np.uint8)
        for i,ptr in enumerate(bases):
            scroll = (ib>>4)&15 if i&1 else ia&15
            origin = (ptr+offsets[i&1])*8+16-scroll
            indices |= self.bits[origin[:,None]+X[None,:]]<<i
        extra = np.frombuffer(self.cpu,">u4",384,light-SLOW).reshape(192,2).astype(np.int64)
        colors = np.tile(np.frombuffer(self.cpu,">u2",32,pal-SLOW),(192,1))
        for pair in np.hstack((pairs,extra)).T:
            reg=((pair>>16)-0x180)//2
            ok=reg<32
            assert np.all(reg>=0) and np.max(pair&65535)<4096
            colors[Y[ok],reg[ok]]=pair[ok]&4095
        if spr:
            self.sprites(frame,spr,indices)
        im=colors[Y[:,None],indices]
        if top:
            # A closed portion of the display still shows COLOR00.
            im[:top]=colors[:top,0,None]
            im[-top:]=colors[-top:,0,None]
        return RGB[im]

    def sprites(self,f,style,indices):
        src,address=struct.unpack_from(">II",self.cpu,self.sy["spr_tables"]-SLOW+(style-1)*8)
        p=self.sy["spr_seeds"]-SLOW
        for i in range(6):
            for k in range(8):
                delay,base=struct.unpack_from(">HI",self.cpu,p)
                value=struct.unpack_from(">I",self.cpu,address-SLOW+((delay+f*4)&1020))[0]+base
                y=(value>>24)-64
                # OCS sprite output is one lores pixel past the DIW origin.
                x=((value>>16)&255)*2+(value&1)-128
                assert (value>>8)&255 == y+69
                rows=self.bits[(src+4)*8:(src+24)*8].reshape(5,32)
                for dy,dx in np.argwhere(rows[:,:16]):
                    if 0<=x+dx<320:
                        indices[y+dy,x+dx]=17+4*(i//2)
                src+=24
                p+=6
            src+=4

    def cloud(self,f,draw):
        _,mode,_,pal,ptr,*_=self.cue(f)
        target=np.zeros((192,320),np.uint8) if draw else None
        if mode==1:
            start=ptr-self.sy["samples"]
            assert 0<=start<=len(self.pcm)-320
            if draw:
                gain=struct.unpack_from(">H",self.cpu,self.sy["cues"]-SLOW+f*32+12)[0]
                rows=np.frombuffer(self.cpu,">i2",256,self.sy["scope_rows"]-SLOW+gain)
                d=rows[self.pcm[start:start+320].view(np.uint8)]//48
                target[92+d,X]=1
                target[92-d,X]=1
        else:
            if f%2==0:
                return
            m=np.frombuffer(self.cpu,">i4",16,ptr-SLOW).astype(np.int64).reshape(4,4)
            axis=np.arange(160,dtype=np.int64)[:,None]*m[:,3]+m[:,1]
            assert (axis>>18).min()>=-128 and (axis>>18).max()<128
            first,second=struct.unpack_from(">HH",self.cpu,self.sy["cues"]-SLOW+f*32+12)
            assert not first%26 and not second%26 and first<=self.sy["split"]*26
            assert not second or first==self.sy["split"]*26
            n=(first+second)//26
            assert 0<=n<=1024
            model=np.vstack((self.ray[:n],self.points[n:]))
            x=(((model+80)*m[:,2]+m[:,0])>>16).sum(axis=1)+160
            y=(((model+80)*m[:,3]+m[:,1])>>18).sum(axis=1)+96
            assert x.min()>=0 and y.min()>=0 and x.max()<320 and y.max()<192
            self.worst=max(self.worst,abs(y-96).max())
            if draw:
                target[y,x]=1
        return target

    def render(self,f):
        _,mode,_,pal,*_=self.cue(f)
        if not mode:
            return self.surface(f,True)
        img=np.zeros((192,320),np.uint8)
        for j,g in enumerate(self.exposures[f][:3 if mode==1 else 4]):
            img |= self.cloud(g,True)<<j
        if mode==1:
            start=self.sy["scope_card"]*8
            img|=self.bits[start:start+9216*8].reshape(192,384)[:,32:352]<<3
        return RGB[np.frombuffer(self.cpu,">u2",32,pal-SLOW)[img]]

    def audio_check(self):
        mod=self.song
        lens=[struct.unpack_from(">H",mod,42+i*30)[0]*2 for i in range(31)]
        for i in range(31):
            assert mod[44+i*30]==0 and mod[45+i*30]<=64
            assert mod[46+i*30:50+i*30]==bytes([0,0,0,1])
        assert sum(lens)+1084+1024*score.ORDERS==len(mod)
        assert list(mod[952:952+score.ORDERS])==list(range(score.ORDERS))
        played=set()
        for n in range(0,score.ORDERS*1024,4):
            a,b,c,d=mod[1084+n:1088+n]
            ins=(a&240)|(c>>4)
            period=(a&15)*256+b
            assert not period or period in score.PERIOD
            assert bool(period)==bool(ins)
            fx=c&15
            assert fx in (0,1,2,12,15)
            if fx==12:
                assert d<=64
            if fx==15:
                assert d==score.TICKS and n<16
            if ins:
                assert lens[ins-1]*period/3546895>.025
                played.add(ins)
        assert played==set(range(1,21))
        return len(played)

    def check(self):
        print("Boot checksum, packed streams and disk MOD match. Instruments:", self.audio_check())
        counts=[0,0,0]
        for f in range(score.FRAMES):
            mode=self.cue(f)[1]
            counts[mode]+=1
            if mode:
                self.cloud(f,False)
            else:
                self.surface(f,False)
        print(f"{sum(counts)} frames. Raster, scope and 3D: {counts}. Peak projected Y offset {self.worst}.")

    def sheet(self,frames,output,cols=4):
        img=Image.new("RGB",(cols*324,((len(frames)+cols-1)//cols)*212),(13,15,23))
        d=ImageDraw.Draw(img)
        for i,f in enumerate(frames):
            x,y=i%cols*324,i//cols*212
            img.paste(Image.fromarray(self.render(f)),(x,y))
            d.text((x+4,y+194),f"{f/50:06.2f}  /  {f}",fill=(164,187,210))
        img.save(output)

    def preview(self,output):
        """Reference MP4. Keep edges pixel-aligned and trim the MOD decoder tail."""
        output.parent.mkdir(parents=True,exist_ok=True)
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo",
             "-pixel_format","rgb24","-video_size","320x192","-framerate","50",
             "-i","pipe:0","-i",str(self.folder/"Fathom.mod"),
             "-map","0:v","-map","1:a","-vf","scale=1280:768:flags=neighbor:out_color_matrix=bt709",
             "-c:v","libx264","-crf","15","-preset","fast","-pix_fmt","yuv420p",
             "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
             "-c:a","aac","-b:a","256k","-t",str(score.FRAMES/50),
             "-metadata","title=FATHOM | Software reference, four-channel MOD",
             "-movflags","+faststart",str(output)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            for f in range(score.FRAMES):
                enc.stdin.write(self.render(f).tobytes())
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("ffmpeg render failed")
        print(output)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sheet",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--out",type=Path,default=OUT)
    args=p.parse_args()
    ref=Reference(args.out)
    ref.check()
    if args.sheet:
        ref.sheet([320*j+k for j in range(16) for k in (73,236)],TMP/"reference.png")
    if args.preview:
        ref.preview(CAP/"Fathom-reference.mp4")
