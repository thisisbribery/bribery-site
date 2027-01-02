"""One manual for both slots: the official README, with what only the beta has put in its place and tagged BETA.

build.py calls merge(official, beta). Lines, rows and sections that only the beta's README has are tagged by themselves:
a new section or ### part gets the tag on its heading, anything else on the line. A line the beta *changed* needs wording
that's right for both, so it has to be in LINES below. If one isn't, this stops and prints it, so a beta release starts by
running build.py and adding what it asks for. Going official: the beta README becomes the official one, then empty LINES.

In LINES: (words found in one line of the official README, or None; words found in one line of the beta's, or None; the line).
@ is the BETA tag. OFFICIAL / BETA as the line means take that README's own line, untagged.
"""
import difflib, re, sys

TAG = "\u27e6BETA\u27e7"
OFFICIAL, BETA = object(), object()
AS_BETA = ("Design and credit", "Not affiliated or endorsed")  # whole sections taken from the beta's README
FILES = "https://github.com/thisisbribery/deluge-bribes-v1/tree/beta/"

LINES = [
    ("# BRIBELUGE: Deluge Bribes FW", "# BRIBELUGE: Deluge Bribes FW", OFFICIAL),
    ("**Source code (GPL-3.0):**", "**Source code (GPL-3.0):**", OFFICIAL),
    ("1. **[Stumble swing]", "1. **[Stumble swing]",
     "1. **[Stumble swing](#1-stumble-swing):** Extra swing styles (HOPP, DEEP, SQEZ, FOLD, plus TRIP and CLSTR @), seven levels each, on SHIFT + TEMPO. New songs start on Stumble SQEZ."),
    ("9. **[303 synth]", "9. **[303 synth]", ("Beside it, [303 V2]", "@ Beside it, [303 V2]")),
    ("13. **[Synth browser]", "13. **[Synth browser]", ("BRUNO106, 303 V2,", "BRUNO106, 303 V2 @,")),
    ("27. **[BRIBELUGE GLASS]", "27. **[BRIBELUGE GLASS]",
     ("over USB or through the [FM-1](#48-fm-1-satellite)'s Bluetooth:", "over USB, or through the [FM-1](#48-fm-1-satellite)'s Bluetooth @:"),
     ("A mixer for the whole song, a lock", "@ A mixer for the whole song, a lock")),
    # Download, Install
    ("[`firmware/deluge-bribes-v", "[`firmware/deluge-bribes-beta-", OFFICIAL),
    ("SHA-256: `", "SHA-256: `", "{official}\n\n@ [`firmware/{bin}`](https://github.com/thisisbribery/deluge-bribes-v1/raw/beta/firmware/{bin})\n\n{beta}"),
    ("1. Copy `deluge-bribes-v", "1. Copy `deluge-bribes-beta-", "1. Copy the firmware's `.bin` file (`{official_bin}`, or `{bin}` @) to the top level of the Deluge's SD card. Remove any other `.bin` files from the top level."),
    # Stumble
    ("Stumble swing replaces it with four styles", "Stumble swing replaces it with six styles",
     ("replaces it with six styles that move the notes in different shapes, each with seven levels.",
      "replaces it with four styles that move the notes in different shapes, each with seven levels. @ There are two more, TRIP and CLSTR.")),
    ("New songs start with Stumble on, style SQEZ", "New songs start with Stumble on, style SQEZ",
     ("If a song has never used Stumble, turning it on starts at SQEZ. To change it:", "To change it:")),
    ("### The four styles", "### The six styles", "### The styles"),
    ("Every style repeats each beat", "Every style repeats each beat",
     ("They're in this order on the knob and in the menu.", "In v1.80 the order on the knob and in the menu is HOPP, DEEP, SQEZ, FOLD. @ It's the order below, and turning Stumble on in an old song starts at SQEZ instead of HOPP.")),
    ("| **SQEZ** | The", "| **SQEZ** | The", BETA),
    ("- **SHIFT + push and turn TEMPO** steps", "- **SHIFT + push and turn TEMPO** steps",
     ("steps through SQEZ, TRIP, HOPP, DEEP, FOLD and CLSTR while", "steps through the styles while")),
    ("- **v1:** Stumble swing", "- **v1:** Stumble swing", BETA),
    # Instrument picker, Glass, panels, USB audio
    ("| **Synth Instrument** | **SYNT** |", "| **Synth Instrument** | **SYNT** |", ("**303 V2**,", "**303 V2** @,")),
    ("A second screen for the Deluge on a phone", "A second screen for the Deluge on a phone",
     ("or [over Bluetooth](#52-glass-over-bluetooth) when an FM-1 has the USB port.", "or [over Bluetooth](#52-glass-over-bluetooth) when an FM-1 has the USB port @.")),
    ("It talks plain USB MIDI. The display mirror", "It talks plain USB MIDI. The display mirror", BETA),
    ("- **Top bar:** Play, Record", "- **Top bar:** Play, Record", ("Under it, **MIRROR**", "@ Under it, **MIRROR**")),
    ("- **Song:** rows view and grid view", "- **Song:** rows view and grid view",
     ("Tap a clip to open it (in grid view, hold it), its launch pad to launch it (in grid view, tap it), or a section to launch that.",
      "Tap a clip or a section to launch it. @ Tap a clip to open it (in grid view, hold it), and its launch pad to launch it (in grid view, tap it).")),
    ("- This takes the place of the main settings", "- This takes the place of the main settings", BETA),
    ("needs a browser with Web MIDI: Chrome", "needs a browser with Web MIDI: Chrome", BETA),
    (None, "- It needs Bribeluge on the Deluge.", BETA),
    ("- **303:** brushed metal", "- **303:** brushed metal", ("A [303 V2](#303-v2) has", "@ A [303 V2](#303-v2) has")),
    ("are on the [USB audio page]", "are on the [USB audio page]", OFFICIAL),
    # Quick reference
    ("Step through the Stumble swing styles:", "Step through the Stumble swing styles:",
     ("SQEZ, TRIP, HOPP, DEEP, FOLD, CLSTR (Stumble on)", "HOPP, DEEP, SQEZ, FOLD, and TRIP and CLSTR @ (Stumble on)")),
    ("| Synth browser: pick a type", "| Synth browser: pick a type", ("**303 V2**,", "**303 V2** @,")),
]


