// SPDX-License-Identifier: GPL-3.0-only
// BribeFM1 installer page, by thisisbribery, 2026. The transfer itself is fm1ota.js.
import { Updater, IS_OTA, IS_MOD } from "./fm1ota.js";
import { openPackage, sha256hex, FACTORY, FACTORY_V15 } from "./fm1pkg.js";

const $ = (id) => document.getElementById(id);
const put = (el, cls, head, text) => {          // a status box; text only, never markup
  el.className = cls;
  const b = document.createElement("b"); b.textContent = head;
  el.replaceChildren(b, " " + text);
};
const meta = fetch("firmware.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw 0; return r.json(); });
const JOBS = {
  install: { btn: $("installBtn"), hint: $("installHint"), job: $("installJob"), status: $("installStatus") },
  factory: { btn: $("factoryBtn"), hint: $("factoryHint"), job: $("factoryJob"), status: $("factoryStatus") },
};
const canMidi = !!navigator.requestMIDIAccess;
let up = null, dev = null, busy = false, accepted = false, factory = null, rescan = 0, scanning = null, missed = false;

meta.then((m) => {
  document.querySelectorAll("[data-version]").forEach((e) => { e.textContent = m.version; });
  document.querySelectorAll("[data-deluge]").forEach((e) => { e.textContent = m.deluge; });
}).catch(() => {});

// ---- what's plugged in

function what(id) {
  if (!/^(ota-)?FM-1$/i.test(id.model)) return "other";
  if (IS_OTA(id)) return IS_MOD(id) ? "finishMod" : "finishFactory";
  if (IS_MOD(id)) return "mod";
  return id.version >= 15 ? "factory" : "oldFactory";
}

function show() {
  const k = dev && what(dev), box = $("dev");
  const say = (cls, name, text) => { box.className = "dev " + cls; $("devName").textContent = name; $("devText").textContent = text; };
  if (!up) say("", "Not connected yet", "Press Connect.");
  else if (!dev) say("", "No FM-1 found", "Plug it into this computer and turn it on. If it's already on, try another cable: some only charge.");
  else if (k === "other") say("warn", "This isn't an FM-1", "It says it's " + dev.text + ". This firmware is only for the FM-1.");
  else if (k === "finishMod") say("warn", "FM-1, update not finished", "It's in update mode, waiting for the rest. Press Finish installing.");
  else if (k === "finishFactory") say("warn", "FM-1, factory update not finished", "It's in update mode, waiting for M-VAVE's file. Go to Back to factory and finish that first.");
  else if (k === "oldFactory") say("warn", "FM-1, factory V" + dev.version, "That's older than anything I've tried. Update it to V16 with M-VAVE's own updater first.");
  else if (k === "mod") say("on", "FM-1, with modified firmware", "BribeFM1 or something else built on Felucca. You can install over it.");
  else say("on", "FM-1, factory V" + dev.version, "Ready.");

  const i = JOBS.install, f = JOBS.factory;
  const canI = k === "factory" || k === "mod" || k === "finishMod";
  const canF = k === "mod" || k === "finishFactory" || k === "factory";
  i.btn.disabled = busy || !canI;
  f.btn.disabled = busy || !canF || !factory;
  i.btn.firstChild.nodeValue = k === "finishMod" ? "Finish installing " : "Install BribeFM1 ";
  f.btn.textContent = k === "finishFactory" ? "Finish putting V16 back" : "Put factory V16 back";
  i.hint.textContent = busy ? "" : canI ? "Ready." : dev ? "Not from here. See above." : "Connect the FM-1 first.";
  f.hint.textContent = busy ? "" : !factory ? "Needs M-VAVE's file." : canF ? "Ready." : k === "finishMod" ? "Finish installing BribeFM1 first, then come back." : dev ? "Not from here. See Connect." : "Connect the FM-1 first.";
  $("connectBtn").disabled = busy || !canMidi;
  $("connectBtn").textContent = up ? "Look again" : "Connect";
}

// one look at a time; a change during a look asks for another
async function scan() {
  if (!up || busy) return;
  if (scanning) { missed = true; return scanning; }
  scanning = (async () => {
    do {
      missed = false;
      const d = await up.find().catch(() => null);
      dev = d ? d.id : null;
      if (d) d.link.close();
    } while (missed && !busy);
  })();
  await scanning;
  scanning = null;
  show();
}

function noMidi(head, text) {
  const box = $("dev"); box.className = "dev warn"; $("devName").textContent = head; $("devText").textContent = text;
}

async function connect() {
  if (!up) {
    let access;
    try { access = await navigator.requestMIDIAccess({ sysex: true }); }
    catch (_) {
      return noMidi("The browser said no to MIDI", "Click the icon to the left of the page's address, allow MIDI devices, then reload the page.");
    }
    up = new Updater(access);
    access.onstatechange = () => { clearTimeout(rescan); rescan = setTimeout(scan, 700); };
  }
  $("devName").textContent = "Looking...";
  $("devText").textContent = "";
  await scan();
}
$("connectBtn").addEventListener("click", connect);

// ---- M-VAVE's file

async function loadFactory(f) {
  if (!f || busy) return;
  const st = $("fileStatus");
  factory = null; show();
  put(st, "status show", "Checking", f.name);
  try {
    if (f.size > 4e6) throw 0;
    const b = new Uint8Array(await f.arrayBuffer());
    factory = await openPackage(b, FACTORY);
    if (factory) put(st, "status show ok", "\u2713 Official V16 confirmed.", f.name);
    else if (await sha256hex(b) === FACTORY_V15) put(st, "status show bad", "\u2717 That's V15.", "Download it again from the link above to get V16. That's the one I've tested going back to.");
    else throw 0;
  } catch (_) {
    put(st, "status show bad", "\u2717 This isn't M-VAVE's FM-1 V16.", f.name + ", " + f.size.toLocaleString() + " bytes. Use the link above. If M-VAVE has put out a newer one since, let me know and I'll add it.");
  }
  show();
}
const drop = $("drop"), file = $("file");
file.addEventListener("change", () => { loadFactory(file.files[0]); file.value = ""; });
drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
for (const n of ["dragover", "dragenter"]) drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.add("over"); });
for (const n of ["dragleave", "drop"]) drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.remove("over"); });
drop.addEventListener("drop", (e) => loadFactory(e.dataTransfer.files[0]));

