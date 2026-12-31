// ROM-free reference. Read the score, graphics and camera records directly.
const $ = id => document.getElementById(id);
let sourceOffset = 0;
function expand(size, start) {
  const dst = new Uint8Array(size + start);
  let pos = start;
  for (let op; (op = packed[sourceOffset++]);) {
    if (op < 128) {
      dst.set(packed.subarray(sourceOffset, sourceOffset + op), pos);
      pos += op;
      sourceOffset += op;
    } else {
      const dist = packed[sourceOffset++] * 256 + packed[sourceOffset++];
      for (let n = 0; n < op - 125; n++, pos++) dst[pos] = dst[pos-dist];
    }
  }
  if (pos !== dst.length) throw Error("Invalid data length");
  return dst;
}
const chip = expand(meta.chip,4096);
const cpu = expand(meta.cpu,0);
const u16 = addr => (cpu[addr-0xc00000]<<8) | cpu[addr-0xc00000+1];
const i16 = addr => u16(addr)<<16>>16;
const u32 = addr => (u16(addr)<<16) | u16(addr+2);
const bits = new Uint8Array(chip.length*8);
for (let i=0;i<bits.length;i++) bits[i] = (chip[i>>3] >> (7-(i&7))) & 1;
const mod = chip.subarray(meta.module,meta.module+meta.modSize);
const view = new DataView(mod.buffer,mod.byteOffset,mod.length);
const first = 1084 + (Math.max(...mod.subarray(952,952+mod[950]))+1)*1024;
const instruments = [null];
let tail = first;
for (let i=0;i<31;i++) {
  const head = 20+i*30;
  const len = view.getUint16(head+22)*2;
  instruments.push({volume:mod[head+25], pcm:new Int8Array(mod.buffer,mod.byteOffset+tail,len)});
  tail += len;
}
$("save").href = URL.createObjectURL(new Blob([mod],{type:"audio/mod"}));
const creatures = [1,2].map(id => {
  const pcm = instruments[id].pcm;
  return Int8Array.from({length:4096},(_,k) => {
    const i = k*4;
    return ((pcm[i]&3)<<6) | ((pcm[i+1]&3)<<4) | ((pcm[i+2]&3)<<2) | (pcm[i+3]&3);
  });
});
const rgb = Uint32Array.from({length:4096},(_,c) =>
  0xff000000 | ((c&15)*17<<16) | ((c>>4&15)*17<<8) | ((c>>8)*17));
const w = 320, h = 192, count = w*h, frames = meta.frames;
const ctx = $("film").getContext("2d",{alpha:false});
const image = ctx.createImageData(w,h);
const pixel = new Uint32Array(image.data.buffer);
const palette = new Uint32Array(32);
const spriteColors = new Uint32Array(3*h);
const historyBits = new Uint8Array(count);
const cue = f => meta.cues+f*32;
// The 68000 rotates the planes on a completed draw. Keep their cue indices
// so a seek into a transition shows the same trails as uninterrupted play.
const exposures = new Int16Array(4*frames).fill(-1);
for (let f=0;f<frames;f++) {
  const mode=cpu[cue(f)-0xc00000+1];
  const complete=mode===1 || (mode===2 && f%2===1);
  const at=f*4;
  if (f) exposures.copyWithin(at+Number(complete),at-4,at-Number(complete));
  if (complete) exposures[at]=f;
}

