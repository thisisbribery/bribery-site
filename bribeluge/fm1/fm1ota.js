// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 Leo Kuroshita (@kurogedelic), Hügelton Instruments
// Changed for BribeFM1 by thisisbribery, 2026-12-29: one install() that also finishes an update that was
// interrupted, progress by address, and the loader has to belong to the package it's given.
//
// The FM-1 USB-MIDI update protocol over WebMIDI (after tools/fm1_install.py).
// Step 1: the running firmware (official
// or Felucca) reads parts of the package and stages the update loader. Step 2:
// the loader reads the whole image and writes it. Both steps are "the device
// asks, we answer": cmd 0x30 read requests on the logical image.

const HS_QUERY = [0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7];
const UPGRADE = [0xF0, 0x22, 0x24, 0x35, 0x7F, 0xF7];
const MAXDATA = 512;
// Waits come from a worker's timer: a page's timers are clamped to 1 s (and more) when the tab is in the background,
// which made every 10 ms packet wait a second. The worker's timers are not. Without workers, the page's timers.
let timerWorker = null, timerSeq = 0;
const timerWaiters = new Map();
function timers() {
  if (timerWorker !== null) return timerWorker;
  try {
    const src = "onmessage=(e)=>{setTimeout(()=>postMessage(e.data.id),e.data.ms)};";
    timerWorker = new Worker(URL.createObjectURL(new Blob([src], { type: "text/javascript" })));
    timerWorker.onmessage = (e) => { const r = timerWaiters.get(e.data); timerWaiters.delete(e.data); if (r) r(); };
  } catch (_) { timerWorker = false; }
  return timerWorker;
}
const sleep = (ms) => new Promise((r) => {
  const w = timers();
  if (!w) { setTimeout(r, ms); return; }
  const id = ++timerSeq;
  timerWaiters.set(id, r);
  w.postMessage({ id, ms });
});
export const IS_OTA = (id) => /^ota-/i.test(id.model);
// whose update loader is running: Felucca's (which is BribeFM1's too) answers as 900 and up, M-VAVE's as its own version.
// Each finishes only its own kind of package.
export const IS_MOD = (id) => id.version >= 900;
// two models ("ota-" aside) are exactly the same: a package installs only on its own model (the SMK-37 Pro,
// SMK-37 Elite and MKE-P37 builds each on their own model, never an FM-1 and an SMK)
export const sameModel = (a, b) => a.replace(/^ota-/i, "") === b.replace(/^ota-/i, "");

// errors carry a code the page puts into words: notfound, model, otherloader, noloader, noreturn, mismatch (detail:
// the identity), stopped, lost (detail: "check", nothing written, or "write"), badreq
function fail(code, msg, detail = "") { const e = new Error(msg); e.code = code; e.detail = detail; return e; }

export function pack7(data) {
  const out = []; let acc = 0, nb = 0;
  for (const b of data) {
    acc |= b << nb; nb += 8;
    while (nb >= 7) { out.push(acc & 0x7F); acc >>>= 7; nb -= 7; }
  }
  if (nb) out.push(acc & 0x7F);
  return out;
}

export function unpack7(s) {
  const out = []; let acc = 0, nb = 0;
  for (const b of s) {
    acc |= (b & 0x7F) << nb; nb += 7;
    while (nb >= 8) { out.push(acc & 0xFF); acc >>>= 8; nb -= 8; }
  }
  return out;
}

function response(addr, data, fl = 0) {
  const len = data.length;
  const body = [0x00, 0x59, 0x30, (len + 8) & 0xFF, ((len + 8) >> 8) & 0xFF, 0, fl,
    addr & 0xFF, (addr >>> 8) & 0xFF, (addr >>> 16) & 0xFF, (addr >>> 24) & 0xFF,
    len & 0xFF, (len >> 8) & 0xFF, 0, ...data];
  let s = 0;
  for (let i = 6; i < body.length; i++) s += body[i];
  body.push(~s & 0xFF);
  return [0xF0, ...pack7(body), 0xF7];
}