// ---- the job

const STEPS = ["Check", "Update mode", "Write", "Restart"];
function bar(job) {
  const ol = document.createElement("ol"), li = STEPS.map((t) => { const l = document.createElement("li"); l.textContent = t; return l; });
  ol.append(...li);
  const b = document.createElement("div"), i = document.createElement("i"), p = document.createElement("p");
  b.className = "bar"; b.append(i);
  b.setAttribute("role", "progressbar"); b.setAttribute("aria-valuemin", 0); b.setAttribute("aria-valuemax", 100);
  job.replaceChildren(ol, b, p); job.hidden = false;
  job.scrollIntoView({ block: "center" });
  let quiet = 0;
  const at = (n, pct, text) => {
    li.forEach((l, k) => { l.className = k < n ? "did" : k === n ? "now" : ""; });
    i.style.width = pct + "%"; b.setAttribute("aria-valuenow", Math.round(pct));
    p.textContent = text;
    clearTimeout(quiet);
    if (n === 2) quiet = setTimeout(() => { p.textContent = "It's gone quiet. Give it a few minutes before you touch anything."; }, 15000);
  };
  at.stop = () => clearTimeout(quiet);
  return at;
}

function wrong(e, kind) {
  const again = kind === "install" ? "Finish installing" : "Finish putting V16 back";
  const resume = "It's still in update mode, so nothing's lost. Unplug it, plug it back in, and press " + again + ".";
  switch (e.code) {
    case "notfound": return ["The FM-1 has gone.", "Plug it back in and press Look again."];
    case "model": return ["This isn't an FM-1.", "It says it's " + e.detail + ". Nothing was written."];
    case "otherloader": return ["It's waiting for the other firmware.", "An earlier update didn't finish. Finish that one first."];
    case "noloader": return ["It didn't go into update mode.", "Unplug it, plug it back in, press Look again and carry on from there."];
    case "noreturn": return ["It's written, but the FM-1 hasn't come back.", "Turn it off and on, then press Look again. It should say what's on it."];
    case "mismatch": return ["It's written, but the FM-1 says it's running " + e.detail + ".", "Turn it off and on, press Look again, and try once more if it still says that."];
    case "stopped": case "lost":
      return e.detail === "check"
        ? [e.code === "lost" ? "The FM-1 was unplugged." : "The FM-1 stopped answering.", "Nothing was written, so it's as it was. Turn it off and on, and try again."]
        : [e.code === "lost" ? "The FM-1 was unplugged partway." : "The FM-1 stopped partway.", resume];
    case "download": return ["The firmware didn't download properly.", "Nothing was sent to the FM-1. Check your connection, reload the page and try again."];
    default: return ["Something went wrong.", "Turn the FM-1 off and on, then press Look again. If it's in update mode, this page will offer to finish."];
  }
}