function surfaces(f, rec) {
  const desc = u32(rec+8);
  let row = u32(desc+20), lamp = u32(rec+12);
  const wa = u32(desc+24), wb = u32(desc+28);
  const a = u16(rec+16), b = u16(rec+18), da = u16(rec+20), db = u16(rec+22);
  const deltaA=i16(rec+24), deltaB=i16(rec+26), cut=191-u16(rec+28);
  const p = Array.from({length:5}, (_,i)=>u32(desc+i*4)*8);
  if (cut) pixel.fill(palette[0]);
  function paint(ptr) {
    const reg = u16(ptr);
    if (reg < 0x1c0) palette[(reg-0x180)/2] = rgb[u16(ptr+2)];
  }
  for (let y=0;y<h;y++,row+=16,lamp+=8) {
    if (y<cut || y>=h-cut) continue;
    paint(row+8); paint(row+12); paint(lamp); paint(lamp+4);
    for (let pair=0;pair<3;pair++) spriteColors[y*3+pair]=palette[17+pair*4];
    const ia = wa + (((a+y*da)>>6)&1020);
    const ib = wb + (((b+y*db)>>6)&1020);
    const active = u16(row+4)!==0;
    const ax = (i16(row)+deltaA+(active?i16(ia):0))*8+16-(active?u16(ia+2):0);
    const bx = (i16(row+2)+deltaB+(active?i16(ib):0))*8+16-(active?u16(ib+2)>>4:0);
    let j=y*w;
    const i0=p[0]+ax, i1=p[1]+bx, i2=p[2]+ax, i3=p[3]+bx, i4=p[4]+ax;
    for (let x=0;x<w;x++) {
      const c = bits[i0+x] | bits[i1+x]<<1 | bits[i2+x]<<2 | bits[i3+x]<<3 | bits[i4+x]<<4;
      pixel[j++]=palette[c];
    }
  }
  const style=cpu[rec-0xc00000];
  if (!style) return;
  let addr = u32(meta.spr_tables+(style-1)*8);
  const motion = u32(meta.spr_tables+(style-1)*8+4);
  let seed=meta.spr_seeds;
  for (let lane=0;lane<6;lane++) {
    for (let k=0;k<8;k++,addr+=24,seed+=6) {
      const pos=u32(motion+((u16(seed)+f*4)&1020))+u32(seed+2);
      const y=(pos>>>24)-64, x=(pos>>16&255)*2+(pos&1)-128;
      for (let dy=0;dy<5;dy++) {
        for (let dx=0;dx<16;dx++) {
          if (y+dy>=cut && y+dy<h-cut && x+dx>=0 && x+dx<w && bits[(addr+4+dy*4)*8+dx]) {
            pixel[(y+dy)*w+x+dx]=spriteColors[(y+dy)*3+(lane>>1)];
          }
        }
      }
    }
    addr+=4;
  }
}

function lights(f,mode) {
  historyBits.fill(0);
  for (let j=0;j<(mode===1?3:4);j++) {
    const g=exposures[f*4+j];
    if (g<0) break;
    const rec=cue(g), ptr=u32(rec+8);
    if (cpu[rec-0xc00000+1]===1) {
      const gain=meta.scope_rows + u16(rec+12);
      for (let x=0;x<w;x++) {
        const amp=i16(gain+2*chip[ptr+x])/48;
        historyBits[(92-amp)*w+x]|=1<<j;
        historyBits[(92+amp)*w+x]|=1<<j;
      }
    } else {
      const splice=(u16(rec+12)+u16(rec+14))/26;
      const mat=Array.from({length:16},(_,i)=>u32(ptr+4*i));
      for (let i=0;i<1024;i++) {
        const model=creatures[Number(i<splice)];
        let x=160,y=96;
        for (let t=0;t<4;t++) {
          const val=model[4*i+t]+80;
          x+=(mat[4*t+2]*val+mat[4*t])>>16;
          y+=(mat[4*t+3]*val+mat[4*t+1])>>18;
        }
        historyBits[w*y+x]|=1<<j;
      }
    }
  }
  if (mode===1) {
    for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
      historyBits[w*y+x] |= bits[meta.scope_card*8+y*384+32+x]<<3;
    }
  }
  for (let i=0;i<count;i++) pixel[i]=palette[historyBits[i]];
}

function renderFrame(f) {
  const rec=cue(f), pal=u32(rec+4), mode=cpu[rec-0xc00000+1];
  for (let i=0;i<32;i++) palette[i]=rgb[u16(pal+i*2)];
  if (!mode) surfaces(f,rec);
  else lights(f,mode);
  ctx.putImageData(image,0,0);
}

