"""Optional headless regression checks against the disk-data reference.

Uses an existing installed Playwright and Edge/Chrome. No server, downloads
from other sites, ROM, emulator, microphone or host audio output required.
"""

import argparse
import sys
import zlib
sys.dont_write_bytecode = True

from playwright.sync_api import sync_playwright

from check import Reference
from build import OUT,TMP
from score import FRAMES

CRC_SCRIPT = """framesToCheck => {
  const lut=Uint32Array.from({length:256}, (_,v)=>{
    for(let k=0;k<8;k++) v=(v>>>1)^((v&1)?0xedb88320:0);
    return v;
  });
  return framesToCheck.map(f=>{
    renderFrame(f);
    let sum=-1;
    for(let i=0;i<image.data.length;i+=4) {
      for(let j=i;j<i+3;j++) sum=(sum>>>8)^lut[(sum^image.data[j])&255];
    }
    return (sum^-1)>>>0;
  });
}"""


def verify(channel,full):
    ref=Reference()
    chosen=list(range(FRAMES)) if full else sorted(set(range(0,FRAMES,71))|
       {min(FRAMES-1,t*320+i) for t in range(16) for i in (0,1,2,159,160,319)})
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel=channel,headless=True,args=["--mute-audio"])
        page=browser.new_page(viewport={"width":1440,"height":960})
        page.set_default_timeout(10000)
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.on("request",lambda req:errors.append(req.url) if req.url.startswith("http") else None)
        page.goto((OUT/"Fathom.html").as_uri())
        page.screenshot(path=str(TMP/"viewer.png"))
        assert not errors,errors
        # Sample and inspect each signal. Return from the inspector to play.
        page.locator("#play").click()
        page.wait_for_function("playing && current > 4")
        assert page.evaluate("buffer.duration === frames/50 && audio.state === 'running'")
        levels=page.evaluate("""()=>[0,1].map(ch=>{
          let peak=0,total=0;
          for(const v of buffer.getChannelData(ch)){
            total+=v*v; peak=Math.max(peak,Math.abs(v));
          }
          return [peak,Math.sqrt(total/buffer.length)];
        })""")
        print("Web Audio channel peaks and RMS",levels,flush=True)
        assert all(.05<rms<.45 and peak<1 for peak,rms in levels)
        page.locator("#sound").click()
        assert page.evaluate("muted")
        page.locator("#sound").click()
        page.locator("#info").click()
        assert page.evaluate("!playing && $('inspector').open")
        page.locator("#p1").click()
        page.locator("#note").click()
        assert page.evaluate("specimen===1 && previewNote.buffer.length===16384")
        box=page.locator("#specimen").bounding_box()
        yaw=page.evaluate("yaw")
        page.mouse.move(box["x"]+100,box["y"]+80)
        page.mouse.down()
        page.mouse.move(box["x"]+170,box["y"]+130)
        page.mouse.up()
        assert page.evaluate("yaw")!=yaw
        page.keyboard.press("Escape")
        page.wait_for_function("playing")
        page.locator("#position").click(position={"x":220,"y":15})
        assert page.evaluate("playing && current>300")
        page.locator("#play").click()
        assert not page.evaluate("playing")
        page.locator("#full").click()
        page.wait_for_function("!!document.fullscreenElement")
        page.keyboard.press("f")
        page.wait_for_function("!document.fullscreenElement")
        with page.expect_download() as dl:
            page.locator("#save").click()
        assert dl.value.path().read_bytes()==ref.song
        page.set_viewport_size({"width":375,"height":700})
        page.screenshot(path=str(TMP/"mobile.png"))
        page.locator("#info").click()
        page.screenshot(path=str(TMP/"mobile-inspector.png"))
        assert page.evaluate("document.documentElement.scrollWidth<=375 && $('inspector').scrollWidth<=$('inspector').clientWidth")
        page.keyboard.press("Escape")
        for i in range(0,len(chosen),160):
            subset=chosen[i:i+160]
            checksums=page.evaluate(CRC_SCRIPT,subset)
            for f,actual in zip(subset,checksums):
                expected=zlib.crc32(ref.render(f).tobytes())
                assert expected==actual,(f,hex(actual),hex(expected))
        assert not errors,errors
        print("Passed controls, offline data, MOD extraction, and",len(chosen),"RGB frames.")
        browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--channel",default="msedge")
    parser.add_argument("--full",action="store_true")
    a=parser.parse_args()
    verify(a.channel,a.full)
