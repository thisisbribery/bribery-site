"""Publish the latest Bribeluge firmware and its presets to the site's download gate.

    python3 scripts/bribeluge_bin.py [path/to/deluge-bribes-v1]          the official slot
    python3 scripts/bribeluge_bin.py --beta [path/to/deluge-bribes-v1]   the Beta slot beside it

Two slots. New firmware always goes out as a beta first (deluge-bribes-beta-1.81.2.bin, from the public repo's
`beta` branch, checked out at ~/research/bribeluge/public-beta) and writes beta.json. The official files and
latest.json aren't touched. Going official is the plain run, on the public repo's main, with the same bin
renamed deluge-bribes-v1.81.bin: it refuses a bin whose bytes aren't the live beta's (--not-the-beta overrides
that), then empties the Beta slot. An official release older than the live beta leaves the beta up.
A beta needs BETA.md in its repo, the site's "What's in the beta". One line per change, newest first, with the
beta it arrived in, and at least one for the beta going out:
  - **MIXER page** (1.81.1): every track's level on one Glass screen.
Beta names (Mitch, 2026-12-30): "beta 1.81.2" is the second beta of 1.81, and the FM-1 firmware that goes with it has the same number.

Default repo: ~/research/bribeluge/public (public repo clone). Takes the single .bin in its firmware/
folder and the preset folders in presets/, and writes into bribeluge/download/:

  Bribeluge-v<version>.zip      the .bin, PRESETS/KITS and PRESETS/SYNTHS, INSTALL.txt and the GPL licence
  deluge-bribes-v<version>.bin  the firmware on its own, for updates
  Bribeluge-presets-v<version>.zip  the presets on their own (PRESETS/KITS, PRESETS/SYNTHS, PRESETS.txt), for a card
                                that already has the firmware, or a presets-only update
  latest.json                   what the gate reads: the zip first (it downloads after the form), then the .bin
  beta.json                     the same for the beta, plus its notes; {"version": null} when there's no beta

The last KEEP versions' bins and zips stay, so a link from an open tab or a shared post still works; older
ones are removed (vercel.json sends those to /bribeluge/download/replaced/). Run it on every release, and
whenever the presets change, then push.
The zip is built the same way each time, so a rerun with nothing changed leaves no diff.
"""
import hashlib, json, os, pathlib, re, sys, time, zipfile

SITE = pathlib.Path(__file__).resolve().parents[1]
FLAGS = {a for a in sys.argv[1:] if a.startswith("--")}
if FLAGS - {"--beta", "--not-the-beta"}:
    sys.exit(f"unknown option {sorted(FLAGS - {'--beta', '--not-the-beta'})}")
BETA = "--beta" in FLAGS
args = [a for a in sys.argv[1:] if not a.startswith("--")]
REPO = pathlib.Path(args[0] if args else os.path.expanduser("~/research/bribeluge/public" + ("-beta" if BETA else "")))
bins = sorted((REPO / "firmware").glob("deluge-bribes-*.bin"))
if len(bins) != 1:
    sys.exit(f"expected exactly one bin in {REPO / 'firmware'}, found {[b.name for b in bins]}")
src = bins[0]
official = re.fullmatch(r"deluge-bribes-v(\d+(?:\.\d+)+)\.bin", src.name)
beta = re.fullmatch(r"deluge-bribes-beta-(\d+(?:\.\d+)+)\.(\d+)\.bin", src.name)
named = beta or official
if not named:
    sys.exit(f"{src.name}: expected deluge-bribes-v1.81.bin, or deluge-bribes-beta-1.81.2.bin for a beta")
if BETA != bool(beta):
    sys.exit(f"{src.name} is {'an official' if BETA else 'a beta'} name: " +
             ("a beta is called deluge-bribes-beta-1.81.2.bin" if BETA else "run with --beta, or rename it to go official"))
# version: "1.80" or "beta 1.81.2" as latest.json and beta.json say it. label: in text. slug: in file names and tags
number = f"{beta.group(1)}.{beta.group(2)}" if beta else official.group(1)
version = f"beta {number}" if beta else number
label = version if beta else f"v{version}"
slug = f"beta-{number}" if beta else f"v{number}"
base = tuple(int(x) for x in named.group(1).split("."))
data = src.read_bytes()
sha = hashlib.sha256(data).hexdigest()

