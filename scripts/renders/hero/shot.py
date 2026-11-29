#!/usr/bin/env python3
"""Screenshot the live Companion app (served from the site) with a demo panel fed through its own onMessage.

  python3 -m http.server 8799 --bind 127.0.0.1   (from ~/dev/bribery-site)
  python3 shot.py <scene> [out.png]      scenes: tb303 bruno brophet
"""
import json, sys
from playwright.sync_api import sync_playwright

HDR = [0xF0, 0x00, 0x21, 0x7B, 0x01, 0x02]

def name(s):
    b = s.encode()
    return [len(b)] + list(b)

def state(seq, out_type, synth_mode, osc0, engine, preset, row_name=""):
    return HDR + [0x42, seq, 1, out_type, synth_mode, osc0, engine, 0, 0, 2, 127] + name(preset) + name(row_name) + [0xF7]

def panel(which, vals):
    d = HDR + [0x56, 0, which, len(vals)]
    for v in vals:
        d += [(v >> 7) & 0x7F, v & 0x7F]
    if which >= 4:  # drum-style panels: variant, no kit rows, nothing selected
        d += [0, 0, 127]
    return d + [0xF7]

SCENES = {
    # 303: SYNTH, synth mode 303, engine 0x7A
    "tb303": dict(state=(0, 3, 4, 0x7A, "ACID LINE"), which=11, pick={10: 2, 18: 1, 19: 1, 22: 0, 20: 1, 21: 0},
                  knob={0: 0.5, 1: 0.38, 2: 0.78, 3: 0.62, 4: 0.45, 5: 0.7, 6: 0.1, 11: 0.72, 17: 0.5}),
    "bruno": dict(state=(0, 0, 9, 17, "Bass Pluck"), which=1, pick={23: 1}, raw={10: 1},
                  knob={8: 0.04, 7: 0.7, 11: 0.42, 12: 0.5, 14: 0.55, 19: 0.02, 20: 0.42, 21: 0.12, 22: 0.3, 18: 0.7}),
    "brophet": dict(state=(0, 0, 9, 16, "Brophet Pad"), which=2),
}

def main():
    scene = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else scene + ".png"
    sc = SCENES[scene]
    msgs = [state(1, *sc["state"])]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 960}, device_scale_factor=2)
        pg.goto("http://127.0.0.1:8799/bribeluge/companion/launch/")
        pg.wait_for_timeout(1200)
        cl = pg.query_selector('.cx-modein button[data-m="classic"]')
        if cl: cl.click()
        pg.wait_for_timeout(300)
        pg.evaluate("""(msgs) => {
          try { setDetected('bribes'); } catch (e) {}
          try { setStatus('Connected to DELUGE MIDI 1', 'ok'); } catch (e) {}
          msgs.forEach(function (m) { onMessage({ data: new Uint8Array(m) }); });
          // Fill the panel from its own control list: knobs and sliders at a musical spread, switches on a pick
          var P = { 1: bruno, 2: brophet, 11: pTb }[WHICH], v = [];
          for (var i = 0; i < P.n; i++) v.push(0);
          var seed = 7; function rnd() { seed = (seed * 9301 + 49297) % 233280; return seed / 233280; }
          P.sections.forEach(function (sec) { sec.c.forEach(function (c) {
            if (c.b) {
              if (c.mode === "bits") v[c.id] = PICK[c.id] !== undefined ? PICK[c.id] : 1;
              else if (c.mode === "radio") v[c.id] = c.vals[Math.min(c.vals.length - 1, PICK[c.id] !== undefined ? PICK[c.id] : 1)];
              else c.b.forEach(function (b, j) { if (b.id !== undefined) v[b.id] = PICK[b.id] !== undefined ? PICK[b.id] : (j === 0 ? 1 : 0); });
            } else if (c.id !== undefined && RAW[c.id] !== undefined) {
              v[c.id] = RAW[c.id];
            } else if (c.id !== undefined) {
              v[c.id] = Math.round(16383 * (KNOB[c.id] !== undefined ? KNOB[c.id] : 0.22 + rnd() * 0.56));
            }
          }); });
          var d = [0xF0, 0x00, 0x21, 0x7B, 0x01, 0x02, 0x56, 0, WHICH, v.length];
          v.forEach(function (x) { d.push((x >> 7) & 0x7F, x & 0x7F); });
          if (WHICH >= 4) d.push(0, 0, 127);
          d.push(0xF7);
          onMessage({ data: new Uint8Array(d) });
          showText({main: TITLE, mainEnglish: TITLE, popup: false, popupText: "", popupEnglish: "", menu: ""});
          showTransport({playing:true, recording:false, arrangement:false, metronome:false, bpm:12000, view:4});
          showDigits([0x00, 0x30, 0x6D, 0x7E]);
          window.scrollTo(0, 0);
        }""".replace("WHICH", str(sc["which"])).replace("PICK", json.dumps({str(k): v for k, v in sc.get("pick", {}).items()})).replace("RAW", json.dumps({str(k): v for k, v in sc.get("raw", {}).items()})).replace("TITLE", json.dumps(sc["state"][4].upper())).replace("KNOB", json.dumps({str(k): v for k, v in sc.get("knob", {}).items()})), msgs)
        pg.wait_for_timeout(800)
        pg.screenshot(path=out)
        b.close()

main()