function parseRequest(pkt) {
  if (pkt[0] !== 0xF0 || pkt[pkt.length - 1] !== 0xF7) return null;
  const u = unpack7(pkt.slice(1, -1));
  if (u.length !== 15 || u[0] !== 0 || u[1] !== 0x59 || u[2] !== 0x30) return null;
  let s = 0;
  for (let i = 6; i < 14; i++) s += u[i];
  if ((~s & 0xFF) !== u[14]) return null;
  return { fl: u[6], addr: (u[7] | (u[8] << 8) | (u[9] << 16) | (u[10] << 24)) >>> 0, len: u[11] | (u[12] << 8) | (u[13] << 16) };
}

function parseIdentity(pkt) {
  const d = unpack7(pkt.slice(1, -1));
  if (d.length !== 34 || d[0] !== 0 || d[1] !== 0x59 || d[2] !== 0x11) return null;
  const txt = String.fromCharCode(...d.slice(6, 33)).replace(/\0+$/, "");
  const m = /^([^_]+)_(\d+)$/.exec(txt);
  return m ? { text: txt, model: m[1], version: parseInt(m[2], 10) } : null;
}

// one MIDI in/out pair with a SysEx queue
class Link {
  constructor(input, output) {
    this.input = input; this.output = output; this.q = []; this.waiter = null;
    input.onmidimessage = (ev) => {
      if (ev.data[0] !== 0xF0) return;
      this.q.push(Array.from(ev.data));
      if (this.waiter) { const w = this.waiter; this.waiter = null; w(); }
    };
  }
  get lost() { return this.input.state === "disconnected" || this.output.state === "disconnected"; }
  // false when the port is gone (unplugged): WebMIDI throws on a disconnected output
  send(bytes) {
    try { this.output.send(bytes); return true; } catch (_) { return false; }
  }
  drain() { this.q.length = 0; }
  async read(ms) {
    if (!this.q.length) {
      await Promise.race([new Promise((r) => { this.waiter = r; }), sleep(ms)]);
      this.waiter = null;
    }
    return this.q.shift() || null;
  }
  close() { this.input.onmidimessage = null; }
}

async function handshake(link, tries = 3) {
  link.drain();
  for (let t = 0; t < tries; t++) {
    if (!link.send(HS_QUERY)) return null;
    const end = Date.now() + 1000;
    while (Date.now() < end) {
      const p = await link.read(end - Date.now());
      if (!p) break;
      const id = parseIdentity(p);
      if (id) return id;
    }
  }
  return null;
}

export class Updater {
  constructor(access, log) {
    this.access = access;
    this.log = log || (() => {});
  }

  // every in/out pair with the same port name that answers the handshake
  async find(filter) {
    const outs = [...this.access.outputs.values()];
    for (const input of this.access.inputs.values()) {
      if (input.state === "disconnected") continue;
      // never probe other gear
      if (!/fm-1|fmini|smk|elite|mke-p37|starry|felucca|ota|composite|sinco|usb-midi/i.test(input.name || "")) continue;
      const output = outs.find((o) => o.name === input.name && o.state !== "disconnected");
      if (!output) continue;
      try { await input.open(); await output.open(); } catch (_) { continue; }
      const link = new Link(input, output);
      const id = await handshake(link, 2);
      if (id && (!filter || filter(id))) return { link, id, name: input.name };
      link.close();
    }
    return null;
  }