readme = (REPO / "README.md").read_text(encoding="utf-8")
if sha not in readme:
    sys.exit(f"{src.name} sha256 {sha} is not the one in the README: refusing to publish a mismatched bin")

out = SITE / "bribeluge" / "download"
out.mkdir(parents=True, exist_ok=True)
def slot(name):
    f = out / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"version": None}
def vbase(v):
    if v.startswith("beta "):                 # beta 1.81.2 is 1.81's second beta
        return tuple(int(x) for x in v[5:].split(".")[:-1])
    return tuple(int(x) for x in v.split("-")[0].split("."))
live_official, live_beta = slot("latest.json"), slot("beta.json")
notes = []
if BETA:
    if live_official["version"] and base <= vbase(live_official["version"]):
        sys.exit(f"{version} isn't newer than the official v{live_official['version']}")
    bmd = REPO / "BETA.md"
    this = number
    for l in bmd.read_text(encoding="utf-8").splitlines() if bmd.exists() else []:
        if not l.startswith("- "):
            continue
        m = re.fullmatch(r"- \*\*(.+?)\*\* \((\d+(?:\.\d+)+)\): (.+)", l.strip())
        if not m:
            sys.exit(f"BETA.md line isn't '- **Name** (1.81.2): what it does': {l}")
        notes.append({"name": m[1], "in": m[2], "text": m[3]})
    if this not in {n["in"] for n in notes}:
        sys.exit(f"{bmd} needs at least one line for {this}: '- **Name** ({this}): what it does'")
elif live_beta["version"] and vbase(live_beta["version"]) == base and live_beta["sha256"] != sha and "--not-the-beta" not in FLAGS:
    sys.exit(f"{src.name} isn't the same bin as the live {live_beta['version']}, which is what people tested. "
             "Put the new build out as another beta, or pass --not-the-beta if Mitch said to skip that.")

# ---- presets: every folder under presets/KITS and presets/SYNTHS, as they sit on the SD card ----
PRESETS = REPO / "presets"
SKIP = {".DS_Store", "Thumbs.db"}
groups = {}                                   # "KITS" -> {"LXR": [files]}
for top in ("KITS", "SYNTHS"):
    groups[top] = {}
    for sub in sorted(p for p in (PRESETS / top).iterdir() if p.is_dir()):
        files = sorted(f for f in sub.rglob("*") if f.is_file() and f.name not in SKIP and not f.name.startswith("._"))
        if not any(f.suffix.upper() == ".XML" for f in files):
            sys.exit(f"no presets in {sub}")
        groups[top][sub.name] = files
loose = [f for top in ("KITS", "SYNTHS") for f in (PRESETS / top).iterdir() if f.is_file() and f.name not in SKIP]
if loose:
    sys.exit(f"files outside a preset folder, which the install steps don't cover: {[str(f) for f in loose]}")

def count(top, name):
    return sum(1 for f in groups[top][name] if f.suffix.upper() == ".XML")

def names(top):
    n = list(groups[top])
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]

def listing(top):
    return "\n".join(f"        {n:<10}{count(top, n):>4}" for n in groups[top])