// Tiny score-specific MOD mixer, just the same one-shots and four commands as
// the Amiga version. Render once on the user's first play gesture.
let audio, master, buffer, stream, previewNote;
function unlock() {
  if (!audio) {
    audio=new AudioContext();
    master=audio.createGain();
    master.gain.value=muted?0:1;
    master.connect(audio.destination);
  }
  return audio.resume();
}
function mixTrack() {
  const rate=44100, tickSize=rate/50;
  const song=audio.createBuffer(2,frames*tickSize,rate);
  for (let ch=0;ch<4;ch++) {
    const flip=(ch===1||ch===2);
    const l=song.getChannelData(flip?1:0), r=song.getChannelData(flip?0:1);
    let idx=0, src=null, period=428, volume=0, offset=0, speed=6;
    for (let ord=0;ord<mod[950];ord++) for (let row=0;row<64;row++) {
      const i=1084+mod[952+ord]*1024+row*16;
      for (let j=i;j<i+16;j+=4) if ((mod[j+2]&15)===15) speed=mod[j+3];
      const a=i+ch*4, ins=(mod[a]&240)|(mod[a+2]>>4), fx=mod[a+2]&15, param=mod[a+3];
      if (ins) {
        period=(mod[a]&15)*256+mod[a+1];
        idx=0;
        src=instruments[ins].pcm;
        volume=instruments[ins].volume;
      }
      if (fx===12) volume=param;
      for (let tick=0;tick<speed;tick++) {
        if (tick && (fx===1||fx===2)) period=Math.min(856,Math.max(113,period+(fx===1?-param:param)));
        const step=3546895/(period*rate);
        const end=offset+tickSize;
        if (src) for (;offset<end && idx<src.length;offset++,idx+=step) {
          const n=idx|0;
          const s=(src[n]+((src[n+1]||0)-src[n])*(idx-n))*volume/(128*64);
          l[offset]+=s*.365;
          r[offset]+=s*.135;
        }
        offset=end;
      }
    }
    if (offset!==song.length) throw Error("Score clock mismatch");
  }
  return song;
}
let playing=false, current=0, muted=false, anchor=0, anim=0, painted=-1, resumeAfterScrub=false;
const stamp = n => Math.floor(n/60)+":"+String(Math.floor(n%60)).padStart(2,"0");
const digits = n => String(n).padStart(2,"0");
for (const k of [2,4,6,7,9,10,11,12,13,14]) {
  const mark=document.createElement("i");
  mark.style.left=k/16*100+"%";
  $("ticks").appendChild(mark);
}
function show(f) {
  current=Math.min(frames-1,Math.max(0,f|0));
  if (painted===current) return;
  painted=current;
  renderFrame(current);
  $("position").value=current;
  $("fill").style.width=current/(frames-1)*100+"%";
  $("elapsed").textContent=stamp(current/50);
  $("order").textContent="PAT "+digits(Math.floor(current/320))+"  ROW "+digits(Math.floor(current/5)%64);
}
function pump() {
  if (!playing) return;
  show(Math.floor(Math.max(0,audio.currentTime-anchor)*50)%frames);
  anim=requestAnimationFrame(pump);
}
function status() {
  $("playIcon").setAttribute("d",playing?"M5 4H10V20H5ZM14 4H19V20H14Z":"M6 3L21 12 6 21Z");
  $("play").setAttribute("aria-label",playing?"Pause":"Play");
}
function start() {
  unlock();
  buffer ??= mixTrack();
  if (stream) stream.stop();
  stream=audio.createBufferSource();
  stream.buffer=buffer;
  stream.loop=true;
  stream.connect(master);
  const at=audio.currentTime;
  anchor=at-current/50;
  stream.start(at,current/50);
  playing=true;
  status();
  cancelAnimationFrame(anim);
  pump();
}
function pause() {
  playing=false;
  if (stream) {stream.stop();stream=null;}
  cancelAnimationFrame(anim);
  status();
}
function seek(f) {
  show(f);
  if (playing) start();
}
function toggle() { if (playing) pause(); else start(); }
$("stage").onclick=$("play").onclick=toggle;
$("position").oninput=event=>{
  if (playing) {resumeAfterScrub=true;pause();}
  show(+event.target.value);
};
$("position").onchange=()=>{
  if (resumeAfterScrub) {resumeAfterScrub=false;start();}
};
$("sound").onclick=()=>{
  muted=!muted;
  if (audio) master.gain.setTargetAtTime(muted?0:1,audio.currentTime,.01);
  $("sound").setAttribute("aria-label",muted?"Unmute":"Mute");
  $("volumeIcon").setAttribute("d",muted?"M16 9l6 6M16 15l6-6":"M16 8q4 4 0 8M19 5q7 7 0 14");
};
if (!document.fullscreenEnabled) $("full").hidden=true;
$("full").onclick=()=>document.fullscreenElement?document.exitFullscreen():$("deck").requestFullscreen();
let hide;
$("deck").onpointermove=()=>{
  $("deck").classList.remove("idle");
  clearTimeout(hide);
  hide=setTimeout(()=>{if (playing) $("deck").classList.add("idle");},2500);
};

