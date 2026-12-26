#!/usr/bin/env python3
"""Rebuild the Tool4That hub from tools.json: index.html, all/, one page per category and per series, 404.html, robots.txt, sitemap.xml.

Usage:  python3 build_hub.py
Each tool's size and SHA-256 are computed from its file; "updated" changes only when the file changes.
give.json (optional, read only) lists the causes for /give/: with at least one active or planned cause the page is written, every
hub footer links to it, and the home page shows it as a card, a header button, or both ("splash"). Without one, the
page is removed and no page links to it. tools.json's optional "source" (and a series' own "source") shows a GitHub
mark at the top right of the hub pages' header.
An extra that is a second .html download (e.g. an offline edition) gets its own size, SHA-256, and date the same way.
A series (tools.json "series") groups tools inside a category and gets its own page at /<series-slug>/.
A category with a "nav_label" (Cybersecurity, Languages) gets the site bar, compact cards, and the system colors on its
own page and its series pages (HUB_SYS): each card takes the tint, band, and name chip of its tool's "system" ("none" for
a Languages tool: plain green page, plain card). Its own page shows one tab per section (TABS) when it has sections. Those pages alone run script of their own: the bar's menus and the tabs, each pinned by its SHA-256 in
the page's policy. Every other page stays plain and script-free, apart from the privacy card below.
A category with a "parent" (a trade under Skilled trades) is listed on its parent's page, one card each (child_card),
in place of a tile of its own on the home page; it gets its own page, site bar, and tabs once it has a tool.
site.json (optional, read only, shared with prepare_tool.py) holds site-wide text: "privacy_notice", the one-time
privacy card at the end of every page (prep.privacy_block, the same markup and script as on the tool pages; its script
is pinned in every hub page's policy while the card is on, and with "on": false every page keeps its bytes from before
the card), and "acknowledgements", a quiet note under a series (by series slug: its page, and under it on its category
page and /all/), whose link_words link to a cause on /give/.
Standard library only.
"""
import datetime, hashlib, html, importlib.util, json, re, sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl

ROOT = Path(__file__).resolve().parent
CFG_PATH = ROOT / "tools.json"
cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
# The site bar (a category with a "nav_label": Cybersecurity's "Cyber", and "Languages") comes from prepare_tool.py's nav_block,
# the one place that builds it for tool pages and hub pages alike; hub pages get it without its script. Loaded by
# path, so this runs the same with python -I.
_spec = importlib.util.spec_from_file_location("prepare_tool", ROOT / "prepare_tool.py")
prep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prep)
def hub_nav(cat, here, current):
    """The site bar of a hub page. A parent category goes without one until it or a child has a tool: until then the
    bar would hold one link, to the very page it sits on."""
    if not prep.nav_category(cfg, cat) or (kids_of(cat) and not family_tools(cat)): return ""
    return prep.nav_block(cfg, cat, here, current)
def csp_for(*scripts):
    """The hub policy, with script-src pinning each script's text (CSP alone when there are none). While site.json's
    privacy card is on, every hub page carries its script (prep.PN_SCRIPT), so every policy pins it too."""
    scripts += (prep.PN_SCRIPT,) if prep.PN_ON else ()
    return CSP if not scripts else CSP.replace("default-src 'none'; ", "default-src 'none'; script-src " + " ".join(prep.sha256_csp(x) for x in scripts) + "; ", 1)
SITE = cfg["site"].rstrip("/")
TODAY = datetime.date.today().isoformat()
e = html.escape

ICONS = {
    "check": '<path d="M9 16.5l4.6 4.6L23 11.4" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>',
    "wrench": '<path d="M20.5 7.5a5 5 0 0 0-6.3 6.3l-6.4 6.4a1.8 1.8 0 0 0 2.5 2.5l6.4-6.4a5 5 0 0 0 6.3-6.3l-3 3-2.6-.9-.9-2.6z" fill="#fff"/>',
    "terminal": '<path d="M8.5 10.5l5.5 5.5-5.5 5.5" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><path d="M16.5 22h7.5" stroke="#fff" stroke-width="3" stroke-linecap="round"/>',
    "search": '<circle cx="14" cy="14" r="6.5" fill="none" stroke="#fff" stroke-width="3"/><path d="M19 19l5.5 5.5" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>',
    "dollar": '<text x="16" y="23" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-weight="700" font-size="20" fill="#fff">$</text>',
    "chart": '<rect x="7" y="17" width="4.5" height="8" fill="#fff"/><rect x="13.8" y="11" width="4.5" height="14" fill="#fff"/><rect x="20.5" y="7" width="4.5" height="18" fill="#fff"/>',
    "subnet": '<text x="16" y="20.5" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-weight="700" font-size="12" fill="#fff">/24</text>',
    "lock": '<path d="M11.2 15v-3.4a4.8 4.8 0 0 1 9.6 0V15" fill="none" stroke="#fff" stroke-width="2.8"/><rect x="8.5" y="14.5" width="15" height="11" rx="2" fill="#fff"/><circle cx="16" cy="19.4" r="1.8" fill="#0A7552"/><rect x="15.2" y="19.8" width="1.6" height="3.4" fill="#0A7552"/>',
    "path": '<path d="M6 25h5.5v-6h5.5v-6H23V7" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
    "screen": '<rect x="6.5" y="8" width="19" height="13" rx="1.6" fill="none" stroke="#fff" stroke-width="2.6"/><path d="M12.5 25h7M16 21v4" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>',
    "map": '<path d="M6.5 9.5l6.3-2.5 6.4 2.5 6.3-2.5v15.5l-6.3 2.5-6.4-2.5-6.3 2.5z" fill="none" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/><path d="M12.8 7v15.5M19.2 9.5V25" stroke="#fff" stroke-width="2.4"/>',
    "sparkle": '<path d="M14.5 5.5c.9 5.6 3.4 8.1 9 9-5.6.9-8.1 3.4-9 9-.9-5.6-3.4-8.1-9-9 5.6-.9 8.1-3.4 9-9z" fill="#fff"/><path d="M24.5 20.5c.35 2.2 1.3 3.15 3.5 3.5-2.2.35-3.15 1.3-3.5 3.5-.35-2.2-1.3-3.15-3.5-3.5 2.2-.35 3.15-1.3 3.5-3.5z" fill="#fff"/>',
    "speech": '<path d="M14.5 5.5h11a1.6 1.6 0 0 1 1.6 1.6v7.3a1.6 1.6 0 0 1-1.6 1.6H25v3.2l-3.6-3.2h-6.9a1.6 1.6 0 0 1-1.6-1.6V7.1a1.6 1.6 0 0 1 1.6-1.6z" fill="none" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/><path d="M6.5 11.5h11.2a1.6 1.6 0 0 1 1.6 1.6v7.6a1.6 1.6 0 0 1-1.6 1.6h-6.4l-3.8 3.4v-3.4h-1a1.6 1.6 0 0 1-1.6-1.6v-7.6a1.6 1.6 0 0 1 1.6-1.6z" fill="#fff" stroke="#0A7552" stroke-width="1.6" stroke-linejoin="round"/><text x="12.1" y="20.4" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-weight="700" font-size="9" fill="#0A7552">A</text>',
    "car": '<path d="M7 21H5.2v-4.6l3-1 2.7-4.7a2 2 0 0 1 1.7-1h5.9a2 2 0 0 1 1.6.8l3.7 4.9 2.6.8a1.6 1.6 0 0 1 1.1 1.5V21h-1.8M13.5 21h5" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="10.2" cy="21.2" r="2.6" fill="none" stroke="#fff" stroke-width="2.4"/><circle cx="21.8" cy="21.2" r="2.6" fill="none" stroke="#fff" stroke-width="2.4"/>',
    "bolt": '<path d="M18 5.5L8.5 18H15l-1.5 8.5L23.5 14H17z" fill="none" stroke="#fff" stroke-width="2.6" stroke-linejoin="round"/>',
    "thermometer": '<path d="M16.4 17.6V8.8a2.9 2.9 0 0 0-5.8 0v8.8a5 5 0 1 0 5.8 0z" fill="none" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/><circle cx="13.5" cy="21.6" r="2" fill="#fff"/><path d="M13.5 21V13M20.5 9h4M20.5 13.5h2.6M20.5 18h4" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>',
    "vinyl": '<circle cx="16" cy="16" r="10" fill="none" stroke="#fff" stroke-width="2.6"/><circle cx="16" cy="16" r="3.2" fill="#fff"/><path d="M16 9.6a6.4 6.4 0 0 1 6.4 6.4" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>',
}
def mark(icon="four", size=32):
    glyph = ICONS.get(icon) or '<text x="16" y="23.5" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-weight="700" font-size="21" fill="#fff">4</text>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="{size}" height="{size}" aria-hidden="true"><rect width="32" height="32" rx="7" fill="#0A7552"/>{glyph}</svg>'
FAVICON = "data:image/svg+xml," + mark().replace('"', "'").replace("#", "%23").replace("<", "%3C").replace(">", "%3E")

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'"
VH = "position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);white-space:nowrap;border:0"
STYLE = """
:root { --paper:#EEF2EF; --sheet:#FAFBF9; --ink:#13223A; --ink-2:#3D5068; --muted:#5E6F7F; --rule:#C6D1CC; --go:#0A7552; --go-2:#3CC48F; --go-soft:#D6EEE3; --focus:#1D5FD1;
  --font: "Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Ubuntu,"Noto Sans",Arial,sans-serif; }
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 16px/1.5 var(--font); }
a { color: var(--focus); }
footer a { color: inherit; }
.wrap { max-width: 1040px; margin: 0 auto; padding-left: 20px; padding-right: 20px; }
.hero { background: var(--ink); color: #fff; padding: 44px 0 52px; }
.logo { display: flex; align-items: center; gap: 12px; margin: 0 0 26px; font-size: 26px; font-weight: 800; letter-spacing: -0.01em; }
.logo b { color: var(--go-2); }
.hero h1 { margin: 0; font-size: clamp(30px, 5vw, 46px); line-height: 1.1; letter-spacing: -0.02em; max-width: 20ch; }
.lede { margin: 16px 0 0; font-size: 18px; color: #D6DEE8; max-width: 60ch; }
.points { display: flex; flex-wrap: wrap; gap: 10px; margin: 22px 0 0; padding: 0; list-style: none; }
.points li { border: 1.5px solid #3D5068; border-radius: 999px; padding: 5px 14px; font-size: 14px; color: #E6ECF3; }
.points li::before { content: "\\2713  "; color: var(--go-2); font-weight: 700; }
main { padding: 34px 0 20px; }
h2 { font-size: 22px; margin: 0 0 14px; }
.tiles { list-style: none; margin: 0 0 10px; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; }
.tile a { display: flex; gap: 16px; align-items: center; padding: 22px; background: var(--sheet); border: 1px solid var(--rule); border-radius: 10px; text-decoration: none; color: var(--ink); min-height: 100%; }
.tile a:hover { border-color: var(--go); box-shadow: 0 6px 24px rgba(0,0,0,.08); }
.tile svg { flex: none; }
.tile-body { display: grid; gap: 4px; }
.tile-t { font-size: 20px; font-weight: 800; line-height: 1.15; }
.tile-s { color: var(--ink-2); font-size: 15px; }
.tile-n { color: var(--go); font-weight: 700; font-size: 14px; margin-top: 4px; }
.all-link { margin: 4px 0 30px; font-size: 14px; color: var(--ink-2); }
.hero.small { padding: 26px 0 30px; }
.hero.small h1 { font-size: clamp(26px, 4vw, 36px); }
.crumb { margin: 0 0 14px; font-size: 14px; }
.crumb a { display: inline-flex; align-items: center; min-height: 44px; color: #B9C6D6; text-decoration: none; }
.crumb a:hover { color: #fff; text-decoration: underline; }
.logo a { color: inherit; text-decoration: none; display: inline-flex; align-items: center; gap: 12px; min-height: 44px; }
.cat { font-size: 17px; margin: 26px 0 4px; color: var(--ink-2); }
h2 + .cat { margin-top: 6px; }
.cat-note { margin: 0 0 12px; font-size: 14px; color: var(--muted); max-width: 75ch; }
.section-h { font-size: 25px; font-weight: 800; letter-spacing: -0.015em; margin: 40px 0 2px; padding-bottom: 9px; border-bottom: 2px solid var(--go); }
main section > .section-h:first-of-type { margin-top: 4px; }
.section-intro { margin: 10px 0 16px; font-size: 15.5px; color: var(--ink-2); max-width: 72ch; }
.tools { list-style: none; margin: 0 0 34px; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); gap: 16px; }
.tool { background: var(--sheet); border: 1px solid var(--rule); border-radius: 8px; padding: 20px; display: flex; flex-direction: column; gap: 12px; }
.tool-head { display: flex; gap: 12px; align-items: center; }
.tool-head svg { flex: none; }
.tool .tool-name { margin: 0; font-size: 19px; line-height: 1.2; }
.tool .tool-name a { color: var(--ink); text-decoration: none; }
.tool .tool-name a:hover { text-decoration: underline; }
.series-h { font-size: 20px; margin: 30px 0 4px; }
section > .series-h:first-child { margin-top: 0; }
.series-h a { color: var(--ink); }
.count { margin-left: 10px; font-size: 14px; font-weight: 600; color: var(--muted); }
.tagline { margin: 2px 0 0; color: var(--go); font-weight: 700; font-size: 14.5px; }
.tool p.desc { margin: 0; color: var(--ink-2); font-size: 15px; }
.badges { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; }
.badges li { background: var(--go-soft); color: var(--go); border-radius: 4px; padding: 2px 8px; font-size: 12.5px; font-weight: 700; }
.actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: auto; }
.btn { display: inline-block; border: 1.5px solid var(--ink); border-radius: 5px; padding: 10px 16px; min-height: 44px; font-weight: 700; font-size: 15px; text-decoration: none; color: var(--ink); background: #fff; }
.btn.primary { background: var(--ink); color: #fff; }
.btn:hover { filter: brightness(1.08); }
.meta { margin: 0; font-size: 12.5px; color: var(--muted); }
.dlmenu[open] { flex-basis: 100%; }
.dlmenu > summary { cursor: pointer; list-style: none; }
.dlmenu > summary::-webkit-details-marker { display: none; }
.dlmenu > summary::after { content: " ▾"; }
.dlmenu[open] > summary::after { content: " ▴"; }
.dlmenu ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 8px; }
.dlmenu li { display: grid; gap: 2px; }
.dlmenu li a { display: inline-flex; align-items: center; min-height: 44px; font-weight: 700; color: var(--ink); }
.dlmenu .dlm { font-size: 12.5px; color: var(--muted); }
.dlmenu .dlm code { display: block; font: 11.5px/1.4 ui-monospace, "SF Mono", Consolas, "DejaVu Sans Mono", monospace; overflow-wrap: anywhere; color: var(--ink-2); }
.meta code { display: block; margin-top: 3px; font: 11.5px/1.4 ui-monospace, "SF Mono", Consolas, "DejaVu Sans Mono", monospace; overflow-wrap: anywhere; color: var(--ink-2); }
.soon { border-style: dashed; justify-content: center; align-items: center; text-align: center; color: var(--muted); min-height: 140px; }
.how ul { margin: 0 0 28px; padding-left: 20px; max-width: 75ch; }
.how li { margin: 8px 0; }
.how code { font: 13.5px ui-monospace, Consolas, "DejaVu Sans Mono", monospace; background: var(--sheet); border: 1px solid var(--rule); border-radius: 3px; padding: 1px 5px; }
footer { border-top: 1px solid var(--rule); padding: 18px 0 30px; font-size: 13px; color: var(--muted); }
.vh { """ + VH + """; }
.foot-links ul { display: flex; flex-wrap: wrap; gap: 0 20px; margin: 4px 0 0; padding: 0; list-style: none; }
.foot-links a { display: inline-flex; align-items: center; min-height: 44px; color: var(--ink-2); font-weight: 600; font-size: 14px; }
.foot-links a[aria-current] { text-decoration: none; }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
@media (prefers-color-scheme: dark) {
  :root { --paper:#0F1826; --sheet:#152234; --ink:#E6ECF3; --ink-2:#B9C6D6; --muted:#93A3B5; --rule:#2A3B52; --go-soft:#123A2C; --focus:#7FB0FF; }
  .hero { background: #0B1320; }
  .btn { background: var(--sheet); color: var(--ink); border-color: var(--ink-2); }
  .btn.primary { background: var(--go); border-color: var(--go); color: #fff; }
  .badges li, .tagline, .tile-n { color: var(--go-2); }
}
"""