wave = "WAVE" in groups["SYNTHS"]
beta_note = """
THIS IS A BETA. You may experience some bugs. Report them at
https://github.com/thisisbribery/deluge-bribes-v1/issues or email thisisbribery@gmail.com
The latest official version is at https://www.thisisbribery.com/bribeluge/#download
""" if BETA else ""
install = f"""BRIBELUGE {label}
Custom firmware for the Synthstrom Deluge, with its presets.
Guide: https://www.thisisbribery.com/bribeluge/#install
Manual: https://www.thisisbribery.com/bribeluge/manual/
{beta_note}
IN THIS FOLDER
  {src.name}
      The firmware.
  PRESETS/KITS
      Drum synth kits, by folder:
{listing("KITS")}
  PRESETS/SYNTHS
      Synth presets, by folder:
{listing("SYNTHS")}
  LICENSE.txt
      GPL-3.0.

Back up your SD card before you start.

1. FIRMWARE
  1. Put the Deluge's SD card in your computer.
  2. Copy {src.name} to the top level of the card (beside the KITS, SYNTHS and
     SONGS folders, not inside one).
  3. Remove any other .bin files from the top level.

2. PRESETS
  The card already has a KITS folder and a SYNTHS folder. The presets go inside those.
  1. Open KITS on the card. From PRESETS/KITS here, drag {names("KITS")} into it.
  2. Open SYNTHS on the card. From PRESETS/SYNTHS here, drag {names("SYNTHS")}
     into it.

  The card then looks like this:
    {src.name}
{chr(10).join(f"    {top}/{n}" for top in groups for n in groups[top])}

  DON'T drag this folder's KITS or SYNTHS onto the card itself. On a Mac that replaces the card's whole
  KITS or SYNTHS folder, and your own kits and synths go with it. Go one level in, as above.

  UPDATING from an older Bribeluge: delete those {sum(len(g) for g in groups.values())} folders from the card first, then copy the new
  ones. Presets get retuned and renamed between versions, and this clears the old ones out. If you saved
  presets of your own inside one of them, move them somewhere safe first and put them back after.
  If the card has SYNTHS/BRIB (from v1.26), move anything of yours into SYNTHS/BRINGS and delete BRIB.
"""
if wave:
    install += f"""
3. WAVETABLES (only for the {count("SYNTHS", "WAVE")} WAVE presets)
  The WAVE presets play the free BVKER Custom Wavetables pack, which isn't mine to include.
  1. Download it from https://bvker.com/free-serum-wavetables/
  2. Unzip it into SAMPLES/WAVETABLES on the card, so the card has
     SAMPLES/WAVETABLES/BVKER - Custom Wavetables/Analog and the other folders beside Analog.
  Skip this and everything else still works. Only the WAVE presets need it.
"""
install += f"""
{4 if wave else 3}. START IT
  1. Eject the card and put it back in the Deluge, with the Deluge off.
  2. Hold SHIFT and switch the Deluge on. Let go once it starts loading the new firmware.

FINDING THE PRESETS
  Synths: SHIFT + SYNTH, pick a type, then a category, then turn SELECT to play through them.
  Kits:   SHIFT + KIT, pick Cycles or LXR, then turn SELECT.
  The GIN and TRIBE kits and the ULTRAKIK kicks are built into the firmware: nothing to copy.

GOING BACK
  Install an official firmware file the same way. The preset folders can stay on the card.

Unofficial firmware. Use it at your own risk. Not made or supported by Synthstrom Audible.

LICENCE AND CREDIT
  Bribeluge is free software under the GPL-3.0 (LICENSE.txt), built on the Deluge community firmware
  (delugecommunity.com) and the work of its contributors. Full source of every release:
  https://github.com/thisisbribery/DelugeFirmware
  Where the presets come from, and their credits, is in the CREDITS, SOURCES and README files inside the
  preset folders and in the manual.
"""

