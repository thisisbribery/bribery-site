"""Copy Bribeluge Glass from the site to its standalone repo (thisisbribery/bribes-companion).

    python3 scripts/glass_to_repo.py [path/to/bribes-companion]

The site copy (bribeluge/glass/launch/) is the source of truth. The repo copy is the same page made to run on its own,
outside the site: no site shell (/assets/site.css + site.js, the New page style and its New / Classic switch), local
icons and coin, and links that point back at thisisbribery.com. This script makes those changes and nothing else, so
a rerun with nothing new gives no diff. Every rewrite must match: if the site page changed shape, it stops and says
which one, rather than writing a half-converted page.

It writes the repo's index.html, sets its sw.js cache name to the site's (its own file list stays: it has no /assets/),
and prints the version. Commit and push the repo after, as thisisbribery.
"""
import os, pathlib, re, sys

SITE = pathlib.Path(__file__).resolve().parents[1]
APP = SITE / "bribeluge" / "glass" / "launch"
REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/dev/bribes-companion"))
ORIGIN = "https://www.thisisbribery.com"
FIRMWARE = "https://github.com/thisisbribery/deluge-bribes-v1"

s = (APP / "index.html").read_text(encoding="utf-8")


def sub(what, pattern, repl, count=1, flags=0):
    """Replace a pattern that must be there exactly `count` times (0 = at least once)."""
    global s
    n = len(re.findall(pattern, s, flags))
    if (count and n != count) or n == 0:
        sys.exit(f"glass_to_repo: '{what}' matched {n} times, expected {count or 'some'}: the site page changed shape")
    s = re.sub(pattern, repl, s, flags=flags)


# Head: the app's own colour and icons instead of the site's
sub("theme colour", r'<meta name="theme-color" content="#000000">', '<meta name="theme-color" content="#121417">')
sub("site icons",
    r'<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32\.png">\n'
    r'<link rel="icon" type="image/png" sizes="64x64" href="/assets/favicon-64\.png">\n'
    r'<link rel="apple-touch-icon" href="/assets/apple-touch-icon\.png">',
    '<link rel="icon" href="icon-192.png">\n<link rel="apple-touch-icon" href="icon-192.png">')
# Styles: the classic sheet only; the New sheet, the site shell and the both-modes rules go
sub("classic style tag", r'<style data-bx="classic">', "<style>")
sub("New style, site shell and both-modes rules",
    r'\n<style data-bx="new">.*?</style>\n<link rel="stylesheet" href="/assets/site\.css">\n'
    r'<script src="/assets/site\.js"></script>\n<style>\n/\* Both modes:.*?</style>\n',
    "\n", flags=re.S)
# The page's own body class (waiting, v54+) stays; only the site's data attributes go
sub("body attributes", r'<body data-bx-page="companion" data-bx-no-top( class="[^"]*")?>', r"<body\1>")
# The coin is in the repo's own assets/
sub("coin images", r'src="/assets/coin-(front|back)\.png"', r'src="assets/coin-\1.png"', count=2)
# Top bar: the Help link (a site page) becomes the firmware link
sub("help link",
    r'<div class="cx-fwlinks"><a class="fwlink" href="/bribeluge/glass/"[^>]*>Help</a></div>',
    f'<a class="fwlink" href="{FIRMWARE}" target="_blank" rel="noopener">Get Bribeluge firmware</a>')
sub("get the firmware link", r'<a href="/bribeluge/" target="_blank" rel="noopener">Get the firmware</a>',
    f'<a href="{FIRMWARE}" target="_blank" rel="noopener">Get the firmware</a>')
# Footer: out of the New / Classic chrome
sub("footer chrome",
    r'  <div class="cx-chrome">\n    <div class="bx-mode cx-modein"[^\n]*</div>\n  (<footer>.*?</footer>)\n  </div>\n',
    r"  \1\n", flags=re.S)
sub("New / Classic switch script",
    r'<script>\n// New / Classic switch in the app footer.*?</script>\n', "", flags=re.S)
# Everything else that points into the site, absolute (\" for links inside JS strings)
sub("site links", r'(href=\\?"|")/(assets|bribeluge)/', r"\1" + ORIGIN + r"/\2/", count=0)

left = [p for p in ("data-bx", "cx-", "/assets/site", "BRIBERY.", 'href="/', '"/assets/', '"/bribeluge/')
        if p in s]
if left:
    sys.exit(f"glass_to_repo: site-only pieces still in the page: {left}")
version = re.search(r"Bribeluge Glass (v\d+)", s).group(1)
(REPO / "index.html").write_text(s, encoding="utf-8")

# sw.js: the site's cache name, so installed copies of the repo page refresh too
cache = re.search(r'var CACHE = "([^"]+)";', (APP / "sw.js").read_text()).group(1)
sw = (REPO / "sw.js").read_text()
sw2, n = re.subn(r'var CACHE = "[^"]+";', f'var CACHE = "{cache}";', sw)
if n != 1:
    sys.exit("glass_to_repo: no CACHE line in the repo's sw.js")
(REPO / "sw.js").write_text(sw2)
print(f"Glass {version} -> {REPO} (index.html, sw.js cache {cache})")