# System colors, on the hub pages of a category with the site bar alone (Cyber, Languages, and their series pages): the
# block prepare_tool.py writes into the tool pages (its palette lives there, in SYS_PALETTE), for a page of no system,
# then the hub's own rules. The page takes the plain green tint in the light theme and keeps its dark surface; a card
# with data-t4t-sys takes its system's tint and 4px band (light) or 2px outline, glow, and band (dark), and opens its
# badge list with a chip that names the system. A card of every system shows the three-stripe band and keeps its
# neutral edge; a card of no system stays plain. Light muted text darkens so it holds 4.5:1 on the tints. Links and
# buttons keep the site's blue. head() appends this after STYLE, so every other page keeps its bytes. The second part
# is the minimal layout of those pages: the bar's row in the page column, a short header with the tabs in it, compact
# cards with a Details, system columns, and About these tools at the foot.
HUB_SYS = prep.sys_css("none") + """
body { background: var(--t4t-page, var(--paper)); }
@media (prefers-color-scheme: light) { :root { --muted:#546575; } }
.tool[data-t4t-sys] { border-color: var(--t4t-sys-edge, var(--rule)); border-width: var(--t4t-sys-ow, 1px); box-shadow: var(--t4t-sys-glow, none);
  background-image: var(--t4t-band, linear-gradient(transparent, transparent)), linear-gradient(var(--t4t-sys-tint, transparent), var(--t4t-sys-tint, transparent));
  background-size: 100% 4px, 100% 100%; background-repeat: no-repeat; }
.badges li.sys { background: var(--t4t-sys-tint, transparent); color: var(--t4t-sys, var(--ink-2)); border-radius: 999px; font-size: 12.5px; }
.syskey { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; margin: 0 0 14px; font-size: 14px; color: var(--ink-2); }
""" + """
/* the site bar's row lines up with the page's column, so bar and header read as one navy block */
body #t4t-nav .t4t-nav-in { max-width: 1040px; margin: 0 auto; padding-left: 20px; padding-right: 20px; }
.vh { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; border: 0; }
.hero.small { padding: 16px 0 22px; }
.hero-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 16px; margin: 0 0 14px; }
.hero-top .logo { margin: 0; font-size: 20px; }
.hero-top .logo a { gap: 10px; }
.hero-top .crumb { margin: 0; }
/* every hub control a thumb can hit: 44 px tall (the owner's target; WCAG 2.2 asks 24 px in 2.5.8 Target Size (Minimum)) */
.hero-top .logo a { min-height: 44px; }
.hero-top .crumb a { display: inline-flex; align-items: center; min-height: 44px; }
.hero .crumb a:focus-visible, .hero .logo a:focus-visible { outline: 3px solid #8CC4F2; outline-offset: 2px; }
.hero .lede { margin-top: 6px; font-size: 17px; }
/* the tabs: large buttons in the header, an icon over each label; the chosen one is filled white */
.tabs ul { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 132px); gap: 10px; margin: 18px 0 0; padding: 0; list-style: none; }
.tabs a { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px; min-height: 64px; padding: 9px 4px 8px; border: 1.5px solid #5A7090; border-radius: 10px;
  background: #1C2D48; color: #FFFFFF; font-weight: 700; font-size: 15px; line-height: 1.15; text-align: center; text-decoration: none; }
.tabs a svg { flex: none; }
.tabs a:hover { background: #26395A; border-color: #8FA3BF; }
.tabs a:hover span { text-decoration: underline; }
.tabs a:focus-visible { outline: 3px solid #8CC4F2; outline-offset: 2px; }
.tabs a[aria-current] { background: #FFFFFF; border-color: #FFFFFF; color: #13223A; box-shadow: inset 0 -4px 0 #0A7552; }
.tabs a[aria-current]:hover span { text-decoration: none; }
/* forced colors drop the fill and the shadow, so the open tab takes a thick line in the system's own highlight color */
@media (forced-colors: active) { .tabs a[aria-current] { border-bottom: 5px solid Highlight; } }
.tabp { scroll-margin-top: 12px; }
/* with the tabs on, a tab's own link opens the page at its top, header and tabs in view */
html.tabs-on .tabp { scroll-margin-top: 100vh; }
html:not(.tabs-on) .tabp + .tabp { margin-top: 40px; }
html.tabs-on .tabp > .section-h { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; border: 0; }
main { padding-top: 22px; }
.section-intro { margin: 0 0 16px; font-size: 16px; }
/* the first tab's line for a newcomer, and a tab's links to its series when it holds two or more */
.start { margin: -8px 0 12px; font-size: 16px; }
.start a { display: inline-block; padding: 10px 0; font-weight: 700; }
.start.back { margin-bottom: 0; }
.start.back a { display: block; }
.start.back + .start { margin-top: 0; }
.jump ul { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 4px; padding: 0; list-style: none; }
.jump .btn { padding: 10px 14px; }
.jump .count { margin-left: 8px; }
.series-h { margin: 26px 0 2px; }
.series-h a, .tool .tool-name a { position: relative; }
/* a name is one line of text: its tap area reaches 10 px above and below it, with the layout as it was */
.series-h a::after, .tool .tool-name a::after { content: ""; position: absolute; left: 0; right: 0; top: -10px; bottom: -10px; }
.series-line { margin: 0 0 4px; color: var(--ink-2); font-size: 15px; }
/* compact cards: icon, name (the one link that opens the tool), tagline; Details holds the rest */
.tools { grid-template-columns: repeat(auto-fill, minmax(min(100%, 290px), 1fr)); gap: 14px; margin-bottom: 26px; }
.tool { padding: 16px 16px 6px; gap: 6px; }
.tool-head { align-items: flex-start; }
.tool .tool-name { font-size: 18px; }
.tool .actions { gap: 8px; margin-top: auto; padding-top: 4px; }
.tool .btn { padding: 10px 13px; font-size: 14.5px; }
.tool .dlmenu li a { display: inline-block; padding: 10px 0; }
html.cards-on li.tool { cursor: pointer; }
html.cards-on li.tool .more-body, html.cards-on li.tool .dlmenu ul { cursor: auto; }
/* system columns: Cisco, Unix-like, Windows, left to right; rows line up across the columns (subgrid) */
.syscols { margin: 0 0 26px; }
.syscols .syscol { margin-bottom: 14px; }
@media (min-width: 760px) {
  .syscols { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); column-gap: 14px; row-gap: 14px; }
  .syscols .syscol { display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: subgrid; margin: 0; }
  .syscol[data-col="cisco"] { grid-column: 1; } .syscol[data-col="unix"] { grid-column: 2; } .syscol[data-col="windows"] { grid-column: 3; }
""" + "".join(f"  .rows-{n} .syscol {{ grid-row: 1 / span {n}; }}\n" for n in range(1, 9)) + """}
.tool .tagline { color: var(--ink-2); font-weight: 400; font-size: 14.5px; line-height: 1.35; margin-top: 3px; }
.tool .first { margin: 6px 0 0; color: var(--ink-2); font-size: 14px; line-height: 1.75; }
details.more > summary, details.about > summary { display: flex; align-items: center; min-height: 44px; cursor: pointer; list-style: none; font-weight: 700; color: var(--focus); width: max-content; }
details.more > summary { font-size: 14.5px; }
details.more > summary::-webkit-details-marker, details.about > summary::-webkit-details-marker { display: none; }
details.more > summary::after, details.about > summary::after { content: "\\00a0\\25B8"; content: "\\00a0\\25B8" / ""; }
details.more[open] > summary::after, details.about[open] > summary::after { content: "\\00a0\\25BE"; content: "\\00a0\\25BE" / ""; }
details.more > summary:hover, details.about > summary:hover { text-decoration: underline; }
.more-body { display: grid; gap: 12px; padding: 2px 0 12px; }
.series-more { margin: 0 0 10px; }
.series-more .cat-note { margin: 0 0 6px; }
.about { margin: 12px 0 28px; padding-top: 4px; border-top: 1px solid var(--rule); }
.about > summary { font-size: 16px; }
.about .cat-note { margin: 4px 0 12px; }
.about.changed { margin-bottom: 0; }
.about.changed + .about { margin-top: 0; }
.chg { margin: 4px 0 4px; padding-left: 20px; font-size: 14px; color: var(--muted); max-width: 75ch; }
.chg li { margin: 6px 0; overflow-wrap: anywhere; }
.all-chg { display: inline-flex; align-items: center; min-height: 44px; }
@media (prefers-color-scheme: dark) { .tabs a { background: #16243A; border-color: #4A5F7E; } .tabs a:hover { background: #1F3150; } }
@media (max-width: 600px) {
  .tabs ul { grid-auto-columns: minmax(0, 1fr); gap: 5px; margin-top: 14px; }
  .tabs a { min-height: 60px; padding: 8px 2px 7px; font-size: 13px; border-radius: 8px; }
  .hero h1 { font-size: 28px; }
  .hero .lede { font-size: 16px; }
}
@media (max-width: 380px) { .hero .wrap { padding-left: 16px; padding-right: 16px; } .tabs ul { gap: 4px; } .tabs a { font-size: 12.5px; } }
"""
# The category page's tabs (a category with the site bar): one tab per section, each a link to its section
# (cyber/#my-stats). Without script every section shows and the tabs jump to them; TABS shows the section the address
# names (or the one holding the element it names, or the first), marks its tab aria-current, and keeps the address in
# step, so each tab has its own link and the browser's Back button returns to the tab before.
TABS = ("(function(){var d=document,n=d.querySelector('.tabs'),P=d.querySelectorAll('.tabp'),A=n?n.querySelectorAll('a'):[];"
        "if(!n||!P.length)return;"
        "function pick(){var h='',e,p,i;try{h=decodeURIComponent(location.hash.slice(1));}catch(x){}"
        "e=h&&d.getElementById(h);p=e&&e.closest?e.closest('.tabp'):null;p=p||P[0];"
        "for(i=0;i<P.length;i++)P[i].hidden=P[i]!==p;"
        "for(i=0;i<A.length;i++){if(A[i].getAttribute('href')==='#'+p.id)A[i].setAttribute('aria-current','true');else A[i].removeAttribute('aria-current');}}"
        "d.documentElement.classList.add('tabs-on');"
        "n.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^=\"#\"]');if(!a)return;e.preventDefault();"
        "if(location.hash!==a.getAttribute('href'))history.pushState(null,'',a.getAttribute('href'));pick();});"
        "window.addEventListener('hashchange',pick);window.addEventListener('popstate',pick);pick();})();")
# CARDS (the hub pages with the site bar): a click on a card anywhere outside its links, buttons, summaries, and open
# Details opens or closes its Details. A click that ends a text selection, or the second click of a double click,
# changes nothing. The Details summary stays the keyboard's control, and without script the Details works alone.
CARDS = ("(function(){var d=document;d.documentElement.classList.add('cards-on');"
         "d.addEventListener('click',function(e){var t=e.target,c,m,s;if(e.defaultPrevented||e.button||e.detail>1||!t.closest)return;"
         "c=t.closest('li.tool');if(!c||t.closest('a,button,summary,input,select,textarea,label,details.dlmenu,.more-body'))return;"
         "s=window.getSelection&&window.getSelection();if(s&&!s.isCollapsed&&String(s).trim())return;"
         "m=c.querySelector('details.more');if(m)m.open=!m.open;});})();")
# System columns: a group whose cards each cover one system lays them out by system, left to right in this order.
SYS_COLS = ("cisco", "unix", "windows")
# The color key names each system's color in a word. The word is worked out from SYS_PALETTE (the hue of the light line
# color and of the dark outline color), so a retuned palette changes the sentence with it, and a pair of values that
# HUE_WORDS gives no single word stops the build.
HUE_WORDS = ((15, "red"), (45, "orange"), (70, "yellow"), (165, "green"), (200, "teal"), (250, "blue"), (290, "purple"), (335, "pink"), (360, "red"))
def color_word(hexes):
    """The one color word for these palette values (a system's light line color and its dark outline color), or None
    when one of them is too gray to name or the two fall under different words."""
    words = set()
    for h in hexes:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        hi, lo = max(r, g, b), min(r, g, b)
        if hi - lo < 0.2:
            return None
        hue = 60 * (((g - b) / (hi - lo)) % 6 if hi == r else (b - r) / (hi - lo) + 2 if hi == g else (r - g) / (hi - lo) + 4)
        words.add(next(w for top, w in HUE_WORDS if hue <= top))
    return words.pop() if len(words) == 1 else None
SYS_WORD = {s: color_word(prep.SYS_PALETTE[k][:2]) for s, k in prep.SYS_SHORT.items()}
def sys_key(label, cat):
    """The one-line color key under a category's note: a chip for each named system, then what the colors mean. The
    color words come from prepare_tool.py's SYS_PALETTE (SYS_WORD above) and the names from its SYS_LABELS. Empty for a
    category whose tools name no system (Languages: every tool "none")."""
    if not any(prep.SYS_LABELS[t["system"]][0] for t in tools_in(cat)): return ""
    name = {s: prep.SYS_LABELS[s][0] for s in prep.SYSTEMS}
    chips = "".join(f'<span class="t4t-chip" data-t4t-sys="{s}">{e(name[s])}</span>' for s in prep.SYSTEMS if name[s])
    return (f'    <p class="syskey">{chips}<span>Each system keeps its color on every {e(label)} page: {SYS_WORD["windows"]} for {e(name["windows"])}, '
            f'{SYS_WORD["unix"]} for {e(name["unix"])} systems (Linux and FreeBSD), and {SYS_WORD["cisco"]} for {e(name["cisco"])}. '
            'A three-color band marks pages that cover every system.</span></p>\n')