const warn = (e) => { e.preventDefault(); e.returnValue = ""; };

async function run(kind) {
  if (busy) return;
  busy = true; show();
  const J = JOBS[kind], at = bar(J.job);
  let lock = null, m = null;
  J.status.className = "status";
  addEventListener("beforeunload", warn);
  try {
    at(0, 0, kind === "install" ? "Getting the firmware." : "Checking.");
    if (scanning) await scanning;
    let image = factory, product = FACTORY.product;
    if (kind === "install") {
      try {
        m = await meta;
        const r = await fetch(m.file);
        image = r.ok ? await openPackage(new Uint8Array(await r.arrayBuffer()), m) : null;
        product = m.product;
      } catch (_) { image = null; }
      if (!image) { const e = new Error("download"); e.code = "download"; throw e; }
    }
    try { lock = await navigator.wakeLock.request("screen"); } catch (_) {}
    await up.install(image, product, (s, x) => {
      if (s === "start") at(0, 0, "The FM-1 is checking the file.");
      else if (s === "check") at(0, 5 * x, "The FM-1 is checking the file.");
      else if (s === "loader") at(1, 6, "Going into update mode. The FM-1 restarts here.");
      else if (s === "write") at(2, 8 + 88 * x, "Writing: " + Math.round(100 * x) + "%. Don't unplug it.");
      else if (s === "restart") at(3, 97, "Written. Waiting for the FM-1 to restart.");
      else if (s === "done") at(4, 100, "");
    });
    if (kind === "install") put(J.status, "status show ok", "\u2713 Done. BribeFM1 " + m.version + " is on.", "Unplug the FM-1 from the computer and go to step 3.");
    else put(J.status, "status show ok", "\u2713 Done. Factory V16 is back on.", "It's a normal FM-1 again.");
  } catch (e) {
    J.job.hidden = true;
    put(J.status, "status show bad", ...wrong(e, kind));
    if (!e.code) console.error(e);
  }
  at.stop();
  removeEventListener("beforeunload", warn);
  if (lock) lock.release().catch(() => {});
  busy = false;
  await scan();
}

const dlg = $("riskDlg");
$("installBtn").addEventListener("click", () => { if (accepted) run("install"); else dlg.showModal(); });
$("riskCancel").addEventListener("click", () => dlg.close());
$("riskAccept").addEventListener("click", () => { accepted = true; dlg.close(); run("install"); });
$("factoryBtn").addEventListener("click", () => run("factory"));
show();
if (!canMidi) noMidi("This browser can't do it", "Open this page in Chrome or Edge on a computer. Safari, Firefox and phones can't talk to the FM-1.");