def one(lines, words, where):
    at = [i for i, l in enumerate(lines) if words in l]
    if len(at) != 1:
        sys.exit(f"merge_beta: {words!r} is in {len(at)} lines of the {where} README, expected 1")
    return at[0]


def put_tag(line):
    """The tag at the front of what the line says, whatever kind of line it is"""
    line = re.sub(r"\]\((?!https?:|#|mailto:)", "](" + FILES, line)  # the beta's own files are on its branch
    if line.startswith("|"):
        return "| " + TAG + " " + line[1:].lstrip()
    m = re.match(r"(#{2,6} |\s*(?:[-*]|\d+\.) )(.*)", line)
    if m and line.startswith("#"):
        return f"{line} {TAG}"
    return m.group(1) + TAG + " " + m.group(2) if m else TAG + " " + line


def plain(line):
    s = line.strip()
    return not s or s == "---" or s.startswith("<a id=") or bool(re.fullmatch(r"\|[\s:|-]+\|", s)) or s.startswith("[Back to top]")


def sections(lines):
    out, cur = [], ["", []]
    for l in lines:
        if l.startswith("## "):
            out.append(cur); cur = [re.sub(r"^## (\d+\. )?", "", l), []]
        cur[1].append(l)
    return out + [cur]


def merge_section(a, b, left):
    out, under = [], False
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out += b[j1:j2]; under = False
            continue
        if any(l.strip() for l in a[i1:i2]):
            left.append(("official", [l for l in a[i1:i2] if l.strip()], "beta", [l for l in b[j1:j2] if l.strip()]))
        new = b[j1:j2]
        under = False
        for k, l in enumerate(new):
            if l.startswith("#"):
                out.append(put_tag(l)); under = True
            elif under or plain(l):
                out.append(l)
            elif l.startswith("|") and k + 1 < len(new) and re.fullmatch(r"\|[\s:|-]+\|", new[k + 1].strip()):
                out.append(l)  # a new table's header row
            else:
                out.append(put_tag(l))
    return out


def merge(official, beta):
    a, b = official.split("\n"), beta.split("\n")
    bin_a, bin_b = (re.search(r"deluge-bribes-[\w.-]+\.bin", t).group(0) for t in (official, beta))
    for there, here, *what in LINES:
        i = one(a, there, "official") if there else None
        j = one(b, here, "beta")
        if what[0] is OFFICIAL:
            line = a[i]
        elif what[0] is BETA:
            line = b[j]
        elif isinstance(what[0], str):
            line = what[0].format(official=a[i] if there else "", beta=b[j], bin=bin_b, official_bin=bin_a)
        else:
            line = b[j]
            for old, new in what:
                if line.count(old) != 1:
                    sys.exit(f"merge_beta: {old!r} isn't once in the beta's line {here!r}")
                line = line.replace(old, new)
        line = line.replace(" @", " " + TAG).replace("@ ", TAG + " ") if not (what[0] is OFFICIAL or what[0] is BETA) else line
        b[j] = line
        if i is not None:
            a[i] = line
        else:  # a line both should have: put it after the same neighbour
            before = next(l for l in reversed(b[:j]) if l.strip())
            a.insert(a.index(before) + 1, line)
    # a line that only moved goes where the beta has it
    order = one(a, "| **SQEZ** | The", "official"); row = a.pop(order); a.insert(next(i for i, l in enumerate(a) if l.startswith("| **HOPP** |")), row)
    A, left, out = dict(sections(a)), [], []
    for name, lines in sections(b):
        if name not in A:
            out += [put_tag(lines[0])] + lines[1:]
        elif name in AS_BETA:
            out += lines
        else:
            out += merge_section(A[name], lines, left)
    gone = [n for n in A if n not in dict(sections(b))]
    if left or gone:
        for o, x, w, y in left:
            print("CHANGED\n  official:", *x, "\n  beta:", *y, sep="\n  ")
        sys.exit(f"merge_beta: {len(left)} changed lines need wording in LINES; sections only in the official: {gone}")
    return "\n".join(out)