# ---- Give back (give.json) and the source link (tools.json "source")
# give.json is the owner's list of causes. The build only reads it (tools.json is rewritten on every build with its
# non-ASCII text escaped; this file keeps names exactly as typed). Tool4That never handles money: each cause is one
# outbound link, and the page says so. With no active or planned cause there is no page and no link to it anywhere.
GIVE_PATH = ROOT / "give.json"
GIVE_KINDS = ("nonprofit", "personal-gift")
GIVE_STATUSES = ("active", "planned", "completed", "retired")   # planned: announced, not open yet (no link)
GIVE_OPEN = ("active", "planned")   # either one puts the page and its links on the site
GIVE_SPLASH = ("card", "header", "both")
GIVE_KEYS = {"slug", "name", "kind", "why", "url", "status", "checked", "note"}
GIVE_TOP = {"title", "intro", "splash", "card", "outro", "causes"}
GIVE_STALE_DAYS = 180   # the build prints a reminder for an active cause last checked longer ago than this (planned causes have no link to check)
GIVE_LEAVE = "These links leave this site. Tool4That receives nothing and never handles your gift."
GIVE_LEAVE_PLANNED = "Nothing to give to yet. When a cause opens, its link will go straight to that cause; Tool4That receives nothing and never handles your gift."
GIVE_GIFT_LABEL = "A personal gift, not a tax-deductible donation"
# query keys that only track a visit; a cause's address may carry none of them
TRACKING_KEYS = re.compile(r"^(utm_\w+|gclid|gbraid|wbraid|dclid|fbclid|msclkid|yclid|twclid|igshid|mc_cid|mc_eid|_hsenc|_hsmi|mkt_tok|li_fat_id|ttclid|_ga|_gl)$", re.I)
SLUG_RE = prep.SLUG_RE
GIVE = json.loads(GIVE_PATH.read_text(encoding="utf-8")) if GIVE_PATH.is_file() else None
def text_ok(x): return isinstance(x, str) and bool(x.strip())
def give_problems(g):
    """What is wrong with give.json, one line each (empty when it is fine or absent)."""
    if g is None: return []
    if not isinstance(g, dict): return ["give.json: must be one JSON object"]
    out = [f'give.json: unknown key "{k}" (keys that start with _ are notes)' for k in g if k not in GIVE_TOP and not k.startswith("_")]
    for k in ("title", "intro"):
        if not text_ok(g.get(k)): out.append(f'give.json: needs a "{k}"')
    if g.get("splash", "card") not in GIVE_SPLASH: out.append('give.json: "splash" must be ' + ", ".join(f'"{s}"' for s in GIVE_SPLASH))
    card = g.get("card", {})
    if not isinstance(card, dict) or any(k not in ("heading", "text", "button") or not text_ok(v) for k, v in card.items()):
        out.append('give.json: "card" holds only "heading", "text", and "button", each a line of text')
    if "outro" in g and not text_ok(g["outro"]): out.append('give.json: "outro" must be text (or leave it out)')
    causes = g.get("causes")
    if not isinstance(causes, list): return out + ['give.json: needs "causes", a list']
    seen = set()
    for i, c in enumerate(causes):
        if not isinstance(c, dict): out.append(f"give.json: cause {i + 1} must be an object"); continue
        w = f'give.json cause "{c.get("slug") or i + 1}"'
        out += [f'{w}: unknown key "{k}"' for k in c if k not in GIVE_KEYS and not k.startswith("_")]
        if not isinstance(c.get("slug"), str) or not SLUG_RE.fullmatch(c["slug"]): out.append(f"{w}: slug must be lower-case letters, digits, and single hyphens")
        elif c["slug"] in seen: out.append(f"{w}: slug used twice")
        else: seen.add(c["slug"])
        for k in ("name", "why"):
            if not text_ok(c.get(k)): out.append(f'{w}: needs a "{k}"')
        if c.get("kind") not in GIVE_KINDS: out.append(f'{w}: kind must be ' + " or ".join(f'"{k}"' for k in GIVE_KINDS))
        if c.get("status") not in GIVE_STATUSES: out.append(f'{w}: status must be ' + ", ".join(f'"{s}"' for s in GIVE_STATUSES))
        if "note" in c and not text_ok(c["note"]): out.append(f'{w}: "note" must be text (or leave it out)')
        # a planned cause needs neither a link nor a checked date (it shows no link); any it has are still checked
        planned = c.get("status") == "planned"
        if not (planned and "checked" not in c):
            try:
                if datetime.date.fromisoformat(c.get("checked", "")) > datetime.date.today(): out.append(f"{w}: checked is in the future")
            except (TypeError, ValueError):
                out.append(f'{w}: checked must be a date, YYYY-MM-DD')
        if planned and "url" not in c:
            continue
        u = urlsplit(c.get("url") or "") if isinstance(c.get("url"), str) else None
        if not u or u.scheme != "https" or not u.hostname or u.username or u.password:
            out.append(f"{w}: url must be a full https:// address")
        else:
            bad = [k for k, _ in parse_qsl(u.query, keep_blank_values=True) if TRACKING_KEYS.match(k)]
            if bad: out.append(f"{w}: url carries tracking parameters ({', '.join(bad)}); remove them")
    return out
GIVE_BAD = give_problems(GIVE)
GIVE_ON = bool(GIVE) and not GIVE_BAD and any(c["status"] in GIVE_OPEN for c in GIVE["causes"])
SPLASH = GIVE.get("splash", "card") if GIVE_ON else None
SOURCE = cfg.get("source")
def source_problems(src, where):
    if src is None: return []
    if not isinstance(src, dict) or set(src) - {"url", "label"}: return [f'{where} "source": an object with "url" and an optional "label"']
    u = urlsplit(src.get("url") or "")
    if u.scheme != "https" or not u.hostname: return [f'{where} "source": url must be a full https:// address']
    if "label" in src and not text_ok(src["label"]): return [f'{where} "source": label must be text']
    return []
ANY_SOURCE = bool(SOURCE) or any(s.get("source") for s in cfg.get("series", []))

HEART_PATH = '<path d="M12 20.6s-7.4-4.5-9.2-9.1C1.5 8.2 3.5 4.6 7.1 4.6c2 0 3.6 1.1 4.9 2.9 1.3-1.8 2.9-2.9 4.9-2.9 3.6 0 5.6 3.6 4.3 6.9-1.8 4.6-9.2 9.1-9.2 9.1z" fill="currentColor"/>'
def heart(size=18, cls="heart"):
    return f'<svg class="{cls}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}" aria-hidden="true" focusable="false">{HEART_PATH}</svg>'
# GitHub's mark (Octicons "mark-github", MIT), the shape GitHub asks sites to use when they link to it
GH_MARK = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="22" height="22" aria-hidden="true" focusable="false"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>')
EXT_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
# Style for the header corner (the GitHub mark, the home page's heart button) and the footer's Give back link. Added
# to every hub page only while one of them shows, so with neither every page keeps its bytes.
CHROME_CSS = ("""
.toprow { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 12px; margin: 0 0 26px; }
.toprow .logo, .hero-top .toprow .logo { margin: 0; }
.corner { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.corner a { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-width: 44px; min-height: 44px; padding: 0; border: 1.5px solid #5A7090; border-radius: 999px;
  color: #FFFFFF; background: transparent; font-weight: 700; font-size: 15px; text-decoration: none; }
.corner a:hover { background: #26395A; border-color: #8FA3BF; }
.corner a:focus-visible { outline: 3px solid #8CC4F2; outline-offset: 2px; }
""" if ANY_SOURCE or GIVE_ON else "") + ("""
.corner .give-pill { padding: 0 16px 0 13px; }
.corner .give-pill .heart { color: #FF8FB3; }
@media (max-width: 440px) { .corner .give-pill { padding: 0; } .give-pill-t { """ + VH + """; } }
.foot-give { margin: 4px 0 0; }
.foot-give a { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--ink-2); font-weight: 600; font-size: 14px; }
.foot-give a[aria-current] { text-decoration: none; }
.heart { color: #B0275C; flex: none; }
@media (prefers-color-scheme: dark) { .heart { color: #FF8FB3; } }
""" if GIVE_ON else "")
# The home page's card (splash "card" or "both"): one full-width card under the category cards.
GIVE_CARD_CSS = """
.givecard { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 18px; margin: 0 0 34px; padding: 20px 22px; background: var(--sheet); border: 1px solid var(--rule); border-radius: 10px; }
.givecard .heart-badge { flex: none; display: grid; place-items: center; width: 48px; height: 48px; border-radius: 12px; background: #FBE3EC; }
.givecard-body { flex: 1 1 280px; min-width: 0; }
.givecard h2 { margin: 0 0 4px; font-size: 19px; }
.givecard p { margin: 0; color: var(--ink-2); font-size: 15px; max-width: 62ch; }
.give-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 44px; }
@media (prefers-color-scheme: dark) { .givecard .heart-badge { background: #3A1626; } }
"""
# The give page.
GIVE_PAGE_CSS = """
.vh { """ + VH + """; }
.leave { display: flex; gap: 10px; align-items: flex-start; margin: 0 0 24px; padding: 14px 16px; background: var(--sheet); border: 1px solid var(--rule); border-left: 4px solid var(--go); border-radius: 8px; font-weight: 600; max-width: 75ch; }
.leave svg { flex: none; margin-top: 3px; }
.causes { list-style: none; margin: 0 0 30px; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 16px; }
.cause { display: flex; flex-direction: column; gap: 10px; padding: 20px; background: var(--sheet); border: 1px solid var(--rule); border-radius: 10px; scroll-margin-top: 12px; }
.cause:target { border-color: var(--go); box-shadow: 0 0 0 2px var(--go); }
.cause-name { margin: 0; font-size: 19px; line-height: 1.25; overflow-wrap: anywhere; }
.kind { align-self: flex-start; margin: 0; padding: 2px 9px; border-radius: 6px; background: var(--go-soft); color: var(--go); font-size: 13px; font-weight: 700; }
.kind.gift { display: inline-flex; gap: 6px; align-items: center; background: #E6EDF7; color: #1E3A66; }
.cause .why, .cause .cnote { margin: 0; color: var(--ink-2); font-size: 15px; overflow-wrap: anywhere; }
.cause .cnote { font-size: 14px; }
.checked { margin: 0; font-size: 13px; color: var(--muted); }
.coming { margin: auto 0 0; align-self: flex-start; display: inline-flex; align-items: center; min-height: 44px; padding: 0 14px; border: 1.5px dashed var(--rule); border-radius: 5px; color: var(--ink-2); font-weight: 700; font-size: 15px; }
.cause .give-btn { margin-top: auto; align-self: flex-start; max-width: 100%; text-align: center; overflow-wrap: anywhere; }
.past { margin: 0 0 18px; padding-top: 4px; border-top: 1px solid var(--rule); max-width: 75ch; }
.past > summary { display: flex; list-style: none; align-items: center; min-height: 44px; cursor: pointer; font-weight: 700; color: var(--focus); width: max-content; max-width: 100%; }
.past > summary::-webkit-details-marker { display: none; }
.past > summary::after { content: "\\00a0\\25B8"; content: "\\00a0\\25B8" / ""; }
.past[open] > summary::after { content: "\\00a0\\25BE"; content: "\\00a0\\25BE" / ""; }
.past > summary:hover { text-decoration: underline; }
.past p, .past li { color: var(--ink-2); font-size: 15px; }
.past ul { margin: 0 0 12px; padding-left: 20px; }
.past li { margin: 6px 0; overflow-wrap: anywhere; }
.outro { margin: 8px 0 24px; color: var(--muted); font-size: 14px; max-width: 75ch; }
@media (prefers-color-scheme: dark) { .kind { color: var(--go-2); } .kind.gift { background: #1F2F47; color: #C9D8EE; } }
"""
def corner(base, home=False, source=None):
    """The header's top-right links: on the home page the heart button (splash "header" or "both"), then the GitHub
    mark when tools.json (or this series) has a "source". Empty when neither shows."""
    src, links = source or SOURCE, []
    if home and SPLASH in ("header", "both"):
        links.append(f'<a class="give-pill" href="{base}give/">{heart(20)}<span class="give-pill-t">Give back</span></a>')
    if src:
        label = src.get("label") or "Source on GitHub"
        links.append(f'<a class="gh" href="{e(src["url"])}" aria-label="{e(label)}" title="{e(label)}" rel="noopener noreferrer">{GH_MARK}</a>')
    return f'<div class="corner">{"".join(links)}</div>' if links else ""
def top(base, home=False, source=None):
    """The logo, with the corner links at the right of its row when there are any (otherwise the logo alone, as before)."""
    c = corner(base, home, source)
    return f'<div class="toprow">{LOGO(base)}{c}</div>' if c else LOGO(base)