// The inspection view reads the low bits again, independent of the camera score.
let specimen=0, yaw=.48, pitch=-.18, resumeOnClose=false, drag, previewLoop=0;
const scope=$("specimen").getContext("2d");
function rotate(now) {
  scope.fillStyle="#020710";
  scope.fillRect(0,0,w,h);
  const points=creatures[specimen];
  const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.cos(pitch),d=Math.sin(pitch);
  const wave=Math.sin(now*.0037);
  for (let i=0;i<points.length;i+=4) {
    const q=points[i+3],x=points[i]+(specimen?0:q*.36*wave);
    const z=points[i+2],y=points[i+1]+(specimen?q*.68*wave:0);
    const u=x*a+z*b,v=z*a-x*b,t=y*c+v*d,depth=v*c-y*d;
    const size=1+depth/490;
    scope.fillStyle=specimen?(depth<0?"#e7685d":"#ffe3ab"):(depth<0?"#318fd0":"#94ffec");
    scope.fillRect(160+Math.round(u*size*1.1),96+Math.round(t*size*1.1),1,1);
  }
  previewLoop=requestAnimationFrame(rotate);
}
$("info").onclick=()=>{
  resumeOnClose=playing;
  pause();
  $("inspector").showModal();
  rotate(performance.now());
};
$("close").onclick=()=>$("inspector").close();
$("inspector").onclose=()=>{
  cancelAnimationFrame(previewLoop);
  if (previewNote) previewNote.stop();
  if (resumeOnClose) start();
};
for (const i of [0,1]) $("p"+i).onclick=()=>{
  specimen=i;
  yaw=i?-.19:.48; pitch=i?.25:-.18;
  for (const j of [0,1]) $("p"+j).setAttribute("aria-pressed",String(i===j));
};
$("note").onclick=()=>{
  unlock();
  if (previewNote) previewNote.stop();
  const pcm=instruments[specimen+1].pcm;
  const buf=audio.createBuffer(1,pcm.length,8287);
  const wave=buf.getChannelData(0);
  for (let i=0;i<wave.length;i++) wave[i]=pcm[i]/256;
  previewNote=audio.createBufferSource();
  previewNote.buffer=buf;
  previewNote.connect(audio.destination);
  previewNote.start();
};
$("specimen").onpointerdown=e=>{
  e.target.setPointerCapture(e.pointerId);
  drag=[e.clientX,e.clientY];
};
$("specimen").onlostpointercapture=()=>{drag=null;};
$("specimen").onpointermove=e=>{
  if (!drag) return;
  yaw+=(e.clientX-drag[0])*.014;
  pitch+=(e.clientY-drag[1])*.014;
  drag=[e.clientX,e.clientY];
};
document.addEventListener("keydown",e=>{
  if ($("inspector").open) {
    if (e.key==="ArrowLeft") yaw-=.15;
    if (e.key==="ArrowRight") yaw+=.15;
    if (e.key==="ArrowUp") pitch-=.15;
    if (e.key==="ArrowDown") pitch+=.15;
    return;
  }
  if (e.altKey||e.ctrlKey||e.metaKey) return;
  if (e.code==="Space" && e.target.tagName!=="BUTTON") {e.preventDefault();toggle();}
  if (e.code==="KeyF" && document.fullscreenEnabled) $("full").click();
  if (e.code==="KeyM") $("sound").click();
  if (e.target!==$("position")) {
    if (e.key==="ArrowRight") seek(current+250);
    if (e.key==="ArrowLeft") seek(current-250);
  }
});
renderFrame(192);