  async waitFor(filter, ms) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      const dev = await this.find(filter);
      if (dev) return dev;
      await sleep(1000);
    }
    return null;
  }

  // serve read requests until the device asks for one of the finish addresses; stops early
  // when the port disappears (lost: true) instead of waiting out idleMs
  async serve(link, image, finishAddr, idleMs, onProgress) {
    let served = 0, last = Date.now();
    for (;;) {
      const pkt = await link.read(1000);
      if (!pkt) {
        if (link.lost) return { served, finished: false, lost: true };
        if (Date.now() - last > idleMs) return { served, finished: false };
        continue;
      }
      const r = parseRequest(pkt);
      if (!r) continue;
      last = Date.now();
      if (r.addr === 0xE0000000 || r.addr === 0xF0000000) {
        link.send(response(r.addr, [...new TextEncoder().encode("success"), 0]));
        if (r.addr === finishAddr) return { served, finished: true };
        continue;
      }
      if (r.len > MAXDATA || r.addr + r.len > image.length) throw fail("badreq", `bad request ${r.addr.toString(16)}+${r.len}`);
      await sleep(10);
      if (!link.send(response(r.addr, Array.from(image.subarray(r.addr, r.addr + r.len)), r.fl))) {
        return { served, finished: false, lost: true };
      }
      served++;
      if (onProgress) onProgress(served, r.addr);
    }
  }

  // The whole job: running firmware -> loader -> new firmware. An FM-1 already in update mode only needs the write.
  // onStep(name, x): "start" identity, "check" 0..1, "loader", "write" 0..1, "restart", "done" identity
  async install(image, product, onStep) {
    const step = onStep || (() => {});
    const [model, version] = product.split("_");
    const want = { version: parseInt(version, 10) };
    const dev = await this.find();
    if (!dev) throw fail("notfound", "FM-1 not found");
    if (!sameModel(dev.id.model, model)) {
      dev.link.close();
      throw fail("model", `the device is ${dev.id.text}, the package is for ${product}`, dev.id.text);
    }
    if (IS_OTA(dev.id) && IS_MOD(dev.id) !== IS_MOD(want)) {
      dev.link.close();
      throw fail("otherloader", `${dev.id.text} is waiting for the other firmware`, dev.id.text);
    }
    const ota = IS_OTA(dev.id) ? dev : await this.check(dev, image, model, step);
    await this.write(ota, image, IS_MOD(want) ? 2 : 1, step);
    step("restart");
    await sleep(3000);
    const back = await this.waitFor((id) => !IS_OTA(id), 40000);
    if (!back) throw fail("noreturn", "written, but the FM-1 did not come back");
    back.link.close();
    if (back.id.text !== product) throw fail("mismatch", `written, but the FM-1 reports ${back.id.text}`, back.id.text);
    step("done", back.id.text);
    return back.id.text;
  }

  // step 1: the running firmware checks the package and starts its loader. Nothing of the old firmware is touched
  async check(dev, image, model, step) {
    step("start", dev.id.text);
    dev.link.send(UPGRADE);
    await sleep(2000);
    const r = await this.serve(dev.link, image, 0xE0000000, 8000, (n) => step("check", Math.min(1, n / 74)));
    dev.link.close();
    if (!r.finished) throw fail(r.lost ? "lost" : "stopped", `the FM-1 ${r.lost ? "was disconnected" : "stopped"} after ${r.served} requests: nothing was written`, "check");
    step("loader");
    await sleep(3000);
    const ota = await this.waitFor((id) => IS_OTA(id) && sameModel(id.model, model), 30000);
    if (!ota) throw fail("noloader", "the update loader did not appear");
    return ota;
  }

  // step 2: the loader reads and writes the package. Ours reads it all once to check it before it erases anything
  // (passes = 2); the bar follows the addresses and never goes back
  async write(ota, image, passes, step) {
    let pass = 0, last = 0, shown = 0;
    step("write", 0);
    ota.link.send(UPGRADE);
    await sleep(2000);
    const r = await this.serve(ota.link, image, 0xF0000000, 180000, (n, addr) => {
      if (addr + image.length / 2 < last && pass < passes - 1) pass++;
      last = addr;
      shown = Math.max(shown, Math.min(1, (pass + addr / image.length) / passes));
      step("write", shown);
    });
    ota.link.close();
    if (!r.finished) throw fail(r.lost ? "lost" : "stopped", `the loader ${r.lost ? "was disconnected" : "stopped"} after ${r.served} requests`, "write");
    step("write", 1);
  }
}