def head(title, desc, url, image, extra="", csp=None, chrome=True):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp or csp_for()}">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="{FAVICON}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(cfg['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<style>{STYLE}{CHROME_CSS if chrome else ""}{extra}</style>
</head>
"""

def refresh(t):
    data = (ROOT / t["file"]).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if sha != t.get("sha256"):
        t["sha256"], t["updated"] = sha, TODAY
    t["_kb"] = max(1, round(len(data) / 1024))

def html_extras(t): return [x for x in t.get("extras", []) if x["file"].lower().endswith(".html")]
def size(kb): return f"{kb} KB" if kb < 1024 else f"{kb / 1024:.1f} MB"
# A card with a second .html download lists one meta line per file; SHA&#8209;256 uses a non-breaking hyphen, so the
# label stays on one line next to its fingerprint.

# The tabs' icons (a section's "icon" in tools.json): line drawings in the text color, 24 px, above each tab's label.
TAB_ICONS = {
    "chart": '<path d="M4 20h16"/><path d="M7 16v-4M12 16V7M17 16v-6"/>',
    "book": '<path d="M12 6.5C10 5 7 4.6 4 5v13c3-.4 6 0 8 1.5 2-1.5 5-1.9 8-1.5V5c-3-.4-6 0-8 1.5z"/><path d="M12 6.5v13"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".9" fill="currentColor"/>',
    "screen": '<rect x="3.5" y="4.5" width="17" height="11.5" rx="1.5"/><path d="M8.5 20h7M12 16v4"/>',
    "team": '<circle cx="9" cy="8.5" r="3"/><path d="M3.5 19c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5"/><circle cx="16.5" cy="9.5" r="2.4"/><path d="M15.5 14.2c2.6-.3 4.5 1.3 5 4.3"/>',
}
def tab_icon(name):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{TAB_ICONS.get(name, TAB_ICONS["target"])}</svg>')

def tongue(text, cat): return prep.native_names(cfg, cat, text)   # escaped text, each language's own name marked with its lang
def card_name(t):
    """The name on a compact card: as its series' heading right above it leaves it to say ("Deutsch" under Language Frames)."""
    s = next((s for s in cfg.get("series", []) if s["slug"] == t.get("series")), None)
    return prep.name_in_series(t, s) if s else t["name"]

def compact_card(t, base, lvl):
    """One tool's card on the hub pages of a category with the site bar: the system band and tint (data-t4t-sys), the
    icon, the name (a link to the tool), the tagline, and the action buttons (Open, the downloads, Defense Ladder's
    grade menu, Cyber PUG's photo edition). A native Details (<details><summary>) holds the rest: the description, the
    tags (opened by the system chip), the download note, and the Updated / size / SHA-256 lines. CARDS adds a click
    anywhere else on the card to open or close it; without script the Details works alone."""
    chip = prep.SYS_LABELS[t["system"]][0]
    # each action's spoken name ends with the tool's name ("Open: Baseline"), so a list of links tells the cards apart
    # (WCAG 2.4.4 Link Purpose (In Context)); the visible word leads it, so voice control still finds "Open" (2.5.3)
    nm = f'<span class="vh">: {tongue(t["name"], t["category"])}</span>'
    badges = (f'<li class="sys t4t-chip">{e(chip)}</li>' if chip else "") + "".join(f"<li>{tongue(b, t.get('category'))}</li>" for b in t.get("badges", []) if not chip or b.lower() != chip.lower())
    label = t.get("download_label", "Download .html")
    opens = "".join(f'<a class="btn" href="{base}{e(x["file"])}">{e(x["open_label"])}{nm}</a>' for x in t.get("extras", []) if x.get("open_label"))
    note = f'<p class="desc">{e(t["download_note"])}</p>' if t.get("download_note") else ""
    if t.get("download_menu"):
        items = [(t.get("download_label", "Everything"), t, t["file"], t["download_as"])] + [
            (x["label"], x, x["file"], x.get("download_as") or Path(x["file"]).name) for x in html_extras(t)]
        lis = "".join(f'<li><a href="{base}{e(f)}" download="{e(da)}">{e(lab)}{nm}</a><span class="dlm">{size(x["_kb"])} &middot; Updated {x["updated"]} &middot; SHA&#8209;256<code>{x["sha256"]}</code></span></li>'
                      for lab, x, f, da in items)
        actions = opens + f'<details class="dlmenu"><summary class="btn">{e(t.get("download_menu_label", "Download"))}{nm}</summary><ul>{lis}</ul></details>'
        meta = ""
    else:
        extras = "".join(f'<a class="btn" href="{base}{e(x["file"])}" download="{e(x.get("download_as") or Path(x["file"]).name)}">{e(x["label"])}{nm}</a>' for x in t.get("extras", []))
        actions = opens + f'<a class="btn" href="{base}{e(t["file"])}" download="{e(t["download_as"])}">{e(label)}{nm}</a>' + extras
        if html_extras(t):
            meta = "".join(f'<p class="meta">{e(lab)} &middot; Updated {x["updated"]} &middot; {size(x["_kb"])} &middot; SHA&#8209;256<code>{x["sha256"]}</code></p>'
                           for lab, x in [(label, t)] + [(x["label"], x) for x in html_extras(t)])
        else:
            meta = f'<p class="meta">Updated {t["updated"]} &middot; {t["_kb"]} KB &middot; SHA&#8209;256<code>{t["sha256"]}</code></p>'
    actions = f'<a class="btn primary" href="{base}{e(t["slug"])}/">Open{nm}</a>' + actions
    # "Learn first": the course units to take before this tool, each a link to the unit, named by its own title
    # "Later on": the units its later levels lean on. "Check where to start": the course's readiness checks, each
    # named by its grade, for a learner who knows some already
    first = ""
    unit = lambda u: f'<a href="{base}{LADDER_SLUG}/#{e(u)}">{e(LADDER_UNITS[u])}</a>'
    if t.get("learn_first"):
        first = '<p class="first"><b>Learn first:</b> ' + ", then ".join(unit(u) for u in t["learn_first"]) + ".</p>"
    if t.get("learn_later"):
        first += '<p class="first">Later on: ' + ", then ".join(unit(u) for u in t["learn_later"]) + ".</p>"
    if t.get("start_higher"):
        first += '<p class="first">Know some of this already? Check where to start: ' + oxford(
            [f'<a href="{base}{LADDER_SLUG}/#{e(u)}">{e(u.split("/")[0].capitalize())}<span class="vh">: {e(LADDER_UNITS[u])}</span></a>'
             for u in t["start_higher"]], "or") + ".</p>"
    return (f'      <li class="tool" data-t4t-sys="{e(t["system"])}">\n'
            f'        <div class="tool-head">{mark(t.get("icon", "four"), 40)}<div><h{lvl} class="tool-name"><a href="{base}{e(t["slug"])}/">{tongue(card_name(t), t["category"])}</a></h{lvl}><p class="tagline">{tongue(t["tagline"], t["category"])}</p>{first}</div></div>\n'
            f'        <div class="actions">{actions}</div>\n'
            f'        <details class="more"><summary>Details<span class="vh">: {tongue(t["name"], t["category"])}</span></summary><div class="more-body">\n'
            f'          <p class="desc">{tongue(t["description"], t["category"])}</p>\n'
            f'          <ul class="badges" aria-label="Tags">{badges}</ul>{note}{meta}\n'
            '        </div></details>\n'
            '      </li>\n')

def tool_card(t, base, lvl=3, colored=False):
    """One tool's card. colored (the hub pages of a category with the site bar): the compact card (compact_card).
    Otherwise the full card, as every page outside the site bar's category shows it."""
    if colored:
        return compact_card(t, base, lvl)
    chip = prep.SYS_LABELS[t["system"]][0] if colored else ""
    nm = f'<span class="vh">: {tongue(t["name"], t.get("category"))}</span>'   # as on the compact card: "Open: <tool>"
    tool = f'<li class="tool" data-t4t-sys="{e(t["system"])}">' if colored else '<li class="tool">'
    badges = (f'<li class="sys t4t-chip">{e(chip)}</li>' if chip else "") + "".join(f"<li>{tongue(b, t.get('category'))}</li>" for b in t.get("badges", []) if not chip or b.lower() != chip.lower())
    extras = "".join(f'<a class="btn" href="{base}{e(x["file"])}" download="{e(x.get("download_as") or Path(x["file"]).name)}">{e(x["label"])}{nm}</a>' for x in t.get("extras", []))
    # an extra with "open_label" also opens in the browser, beside the main Open button
    opens = "".join(f'<a class="btn" href="{base}{e(x["file"])}">{e(x["open_label"])}{nm}</a>' for x in t.get("extras", []) if x.get("open_label"))
    label = t.get("download_label", "Download .html")
    note = f'        <p class="desc">{e(t["download_note"])}</p>\n' if t.get("download_note") else ""
    if t.get("download_menu"):
        # one Download menu: the main file first, then each .html extra, each with its size and SHA-256
        items = [(t.get("download_label", "Everything"), t, t["file"], t["download_as"])] + [
            (x["label"], x, x["file"], x.get("download_as") or Path(x["file"]).name) for x in html_extras(t)]
        lis = "".join(f'<li><a href="{base}{e(f)}" download="{e(da)}">{e(lab)}{nm}</a><span class="dlm">{size(x["_kb"])} &middot; Updated {x["updated"]} &middot; SHA&#8209;256<code>{x["sha256"]}</code></span></li>'
                      for lab, x, f, da in items)
        menu = f'<details class="dlmenu"><summary class="btn">{e(t.get("download_menu_label", "Download"))}{nm}</summary><ul>{lis}</ul></details>'
        return f"""      {tool}
        <div class="tool-head">{mark(t.get('icon', 'four'), 44)}<div><h{lvl} class="tool-name"><a href="{base}{e(t['slug'])}/">{tongue(t['name'], t.get('category'))}</a></h{lvl}><p class="tagline">{tongue(t['tagline'], t.get('category'))}</p></div></div>
        <p class="desc">{tongue(t['description'], t.get('category'))}</p>
        <ul class="badges" aria-label="Tags">{badges}</ul>
        <div class="actions"><a class="btn primary" href="{base}{e(t['slug'])}/">Open{nm}</a>{menu}</div>
{note}      </li>
"""
    if html_extras(t):
        meta = '</p>\n        <p class="meta">'.join(f'{e(lab)} &middot; Updated {x["updated"]} &middot; {size(x["_kb"])} &middot; SHA&#8209;256<code>{x["sha256"]}</code>'
                       for lab, x in [(label, t)] + [(x["label"], x) for x in html_extras(t)])
    else:
        meta = f"Updated {t['updated']} &middot; {t['_kb']} KB &middot; SHA-256<code>{t['sha256']}</code>"
    return f"""      {tool}
        <div class="tool-head">{mark(t.get('icon', 'four'), 44)}<div><h{lvl} class="tool-name"><a href="{base}{e(t['slug'])}/">{tongue(t['name'], t.get('category'))}</a></h{lvl}><p class="tagline">{tongue(t['tagline'], t.get('category'))}</p></div></div>
        <p class="desc">{tongue(t['description'], t.get('category'))}</p>
        <ul class="badges" aria-label="Tags">{badges}</ul>
        <div class="actions"><a class="btn primary" href="{base}{e(t['slug'])}/">Open{nm}</a>{opens}<a class="btn" href="{base}{e(t['file'])}" download="{e(t['download_as'])}">{e(label)}{nm}</a>{extras}</div>
{note}        <p class="meta">{meta}</p>
      </li>
"""

CATS = cfg["categories"]
# the category table first: a slug, a parent, or a title that is missing or incorrect would mislead every check after it
_bad = prep.category_problems(cfg)
if _bad:
    sys.exit("tools.json problems, nothing written:\n  " + "\n  ".join(_bad))
SERIES = cfg.setdefault("series", [])
SECTIONS = cfg.setdefault("sections", [])
CAT_SLUGS, SER_SLUGS = {c["slug"] for c in CATS}, {s["slug"] for s in SERIES}
# The site's own pages (see "the site's own pages" below): their folders, with "all" and "give", are reserved names.
SITE_LINKS = (("accessibility", "Accessibility"), ("changes", "What changed"), ("schools", "For schools"))
RESERVED = {"all", "give"} | {s for s, _ in SITE_LINKS}
SEC_KEYS = {(sec["category"], sec["slug"]) for sec in SECTIONS}
problems = []
for sec in SECTIONS:
    if sec.get("category") not in CAT_SLUGS: problems.append(f'section "{sec.get("slug")}": unknown category "{sec.get("category")}"')
for s in SERIES:
    if s.get("category") not in CAT_SLUGS: problems.append(f'series "{s["slug"]}": unknown category "{s.get("category")}"')
    if "/" in s["slug"] or s["slug"] in CAT_SLUGS | RESERVED: problems.append(f'series "{s["slug"]}": slug must be one folder name, not a category or a reserved name (' + ", ".join(sorted(RESERVED)) + ")")
    problems += source_problems(s.get("source"), f'series "{s["slug"]}":')
    if s.get("section") and (s.get("category"), s["section"]) not in SEC_KEYS: problems.append(f'series "{s["slug"]}": unknown section "{s.get("section")}" in its category')
def sectioned_cat(cat): return any(sec["category"] == cat for sec in SECTIONS)
for t in cfg["tools"]:
    if t["slug"].split("/")[0] in RESERVED or t["slug"] in CAT_SLUGS | SER_SLUGS: problems.append(f'tool "{t["slug"]}": slug is a reserved folder name')
    if t.get("category") not in CAT_SLUGS: problems.append(f'tool "{t["slug"]}": unknown category "{t.get("category")}"')
    if t.get("series") and t["series"] not in SER_SLUGS: problems.append(f'tool "{t["slug"]}": unknown series "{t["series"]}"')
    elif t.get("series") and next(s for s in SERIES if s["slug"] == t["series"])["category"] != t.get("category"): problems.append(f'tool "{t["slug"]}": its series belongs to another category')
    if t.get("section") and (t.get("category"), t["section"]) not in SEC_KEYS: problems.append(f'tool "{t["slug"]}": unknown section "{t.get("section")}" in its category')
    if sectioned_cat(t.get("category")) and not t.get("series"):
        if not t.get("section"): problems.append(f'tool "{t["slug"]}": category "{t.get("category")}" uses sections, so this loose tool needs a "section"')
    for f in [t["file"]] + [x["file"] for x in t.get("extras", [])]:
        if not (ROOT / f).is_file(): problems.append(f'tool "{t["slug"]}": file not found: {f}')
        # the names ledger: preparing swaps every {{name:…}} and {{section:…}} key for its name, so a published file holds none
        elif prep.NAME_LEFT.search((ROOT / f).read_bytes().decode("utf-8", "replace")): problems.append(f'tool "{t["slug"]}": {f} holds a names-ledger key ({{{{name:…}}}} or {{{{section:…}}}}); prepare it again from its source')
    # system colors: every tool of a category with the site bar names its system, and a tool of any other category names none
    if prep.nav_category(cfg, t.get("category")):
        if t.get("system") not in prep.SYSTEMS: problems.append(f'tool "{t["slug"]}": needs a "system" (' + ", ".join(prep.SYSTEMS[:-1]) + f', or {prep.SYSTEMS[-1]}) for its system colors')
    elif "system" in t: problems.append(f'tool "{t["slug"]}": "system" belongs to tools of a category with the site bar alone; take it out')
for c in CATS:
    if "start_section" in c and (c["slug"], c["start_section"]) not in SEC_KEYS: problems.append(f'category "{c["slug"]}": "start_section" names "{c["start_section"]}", which is not one of its sections')
for s in SERIES:
    if sectioned_cat(s.get("category")) and not s.get("section"): problems.append(f'series "{s["slug"]}": category "{s.get("category")}" uses sections, so this series needs a "section"')
# the color key's words: each system's two palette values give one color word, and the three words differ
for s, w in SYS_WORD.items():
    if not w: problems.append(f'system colors: SYS_PALETTE gives {s} the values {" and ".join(prep.SYS_PALETTE[prep.SYS_SHORT[s]][:2])}, which HUE_WORDS in build_hub.py gives no single color word; the color key needs one')
if all(SYS_WORD.values()) and len(set(SYS_WORD.values())) < len(SYS_WORD): problems.append("system colors: two systems share one color word (" + ", ".join(f"{s}: {w}" for s, w in SYS_WORD.items()) + "); the color key tells the systems apart by word")
# "give" is the give page's folder; give.json and the site's "source" are checked here too
problems += [f'category "{c["slug"]}": "{c["slug"]}" is a reserved folder name' for c in CATS if c["slug"] in RESERVED] + GIVE_BAD + source_problems(SOURCE, "tools.json")
# ---- the site's own pages: /accessibility/ (accessibility.json), /changes/ (changes.json), and /schools/ (facts the
# build reads from the published pages). Each JSON file is the owner's text file, read here and never rewritten; with
# a file absent its page and every link to it are left out. Why: The 2026-12-23 evaluation (sixteen evaluators) found
# no accessibility page (four evaluators: "claim only what was tested"), no dated list of changes (two), and no facts
# for a school's technician (one, the school-team persona).
def day_ok(x):
    try: return isinstance(x, str) and len(x) == 10 and datetime.date.fromisoformat(x).isoformat() == x and x <= TODAY
    except ValueError: return False
def day(d): return f'<time datetime="{d}">{datetime.date.fromisoformat(d).strftime("%B")} {int(d[8:])}, {d[:4]}</time>'   # December 23, 2026
def lines_ok(x): return isinstance(x, list) and bool(x) and all(text_ok(v) for v in x)
def read_json(name):
    f = ROOT / name
    if not f.is_file(): return None, []
    try: d = json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as err: return None, [f"{name}: not readable as JSON in UTF-8 ({err})"]
    return (d, []) if isinstance(d, dict) else (None, [f"{name}: should be one object"])
ACCESS, ACCESS_BAD = read_json("accessibility.json")
CHANGES, CHANGES_BAD = read_json("changes.json")
ACCESS_STALE_DAYS = 180   # the build prints a reminder once "checked" is older than this
def access_problems(a):
    if a is None: return []
    out, w = [], "accessibility.json:"
    extra = {k for k in a if not k.startswith("_")} - {"checked", "goal", "method", "scope", "works", "gaps"}
    if extra: out.append(f"{w} unknown keys: " + ", ".join(sorted(extra)))
    if not day_ok(a.get("checked")): out.append(f'{w} "checked" should be a day, today or earlier (YYYY-MM-DD)')
    for k in ("goal", "scope"):
        if not text_ok(a.get(k)): out.append(f'{w} "{k}" should be one paragraph of text')
    for k in ("method", "works"):
        if not lines_ok(a.get(k)): out.append(f'{w} "{k}" should be a list of one or more sentences')
    gaps = a.get("gaps")
    if not isinstance(gaps, list): return out + [f'{w} "gaps" should be a list (empty when none is known)']
    for i, g in enumerate(gaps, 1):
        if not isinstance(g, dict) or set(g) != {"where", "text", "found"} or not text_ok(g.get("where")) or not text_ok(g.get("text")) or not day_ok(g.get("found")):
            out.append(f'{w} gap {i} needs "where", "text", and "found" (a day, today or earlier), and no other key')
        elif day_ok(a.get("checked")) and g["found"] > a["checked"]: out.append(f'{w} gap {i} was found after "checked"; move "checked" to the day of the latest check')
    return out
def changes_problems(c):
    if c is None: return []
    out, w = [], "changes.json:"
    extra = {k for k in c if not k.startswith("_")} - {"since", "changes"}
    if extra: out.append(f"{w} unknown keys: " + ", ".join(sorted(extra)))
    if not day_ok(c.get("since")): out.append(f'{w} "since" should be the day the list starts (YYYY-MM-DD)')
    rows = c.get("changes")
    if not isinstance(rows, list) or not rows: return out + [f'{w} "changes" should be a list of one or more lines']
    seen = set()
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict) or set(r) != {"date", "where", "text"} or not day_ok(r.get("date")) or not text_ok(r.get("text")):
            out.append(f'{w} line {i} needs "date" (a day, today or earlier), "where", and "text", and no other key'); continue
        if not isinstance(r["where"], str) or (r["where"] != "site" and r["where"] not in CAT_SLUGS): out.append(f'{w} line {i}: "where" should be site or a category ({", ".join(sorted(CAT_SLUGS))})')
        if not r["text"].rstrip().endswith((".", '."')): out.append(f"{w} line {i}: end the text with a period")
        if day_ok(c.get("since")) and r["date"] < c["since"]: out.append(f'{w} line {i} is dated before "since"')
        if (r["date"], r["text"]) in seen: out.append(f"{w} line {i} repeats an earlier line")
        seen.add((r["date"], r["text"]))
    return out
ACCESS_BAD += access_problems(ACCESS)
CHANGES_BAD += changes_problems(CHANGES)
problems += ACCESS_BAD + CHANGES_BAD
ACCESS_ON, CHANGES_ON = bool(ACCESS) and not ACCESS_BAD, bool(CHANGES) and not CHANGES_BAD
SITE_ON = {"schools"} | ({"accessibility"} if ACCESS_ON else set()) | ({"changes"} if CHANGES_ON else set())
# /schools/ names the outside addresses each tool reaches, read from the tool page's own Content-Security-Policy. The
# build stops, before it writes a page, on a policy that starts elsewhere than default-src 'none' or that holds a
# source it cannot read as one https address, so the page never says "one address" by oversight.
NOT_SOURCES = ("upgrade-insecure-requests", "block-all-mixed-content", "sandbox", "require-trusted-types-for", "trusted-types")
SAFE_SOURCE = re.compile(r"^('[^']+'|data:|blob:)$")
def policy_hosts(f):
    """(the outside hosts a published page may reach, problems), from its Content-Security-Policy."""
    if not (ROOT / f).is_file(): return [], []   # a missing file is reported above
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"', (ROOT / f).read_bytes().decode("utf-8", "replace"))
    pol = html.unescape(m.group(1)) if m else ""
    if not pol.startswith("default-src 'none'"): return [], [f"{f}: its Content-Security-Policy should start from default-src 'none', so that /schools/ can say what it loads; prepare the page again"]
    hosts, bad = set(), set()
    for d in pol.split(";"):
        w = d.split()
        if not w or w[0] in NOT_SOURCES: continue   # every other directive is read as a list of sources
        for src in w[1:]:
            u = urlsplit(src) if not SAFE_SOURCE.match(src) else None
            if u is None: continue
            if u.scheme == "https" and u.hostname and "*" not in u.hostname: hosts.add(u.hostname)
            else: bad.add(src)
    return sorted(hosts - {urlsplit(SITE).hostname}), ([f"{f}: /schools/ can't read the source {', '.join(sorted(bad))} in its Content-Security-Policy; name each outside address as https://host/..."] if bad else [])
REACH = {}
for t in cfg["tools"]:
    main, bad = policy_hosts(t["file"]); problems += bad
    extras = []
    for x in html_extras(t):
        h, bad = policy_hosts(x["file"]); problems += bad; extras.append((x, h))
    REACH[t["slug"]] = (main, extras)
def changes_sorted(): return sorted(CHANGES["changes"], key=lambda r: r["date"], reverse=True) if CHANGES_ON else []   # stable: the file's order within a day
# site.json: the privacy card and the series acknowledgements (prepare_tool.site_problems checks its form; here each
# note must name a series tools.json lists and a cause give.json lists)
problems += prep.SITE_BAD
problems += [f'site.json privacy_notice: never_store names "{x}", which is not a tool in tools.json' for x in sorted(prep.PN_NEVER) if x not in {t["slug"] for t in cfg["tools"]}]
ACKS = {k: v for k, v in prep.SITE_CFG.get("acknowledgements", {}).items() if not k.startswith("_")} if not prep.SITE_BAD else {}
problems += [f'site.json acknowledgement "{k}": no series "{k}" in tools.json' for k in ACKS if k not in SER_SLUGS]
problems += [f'site.json acknowledgement "{k}": give_cause "{a["give_cause"]}" is not a cause in give.json' for k, a in ACKS.items()
             if not (GIVE and not GIVE_BAD and any(c.get("slug") == a["give_cause"] for c in GIVE["causes"]))]
# The licence: LICENSE stays the official CC BY-NC-SA 4.0 legal code, byte for byte, and no file the repository owns names
# the MIT License as Tool4That's own licence any more (LICENSING.md, NOTICE.md, and CLAUDE.md speak of it on purpose,
# for earlier versions and for third-party parts; comment lines in the scripts are skipped, so a note on a third-party
# part stays possible there). Tool pages and third-party folders are built or copied from elsewhere: their sources
# carry their own lines.
LICENCE_SHA256 = "e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd"
OWN_MIT = re.compile(r"\bM[I]T\b")
OLD_NAME = "M" "IT License"  # written in two parts, so this script passes its own check
def licence_problems():
    out = []
    lic = ROOT / "LICENSE"
    if not lic.is_file() or hashlib.sha256(lic.read_bytes()).hexdigest() != LICENCE_SHA256:
        out.append("LICENSE: not the official CC BY-NC-SA 4.0 legal code (SHA-256 " + LICENCE_SHA256 + "); fetch "
                   "https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt again and never edit it")
    owned = ["README.md", "tools.json", "site.json", "give.json", "build_hub.py", "prepare_tool.py", "add_tools.py", "build_concepts.py"]
    owned += sorted(str(p.relative_to(ROOT)).replace("\\", "/") for d in ("manifests", "design") for p in (ROOT / d).glob("*") if p.is_file())
    for f in owned:
        p = ROOT / f
        if not p.is_file(): continue
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            if f.endswith(".py") and line.lstrip().startswith("#"): continue
            if OWN_MIT.search(line):
                out.append(f"{f}:{n}: names the {OLD_NAME}; Tool4That's licence is CC BY-NC-SA 4.0 (LICENSING.md), and a "
                           "third-party part under that licence belongs in NOTICE.md")
    return out
# A category with "native_names" ({a language's own name: its language tag}) lists its languages by those names: each
# shows in the name and the tagline of one tool, so a rename that reaches one of these places alone stops here.
for c in CATS:
    mine = [t for t in cfg["tools"] if t.get("category") == c["slug"]]
    problems += [f'category "{c["slug"]}": native_names has "{n}", which should show in the name and the tagline of exactly one tool'
                 for n in c.get("native_names") or {} if sum(n in t["name"] and n in t["tagline"] for t in mine) != 1]
problems += licence_problems()
# A tool's optional "learn_first" lists the Defense Ladder units to take before it, in order ("freshman/f5"). Its compact
# card names each unit by the title the published course page holds, so a title has one home, and a unit that leaves the
# course stops the build here. Why: A learner is asked only what was taught first (the pretraining principle, Mayer).
LADDER_SLUG = "defense-ladder"
LADDER_GRADES = {"f": "freshman", "s": "sophomore", "j": "junior", "se": "senior"}
def ladder_units():
    """{"freshman/f5": "First look at Windows", ...} from the published course page's unit data."""
    page = ROOT / LADDER_SLUG / "index.html"
    if not page.is_file(): return {}
    found = re.findall(r"\{\s*id:\s*'((se|f|s|j)\d+)'\s*,\s*title:\s*'((?:[^'\\]|\\.)*)'", page.read_text(encoding="utf-8"))
    return {f"{LADDER_GRADES[g]}/{u}": re.sub(r"\\(.)", r"\1", title) for u, g, title in found}
UNIT_LISTS = ("learn_first", "learn_later", "start_higher")
LADDER_UNITS = ladder_units() if any(k in t for t in cfg["tools"] for k in UNIT_LISTS) or any("resume" in c for c in cfg["categories"]) else {}
def oxford(items, word="and"):
    """"a", "a and b", "a, b, and c": a list in a sentence, with the Oxford comma."""
    return items[0] if len(items) == 1 else f" {word} ".join(items) if len(items) == 2 else ", ".join(items[:-1]) + f", {word} " + items[-1]
def learn_problems():
    out = []
    for t in cfg["tools"]:
        for k in UNIT_LISTS:
            if k not in t: continue
            lf = t[k]
            if not (isinstance(lf, list) and lf and all(isinstance(u, str) for u in lf) and len(set(lf)) == len(lf)):  # strings first: a nested list cannot be hashed
                out.append(f'tool "{t["slug"]}": {k} should be a list of one or more different units, such as ["freshman/f5"]')
                continue
            if not next((c for c in CATS if c["slug"] == t.get("category")), {}).get("nav_label"):
                out.append(f'tool "{t["slug"]}": {k} shows on the compact cards only (a category with the site bar)')
            out += [f'tool "{t["slug"]}": {k} names "{u}", which the published {LADDER_SLUG}/index.html has no unit for'
                    for u in lf if u not in LADDER_UNITS]
        flat = lambda k: [u for u in t.get(k) or [] if isinstance(u, str)] if isinstance(t.get(k) or [], list) else []
        both = set(flat("learn_first")) & set(flat("learn_later"))
        if both: out.append(f'tool "{t["slug"]}": {", ".join(sorted(both))} is in both learn_first and learn_later; name each unit once')
        checks = flat("start_higher")
        if any(not re.fullmatch(r"[a-z]+/(se|f|s|j)0", u) for u in checks) or len({u.split("/")[0] for u in checks}) != len(checks):
            out.append(f'tool "{t["slug"]}": start_higher lists readiness checks only, one for a grade, such as ["sophomore/s0"]')
    return out
problems += learn_problems()
# RESUME (the tabbed category page whose category names the course in "resume"): a learner who comes back finds
# "Welcome back. Last opened in Defense Ladder:" and a link to that unit, above the newcomer's line, which stays (on a
# shared computer the next learner is new). The script reads the place the course saved on this device (its progress
# store, under "_nav": the last unit opened), changes nothing there, and sends nothing. It shows a unit only when the
# published course page still holds it, by the title that page holds, and it adds nothing when there is no saved place,
# storage is closed, the place names a unit that has gone, or the place is the course's first unit (the course leaves
# that one out of its own Continue offer, since a first glance at the course saves it). "Last opened" is true whether
# or not the unit is finished. Why: The 2026-12-23 evaluation (five of sixteen evaluators) found that the Cyber page greeted a returning
# learner as new and put the place in the course three taps away; a visible next step on return is a prevalent norm
# of learning platforms, and it lowers the effort of starting a session.
LADDER_STORE = "defense-ladder-v1"
def resume_problems():
    out = []
    for c in cfg["categories"]:
        if "resume" not in c: continue
        page = ROOT / LADDER_SLUG / "index.html"
        text = page.read_text(encoding="utf-8") if page.is_file() else ""
        secs = [sec["slug"] for sec in SECTIONS if sec["category"] == c["slug"]]
        if c["resume"] != LADDER_SLUG or not any(t["slug"] == LADDER_SLUG for t in cfg["tools"]): out.append(f'category "{c["slug"]}": "resume" should be "{LADDER_SLUG}", the one tool whose saved place the hub page can read')
        elif not c.get("nav_label") or not secs or c.get("start_section") not in secs[1:]:
            out.append(f'category "{c["slug"]}": "resume" adds a line above the one "start_section" gives on a tabbed page, so the category needs the site bar, sections, and a "start_section" other than its first')
        elif not LADDER_UNITS or f"'{LADDER_STORE}'" not in text or "const NAV='_nav'" not in text:
            out.append(f'category "{c["slug"]}": the published {LADDER_SLUG}/index.html no longer keeps its place under "{LADDER_STORE}" and "_nav" as RESUME reads it; update resume_script or remove "resume"')
    return out
problems += resume_problems()
def resume_script(c):
    name = next((t["name"] for t in cfg["tools"] if t["slug"] == LADDER_SLUG), None)
    if c.get("resume") != LADDER_SLUG or not name or not LADDER_UNITS: return ""
    js = lambda v: json.dumps(v, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return ("(function(){var d=document,p=d.querySelector('p.start'),U=" + js(LADDER_UNITS) + ",H=" + js(next(iter(LADDER_UNITS))) + ",v,n,k,a,q;"
            "if(!p)return;"
            "try{v=JSON.parse(localStorage.getItem(" + js(LADDER_STORE) + ")||'null');}catch(x){return;}"
            "n=v&&v._nav&&v._nav.last;"
            "if(!n||typeof n[0]!=='string'||typeof n[1]!=='string')return;"
            "k=n[0]+'/'+n[1];"
            "if(k===H||!Object.prototype.hasOwnProperty.call(U,k))return;"
            "a=d.createElement('a');a.href='../" + LADDER_SLUG + "/#'+k;a.textContent=U[k];"
            "q=d.createElement('p');q.className='start back';q.textContent=" + js("Welcome back. Last opened in " + name + ": ") + ";q.appendChild(a);"
            "p.parentNode.insertBefore(q,p);})();")
if problems:
    sys.exit("tools.json, give.json, site.json, or licence problems, nothing written:\n  " + "\n  ".join(problems))
# Each tool page with the site bar carries its Menu as it was when the page was prepared, so after a tool of that
# category is added, renamed, or moved (or a tool leaves the category), its pages need prepare_tool.py --refresh-nav.
# The same pages carry the system colors as SYS_PALETTE and the tool's "system" had them, so a change to either needs
# the same run.
stale = []
for f, t in prep.tool_files(cfg):
    text = (ROOT / f).read_text(encoding="utf-8")
    try:
        if prep.nav_refresh(cfg, t, text) != text:
            stale.append(f)
    except ValueError as err:
        stale.append(f"{f} ({err})")
if stale:
    sys.exit("Site bar or system colors out of date, nothing written. Run py prepare_tool.py --refresh-nav, then build_hub.py again:\n  " + "\n  ".join(stale))
# The system mapping and the chip names have one source (tools.json and prepare_tool.py's SYS_LABELS). The manifests,
# the Concept Codex's and Record's page data, and the scripts of the tools that write chips themselves carry
# copies, and the build stops while one disagrees (prepare_tool.sys_problems has the rules and names the way back).
sys_drift = prep.sys_problems(cfg)
if sys_drift:
    sys.exit("System mapping or names out of step with tools.json and SYS_LABELS, nothing written:\n  " + "\n  ".join(sys_drift))
# Once tools.json lists Record, its code reader and slot lists must match the Cyber tools': every segment
# of its page data has a published tool page (Defense Ladder's grade downloads included) whose /*@t4t-done*/ block
# carries the same g, k, and slot list, no other Cyber page carries a block, design/progress-code.js's encode part
# equals CODE_ENC, and the page's encoder and decoder equal CODE_ENC and design/progress-code.js's decode part
# (prepare_tool.progress_problems has the rules).
out_of_step = prep.progress_problems(cfg)
if out_of_step:
    sys.exit("Record is out of step with the Cyber tools, nothing written. Run "
             "py -I ..\\tool4that-src-dlbackup\\curriculum\\build_progress_items.py --write --repo ., then "
             "py -I ..\\tool4that-src-dlbackup\\curriculum\\build_progress_page.py --repo ., "
             "prepare the changed pages again, then build_hub.py:\n  " + "\n  ".join(out_of_step))
for t in cfg["tools"]:
    refresh(t)
    for x in html_extras(t):
        refresh(x)
def tools_in(slug): return [t for t in cfg["tools"] if t.get("category") == slug]
def in_series(slug): return [t for t in cfg["tools"] if t.get("series") == slug]
def kids_of(cat): return prep.child_categories(cfg, cat)
def family_tools(cat): return tools_in(cat) + [t for k in kids_of(cat) for t in tools_in(k["slug"])]   # a parent's own and its children's
def in_text(title): return title[:1].lower() + title[1:] if title[1:2].islower() else title   # a title inside a sentence ("CNC" and "A/C" stay as they are)
def described(c):
    """A category's description, a parent's CHILD_KEY swapped for its children's titles, so each title is typed once."""
    kids = [in_text(k["title"]) for k in kids_of(c["slug"])]
    return c["description"].replace(prep.CHILD_KEY, oxford(kids)) if kids else c["description"]
def count(n): return f'{n} tool{"s" if n != 1 else ""}'
WAITING = "In the works"   # a category whose first tool is still to come
# the categories in page order, each parent's children right after it; a child without a tool has no page, so it is left out
OPEN_CATS = [x for c in CATS if "parent" not in c for x in [c] + [k for k in kids_of(c["slug"]) if tools_in(k["slug"])]]
def series_in(cat): return [s for s in SERIES if s["category"] == cat and in_series(s["slug"])]
def loose_in(cat, sec=None): return [t for t in cfg["tools"] if t.get("category") == cat and not t.get("series") and (sec is None or t.get("section") == sec)]
def series_in_sec(cat, sec): return [s for s in SERIES if s["category"] == cat and s.get("section") == sec and in_series(s["slug"])]
def sections_in(cat): return [sec for sec in SECTIONS if sec["category"] == cat and (loose_in(cat, sec["slug"]) or series_in_sec(cat, sec["slug"]))]
NAME = e(cfg["name"])
LOGO = lambda base: f'<p class="logo"><a href="{base}">{mark(size=40)}<span>Tool<b>4</b>That</span></a></p>'
# The licence line in every hub footer. It links to LICENSING.md in the repository that tools.json's "source" names (the
# plain-words page, which also lists the parts made by others), or to the licence's own page without a source.
LICENCE_URL = (SOURCE["url"].rstrip("/") + "/blob/main/LICENSING.md") if SOURCE else "https://creativecommons.org/licenses/by-nc-sa/4.0/"
LICENCE_LINE = f'Free for non-commercial use, with credit, on the same terms: <a href="{e(LICENCE_URL)}">CC BY-NC-SA 4.0</a>.'
def foot(base, here=None):
    """The footer of every hub page: the disclaimer, where the site lives, links to the site's own pages (SITE_LINKS),
    and, while give.json lists an active or planned cause, a heart and "Give back" under them. here: the folder of the
    page itself ("give", "accessibility", ...), whose link is marked as the current page."""
    links = "".join(f'<li><a href="{base}{s}/"' + (' aria-current="page"' if here == s else "") + f'>{e(t)}</a></li>' for s, t in SITE_LINKS if s in SITE_ON)
    give = (f'<nav class="foot-links" aria-label="About this site"><ul>{links}</ul></nav>' if links else "") + ((f'<p class="foot-give"><a href="{base}give/"' + (' aria-current="page"' if here == "give" else "") + f'>{heart(16)}Give back</a></p>') if GIVE_ON else "")
    return f"""<footer>
  <div class="wrap">Independent projects, free to use. Not affiliated with any government agency. Planning aids, not professional advice.<br>{LICENCE_LINE}<br>Tool4That started on GitHub at <a href="https://tool4that.github.io/">tool4that.github.io</a>, which stays online as the backup copy of this site. Main site: <a href="https://freeapp4that.store/">freeapp4that.store</a>.{give}</div>
</footer>
{prep.privacy_block()}</body>
</html>
"""
HOW = """  <section class="how" aria-labelledby="h-how">
    <h2 id="h-how">How these tools work</h2>
    <ul>
      <li><b>One file each.</b> Open a tool here, or download it and run it from your computer, even offline.</li>
      <li><b>Private by design.</b> Your data stays in your browser. Each tool says exactly what it keeps.</li>
      <li><b>Check your download.</b> Each tool lists its SHA-256 fingerprint. Compare it with <code>sha256sum FILE</code> (Linux), <code>shasum -a 256 FILE</code> (Mac), or <code>certutil -hashfile FILE SHA256</code> (Windows).</li>
      <li><b>Built with AI.</b> Tools are made with AI assistance and tested before release.</li>
    </ul>
  </section>
"""
total = len(cfg["tools"])

# ---- home: pick a category
def tile(c):
    """A category's tile: its count, then its sections (or its series). A parent counts its children's tools too and
    names the children that have a page, or, while none has, every child as in the works."""
    n = len(family_tools(c["slug"]))
    secs = sections_in(c["slug"])
    groups = (secs if secs else series_in(c["slug"])) + [k for k in kids_of(c["slug"]) if tools_in(k["slug"]) or not n]
    names = "".join(f" &middot; {e(g['title'])}" for g in groups)
    return (f'      <li class="tile"><a href="{e(c["slug"])}/">{mark(c.get("icon", "four"), 48)}<span class="tile-body"><span class="tile-t">{e(c["title"])}</span>'
            f'<span class="tile-s">{e(c["tagline"])}</span><span class="tile-n">{count(n) if n else WAITING}{names} &rarr;</span></span></a></li>\n')
def give_card():
    """The home page's Give back card (splash "card" or "both"), full width under the category cards."""
    if SPLASH not in ("card", "both"): return ""
    card = GIVE.get("card", {})
    return (f'  <aside class="givecard" aria-labelledby="h-give">\n'
            f'    <span class="heart-badge">{heart(26)}</span>\n'
            f'    <div class="givecard-body"><h2 id="h-give">{e(card.get("heading", "Enjoy these tools? Give back."))}</h2>\n'
            f'    <p>{e(card.get("text", GIVE["intro"]))}</p></div>\n'
            f'    <a class="btn give-btn" href="give/">{e(card.get("button", "See the causes"))}</a>\n'
            '  </aside>\n')
title = f"{cfg['name']}: free tools that run in your browser"
desc = cfg.get("description", "Need a tool for that? Free single-file tools that run in your browser, account-free and tracker-free.")
home = head(title, desc, SITE + "/", SITE + "/og-image.png", GIVE_CARD_CSS if SPLASH in ("card", "both") else "") + f"""<body>
<header class="hero">
  <div class="wrap">
    {top("./", home=True)}
    <h1>Need a tool for that? There's a {NAME}.</h1>
    <p class="lede">Free, single-file tools that run entirely in your browser. Open them here, or download one and use it offline.</p>
    <ul class="points"><li>Account-free</li><li>Tracker-free</li><li>Stays on your device</li><li>Free</li></ul>
  </div>
</header>
<main class="wrap">
  <section aria-labelledby="h-pick">
    <h2 id="h-pick">Pick a category</h2>
    <ul class="tiles">
{"".join(tile(c) for c in CATS if "parent" not in c)}    </ul>
    <p class="all-link">Or <a href="all/">browse all {total} tools on one page</a>.</p>
  </section>
""" + give_card() + HOW + "</main>\n" + foot("./")
(ROOT / "index.html").write_text(home, encoding="utf-8", newline="\n")

# ---- one page per category, plus an all-tools page
def note(x): return f'    <p class="cat-note">{e(x["note"])}</p>\n' if x.get("note") else ""
def cards(ts, base, lvl, colored=False):
    """A group's cards. On the hub pages of a category with the site bar, a group whose cards each cover one system
    (Lockdown Drills, the Ranges) lays them out in system columns (SYS_COLS: Cisco, Unix-like, Windows, left to right,
    and stacked in that order on phones), each column in tools.json order; any other group keeps the plain grid."""
    if colored and len(ts) > 1 and all(t["system"] in SYS_COLS for t in ts) and len({t["system"] for t in ts}) > 1:
        cols = [(s, [t for t in ts if t["system"] == s]) for s in SYS_COLS]
        rows = max(len(c) for _, c in cols)
        return (f'    <div class="syscols rows-{rows}">\n' + "".join(
            f'    <ul class="tools syscol" data-col="{s}" aria-label="{e(prep.SYS_LABELS[s][0])}">\n' + "".join(tool_card(t, base, lvl, colored) for t in c) + "    </ul>\n"
            for s, c in cols if c) + "    </div>\n")
    return '    <ul class="tools">\n' + "".join(tool_card(t, base, lvl, colored) for t in ts) + "    </ul>\n"
def series_block(s, base, lvl, colored=False):
    n = len(in_series(s["slug"]))
    head_ = f'    <h{lvl} class="series-h" id="s-{e(s["slug"])}"><a href="{base}{e(s["slug"])}/">{e(s["title"])}</a><span class="count">{n} tool{"s" if n != 1 else ""}</span></h{lvl}>\n'
    if colored:
        # one line under the name; the series' longer text sits in its Details
        return (head_ + (f'    <p class="series-line">{tongue(s["line"], s["category"])}</p>\n' if s.get("line") else "")
                + f'    <details class="more series-more"><summary>Details<span class="vh">: {e(s["title"])}</span></summary><p class="cat-note">{tongue(s["description"], s["category"])}</p></details>\n'
                + cards(in_series(s["slug"]), base, lvl + 1, colored) + ack(s, base))
    return head_ + f'    <p class="cat-note">{tongue(s["description"], s["category"])}</p>\n' + cards(in_series(s["slug"]), base, lvl + 1, colored) + ack(s, base)
# A series' acknowledgement (site.json "acknowledgements"): one quiet line under the series, on its page and wherever
# the hub lists it, its link_words linking to the cause on /give/ (never straight to the organisation); while that
# cause isn't open (give.json: active or planned) the line shows without a link. ACK_CSS goes only to a page that shows
# one, so every other hub page keeps its bytes.
ACK_CSS = """
.ack { margin: 0 0 30px; padding: 2px 0 2px 12px; border-left: 3px solid var(--rule); max-width: 75ch; font-size: 14.5px; color: var(--ink-2); }
.series-card .ack { margin: 0; font-size: 14px; }
"""
def ack_open(a): return GIVE_ON and any(c["slug"] == a["give_cause"] and c["status"] in GIVE_OPEN for c in GIVE["causes"])
def ack(s, base, pad="    "):
    a = ACKS.get(s["slug"])
    if not a: return ""
    before, after = a["text"].split(a["link_words"], 1)
    words = f'<a href="{base}give/#{e(a["give_cause"])}">{e(a["link_words"])}</a>' if ack_open(a) else e(a["link_words"])
    return f'{pad}<p class="ack">{tongue(before, s["category"])}{words}{tongue(after, s["category"])}</p>\n'
def ack_css(series): return ACK_CSS if any(s["slug"] in ACKS for s in series) else ""
# on the hub pages of a category with "native_names": card names a size smaller on the narrowest phones, so the longest
# (ʻŌlelo Hawaiʻi (preview)) keeps to one line at 320 px
def native_css(c): return "@media (max-width: 350px) { .tool .tool-name { font-size: 16px; } }\n" if c.get("native_names") else ""
# style for series_card, added only to a category page that shows one, so every other hub page keeps its bytes
SERIES_CARD_CSS = """
.langs { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.langs li { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; border-top: 1px solid var(--rule); padding-top: 8px; }
.langs .lang { flex: 1 1 4em; font-weight: 700; font-size: 16px; color: var(--ink); }
.langs .btn { padding: 6px 12px; font-size: 14px; }
.series-card .actions { align-items: center; }
.series-card .count { margin-left: 0; }
"""
def series_card(s, base, lvl):
    """A series with "tile": true, on its category's own page: one card beside the loose tools (Chop Lab beside
    Language Frames), naming each tool of the series with its own Open and Download, and opening the series page."""
    ts = in_series(s["slug"])
    rows = "".join(f'<li><a class="lang" href="{base}{e(t["slug"])}/">{e(prep.name_in_series(t, s))}</a>'
                   f'<a class="btn" href="{base}{e(t["slug"])}/" aria-label="Open {e(t["name"])}">Open</a><a class="btn" href="{base}{e(t["file"])}" download="{e(t["download_as"])}" aria-label="Download {e(t["name"])}">Download</a></li>'
                   for t in ts)
    return f"""      <li class="tool series-card">
        <div class="tool-head">{mark(s.get('icon', 'four'), 44)}<div><h{lvl} class="tool-name"><a href="{base}{e(s['slug'])}/">{e(s['title'])}</a></h{lvl}><p class="tagline">{e(s.get('line') or '')}</p></div></div>
        <p class="desc">{e(s['description'])}</p>
        <ul class="langs" aria-label="{e(s['title'])}">{rows}</ul>
{ack(s, base, "        ")}        <div class="actions"><a class="btn primary" href="{base}{e(s['slug'])}/">Open {e(s['title'])}</a><span class="count">{len(ts)} {e(s.get('tile_noun', 'tools'))}</span></div>
      </li>
"""
# A parent category's page (Skilled trades): one compact card per child, under the parent's own tools. A child with a
# tool has a page, so its card carries Open and a Details; until then the card carries a small label, "In the works",
# under its tagline and leads nowhere. The label is a tag like the ones on a tool's card, smaller than any button; its
# clear border shows with forced colors on, where the fill goes. The style goes only to the pages of a parent and its
# children, so every other hub page keeps its bytes.
FAMILY_CSS = """
.works { width: max-content; margin: 8px 0 0; padding: 1px 9px; border: 1px solid transparent; border-radius: 999px; background: var(--go-soft); color: var(--ink-2); font-size: 13px; font-weight: 600; }
.safety { margin-bottom: 16px; font-size: 15px; color: var(--ink-2); }
.tool.wait { padding-bottom: 16px; }
html.cards-on li.tool.wait { cursor: auto; }
"""
def child_card(c, base, lvl):
    n, title = len(tools_in(c["slug"])), e(c["title"])
    nm = f'<span class="vh">: {title}</span>'   # as on the compact card: "Open: Electrician"
    name = f'<a href="{base}{e(c["slug"])}/">{title}</a>' if n else title
    return (f'      <li class="tool{"" if n else " wait"}">\n'
            f'        <div class="tool-head">{mark(c.get("icon", "four"), 40)}<div><h{lvl} class="tool-name">{name}</h{lvl}><p class="tagline">{e(c["tagline"])}</p>{"" if n else f'<p class="works">{WAITING}</p>'}</div></div>\n'
            + (f'        <div class="actions"><a class="btn primary" href="{base}{e(c["slug"])}/">Open{nm}</a></div>\n'
               f'        <details class="more"><summary>Details{nm}</summary><div class="more-body">\n'
               f'          <p class="desc">{e(described(c))}</p>\n          <p class="meta">{count(n)}</p>\n        </div></details>\n' if n else "")
            + '      </li>\n')
def in_family(c): return "parent" in c or bool(kids_of(c["slug"]))
def safety(c):
    """The note of a parent or a child, in full view and in print on each of their pages, where every other category
    with the site bar folds its note into About these tools: on Skilled trades it names what can kill and who does the
    real work. Why: A learner who arrives by a search or a shared link meets a trade's page first."""
    return f'    <p class="cat-note safety">{e(c["note"])}</p>\n' if c.get("note") and in_family(c) else ""
def child_cards(c, base, lvl):
    """The cards of a parent's children, then the parent's note. While the whole family waits for its first tool, one
    line above the cards says what "In the works" means for the visitor."""
    if not kids_of(c["slug"]): return ""
    wait = "" if family_tools(c["slug"]) else f'    <p class="section-intro">The first courses are being built. Each {e(c.get("nav_noun") or "one")} opens here with its first course.</p>\n'
    return wait + f'    <ul class="tools" aria-label="{e(c["nav_label"])}">\n' + "".join(child_card(k, base, lvl) for k in kids_of(c["slug"])) + "    </ul>\n" + safety(c)
def family_about(c):
    """What About these tools opens with on the page of a parent or a child: its description, and, once there is a tool
    to have progress in, where that progress stays."""
    return (f'    <p class="cat-note">{e(described(c))}</p>\n'
            + ('    <p class="cat-note">Progress stays in your browser.</p>\n' if family_tools(c["slug"]) else ""))
def waiting_line(c):
    """On /all/, under a parent: the children whose first tool is still to come, which have no heading there. The titles
    stand apart as on the home tile, since a title may hold an "and" of its own (Heating and cooling)."""
    kids = [e(k["title"]) for k in kids_of(c["slug"]) if not tools_in(k["slug"])]
    return f'    <p class="cat-note">{WAITING}: {" &middot; ".join(kids)}</p>\n' if kids else ""
# the Cyber Start briefs (cyber/briefs/, see the README), linked from the Cyber page's About; each link shows once its file is in that folder
BRIEFS = (("cyber-start-learners.pdf", "Cyber Start for learners", "PDF"), ("cyber-start-coaches.pdf", "Cyber Start for coaches", "PDF"),
          ("cyber-start-coaches.pptx", "the coach slides to present", "PowerPoint"))
def briefs(c):
    have = [(f, t, k) for f, t, k in BRIEFS if (ROOT / c["slug"] / "briefs" / f).is_file()] if c["slug"] == "cyber" else []
    if not have: return ""
    links = [f'<a href="briefs/{e(f)}">{e(t)}</a> ({k})' for f, t, k in have]
    return '    <p class="cat-note">Getting started: ' + (", ".join(links[:-1]) + ", and " + links[-1] if len(links) > 2 else " and ".join(links)) + ".</p>\n"
def about(x, label, cat, more=""):
    """About these tools, at the foot of a hub page with the site bar: the page's longer text (more), its note (the
    disclaimer), and the system color key (sys_key, for category cat), in a native Details."""
    return (f'  <details class="about"><summary>About these tools</summary>\n{more}{note(x)}{report_line()}{sys_key(label, cat)}  </details>\n')
def report_line(ask="Found a mistake?", cls=' class="cat-note"'):
    """Where to report a mistake: the public issue page of the site's source (tools.json "source"), as the Language
    Frames courses already link it. It says first that the page is public and asks for an account there. Why: The
    2026-12-23 evaluation (four evaluators) found no way to report a mistake from the Cyber section."""
    url = (cfg.get("source") or {}).get("url", "")
    if not url.startswith("https://github.com/"): return ""
    return (f'    <p{cls}>{e(ask)} <a href="{e(url.rstrip("/"))}/issues/new">Report it on GitHub</a>. '
            'That page is public and asks for a GitHub account; a coach or a friend can post for you.</p>\n')
def changed(cat, most=5):
    """What changed, above About these tools on a category page with the site bar: the category's newest lines from
    changes.json (most of them), each with its day, and a link to /changes/. Empty while the category has no line."""
    rows = [r for r in changes_sorted() if r["where"] == cat][:most]
    if not rows: return ""
    return ('  <details class="about changed"><summary>What changed</summary>\n    <ul class="chg">\n'
            + "".join(f'      <li>{day(r["date"])}: {tongue(r["text"], cat)}</li>\n' for r in rows)
            + '    </ul>\n    <p class="cat-note"><a class="all-chg" href="../changes/">Every change, by date</a></p>\n  </details>\n')
def tab_nav(c, secs):
    """The Cyber page's tabs, in its header under the title: one link per section (#<slug>), an icon above each label."""
    return ('    <nav class="tabs" aria-label="' + e(c["title"]) + ' groups"><ul>'
            + "".join(f'<li><a href="#{e(sec["slug"])}">{tab_icon(sec.get("icon", ""))}<span>{e(sec["title"])}</span></a></li>' for sec in secs)
            + "</ul></nav>\n")
# Two aids on the tabbed category page, both plain links that work without script. start_line: on the first tab, one
# line that sends a newcomer to the section the category names in "start_section" (tools.json), by that section's own
# title. jump_nav: on a tab that holds two or more series, a link to each with its count, so the second series shows
# before a long scroll. Why: The 2026-12-22 interface evaluation found that newcomers land on My Stats with the course
# one tab away, and that Net Drills starts 2.8 phone screens down the Drills tab with no sign above that it is there.
def start_line(c, sec, secs):
    s = next((x for x in secs if x["slug"] == c.get("start_section")), None)
    if not s or sec is not secs[0] or s is sec: return ""
    return f'    <p class="start">New here? <a href="#{e(s["slug"])}">Start in {e(s["title"])}</a>.</p>\n'
def jump_nav(c, sec):
    ss = series_in_sec(c["slug"], sec["slug"])
    if len(ss) < 2: return ""
    return (f'    <nav class="jump" aria-label="Series in {e(sec["title"])}"><ul>' + "".join(
        f'<li><a class="btn" href="#s-{e(s["slug"])}">{e(s["title"])}<span class="count">{len(in_series(s["slug"]))}<span class="vh"> tools</span></span></a></li>'
        for s in ss) + "</ul></nav>\n")
def listing(c, base, lvl=2, sectioned=False, colored=False, tabbed=False, tiles=False):
    """A category's tools: loose tools first (names at heading level lvl), then one group per series (heading lvl, names lvl+1).
    When sectioned, group everything under its section (heading lvl), with loose tools and series one level below.
    colored (the category's own page, when it has the site bar): compact cards with their system colors; the note
    and the color key go to About at the page's foot. tabbed (the same page): each section sits in its own
    <section class="tabp" id="<slug>"> (its heading visually hidden while the tabs run, its intro one line), and the
    tabs (tab_nav) sit in the header; TABS shows one section at a time."""
    secs = sections_in(c["slug"]) if sectioned else []
    if not secs:
        loose = loose_in(c["slug"])
        # tiles (the category's own page): a series with "tile": true shows as one card in the loose tools' grid
        tiled = [s for s in series_in(c["slug"]) if tiles and s.get("tile")]
        if tiled:
            out = ("" if colored else note(c)) + '    <ul class="tools">\n' + "".join(tool_card(t, base, lvl, colored) for t in loose) + "".join(series_card(s, base, lvl) for s in tiled) + "    </ul>\n"
        else:
            out = ("" if colored else note(c)) + (cards(loose, base, lvl, colored) if loose else "")
        for s in series_in(c["slug"]):
            if s not in tiled: out += series_block(s, base, lvl, colored)
        return out
    out = "" if colored else note(c)
    for sec in secs:
        if tabbed: out += f'    <section class="tabp" id="{e(sec["slug"])}" aria-labelledby="sec-{e(sec["slug"])}">\n'
        out += f'    <h{lvl} class="section-h" id="sec-{e(sec["slug"])}">{e(sec["title"])}</h{lvl}>\n'
        if sec.get("intro"): out += f'    <p class="section-intro">{e(sec["intro"])}</p>\n'
        if tabbed: out += start_line(c, sec, secs) + jump_nav(c, sec)
        loose = loose_in(c["slug"], sec["slug"])
        if loose: out += cards(loose, base, lvl + 1, colored)
        for s in series_in_sec(c["slug"], sec["slug"]):
            out += series_block(s, base, lvl + 1, colored)
        if tabbed: out += "    </section>\n"
    return out
# The hero of a hub page with the site bar: the logo (and, on the category page, "All categories") in one row, the
# title, one short line, and on the category page the tabs.
def hub_hero(title, line, crumb="", tabs="", source=None, cat=None):
    return f"""<header class="hero small">
  <div class="wrap">
    <div class="hero-top">{LOGO("../")}{crumb}{corner("../", source=source)}</div>
    <h1>{e(title)}</h1>
    <p class="lede">{tongue(line, cat)}</p>
{tabs}  </div>
</header>
"""
for c in OPEN_CATS:
    kids, family = kids_of(c["slug"]), in_family(c)
    colored = bool(prep.nav_category(cfg, c["slug"]))   # system colors, the bar's menus, the tabs, and the cards' clicks go with the site bar
    tabbed = colored and bool(sections_in(c["slug"]))
    secs = sections_in(c["slug"]) if tabbed else []
    resume = resume_script(c) if tabbed else ""
    bar = hub_nav(c["slug"], c["slug"] + "/", ("category", c["slug"]))
    clicks = colored and bool(family_tools(c["slug"]))   # CARDS opens a card's Details, which a card in the works lacks
    # the link up: to the parent's page from a child, else to the home page
    up = next(((f'../{p["slug"]}/', p["title"]) for p in CATS if p["slug"] == c.get("parent")), ("../", "All categories"))
    hero = (hub_hero(c["title"], c["tagline"], f'<p class="crumb"><a href="{e(up[0])}">&larr; {e(up[1])}</a></p>', tab_nav(c, secs) if tabbed else "", cat=c["slug"]) if colored else f"""<header class="hero small">
  <div class="wrap">
    {top("../")}
    <p class="crumb"><a href="../">&larr; All categories</a></p>
    <h1>{e(c['title'])}</h1>
    <p class="lede">{e(c['description'])}</p>
  </div>
</header>
""")
    page = head(f"{c['title']} | {cfg['name']}", described(c), f"{SITE}/{c['slug']}/", SITE + "/og-image.png",
                (HUB_SYS if colored else "") + (SERIES_CARD_CSS if any(s.get("tile") for s in series_in(c["slug"])) and not sections_in(c["slug"]) else "") + ack_css(series_in(c["slug"])) + native_css(c) + (FAMILY_CSS if family else ""),
                csp_for(*([prep.NAV_HUB_SCRIPT] if bar else []), *([TABS] if tabbed else []), *([resume] if resume else []), *([CARDS] if clicks else []))) + f"""<body>{bar}
{hero}<main class="wrap">
  <section aria-label="{e(c['title'])} tools">
{"" if kids else safety(c)}{listing(c, "../", 2, sectioned=True, colored=colored, tabbed=tabbed, tiles=True)}{child_cards(c, "../", 2)}  </section>
{changed(c["slug"]) + about({} if family else c, c["nav_label"], c["slug"], family_about(c) if family else briefs(c)) if colored else ""}</main>
""" + (f"<script>{TABS}</script>\n" if tabbed else "") + (f"<script>{resume}</script>\n" if resume else "") + (f"<script>{CARDS}</script>\n" if clicks else "") + foot("../")
    (ROOT / c["slug"]).mkdir(exist_ok=True)
    (ROOT / c["slug"] / "index.html").write_text(page, encoding="utf-8", newline="\n")
for s in SERIES:
    if not in_series(s["slug"]):
        continue
    c = next(c for c in CATS if c["slug"] == s["category"])
    # the site bar's trail already links up to the category page, so a series page with the bar skips the back link
    colored = bool(prep.nav_category(cfg, c["slug"]))
    if colored:
        page = head(f"{s['title']} | {cfg['name']}", s["description"], f"{SITE}/{s['slug']}/", SITE + "/og-image.png", HUB_SYS + ack_css([s]) + native_css(c) + (FAMILY_CSS if in_family(c) else ""),
                    csp_for(prep.NAV_HUB_SCRIPT, CARDS)) + f"""<body>{hub_nav(c["slug"], s["slug"] + "/", ("series", s["slug"]))}
{hub_hero(s["title"], s.get("line") or s["description"], source=s.get("source"), cat=c["slug"])}<main class="wrap">
  <section aria-label="{e(s['title'])} tools">
{safety(c)}{cards(in_series(s["slug"]), "../", 2, colored)}{ack(s, "../")}  </section>
{about(s, prep.nav_category(cfg, c["slug"])["nav_label"], c["slug"], f'    <p class="cat-note">{tongue(s["description"], c["slug"])}</p>' + chr(10))}</main>
<script>{CARDS}</script>
""" + foot("../")
    else:
        crumb = f'\n    <p class="crumb"><a href="../{e(c["slug"])}/">&larr; {e(c["title"])}</a></p>'
        page = head(f"{s['title']} | {cfg['name']}", s["description"], f"{SITE}/{s['slug']}/", SITE + "/og-image.png", ack_css([s]), None) + f"""<body>{hub_nav(c["slug"], s["slug"] + "/", ("series", s["slug"]))}
<header class="hero small">
  <div class="wrap">
    {top("../", source=s.get("source"))}{crumb}
    <h1>{e(s['title'])}</h1>
    <p class="lede">{e(s['description'])}</p>
  </div>
</header>
<main class="wrap">
  <section aria-label="{e(s['title'])} tools">
{note(s)}{cards(in_series(s["slug"]), "../", 2, colored)}{ack(s, "../")}  </section>
</main>
""" + foot("../")
    (ROOT / s["slug"]).mkdir(exist_ok=True)
    (ROOT / s["slug"] / "index.html").write_text(page, encoding="utf-8", newline="\n")
allpage = head(f"All tools | {cfg['name']}", f"Every {cfg['name']} tool on one page: " + ", ".join(c["title"].lower() for c in OPEN_CATS) + ".", SITE + "/all/", SITE + "/og-image.png", ack_css([s for s in SERIES if in_series(s["slug"])])) + f"""<body>
<header class="hero small">
  <div class="wrap">
    {top("../")}
    <p class="crumb"><a href="../">&larr; Pick a category</a></p>
    <h1>All tools</h1>
    <p class="lede">Every tool on one page.</p>
  </div>
</header>
<main class="wrap">
""" + "".join(f'  <section aria-labelledby="h-{e(c["slug"])}">\n    <h2 id="h-{e(c["slug"])}"><a href="../{e(c["slug"])}/">{e(c["title"])}</a></h2>\n' + listing(c, "../", 3) + waiting_line(c) + "  </section>\n" for c in OPEN_CATS) + "</main>\n" + foot("../")
(ROOT / "all").mkdir(exist_ok=True)
(ROOT / "all" / "index.html").write_text(allpage, encoding="utf-8", newline="\n")

# ---- the give page: the owner's causes (give.json), each one outbound link; completed and retired ones listed without links
def give_host(url):
    h = urlsplit(url).hostname or ""
    return h[4:] if h.startswith("www.") else h
def cause_card(c):
    gift = c["kind"] == "personal-gift"
    kind = (f'<p class="kind gift">{GIFT_ICON}{e(GIVE_GIFT_LABEL)}</p>' if gift else '<p class="kind">Nonprofit</p>')
    note = f'\n        <p class="cnote">{e(c["note"])}</p>' if c.get("note") else ""
    verb = "Contribute" if gift else "Donate"
    return (f'      <li class="cause" id="{e(c["slug"])}">\n'
            f'        <h3 class="cause-name">{e(c["name"])}</h3>\n'
            f'        {kind}\n'
            f'        <p class="why">{e(c["why"])}</p>{note}\n'
            + (f'        <p class="coming">Coming soon</p>\n' if c["status"] == "planned" else
               f'        <p class="checked">Link last checked <time datetime="{c["checked"]}">{c["checked"]}</time></p>\n'
               f'        <a class="btn primary give-btn" href="{e(c["url"])}" rel="noopener noreferrer">{verb} at {e(give_host(c["url"]))}{EXT_ICON}<span class="vh">: {e(c["name"])}, leaves this site</span></a>\n')
            + '      </li>\n')
GIFT_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path d="M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-1.5-3-5-3.5-5-1.2C7 7 9.5 7 12 7zm0 0c1.5-3 5-3.5 5-1.2C17 7 14.5 7 12 7z" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/></svg>'
INFO_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 11v6M12 7.5v.5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>'
GIVE_DIR = ROOT / "give"
if GIVE_ON:
    act = [c for c in GIVE["causes"] if c["status"] == "active"]
    soon = [c for c in GIVE["causes"] if c["status"] == "planned"]
    done = [c for c in GIVE["causes"] if c["status"] == "completed"]
    gone = [c for c in GIVE["causes"] if c["status"] == "retired"]
    def past_item(c, why=True):
        bits = [f"<b>{e(c['name'])}</b>."] + ([e(c["why"])] if why else []) + ([e(c["note"])] if c.get("note") else [])
        return "      <li>" + " ".join(bits) + "</li>\n"
    past = ""
    if done:
        past += (f'  <details class="past" open><summary>Completed ({len(done)})</summary>\n'
                 '    <p>These reached their goal, so they no longer take gifts here.</p>\n'
                 '    <ul>\n' + "".join(past_item(c) for c in done) + '    </ul>\n  </details>\n')
    if gone:
        past += (f'  <details class="past"><summary>No longer listed ({len(gone)})</summary>\n'
                 '    <p>Causes taken off this list. Their links are gone on purpose.</p>\n'
                 '    <ul>\n' + "".join(past_item(c, why=False) for c in gone) + '    </ul>\n  </details>\n')
    outro = f'  <p class="outro">{e(GIVE["outro"])}</p>\n' if GIVE.get("outro") else ""
    givepage = head(f"{GIVE['title']} | {cfg['name']}", GIVE["intro"], SITE + "/give/", SITE + "/og-image.png", GIVE_CARD_CSS + GIVE_PAGE_CSS) + f"""<body class="givep">
<header class="hero small">
  <div class="wrap">
    {top("../")}
    <p class="crumb"><a href="../">&larr; All categories</a></p>
    <h1>{e(GIVE['title'])}</h1>
    <p class="lede">{e(GIVE['intro'])}</p>
  </div>
</header>
<main class="wrap">
  <p class="leave">{INFO_ICON}<span>{e(GIVE_LEAVE if act else GIVE_LEAVE_PLANNED)}</span></p>
  <section aria-labelledby="h-causes">
    <h2 id="h-causes">Causes {e(cfg["name"])} supports</h2>
    <ul class="causes">
""" + "".join(cause_card(c) for c in act + soon) + "    </ul>\n  </section>\n" + past + outro + "</main>\n" + foot("../", here="give")
    GIVE_DIR.mkdir(exist_ok=True)
    (GIVE_DIR / "index.html").write_text(givepage, encoding="utf-8", newline="\n")
elif (GIVE_DIR / "index.html").is_file():
    # no active or planned cause: the page goes, and no page links to it
    (GIVE_DIR / "index.html").unlink()
    if not any(GIVE_DIR.iterdir()): GIVE_DIR.rmdir()

# ---- the site's own pages (see the checks above). Plain pages with no script of their own; each says only what its
# data file or the published pages themselves show.
PAGE_CSS = """
.page h2 { margin: 30px 0 8px; }
.page > :first-child, .page section:first-child > h2 { margin-top: 0; }
.page h3 { margin: 18px 0 4px; font-size: 17px; color: var(--ink-2); }
.page p, .page ul { margin: 0 0 12px; max-width: 75ch; }
.page ul { padding-left: 20px; }
.page li { margin: 7px 0; overflow-wrap: anywhere; }
.page .when { color: var(--muted); font-size: 14px; }
.page code { font: 13.5px ui-monospace, Consolas, "DejaVu Sans Mono", monospace; background: var(--sheet); border: 1px solid var(--rule); border-radius: 3px; padding: 1px 5px; overflow-wrap: anywhere; }
"""
def site_page(slug, title, lede, desc, body):
    page = head(f"{title} | {cfg['name']}", desc, f"{SITE}/{slug}/", SITE + "/og-image.png", PAGE_CSS) + f"""<body class="sitep">
<header class="hero small">
  <div class="wrap">
    {top("../")}
    <p class="crumb"><a href="../">&larr; All categories</a></p>
    <h1>{e(title)}</h1>
    <p class="lede">{e(lede)}</p>
  </div>
</header>
<main class="wrap page">
{body}</main>
""" + foot("../", here=slug)
    (ROOT / slug).mkdir(exist_ok=True)
    (ROOT / slug / "index.html").write_text(page, encoding="utf-8", newline="\n")
def drop_page(slug):
    d = ROOT / slug
    if (d / "index.html").is_file():
        (d / "index.html").unlink()
        if not any(d.iterdir()): d.rmdir()
# no tool, no page: a child or a series whose last tool has left tools.json loses the page an earlier build wrote for it
for x in [c for c in CATS if "parent" in c and not tools_in(c["slug"])] + [s for s in SERIES if not in_series(s["slug"])]:
    if prep.hub_page(x["slug"]): drop_page(x["slug"])
def sec(key, title, inner): return f'  <section aria-labelledby="h-{key}">\n    <h2 id="h-{key}">{e(title)}</h2>\n{inner}  </section>\n'
def ul(items, pad="    "): return f"{pad}<ul>\n" + "".join(f"{pad}  <li>{x}</li>\n" for x in items) + f"{pad}</ul>\n"
if ACCESS_ON:
    wheres = list(dict.fromkeys(g["where"] for g in ACCESS["gaps"]))
    gaps = "".join(f'    <h3>{e(w)}</h3>\n' + ul(f'{e(g["text"])} <span class="when">Found {day(g["found"])}.</span>' for g in ACCESS["gaps"] if g["where"] == w) for w in wheres)
    listed = ('    <p>These are the main gaps found so far. Each gap leaves this list when its fix is published' + (', and the fix is named under <a href="../changes/">What changed</a>' if CHANGES_ON else "") + '.</p>\n') if gaps else "    <p>None is known today.</p>\n"
    site_page("accessibility", "Accessibility", "What was checked, what works, and what falls short today.",
              f"How {cfg['name']} was checked for accessibility, what works, the known gaps, and how to report a barrier.",
              f'  <p>{e(ACCESS["goal"])}</p>\n'
              + sec("checked", "How it was checked", ul(e(x) for x in ACCESS["method"]) + f'    <p>{e(ACCESS["scope"])}</p>\n    <p class="when">Latest check: {day(ACCESS["checked"])}.</p>\n')
              + sec("works", "What works", ul(e(x) for x in ACCESS["works"]))
              + sec("gaps", "Known gaps", listed + gaps)
              + sec("report", "Report a barrier", report_line("Something here keeps you from learning?", "") or "    <p>Tell the person who gave you this link.</p>\n"))
else: drop_page("accessibility")
if CHANGES_ON:
    rows, label = changes_sorted(), {c["slug"]: c["title"] for c in CATS} | {"site": "Whole site"}
    days = list(dict.fromkeys(r["date"] for r in rows))
    earlier = (f' Earlier changes are in <a href="{e(SOURCE["url"].rstrip("/"))}/commits/main">the public history on GitHub</a>.' if SOURCE and SOURCE.get("url", "").startswith("https://github.com/") else "")
    site_page("changes", "What changed", "What a learner would notice, by date, newest first.",
              f"What changed on {cfg['name']}, by date: New lessons, fixes, and pages.",
              f'  <p class="when">This list starts on {day(CHANGES["since"])}.{earlier}</p>\n'
              + "".join(f'  <section aria-labelledby="d-{d}">\n    <h2 id="d-{d}">{day(d)}</h2>\n' + ul(f'{e(label[r["where"]])}: {tongue(r["text"], r["where"])}' for r in rows if r["date"] == d) + "  </section>\n" for d in days))
else: drop_page("changes")
# /schools/: what a school's technician asks before allowing a site. The addresses come from each published tool page's
# own Content-Security-Policy (REACH, checked above), so the page says what the pages themselves enforce.
SCHOOLS_CHECKED = "2026-12-23"   # the day the fixed sentences below were last checked against the pages
def reaches(t): return bool(REACH[t["slug"]][0]) or any(h for _, h in REACH[t["slug"]][1])
own = [c["title"] for c in CATS if tools_in(c["slug"]) and not any(reaches(t) for t in tools_in(c["slug"]))]
def reach_line(t):
    main, extras = REACH[t["slug"]]
    out = f'{e(t["name"])}: ' + (oxford([f"<code>{e(h)}</code>" for h in main]) if main else "no outside address") + "."
    for x, h in extras:
        out += f' Its second download ({e(x.get("label") or Path(x["file"]).name)}) reaches ' + (oxford([f"<code>{e(h2)}</code>" for h2 in h]) if h else "no outside address") + "."
    return out
others = [reach_line(t) for t in cfg["tools"] if reaches(t)]
host, backup = urlsplit(SITE).hostname, "tool4that.github.io"
site_page("schools", "For schools", "Facts for the person who looks after a school's network and computers.",
          f"What {cfg['name']} needs from a school network: One address, nothing to install, and what stays on the computer.",
          sec("allow", "One address to allow", ul([
              f'Allow <code>{e(host)}</code> over HTTPS (port 443). A backup copy of the site is at <code>{backup}</code>.',
              (f'Every {oxford([e(x) for x in own])} page loads all of its parts from that one address.' if own else "Each tool names the addresses it reaches in its own policy."),
              "Each page carries a Content-Security-Policy that lists every address its own code may load from or send to, and the browser blocks the rest.",
              "Cloudflare, the host, also asks the browser to report failed connections to <code>a.nel.cloudflare.com</code>. The site works with that address blocked.",
              "Links to official documentation and to GitHub open other sites. The lessons read without them; a few labs ask for a virtual machine, which is set up separately.",
              ]) + ("    <p>These tools reach other addresses, which their policies name:</p>\n" + ul(others) if others else ""))
          + sec("install", "Nothing to install", ul([
              "The tools run in the browser, free of accounts, sign-ins, extensions, and plug-ins.",
              "The pages are free of ads, analytics, trackers, and cookies.",
              "The site is served by Cloudflare Pages, and its backup by GitHub Pages. Like any web host, each sees the request for a page.",
              "Chop Lab asks for the microphone when a learner presses Mic, and the audio stays on the device."]))
          + sec("stays", "What stays on the computer", ul([
              "Progress is saved in the browser's own storage for this site (localStorage; Chop Lab also uses IndexedDB), on that computer and browser profile alone.",
              "Clearing the site's data in the browser clears that progress. So does a computer that wipes its profile at sign-out.",
              'To carry Cybersecurity results to another computer, a learner opens any Cyber tool, chooses "Copy my progress code" under My Stats in its menu, and adds the code in Record on the other computer. A coach reads codes in Team Roster.',
              "A progress code holds results (right, or to retry), how each was reached (tries, hints, repeats, and a rough time), and Baseline results. It carries no name.",
              'To move the whole Defense Ladder course, a learner uses "Save everything to a file" on the first computer, then "Load from a file" on the other.']))
          + sec("offline", "Offline, from a file", ul([
              "Each tool is one HTML file. Its card has a Download button, and the file opens from a disk or a shared folder.",
              "A tool that loads everything from this site runs offline from that file.",
              "Each card shows the file's SHA-256, on some pages under Details. Compare it with <code>certutil -hashfile FILE SHA256</code> (Windows), <code>shasum -a 256 FILE</code> (Mac), or <code>sha256sum FILE</code> (Linux).",
              "A file opened from a disk keeps its progress apart from the website's."]))
          + sec("browsers", "Browsers", ul([
              "The December 2026 reviews ran in Microsoft Edge, which shares its engine with Google Chrome. Firefox and Safari await a check.",
              ] + (['What was checked for accessibility, and the known gaps, are on <a href="../accessibility/">Accessibility</a>.'] if ACCESS_ON else [])))
          + sec("ask", "Questions", (report_line("Something here is unclear or incorrect?", "") or "    <p>Ask the person who gave you this link.</p>\n") + f'    <p class="when">Facts checked: {day(SCHOOLS_CHECKED)}.</p>\n'))

notfound = head(f"Page not found | {cfg['name']}", "That page doesn't exist.", SITE + "/", SITE + "/og-image.png", chrome=False).replace('<link rel="canonical"', '<meta name="robots" content="noindex">\n<link rel="canonical"') + f"""<body>
<header class="hero"><div class="wrap">{LOGO(SITE + "/")}<h1>That page isn't here.</h1>
<p class="lede"><a href="{SITE}/" style="color:#fff;display:inline-flex;align-items:center;min-height:44px">Back to all tools</a></p></div></header>
{prep.privacy_block()}</body>
</html>
"""
(ROOT / "404.html").write_text(notfound, encoding="utf-8", newline="\n")
# web archives (the Internet Archive's Wayback Machine crawlers) may not capture the site; search engines may
ARCHIVE_BOTS = ["ia_archiver", "archive.org_bot"]
(ROOT / "robots.txt").write_text("".join(f"User-agent: {b}\nDisallow: /\n\n" for b in ARCHIVE_BOTS) + f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8", newline="\n")
latest = max([TODAY] + [t["updated"] for t in cfg["tools"]])
urls = [(SITE + "/", latest), (SITE + "/all/", latest)] + [(f"{SITE}/{c['slug']}/", max([t["updated"] for t in family_tools(c["slug"])] or [TODAY])) for c in OPEN_CATS] + [(f"{SITE}/{s['slug']}/", max(t["updated"] for t in in_series(s["slug"]))) for s in SERIES if in_series(s["slug"])] + [(f"{SITE}/{t['slug']}/", t["updated"]) for t in cfg["tools"]] + ([(SITE + "/give/", max([c["checked"] for c in GIVE["causes"] if c["status"] != "retired" and c.get("checked")] or [None]))] if GIVE_ON else []) + ([(SITE + "/accessibility/", ACCESS["checked"])] if ACCESS_ON else []) + ([(SITE + "/changes/", changes_sorted()[0]["date"])] if CHANGES_ON else []) + [(SITE + "/schools/", SCHOOLS_CHECKED)]
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" if d else f"  <url><loc>{u}</loc></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8", newline="\n")
(ROOT / ".nojekyll").touch()
for t in cfg["tools"]:
    t.pop("_kb", None)
    for x in t.get("extras", []):
        x.pop("_kb", None)
CFG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
for t in cfg["tools"]:
    print(f"{t['slug']:<28} {t['updated']}  {t['sha256']}")
    for x in html_extras(t):
        print(f"{'  + ' + Path(x['file']).name:<28} {x['updated']}  {x['sha256']}")
print(f"hub rebuilt for {SITE}: {len(CATS)} categories, {sum(1 for s in SERIES if in_series(s['slug']))} series, {total} tools")
if GIVE_ON:
    print(f"give page: {sum(c['status'] == 'active' for c in GIVE['causes'])} active and {sum(c['status'] == 'planned' for c in GIVE['causes'])} planned causes, home page shows it as: {SPLASH}")
    for c in GIVE["causes"]:
        if c["status"] != "active": continue   # only an open cause has a link to re-check
        days = (datetime.date.today() - datetime.date.fromisoformat(c["checked"])).days
        if days > GIVE_STALE_DAYS:
            print(f'  reminder: "{c["slug"]}" was last checked {days} days ago; open its link, then update "checked" in give.json')
elif GIVE is not None:
    print("give page: no active or planned cause in give.json, so no page and no links to it")
print("site pages: " + ", ".join(f"/{s}/" for s, _ in SITE_LINKS if s in SITE_ON) + ("" if ACCESS_ON else "; accessibility.json is absent, so no /accessibility/") + ("" if CHANGES_ON else "; changes.json is absent, so no /changes/"))
if ACCESS_ON and (datetime.date.today() - datetime.date.fromisoformat(ACCESS["checked"])).days > ACCESS_STALE_DAYS:
    print(f'  reminder: accessibility.json was last checked on {ACCESS["checked"]}; check the pages again, then update "checked" and the gaps')
print("privacy card: " + ("on, on every hub page (tool pages get it from prepare_tool.py --refresh-nav)" if prep.PN_ON else "off"))
for k, a in ACKS.items():
    print(f'acknowledgement under "{k}": ' + (f'its link_words lead to /give/#{a["give_cause"]}' if ack_open(a) else f'shown without a link: give.json has no open cause "{a["give_cause"]}"'))