folder = f"Bribeluge-{slug}"
zname = f"{folder}.zip"
KEEP = 3                                      # this version and the two before it
def vkey(f):
    m = re.search(r"v(\d+(?:\.\d+)+)", f.name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()
ours = [f for f in [*out.glob("*-v*.*"), *out.glob("*-beta-*.*")] if f.suffix in (".bin", ".zip")]
betas = [f for f in ours if "-beta" in f.name]
officials = [f for f in ours if "-beta" not in f.name]
if BETA:
    for old in betas:                         # one beta at a time
        old.unlink()
else:
    kept = sorted({vkey(f) for f in officials} | {vkey(src)}, reverse=True)[:KEEP]
    for old in officials:
        if vkey(old) not in kept:
            old.unlink()
(out / src.name).write_bytes(data)

# fixed timestamps (the release commit's) and a fixed order, so the same inputs give the same zip
stamp = time.localtime(src.stat().st_mtime)[:6]
with zipfile.ZipFile(out / zname, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    def add(name, blob):
        zi = zipfile.ZipInfo(f"{folder}/{name}", date_time=stamp)
        zi.external_attr = (0o100000 | 0o644) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, blob, compresslevel=9)
    add("INSTALL.txt", install.replace("\n", "\r\n"))      # CRLF so Windows Notepad shows it properly
    add(src.name, data)
    add("LICENSE.txt", (REPO / "LICENSE").read_bytes())
    for top in groups:
        for sub, files in groups[top].items():
            for f in files:
                add(f"PRESETS/{f.relative_to(PRESETS).as_posix()}", f.read_bytes())
zdata = (out / zname).read_bytes()

# the presets on their own: the PRESETS steps from INSTALL.txt, no firmware
pfolder = f"Bribeluge-presets-{slug}"
pname = f"{pfolder}.zip"
pinstall = install[:install.index("1. FIRMWARE")].replace(
    "Custom firmware for the Synthstrom Deluge, with its presets.",
    "The presets on their own, for a card that already has Bribeluge " + label + ".\nThe firmware is in " + zname + ".")
pinstall = re.sub(r"  " + re.escape(src.name) + r"\n      The firmware.\n", "", pinstall)
pinstall += install[install.index("2. PRESETS"):install.index("START IT") - 3].replace("2. PRESETS", "1. PRESETS", 1).replace(
    "3. WAVETABLES", "2. WAVETABLES").replace("    " + src.name + "\n", "")
pinstall += install[install.index("FINDING THE PRESETS"):install.index("GOING BACK")]
pinstall += install[install.index("LICENCE AND CREDIT"):]
with zipfile.ZipFile(out / pname, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    def padd(name, blob):
        zi = zipfile.ZipInfo(f"{pfolder}/{name}", date_time=stamp)
        zi.external_attr = (0o100000 | 0o644) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, blob, compresslevel=9)
    padd("PRESETS.txt", pinstall.replace("\n", "\r\n"))
    padd("LICENSE.txt", (REPO / "LICENSE").read_bytes())
    for top in groups:
        for sub, files in groups[top].items():
            for f in files:
                padd(f"PRESETS/{f.relative_to(PRESETS).as_posix()}", f.read_bytes())
pdata = (out / pname).read_bytes()

total = sum(count(top, n) for top in groups for n in groups[top])
(out / ("beta.json" if BETA else "latest.json")).write_text(json.dumps({
    "version": version,
    **({"tag": slug, "notes": notes} if BETA else {}),
    "file": f"/bribeluge/download/{src.name}",
    "name": src.name,
    "bytes": len(data),
    "sha256": sha,
    "zip": {"file": f"/bribeluge/download/{zname}", "name": zname, "bytes": len(zdata),
            "sha256": hashlib.sha256(zdata).hexdigest(), "presets": total},
    "presets_zip": {"file": f"/bribeluge/download/{pname}", "name": pname, "bytes": len(pdata),
                    "sha256": hashlib.sha256(pdata).hexdigest(), "presets": total},
    "files": [
        {"label": "firmware + presets", "file": f"/bribeluge/download/{zname}", "name": zname},
        {"label": ".bin only", "file": f"/bribeluge/download/{src.name}", "name": src.name},
        {"label": "presets only", "file": f"/bribeluge/download/{pname}", "name": pname},
    ],
}, indent=2) + "\n")
if not BETA and (not live_beta["version"] or vbase(live_beta["version"]) <= base):
    for old in betas:
        old.unlink()
    (out / "beta.json").write_text(json.dumps({"version": None}, indent=2) + "\n")
    if live_beta["version"]:
        print(f"{live_beta['version']} is now official: Beta slot emptied")
print(f"bribeluge {'' if BETA else 'official '}{label}: {src.name} ({len(data)} bytes) sha256 {sha[:16]}...")
print(f"  {zname}: {len(zdata) // 1024} KB, {total} presets in "
      + ", ".join(f"{top}/{n} {count(top, n)}" for top in groups for n in groups[top]))
print(f"  {pname}: {len(pdata) // 1024} KB, presets only")
