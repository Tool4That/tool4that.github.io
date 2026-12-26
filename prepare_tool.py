#!/usr/bin/env python3
"""Prepare a single-file HTML tool for Tool4That.

Usage:
  py prepare_tool.py SOURCE.html SLUG --name "Tool Name" --description "One or two sentences." [--icon "🔢"]
      [--allow-script URL]          let the page load a library from this exact address (e.g. pdf.js on cdnjs)
      [--accept-runtime-fallback]   accept guarded claude.ai features that fall back when absent
      [--frame-guard]               refuse to run inside another site's frame (tools that read personal data)
      [--allow-connect URL]         let the page fetch data from this exact https address prefix (e.g. an OCR language model)
      [--allow-wasm]                let the page run WebAssembly ('wasm-unsafe-eval'; e.g. an OCR engine)
      [--allow-worker-blob]         let the page start a web worker from a blob: address (e.g. tesseract.js)
      [--allow-connect-data]        add data: to connect-src, so an engine can decode its own embedded WebAssembly (data: never reaches the network)
      [--allow-script-blob]         add blob: to script-src, so a page can run libraries it decodes from its own embedded data blocks, each pinned by --pin-block (an offline edition)
      [--pin-block SHA256]          with --allow-script-blob (required, repeatable): the SHA-256 of one file the page carries as a data block
      [--out NAME]                  write SLUG/NAME (e.g. pfat-offline.html, a second download) instead of SLUG/index.html
      [--category C] [--series S] [--section X]   where the tool sits, when tools.json doesn't list it yet (add_tools.py
                                    passes them; a new Cyber tool prepared by hand needs --category cyber for its site bar)
      [--system S]                  the Cyber tool's system (windows, unix, cisco, all, or none), when tools.json
                                    doesn't give it yet (add_tools.py passes it); it picks the page's system colors
  py prepare_tool.py --refresh-nav [FILE ...]
      bring the site bar, footer block (its links and the privacy card), and system colors of published tool pages
      (every tool page in tools.json when no FILE is named) up to date with tools.json, give.json, site.json, and
      SYS_PALETTE, in place, after a tool is added, renamed, or moved, the palette or a tool's "system" changes, or
      the privacy card's words or its on/off switch change; build_hub.py refuses to build until they are
  py prepare_tool.py --check-codec
      confirm that design/progress-code.js's encode part equals CODE_ENC (the progress code encoder every Cyber
      tool page's site bar carries) byte for byte
  py prepare_tool.py --sys-palette
      print the system colors as one JSON object (systems, labels, palette, and each system's block CSS), so tests
      read their expected values from here
  py prepare_tool.py --names
      print the names ledger as one JSON object ("name": each tool and series slug with its name, "section": each
      section slug with its title), the names that {{name:<slug>}} and {{section:<slug>}} keys in a source become

It swaps every names-ledger key in the page (and in --name and --description) for its name from tools.json first, and
stops on a key tools.json cannot fill. It refuses pages that aren't self-contained or safe. With --allow-script-blob it also reads every element the way a
browser does, decodes every data block (exactly <script type="application/octet-stream" id="vendor-NAME">), and accepts
the page only when each block is one of the --pin-block files, each pinned file and each vendor-* id is present exactly
once, every other element keeps clear of vendor-* ids and octet-stream, and every other non-running script block is JSON-LD.
Otherwise it writes SLUG/index.html (or SLUG/NAME with --out) with:
  - a strict Content Security Policy that pins every inline <script> by SHA-256 (no 'unsafe-inline' scripts)
  - a description, canonical address, link-preview tags, and an emoji icon
  - a small "More free tools at Tool4That" link back to the hub
  - while site.json's privacy_notice is on, the one-time privacy card in the same footer block (see privacy_block)
  - for a tool in a category with a "nav_label" (Cybersecurity: "Cyber", Languages: "Languages"), the site bar right after <body> (see nav_block)
    and a footer link to the category page in place of the hub link
  - for such a tool with a "system", the system colors: one <!-- tool4that:sys --> style block right after the head
    block, holding the palette (SYS_PALETTE, its one home) as --t4t-* tokens for that system (see sys_css)
Re-running is safe: everything it adds sits between tool4that marker comments and is replaced.
Next: add the tool to tools.json, then run build_hub.py. Standard library only.
"""
import argparse, base64, hashlib, html, json, re, sys, urllib.parse
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
SITE = CFG["site"].rstrip("/")

# The names ledger: tools.json holds every visible tool, series, and section name once. Sources write a key in place of
# a name, {{name:<tool or series slug>}} or {{section:<section slug>}}, and preparing a page swaps each key for the
# name before anything else runs, so the policy's hashes cover the names. Slugs are permanent addresses: a rename
# changes the name in tools.json alone, never a slug. An unknown key, or one left in a page, stops the run.
NAME_KEY = re.compile(r"\{\{(name|section):([a-z0-9][a-z0-9/-]*)\}\}")
NAME_LEFT = re.compile(r"\{\{\s*(?:name|section)\s*:")


def name_ledger(cfg=None):
    """{"name": {tool or series slug: name}, "section": {section slug: title}} from tools.json."""
    cfg = cfg or CFG
    names = {t["slug"]: t["name"] for t in cfg.get("tools", [])}
    names.update({s["slug"]: s["title"] for s in cfg.get("series", [])})
    return {"name": names, "section": {s["slug"]: s["title"] for s in cfg.get("sections", [])}}


def name_problems(text, ledger):
    """The keys of text that the ledger lacks, then any key-like text a swap would leave behind."""
    bad = sorted({m.group(0) for m in NAME_KEY.finditer(text) if m.group(2) not in ledger[m.group(1)]})
    rest = NAME_KEY.sub("", text)
    return bad + [rest[m.start():m.start() + 40].split("\n")[0] for m in NAME_LEFT.finditer(rest)][:5]


def resolve_names(text, cfg=None, where="the page", ledger=None):
    """text with every names-ledger key swapped for its name; stops on an unknown key or a malformed one."""
    if "{{" not in text:
        return text
    ledger = ledger or name_ledger(cfg)
    bad = name_problems(text, ledger)
    if bad:
        sys.exit(f"Not written: {where} holds names-ledger keys that tools.json cannot fill: " + ", ".join(bad)
                 + ". Use {{name:<tool or series slug>}} or {{section:<section slug>}} with a slug tools.json lists.")
    return NAME_KEY.sub(lambda m: ledger[m.group(1)][m.group(2)], text)

BLOCKERS = [
    (r'<script\b[^>]*\bsrc\s*=\s*["\']?(?:https?:)?//', "loads a script from another site"),
    (r'<link\b(?=[^>]*rel\s*=\s*["\']?stylesheet)(?=[^>]*href\s*=\s*["\']?(?:https?:)?//)', "loads a stylesheet from another site"),
    (r'@import\s+(?:url\()?\s*["\']?(?:https?:)?//', "imports CSS from another site"),
    (r'<(?:img|iframe|video|audio|source|embed|object)\b[^>]*\bsrc\s*=\s*["\']?(?:https?:)?//', "loads media from another site"),
    (r'\bfetch\s*\(|XMLHttpRequest|new\s+WebSocket|EventSource\s*\(|sendBeacon', "makes network requests"),
    (r'<[a-z][^<>]*\son[a-z]+\s*=\s*["\']', "uses inline event handlers (onclick=...), which the policy blocks"),
    (r'href\s*=\s*["\']\s*javascript:', "uses javascript: links"),
    (r'\beval\s*\(|new\s+Function\s*\(|set(?:Timeout|Interval)\s*\(\s*["\']', "runs code from strings"),
    (r'window\.(?:claude|storage|fs)\b', "uses claude.ai-only artifact features"),
    (r'new\s+(?:Shared)?Worker\s*\(', "starts a web worker (blocked by the policy)"),
]
SCRIPT = re.compile(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", re.I)
SCRIPT_TYPE = re.compile(r"\btype\s*=\s*[\"']?([^\"'\s>]+)", re.I)
RUNS = ("text/javascript", "application/javascript", "module")
MARK = re.compile(r"<!-- tool4that:(head|foot|nav|sys) -->[\s\S]*?<!-- /tool4that:\1 -->\n?")
NAV_MARK = re.compile(r"<!-- tool4that:nav -->[\s\S]*?<!-- /tool4that:nav -->\n?")
SYS_MARK = re.compile(r"<!-- tool4that:sys -->[\s\S]*?<!-- /tool4that:sys -->\n?")
HEAD_END = "<!-- /tool4that:head -->\n"
FOOT_MARK = re.compile(r"<!-- tool4that:foot -->[\s\S]*?<!-- /tool4that:foot -->\n?")
CSP_META = re.compile(r'(<meta http-equiv="Content-Security-Policy" content=")([^"]*)(">)')
# where the site bar goes: right after the real <body ...> tag (one inside a comment, script, or style doesn't count),
# and after any skip links that open the page, so a skip link stays the first stop on the keyboard
RAW_TEXT = re.compile(r"<!--[\s\S]*?(?:-->|$)|<(script|style|textarea|title)\b[^>]*>[\s\S]*?(?:</\1\s*>|$)", re.I)
BODY_TAG = re.compile(r"<body\b[^>]*>", re.I)
SKIP_LINKS = re.compile(r'(?:\s*<a\b[^>]*\bclass\s*=\s*["\'][^"\']*\bskip\b[^"\']*["\'][^>]*>[^<]*</a>)*', re.I)


def nav_at(page):
    """Where the site bar goes in the page, or None when the page has no <body> tag."""
    m = BODY_TAG.search(RAW_TEXT.sub(lambda x: " " * len(x.group(0)), page))
    return SKIP_LINKS.match(page, m.end()).end() if m else None


def head_at(page):
    """Where the head block goes in the page (right after its charset tag, else right after <head>), or None when
    the page has neither. The system-color block follows the head block."""
    m = re.search(r"<meta\s+charset[^>]*>\s*", page, re.I) or re.search(r"<head\b[^>]*>\s*", page, re.I)
    return m.end() if m else None

# ---- The site bar -------------------------------------------------------------------------------------------------
# A category with a "nav_label" in tools.json (Cybersecurity, labelled "Cyber", and Languages) gets a slim bar at the top of
# every one of its tool pages (here) and hub pages (build_hub.py calls nav_block too): the "<label>" link to the
# category page, then one menu per section of the category, in the order tools.json lists the sections (My Stats,
# Learning, Drills, Ranges, and Team on Cyber). A menu lists its section's loose tools, then its series: a series
# shows as one link to its page, or, with "nav_tools": true in tools.json, as its tools (the Ranges menu lists the
# three Ranges). A category without sections (Languages) gets one menu per series with "nav_tools", named after the series
# (Language Frames: Deutsch, Español, and ʻŌlelo Hawaiʻi (preview)); see nav_menus. A category with a "parent" (a trade
# under Skilled trades) adds one last menu that leads to the parent and to each sibling that has a page; see nav_family. A new tool joins its section's menu through its "section" (or its series'), so adding one is a data
# change alone. The current page carries aria-current="page", and its menu's button a mark. Nothing outside the
# category appears. The markup works without script: each menu button is a link to its section's tab on the
# category page (cyber/#my-stats), and on phones (600 px and narrower) one "Menu" link leads there. NAV_CORE (on tool
# and hub pages alike) turns those links into buttons: a click or tap opens a menu; Enter or Space too; Escape closes
# it and returns focus to its button; Up and Down (Home and End) move through its items, and Down or Up on a button
# opens it; Left and Right move between the buttons; a click or tap outside, or Tab past the last item, closes it;
# aria-expanded is true only while its panel shows; on phones the one Menu button opens every section at once. Keys
# pressed in the bar stay away from the tool's shortcuts. Tool pages add NAV_TOOL (links point at SITE from a
# downloaded copy, Copy my progress code, and the bar stays first in <body> when a tool inserts something before it).
# All of it sits in one <!-- tool4that:nav --> block with one style block scoped under #t4t-nav (ids and classes
# t4t-nav-*), so the tool's CSS never reaches it and it never restyles the tool. The closed bar sits low (z-index 1),
# under a tool's own overlays (menus, panes, dialogs); the open one rises to 90, over the tools' sticky headers.
# A bar whose menus carry no NAV_ACTS button (Languages) takes NAV_PAGE_SCRIPT on its tool pages: NAV_SCRIPT without the
# progress code. NAV_SCRIPT, NAV_PAGE_SCRIPT, and NAV_HUB_SCRIPT are each the same text on every page, so each adds one fixed hash to a page's policy,
# and a change to the menus' lists alone never changes a page's hashes (see refresh_nav).
#
# NAV_ACTS: buttons at the end of the menu that lists a tool, on tool pages only, each run by NAV_SCRIPT's
# ACT table (ACT.<action>): (the tool's slug, label, action). Copy my progress code ends the menu that lists Record
# (My Stats). The copy-code button is followed by a status line (role="status", there from the start so screen
# readers announce it) and a hidden read-only box that shows the code when the clipboard is unavailable.
NAV_ACTS = [("record", "Copy my progress code", "copy-code")]
NAV_PHONE = 600  # px: at this width and narrower, the menus fold into one Menu button
NAV_OUT = ('<li class="t4t-nav-out"><span class="t4t-nav-say" role="status"></span><textarea class="t4t-nav-code" readonly hidden'
           ' rows="3" aria-label="Your progress code"></textarea></li>')

# The Cyber progress code's encoder (format CY2, which carries each tool's marks and, per measured item, its mastery
# steps, and in tag 2 Baseline's results; design/progress-code.js documents it and holds the decoder, which reads
# CY1 and CY2, that Record carries). The site bar embeds it byte for byte (about 7,200 bytes; the CY1 encoder
# was 2,732), so its bytes, and with them the bar's policy hash, are the same on every page; `prepare_tool.py
# --check-codec` confirms design/progress-code.js's encode part matches. ES5 only (var, no eval), plain ASCII, and free of the words the Concept
# Codex's page check refuses, since Record carries it.
CODE_ENC = r"""
var T4T_CODE=(function(){var A='0123456789ABCDEFGHJKMNPQRSTVWXYZ',has=Object.prototype.hasOwnProperty;
function mul(x,y){var r=0;y=y||30;while(y){if(y&1)r^=x;y>>=1;x<<=1;if(x&32)x^=37;}return r;}
function check(s,w){var r=0,i;for(i=0;i<s.length;i++)r=mul(r,w)^A.indexOf(s.charAt(i));return A.charAt(mul(r,w));}
function trim(s){return String(s).replace(/0+$/,'');}
function seg(g,s){return typeof g==='number'&&g===Math.floor(g)&&g>=1&&g<=63&&typeof s==='string'&&/^[012]*$/.test(s)&&trim(s).length<=4095;}
function gam(b,v){var s=v.toString(2),i;for(i=1;i<s.length;i++)b.push(0);for(i=0;i<s.length;i++)b.push(s.charAt(i)==='1'?1:0);}
function ac(src,at,len){var lo=0,hi=16777215,pend=0,out=[],v=0,p=0,i,io;
function nx(){return p++<len?src[at+p-1]:0;}
function put(b){out.push(b);for(;pend;pend--)out.push(1-b);}
if(src)for(i=0;i<24;i++)v=v*2+nx();
io={b:function(m,b){var q=m?Math.floor(4096*m[0]/(m[0]+m[1])):2048,mid=lo+Math.floor((hi-lo+1)*q/4096)-1;
if(src)b=v>mid?1:0;
if(b)lo=mid+1;else hi=mid;
if(m){m[b]+=2;if(m[0]+m[1]>128){m[0]=(m[0]+1)>>1;m[1]=(m[1]+1)>>1;}}
for(;;){if(hi<8388608){if(!src)put(0);}else if(lo>=8388608){if(!src)put(1);lo-=8388608;hi-=8388608;v-=8388608;}
else if(lo>=4194304&&hi<12582912){pend++;lo-=4194304;hi-=4194304;v-=4194304;}else break;
lo*=2;hi=hi*2+1;if(src)v=v*2+nx();}
return b;},
n:function(x,top){var z=0,y=1,s,i;
if(src){while(!io.b(null,0))if(++z>12)throw 0;while(z--)y=y*2+io.b(null,0);if(y>top)throw 0;return y;}
s=x.toString(2);for(i=1;i<s.length;i++)io.b(null,0);for(i=0;i<s.length;i++)io.b(null,+s.charAt(i));return x;},
end:function(){pend++;put(lo<4194304?0:1);return out;}};
return io;}
function mk(n){var a=[];while(n--)a.push([1,1]);return a;}
function items(io,segs,d,known){var T=mk(3),R=mk(3),Me=mk(2),F=mk(2),H=mk(12),Cl=mk(6),B=mk(6),N=mk(6),Hr=mk(12),K,j,g=0,n,i,s,x,sg,dg,hw,ps,pm,pf,ph,pc,pb,pn,pq,t,c,h,f,z=!segs.length,u=0;
d=io.n(d,63);if(d>4)throw 1;
K=io.n(segs.length,63);
for(j=0;j<K;j++){sg=segs[j]||[0,'',[]];g+=io.n(sg[0]-g,63);if(g>63)throw 0;
n=io.n(sg[1].length,4095);if(known&&has.call(known,g)&&n>known[g]+256||z&&(u+=n)>8191)throw 0;
dg='';hw=[];ps=0;pm=1;pf=1;ph=0;pc=0;pb=0;pn=0;pq=0;
for(i=0;i<n;i++){s=+sg[1].charAt(i)||0;x=sg[2][i];
s=io.b(T[ps],s?1:0)?(io.b(R[ps],s>1?1:0)?2:1):0;ps=s;dg+=s;
if(!s){hw.push(0);continue;}
x=typeof x==='number'&&x===Math.floor(x)&&x>0&&x<=(s>1?72:12)?x:0;
if(!io.b(Me[pm],x?1:0)){pm=0;hw.push(0);continue;}
pm=1;x-=1;
if(s>1){t=x%3;c=(x-t)/3%3;h=(x-x%9)/9%4;f=x<36?0:1;
f=io.b(F[pf],f);pf=f;
h=io.b(H[ph],h?1:0)?(io.b(H[4+ph],h>1?1:0)?(io.b(H[8+ph],h>2?1:0)?3:2):1):0;ph=h;
c=d>3?2:io.b(Cl[pc],c?1:0)?(io.b(Cl[3+pc],c>1?1:0)?2:1):0;pc=c;
t=d<3&&io.b(B[pb],t?1:0)?(d<2&&io.b(B[3+pb],t>1?1:0)?2:1):0;pb=t;
hw.push(1+t+3*c+9*h+36*f);}
else{h=x%4;c=(x-h)/4;
c=io.b(N[pn],c?1:0)?(io.b(N[3+pn],c>1?1:0)?2:1):0;pn=c;
h=d<4&&io.b(Hr[pq],h?1:0)?(io.b(Hr[4+pq],h>1?1:0)?(io.b(Hr[8+pq],h>2?1:0)?3:2):1):0;pq=h;
hw.push(1+h+4*c);}}
if(!/[12]$/.test(dg))throw 0;
segs[j]=[g,dg,hw];}
return d;}
function build(rec,how,extra,d){var b=[],gs=[],ss=[],segs=[],k,i,io,p=0,o='',u=0;
for(k in rec)if(has.call(rec,k)&&/^[1-9]\d?$/.test(k)&&seg(+k,rec[k])&&trim(rec[k]))gs.push(+k);
gs.sort(function(x,y){return x-y;});
for(i=0;i<gs.length&&(u+=trim(rec[gs[i]]).length)<8192;i++)segs.push([gs[i],trim(rec[gs[i]]),how&&has.call(how,gs[i])&&how[gs[i]]||[]]);
if(segs.length){io=ac();items(io,segs,d);ss.push([1,io.end()]);}
for(k in extra)if(has.call(extra,k)&&/^[1-9]\d?$/.test(k)&&+k>1&&+k<64&&extra[k]&&extra[k].length<131071)ss.push([+k,extra[k]]);
ss.sort(function(x,y){return x[0]-y[0];});
if(ss.length)gam(b,ss.length+1);
for(i=0;i<ss.length;i++){gam(b,ss[i][0]-p);p=ss[i][0];gam(b,ss[i][1].length+1);b=b.concat(ss[i][1]);}
while(b.length%5)b.push(0);
for(i=0;i<b.length;i+=5)o+=A.charAt(b[i]*16+b[i+1]*8+b[i+2]*4+b[i+3]*2+b[i+4]);
return 'CY2-'+o+check('2'+o)+check('2'+o,29);}
function encode(rec,how,extra){var d=1,c=build(rec,how,extra,d);while(c.length>1818&&d<4)c=build(rec,how,extra,++d);return c;}
function group(c){return c.slice(0,4)+c.slice(4).replace(/(.{10})(?=.)/g,'$1 ');}
function rec(key,raw){var o;try{o=JSON.parse(raw);}catch(e){return null;}
return o&&o.v===1&&typeof o.k==='string'&&'t4t.done.'+o.k===key&&seg(o.g,o.s)?{g:o.g,s:trim(o.s),k:o.k}:null;}
function held(raw){var o,h,k,out={};try{o=JSON.parse(raw);}catch(e){return out;}h=o&&o.v===1?o.held:null;
if(h&&typeof h==='object')for(k in h)if(has.call(h,k)&&/^[1-9]\d?$/.test(k)&&seg(+k,h[k])&&trim(h[k]))out[k]=trim(h[k]);return out;}
function max(a,b){var o='',i,x,y,n=Math.max(a.length,b.length);for(i=0;i<n;i++){x=a.charAt(i)||'0';y=b.charAt(i)||'0';o+=x>y?x:y;}return trim(o);}
function cap(x,top){return typeof x==='number'&&x>=0&&x===Math.floor(x)?(x>top?top:x):-1;}
function pack(s,e){var n,w,h,c,t;if(!e||typeof e!=='object')return 0;
n=cap(e[0],3);w=cap(e[1],2);h=cap(e[2],3);c=cap(e[4],2);t=cap(e[5],2);
if(n<0||w<0||h<0||c<0||t<0||cap(e[3],1)<0)return 0;
if(e[3])h=3;
return s==='2'?(w?1+t+3*c+9*h+(w<2?36:0):0):s==='1'&&!w&&n?1+h+4*(n-1):0;}
function how(g,k,d,raw){var o,m,out=[],i;try{o=JSON.parse(raw);}catch(e){return out;}
m=o&&o.v===1&&o.g===g&&o.k===k?o.m:null;
if(m&&typeof m==='object')for(i=0;i<d.length;i++)out.push(has.call(m,i)?pack(d.charAt(i),m[i]):0);
return out;}
function heldHow(raw){var o,h,k,out={};try{o=JSON.parse(raw);}catch(e){return out;}h=o&&o.v===1?o.held:null;
if(h&&typeof h==='object')for(k in h)if(has.call(h,k)&&/^[1-9]\d?$/.test(k)&&h[k]&&typeof h[k].length==='number')out[k]=h[k];return out;}
function collect(ls){var r={},by={},bad={},hw={},clash=false,i,k,v,h,hh,g,raw,p,n=ls.length;
for(i=0;i<n;i++){k=ls.key(i);if(k==null||k==='t4t.done.held'||!/^t4t\.done\.[a-z0-9.-]+$/.test(k))continue;v=rec(k,ls.getItem(k));if(!v)continue;
if(has.call(by,v.g)){clash=true;bad[v.g]=1;}else{by[v.g]=v.k;r[v.g]=v.s;}}
for(g in bad)if(has.call(bad,g)){delete r[g];delete by[g];}
h=held(ls.getItem('t4t.done.held'));hh=heldHow(ls.getItem('t4t.mastery.held'));
for(g in h)if(has.call(h,g)&&!has.call(bad,g)){if(has.call(r,g))r[g]=max(r[g],h[g]);else{r[g]=h[g];if(has.call(hh,g))hw[g]=hh[g];}}
for(g in by)if(has.call(by,g)){raw=ls.getItem('t4t.mastery.'+by[g]);if(raw!=null)hw[g]=how(+g,by[g],r[g],raw);}
p=pl(ls);return {rec:r,how:hw,clash:clash,place:p?p.bits:null,placeN:p?p.n:0};}
function pl(ls){var K=['windows','unix','cisco'],b=[0,0],t=[],n=0,i,j,o,a,x;
function put(v,w){for(var k=w-1;k>=0;k--)b.push(v>>k&1);}
for(i=0;i<3;i++){o=null;try{o=JSON.parse(ls.getItem('t4t.place.'+K[i]));}catch(e){}
if(!o||o.v!==1||o.k!==K[i]||!(o.b===0||o.b===1||o.b===2)||!(o.r===0||o.r===1||o.r===2||o.r===3||o.r===4)||!(o.a instanceof Array)){b.push(0);continue;}
a=[];for(j=0;j<o.a.length&&a.length<4;j++){x=o.a[j];if(typeof x==='number'&&x===Math.floor(x)&&x>=0&&x<=127&&a.indexOf(x)<0)a.push(x);}
b.push(1);put(o.b,2);put(a.length,3);for(j=0;j<a.length;j++)put(a[j],7);t.push(o.r);n++;}
for(i=0;i<t.length;i++)put(t[i],3);return n?{bits:b,n:n}:null;}
function place(ls){var p=pl(ls);return p?p.bits:null;}
return {A:A,mul:mul,check:check,trim:trim,encode:encode,group:group,rec:rec,held:held,max:max,how:how,heldHow:heldHow,collect:collect,place:place,ac:ac,items:items};})();
"""

# GATHER: each Cyber tool save from before the progress code, and the record (t4t.done.<k>) that tool writes once it
# opens after the update. When a save is here without its record, Copy my progress code says to open Record
# once, which gathers that earlier work. It changes only when a tool with an older save joins (out with --refresh-nav).
GATHER = {
    "defense-ladder-v1": "t4t.done.defense-ladder",
    "lockdown-drills-windows11-v1": "t4t.done.lockdown-drills.windows-11",
    "lockdown-drills-windows-server-v1": "t4t.done.lockdown-drills.windows-server",
    "lockdown-drills-debian-family-v1": "t4t.done.lockdown-drills.debian-family",
    "lockdown-drills-ubuntu-v1": "t4t.done.lockdown-drills.debian-family",
    "lockdown-drills-linux-mint-v1": "t4t.done.lockdown-drills.debian-family",
    "lockdown-drills-freebsd-v1": "t4t.done.lockdown-drills.freebsd",
    "lockdown-drills-cisco-v1": "t4t.done.lockdown-drills.cisco-ios",
    "lockdown-range-windows-v3": "t4t.done.lockdown-range.windows",
    "lockdown-range-linux-v3": "t4t.done.lockdown-range.linux",
    "lockdown-range-cisco-v2": "t4t.done.lockdown-range.cisco-ios",
    "netdrills.cli2.done": "t4t.done.net-drills.ios-cli-lab",
    "netdrills.tickets.due": "t4t.done.net-drills.trouble-tickets",
}

# The bar is the hub header's navy (#13223A light, #0B1320 dark: the hub's --ink and its dark .hero) with white text,
# so on the hub pages bar and header read as one block. Its row items are at least 44 px tall. Menu panels keep a
# light (or dark) sheet of their own. --t4t-nav-ring is the focus ring on the navy (8:1 and more); panel items keep
# --t4t-nav-link as theirs.
NAV_CSS = (
    "#t4t-nav,#t4t-nav *,#t4t-nav *::before,#t4t-nav *::after{all:revert;box-sizing:border-box}"
    "#t4t-nav{--t4t-nav-bg:#13223A;--t4t-nav-on:#FFFFFF;--t4t-nav-ring:#8CC4F2;--t4t-nav-hov:#22375A;--t4t-nav-here:#1E3557;"
    "--t4t-nav-exp:#2B4A78;--t4t-nav-edge:#7F93AD;--t4t-nav-mark:#3CC48F;"
    "--t4t-nav-panel:#FFFFFF;--t4t-nav-field:#F4F6F8;--t4t-nav-ink:#17212B;--t4t-nav-muted:#4A5868;--t4t-nav-line:#B9C4CF;"
    "--t4t-nav-link:#1F5C9E;--t4t-nav-hover:#EBF0F5;--t4t-nav-cur:#DFE9F5;color-scheme:light;"
    "display:block;position:relative;z-index:1;margin:0;padding:0;background:var(--t4t-nav-bg);color:var(--t4t-nav-on);"
    "border:0;font:400 1rem/1.4 system-ui,-apple-system,\"Segoe UI\",Roboto,Arial,sans-serif;"
    "text-align:left;letter-spacing:normal;text-transform:none;user-select:auto;-webkit-user-select:auto}"
    # raised only while a menu is open (NAV_CORE sets the class)
    "#t4t-nav.t4t-nav-open{z-index:90}"
    "@media (prefers-color-scheme:dark){:root:not([data-theme=\"light\"]) #t4t-nav{--t4t-nav-bg:#0B1320;--t4t-nav-hov:#18273D;--t4t-nav-here:#15243A;"
    "--t4t-nav-exp:#22395A;--t4t-nav-panel:#18222D;--t4t-nav-field:#121A23;"
    "--t4t-nav-ink:#E2E9F0;--t4t-nav-muted:#A3B1C0;--t4t-nav-line:#3A4B5D;--t4t-nav-link:#8CC4F2;--t4t-nav-hover:#202D3B;--t4t-nav-cur:#26384B;color-scheme:dark}}"
    ":root[data-theme=\"dark\"] #t4t-nav{--t4t-nav-bg:#0B1320;--t4t-nav-hov:#18273D;--t4t-nav-here:#15243A;--t4t-nav-exp:#22395A;"
    "--t4t-nav-panel:#18222D;--t4t-nav-field:#121A23;--t4t-nav-ink:#E2E9F0;--t4t-nav-muted:#A3B1C0;"
    "--t4t-nav-line:#3A4B5D;--t4t-nav-link:#8CC4F2;--t4t-nav-hover:#202D3B;--t4t-nav-cur:#26384B;color-scheme:dark}"
    "#t4t-nav .t4t-nav-in{display:flex;align-items:center;gap:6px;min-height:56px;margin:0;padding:6px 16px}"
    "#t4t-nav a{color:var(--t4t-nav-link);text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px;border-radius:3px}"
    "#t4t-nav a:hover{text-decoration-thickness:2px}"
    "#t4t-nav a:focus-visible,#t4t-nav button:focus-visible,#t4t-nav textarea:focus-visible{outline:3px solid var(--t4t-nav-link);outline-offset:2px}"
    # the row on the navy: the Cyber link, the menu buttons, and the phone's Menu button
    "#t4t-nav .t4t-nav-top,#t4t-nav .t4t-nav-t,#t4t-nav .t4t-nav-mb{display:flex;align-items:center;gap:7px;min-height:44px;margin:0;padding:0 14px;"
    "border:1px solid transparent;border-radius:8px;background:none;color:var(--t4t-nav-on);font:inherit;font-weight:600;"
    "text-decoration:none;cursor:pointer}"
    "#t4t-nav .t4t-nav-top{flex:none;margin:0 6px 0 0;padding:0 12px;font-size:1.0625rem;font-weight:800}"
    "#t4t-nav .t4t-nav-top:focus-visible,#t4t-nav .t4t-nav-t:focus-visible,#t4t-nav .t4t-nav-mb:focus-visible{outline:3px solid var(--t4t-nav-ring);outline-offset:2px}"
    "#t4t-nav .t4t-nav-top:hover,#t4t-nav .t4t-nav-t:hover,#t4t-nav .t4t-nav-mb:hover{background:var(--t4t-nav-hov);text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:4px}"
    "#t4t-nav .t4t-nav-gs{display:flex;flex-wrap:wrap;align-items:center;gap:4px;margin:0;padding:0;list-style:none}"
    "#t4t-nav .t4t-nav-g{display:block;position:relative;margin:0;padding:0}"
    "#t4t-nav button.t4t-nav-t::after,#t4t-nav button.t4t-nav-mb::after{content:\"\\25BE\";content:\"\\25BE\"/\"\";font-size:1em;line-height:1}"
    "#t4t-nav button[aria-expanded=\"true\"]::after{content:\"\\25B4\";content:\"\\25B4\"/\"\"}"
    "#t4t-nav .t4t-nav-t[aria-expanded=\"true\"],#t4t-nav .t4t-nav-mb[aria-expanded=\"true\"]{background:var(--t4t-nav-exp);border-color:var(--t4t-nav-edge)}"
    # the current page's group (and the Cyber link on the Cyber page): a lighter fill and a green line under it
    "#t4t-nav .t4t-nav-here>.t4t-nav-t,#t4t-nav .t4t-nav-top[aria-current]{background:var(--t4t-nav-here);box-shadow:inset 0 -3px 0 var(--t4t-nav-mark)}"
    "#t4t-nav .t4t-nav-h,#t4t-nav .t4t-nav-mb{display:none}"
    "#t4t-nav .t4t-nav-panel{display:none;position:absolute;top:calc(100% + 6px);left:0;width:max-content;min-width:14rem;"
    "max-width:min(22rem,calc(100vw - 16px));max-height:calc(100vh - 72px);max-height:calc(100dvh - 72px);overflow:auto;"
    "overscroll-behavior:contain;margin:0;padding:6px;list-style:none;background:var(--t4t-nav-panel);color:var(--t4t-nav-ink);"
    "border:1px solid var(--t4t-nav-line);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.25)}"
    "#t4t-nav .t4t-nav-panel.t4t-nav-on{display:block}"
    "#t4t-nav .t4t-nav-panel ul{display:block;margin:0;padding:0;list-style:none}"
    "#t4t-nav .t4t-nav-panel li{display:block;margin:0;padding:0}"
    "#t4t-nav .t4t-nav-panel a,#t4t-nav .t4t-nav-panel button{display:block;width:100%;min-height:44px;margin:0;padding:11px 12px;border:0;"
    "border-radius:5px;background:none;color:var(--t4t-nav-ink);font:inherit;text-align:left;text-decoration:none;cursor:pointer}"
    "#t4t-nav .t4t-nav-panel a:hover,#t4t-nav .t4t-nav-panel button:hover{background:var(--t4t-nav-hover);text-decoration:underline}"
    "#t4t-nav .t4t-nav-panel a[aria-current]{font-weight:700;background:var(--t4t-nav-cur);box-shadow:inset 3px 0 0 var(--t4t-nav-link)}"
    "#t4t-nav .t4t-nav-more{margin-top:6px;padding-top:6px;border-top:1px solid var(--t4t-nav-line)}"
    # the copy-code status line and code box fill the panel's width without widening it (width 0, min-width 100%)
    "#t4t-nav .t4t-nav-say:not(:empty){display:block;width:0;min-width:100%;padding:2px 10px 6px;font-size:.875rem;"
    "line-height:1.4;color:var(--t4t-nav-muted)}"
    "#t4t-nav .t4t-nav-code{display:block;width:0;min-width:100%;margin:2px 0 4px;padding:6px 8px;border:1px solid var(--t4t-nav-line);"
    "border-radius:5px;background:var(--t4t-nav-field);color:var(--t4t-nav-ink);font:400 .8125rem/1.5 ui-monospace,\"SF Mono\",Consolas,"
    "\"DejaVu Sans Mono\",monospace;white-space:pre-wrap;overflow-wrap:normal;word-break:normal;resize:none}"
    "#t4t-nav .t4t-nav-code[hidden]{display:none}"
    # phones: one Menu button opens every section at once, each under its name
    f"@media (max-width:{NAV_PHONE}px){{"
    "#t4t-nav .t4t-nav-in{position:relative}"
    "#t4t-nav .t4t-nav-mb{display:flex;margin:0 0 0 auto;border-color:var(--t4t-nav-edge)}"
    "#t4t-nav .t4t-nav-t{display:none}"
    "#t4t-nav .t4t-nav-gs{display:none;position:absolute;top:calc(100% - 2px);right:8px;width:max-content;min-width:15rem;"
    "max-width:calc(100vw - 16px);max-height:calc(100vh - 72px);max-height:calc(100dvh - 72px);overflow:auto;overscroll-behavior:contain;"
    "padding:6px;background:var(--t4t-nav-panel);border:1px solid var(--t4t-nav-line);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.25)}"
    "#t4t-nav.t4t-nav-mopen .t4t-nav-gs{display:block}"
    "#t4t-nav .t4t-nav-h{display:block;margin:10px 10px 2px;font-size:.8125rem;font-weight:700;color:var(--t4t-nav-muted)}"
    "#t4t-nav .t4t-nav-g:first-child .t4t-nav-h{margin-top:4px}"
    "#t4t-nav .t4t-nav-panel{display:block;position:static;width:auto;min-width:0;max-width:none;max-height:none;overflow:visible;"
    "padding:0;border:0;box-shadow:none}}"
    # Cyber PUG's own toolbar cancels the page's 20px/16px padding with a negative margin, so the bar does the same
    "body[data-doc=\"pug\"]>#t4t-nav{margin:-20px -16px 20px}"
    "@media (forced-colors:active){#t4t-nav .t4t-nav-here>.t4t-nav-t,#t4t-nav .t4t-nav-top[aria-current]{border-bottom:3px solid CanvasText}}"
    "@media print{#t4t-nav{display:none!important}}"
)

# NAV_CORE: the menus' behavior, the same text on tool pages (inside NAV_SCRIPT) and hub pages (NAV_HUB_SCRIPT). ES5.
# It finds the bar, turns each menu's link and the phone's Menu link into buttons, and keeps one menu open at a time.
# G holds each menu ({b: button, p: panel, g: its list item}); `after` holds functions run after every change (NAV_TOOL
# adds one that clears the copy-code line once its button hides).
NAV_CORE = (
    "var w=document.getElementById('t4t-nav'),gs=w&&w.querySelector('.t4t-nav-gs');if(!gs)return;"
    "var G=[],cur=null,mopen=false,mb=null,after=[],i,p,t,"
    f"mq=window.matchMedia?window.matchMedia('(max-width:{NAV_PHONE}px)'):null;"
    "function narrow(){return !!(mq&&mq.matches);}"
    "function btn(a){var b=document.createElement('button');b.type='button';b.className=a.className;b.textContent=a.textContent;"
    "a.parentNode.replaceChild(b,a);return b;}"
    "t=gs.querySelectorAll('.t4t-nav-t');"
    "for(i=0;i<t.length;i++){p=t[i].parentNode;if(p.querySelector('.t4t-nav-panel')){G.push({g:p,p:p.querySelector('.t4t-nav-panel'),b:btn(t[i])});"
    "G[G.length-1].b.setAttribute('aria-controls',G[G.length-1].p.id);}}"
    "t=w.querySelector('.t4t-nav-mb');if(t){mb=btn(t);mb.setAttribute('aria-controls',gs.id);}"
    "function sync(){var i,on;for(i=0;i<G.length;i++){on=G[i]===cur;G[i].b.setAttribute('aria-expanded',on?'true':'false');"
    "G[i].p.classList.toggle('t4t-nav-on',on);}"
    "if(mb)mb.setAttribute('aria-expanded',mopen?'true':'false');w.classList.toggle('t4t-nav-mopen',mopen);"
    "w.classList.toggle('t4t-nav-open',!!cur||mopen);for(i=0;i<after.length;i++)after[i]();}"
    "function shut(f){var b=cur?cur.b:mb;if(!cur&&!mopen)return false;cur=null;mopen=false;sync();if(f&&b)b.focus();return true;}"
    "function open(g){cur=g;mopen=false;sync();}"
    "sync();"
    "if(mq){t=function(){shut(false);};if(mq.addEventListener)mq.addEventListener('change',t);else if(mq.addListener)mq.addListener(t);}"
    "function group(x){for(var i=0;i<G.length;i++)if(G[i].g.contains(x))return G[i];return null;}"
    "function items(r){var l=r.querySelectorAll('a[href],button'),o=[],i;for(i=0;i<l.length;i++)if(l[i].getClientRects().length)o.push(l[i]);return o;}"
    "w.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('button'),i;if(!b)return;"
    "if(b===mb){cur=null;mopen=!mopen;sync();return;}"
    "for(i=0;i<G.length;i++)if(G[i].b===b){if(cur===G[i])shut(false);else open(G[i]);return;}});"
    "w.addEventListener('keydown',function(e){var k=e.key,x=e.target,g=group(x),r=null,first=false,l,n,i;"
    "if(k==='Escape'){if(shut(true))e.preventDefault();}"
    "else if(x.tagName!=='TEXTAREA'){"
    "if(narrow()){if(x===mb&&(k==='ArrowDown'||k==='ArrowUp')){cur=null;mopen=true;sync();r=gs;first=true;}else if(mopen&&gs.contains(x))r=gs;}"
    "else if(g){if(x===g.b&&(k==='ArrowDown'||k==='ArrowUp')){open(g);r=g.p;first=true;}else if(cur===g&&x!==g.b)r=g.p;"
    "if(k==='ArrowRight'||k==='ArrowLeft'){n=G[(G.indexOf(g)+(k==='ArrowRight'?1:G.length-1))%G.length];if(cur)open(n);n.b.focus();e.preventDefault();}}"
    "if(r&&(k==='ArrowDown'||k==='ArrowUp'||k==='Home'||k==='End')){l=items(r);if(l.length){i=l.indexOf(x);"
    "i=first?(k==='ArrowUp'?l.length-1:0):k==='Home'?0:k==='End'?l.length-1:k==='ArrowDown'?(i+1)%l.length:(i<=0?l.length-1:i-1);"
    "l[i].focus();e.preventDefault();}}}"
    "e.stopPropagation();});"
    "w.addEventListener('keyup',function(e){e.stopPropagation();});"
    "function inside(x){return cur?cur.g.contains(x):mopen?gs.contains(x)||(mb&&mb.contains(x)):true;}"
    "function away(e){if(!inside(e.target))shut(false);}"
    "document.addEventListener('pointerdown',away,true);document.addEventListener('click',away,true);"
    "w.addEventListener('focusout',function(e){if(e.relatedTarget&&!inside(e.relatedTarget))shut(false);});"
)
NAV_HUB_SCRIPT = "(function(){" + NAV_CORE + "})();"

# NAV_ONLINE points a downloaded copy's links at the site; NAV_FIRST keeps the bar first in <body>.
NAV_ONLINE = (
    "var b=w.getAttribute('data-t4t-nav-base');"
    "function online(){var l=document.querySelectorAll('#t4t-nav a[href],a.t4t-nav-home'),i;"
    "for(i=0;i<l.length;i++)l[i].href=new URL(l[i].getAttribute('href'),b).href;}"
    "if(location.protocol==='file:'&&b){online();document.addEventListener('DOMContentLoaded',online);}"
)
NAV_FIRST = (
    "function place(){var r=document.body.firstElementChild;while(r&&r!==w&&r.matches('a.skip'))r=r.nextElementSibling;"
    "if(r!==w)document.body.insertBefore(w,r);}"
    "place();new MutationObserver(place).observe(document.body,{childList:true});"
)
NAV_PAGE_SCRIPT = "(function(){" + NAV_CORE + NAV_ONLINE + NAV_FIRST + "})();"

NAV_SCRIPT = (
    "(function(){" + NAV_CORE + NAV_ONLINE +
    "var say=w.querySelector('.t4t-nav-say'),box=w.querySelector('.t4t-nav-code'),cbtn=w.querySelector('[data-t4t-nav-act=\"copy-code\"]');"
    "function tell(t){if(say)say.textContent=t;}"
    "function vis(){return !!(cbtn&&cbtn.getClientRects().length);}"
    "after.push(function(){if(!vis()){tell('');if(box){box.hidden=true;box.value='';}}});"
    + CODE_ENC
    + "var GATHER=" + json.dumps(GATHER, separators=(",", ":")) + ";"
    "var ACT={};"
    # Copy my progress code: every valid t4t.done.* record (and t4t.done.held), with each tool's mastery record
    # (t4t.mastery.<k>, and t4t.mastery.held) and Baseline's results (t4t.place.<system>, in tag 2), as one grouped
    # code on the clipboard, or, when the clipboard is unavailable, selected in the box for Ctrl+C; the status line says
    # what it carries, measured items included, and closes with the Baseline sentence when results ride along
    "ACT['copy-code']=function(){var ls=null,c,g,s,i,ok=0,mi=0,hm=0,n=0,gap=false,fix,tail,code,done,pn,cb=navigator.clipboard,"
    "own=Object.prototype.hasOwnProperty,off='This window keeps saved work switched off, so your code here starts empty. Open a regular window to copy your full code.';"
    "try{ls=window.localStorage;}catch(e){}"
    "if(!ls){tell(off);return;}"
    "try{c=T4T_CODE.collect(ls);for(g in GATHER)if(own.call(GATHER,g)){s=ls.getItem(g);if(s!==null&&s!=='null'&&ls.getItem(GATHER[g])===null)gap=true;}}"
    "catch(e){tell(off);return;}"
    "for(g in c.rec)if(own.call(c.rec,g)&&c.rec[g]){n++;s=c.rec[g];for(i=0;i<s.length;i++){if(s.charAt(i)==='2')ok++;else if(s.charAt(i)==='1')mi++;}}"
    "for(g in c.how)if(own.call(c.how,g)&&c.rec[g])for(i=0;i<c.how[g].length;i++)if(c.how[g][i]>0&&c.rec[g].charAt(i)>'0')hm++;"
    "code=T4T_CODE.group(T4T_CODE.encode(c.rec,c.how,c.place?{2:c.place}:undefined));"
    "fix=c.clash&&gap?'repair your saved results and gather your earlier work into the code':c.clash?'repair your saved results':gap?'gather your earlier work into the code':'';"
    "tail=(fix?' Open {{name:record}} once to '+fix+'.':'')+(location.protocol==='file:'?' This copy keeps its own progress. "
    "Paste the code into {{name:record}} (it opens online) to see it there.':'');"
    "pn=c.placeN?' system'+(c.placeN===1?'':'s'):'';"
    "done=ok+mi?'Copied: '+(ok+mi)+' result'+(ok+mi===1?'':'s')+' from '+n+' tool'+(n===1?'':'s')+' ('+ok+' right, '+mi+' to retry; '+hm+' with mastery measured).'"
    "+(pn?' {{name:baseline}} results for '+c.placeN+pn+' ride along.':'')"
    ":pn?'Copied: {{name:baseline}} results for '+c.placeN+pn+'. Your code fills in as you answer questions and pass checks.'"
    ":'Copied. Your code fills in as you answer questions and pass checks.';"
    "function show(){if(!vis()||!box)return;tell('Selected. Press Ctrl+C (Command+C on a Mac) to copy; on a phone, tap and hold, then Copy.'+tail);"
    "box.value=code;box.hidden=false;box.removeAttribute('readonly');box.focus();box.select();"
    "try{box.setSelectionRange(0,box.value.length);}catch(e){}box.scrollTop=0;box.setAttribute('readonly','');}"
    "tell('');if(box)box.hidden=true;"
    "if(!cb||!cb.writeText){show();return;}"
    "try{cb.writeText(code).then(function(){if(vis())tell(done+tail);},show);}catch(e){show();}};"
    "w.addEventListener('click',function(e){var t=e.target.closest&&e.target.closest('[data-t4t-nav-act]'),f=t&&ACT[t.getAttribute('data-t4t-nav-act')];"
    "if(f){e.preventDefault();f(t);}});"
    + NAV_FIRST + "})();"
)
NAV_SCRIPT = resolve_names(NAV_SCRIPT, where="NAV_SCRIPT")   # the bar's sentences name Record and Baseline from the ledger

# ---- System colors -------------------------------------------------------------------------------------------------
# Every Cyber page shows which system it covers: blue for Windows, purple for Unix-like systems (Linux and FreeBSD),
# orange for Cisco, a three-stripe band for a page of every system, and plain green for a page of none. SYS_PALETTE
# below is the palette's one home. A tool in a category with a "nav_label" names its system in tools.json ("system":
# windows, unix, cisco, all, or none), and its page gets one <!-- tool4that:sys --> style block right after the head
# block, so the page's own CSS, which follows, wins any tie. The block holds the palette as --t4t-* custom properties
# (light values, the dark values in the house theme pattern, more contrast, print, and forced colors), the page's own
# family (--t4t-sys, --t4t-sys-tint, --t4t-sys-edge, --t4t-sys-glow, --t4t-sys-ow, --t4t-page, --t4t-band), one
# [data-t4t-sys="..."] rule per system that sets the same family for an item inside a page, and two shared classes:
# .t4t-chip (a system's name) and .t4t-mark (its letter). A source page reads the tokens with a fallback, var(--t4t-sys,
# <the value it ships with today>), and carries no palette value of its own. A Languages tool covers no computer system,
# so its "system" is "none": its hub pages take the plain green, and its own page keeps its own colors. build_hub.py puts sys_css("none") and its
# card rules on the Cyber hub pages. nav_refresh rebuilds the block, so --refresh-nav carries a palette or mapping
# change to every published page, and build_hub.py refuses to build until it has. The block is a style, so the
# policy's script hashes stay as they are. Every token name starts --t4t- (the site bar's start --t4t-nav-).
# Other files carry a copy of a tool's system or of the names and letters (the manifests, the Concept Codex's and Record's
# page data, and the scripts of the tools in SYS_LABEL_TOOLS): sys_problems, further down, compares each
# with this section and tools.json, and build_hub.py refuses to build while one differs.
SYSTEMS = ("windows", "unix", "cisco", "all", "none")
# key, the name on chips, the letter mark
SYS_LABELS = {"windows": ("Windows", "W"), "unix": ("Unix-like", "U"), "cisco": ("Cisco", "C"), "all": ("Every system", ""), "none": ("", "")}
# short name -> (line or chip or text color on light pages, outline on dark pages, light tint), the brief's values
SYS_PALETTE = {"win": ("#1D5FBF", "#4DA3FF", "#E3EEFB"), "nix": ("#6B3FA0", "#B388FF", "#EDE4F8"), "cis": ("#A84F00", "#FF9F43", "#FDEBD8")}
SYS_GREEN = "#EAF5EA"          # the plain light green page
SYS_SHORT = {"windows": "win", "unix": "nix", "cisco": "cis"}
SYS_ON = ("#FFFFFF", "#0B1118")  # text on a fill of the system color: light theme, dark theme
SYS_WASH, SYS_GLOW = ".08", ".35"  # dark theme: chip and row wash, glow strength
NO_GLOW = "0 0 0 0 transparent"
ANY = ':root:not([data-theme="light"]),:root[data-theme]'  # every theme state, at the weight of the dark rules
# the every-system mark where its stripes are gone (print leaves backgrounds out, forced colors drop gradients):
# a glyph on a plain square
ALL_GLYPH = '.t4t-mark[data-t4t-sys="all"]{background:none}.t4t-mark[data-t4t-sys="all"]::after{content:"\\2261"}'


def _rgb(h):
    return ",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))


def _alias(system):
    """The --t4t-sys* family for one system: what a page (on :root) or an item ([data-t4t-sys]) reads."""
    k = SYS_SHORT.get(system)
    if k:
        return (f"--t4t-sys:var(--t4t-{k});--t4t-sys-tint:var(--t4t-{k}-tint);--t4t-sys-edge:var(--t4t-{k}-edge);"
                f"--t4t-sys-glow:var(--t4t-{k}-glow);--t4t-sys-ow:var(--t4t-ow);--t4t-page:var(--t4t-{k}-page);"
                f"--t4t-band:linear-gradient(var(--t4t-{k}),var(--t4t-{k}))")
    band = "var(--t4t-band3)" if system == "all" else "initial"
    return ("--t4t-sys:initial;--t4t-sys-tint:initial;--t4t-sys-edge:initial;--t4t-sys-glow:initial;--t4t-sys-ow:initial;"
            f"--t4t-page:var(--t4t-green);--t4t-band:{band}")


def sys_css(system):
    """The whole block's CSS for a page of this system (no <style> tags, no newline, the same text on every run)."""
    if system not in SYSTEMS:
        raise ValueError(f"unknown system {system!r}")
    ks = list(SYS_PALETTE)
    const = "".join(f"--t4t-{k}-l:{l};--t4t-{k}-d:{d};--t4t-{k}-t:{t};" for k, (l, d, t) in SYS_PALETTE.items())
    # light: --t4t-ow stays unset, so every edge keeps the width its page gives it today
    light = ("".join(f"--t4t-{k}:var(--t4t-{k}-l);--t4t-{k}-tint:var(--t4t-{k}-t);--t4t-{k}-page:var(--t4t-{k}-t);--t4t-{k}-glow:{NO_GLOW};" for k in ks)
             + f"--t4t-green:{SYS_GREEN};--t4t-on:{SYS_ON[0]};")
    dark = ("".join(f"--t4t-{k}:var(--t4t-{k}-d);--t4t-{k}-tint:rgba({_rgb(SYS_PALETTE[k][1])},{SYS_WASH});--t4t-{k}-page:initial;"
                    f"--t4t-{k}-edge:var(--t4t-{k}-d);--t4t-{k}-glow:0 0 10px rgba({_rgb(SYS_PALETTE[k][1])},{SYS_GLOW});" for k in ks)
            + f"--t4t-green:initial;--t4t-on:{SYS_ON[1]};--t4t-ow:2px")
    paper = ("".join(f"--t4t-{k}:var(--t4t-{k}-l);--t4t-{k}-tint:var(--t4t-{k}-t);--t4t-{k}-page:initial;--t4t-{k}-edge:initial;--t4t-{k}-glow:{NO_GLOW};" for k in ks)
             + f"--t4t-green:initial;--t4t-on:{SYS_ON[0]};--t4t-ow:initial")
    # forced colors: --t4t-<system> and --t4t-on keep their theme values, so the browser forces every use of them (text,
    # borders, fills) the way it forces any page color. As system colors they would stay as written, and a fill of
    # CanvasText under Canvas text loses its label in Chromium, which paints its Canvas plate behind the text.
    forced = ("".join(f"--t4t-{k}-tint:Canvas;--t4t-{k}-page:initial;--t4t-{k}-edge:CanvasText;--t4t-{k}-glow:{NO_GLOW};" for k in ks)
              + "--t4t-green:initial;--t4t-ow:2px")
    more = "--t4t-ow:2px;" + "".join(f"--t4t-{k}-edge:var(--t4t-{k});" for k in ks)
    band3 = "--t4t-band3:linear-gradient(90deg,var(--t4t-win) 0 33.33%,var(--t4t-nix) 33.33% 66.67%,var(--t4t-cis) 66.67% 100%);"
    out = [
        ":root{" + const + light + band3 + f"--t4t-system:{system};" + _alias(system) + "}",
        '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){' + dark + "}}",
        ':root[data-theme="dark"]{' + dark + "}",
        "@media (prefers-contrast:more){:root{" + more.rstrip(";") + "}}",
    ]
    out += [f'[data-t4t-sys="{s}"]{{' + _alias(s) + "}" for s in SYSTEMS]
    out += [
        # two shared parts every Cyber page may use: the system chip (a name) and the system mark (a letter)
        ".t4t-chip{display:inline-block;padding:.05em .55em;border:1.5px solid var(--t4t-sys,currentColor);border-radius:999px;"
        "background:var(--t4t-sys-tint,transparent);color:var(--t4t-sys,inherit);font-size:.78em;font-weight:700;line-height:1.45;"
        "white-space:nowrap;vertical-align:.08em}",
        ".t4t-mark{display:inline-grid;place-items:center;flex:none;width:1.35em;height:1.35em;border:1.5px solid var(--t4t-sys,currentColor);"
        "border-radius:4px;color:var(--t4t-sys,inherit);font:700 .72em/1 system-ui,-apple-system,\"Segoe UI\",Arial,sans-serif}",
        # the mark of an item that covers every system: the three stripes in place of a letter
        '.t4t-mark[data-t4t-sys="all"]{background:var(--t4t-band3);border-color:currentColor}',
        # print and forced colors come last and match the dark rules' weight, so they win in either theme. There the
        # every-system mark shows a glyph, and names, letter marks, and (forced colors) 2px edges carry the system.
        "@media print{" + ANY + "{" + paper + "}" + ALL_GLYPH + "}",
        "@media (forced-colors:active){" + ANY + "{" + forced + "}" + ALL_GLYPH + "}",
    ]
    return "".join(out)


def sys_block(system):
    """The marked block as prepare_tool.py writes it right after its head block."""
    return "<!-- tool4that:sys --><style>" + sys_css(system) + "</style><!-- /tool4that:sys -->\n"


def tool_system(cfg, slug, a=None):
    """The tool's system: the command line's --system when given (add_tools.py passes it before tools.json has the
    tool), else the "system" of its tools.json entry, else None."""
    if a is not None and getattr(a, "system", None):
        return a.system
    return (next((t for t in cfg["tools"] if t["slug"] == slug), None) or {}).get("system")


def sys_palette():
    """--sys-palette: the system colors as one JSON object, so tests read their expected values from here."""
    names = [s for s in SYSTEMS if s in SYS_SHORT]
    pal = {s: dict(zip(("line", "outline", "tint"), SYS_PALETTE[SYS_SHORT[s]])) for s in names}
    for s in names:
        rgb = _rgb(pal[s]["outline"])
        pal[s].update(wash=f"rgba({rgb},{SYS_WASH})", glow=f"0 0 10px rgba({rgb},{SYS_GLOW})")
    print(json.dumps({
        "systems": list(SYSTEMS),
        "labels": {s: {"name": SYS_LABELS[s][0], "letter": SYS_LABELS[s][1]} for s in SYSTEMS},
        "labelsBlock": sys_labels_text(),
        "labelTools": list(SYS_LABEL_TOOLS),
        "short": SYS_SHORT,
        "palette": pal,
        "green": SYS_GREEN,
        "on": {"light": SYS_ON[0], "dark": SYS_ON[1]},
        "wash": float(SYS_WASH),
        "glow": float(SYS_GLOW),
        "css": {s: sys_css(s) for s in SYSTEMS},
    }, indent=2))
    sys.exit(0)


def nav_category(cfg, cat):
    """The category's entry when it carries a site bar ("nav_label"), else None."""
    c = next((c for c in cfg["categories"] if c["slug"] == cat), None)
    return c if c and c.get("nav_label") else None


def name_in_series(t, s):
    """A tool's name as its series' own list shows it: "Deutsch" for "Language Frames: Deutsch" under Language Frames."""
    pre = s["title"] + ": "
    return t["name"][len(pre):] if t["name"].startswith(pre) else t["name"]


def native_names(cfg, cat, text):
    """text as HTML, each language's own name marked with its language, so a screen reader pronounces it properly:
    <span lang="de">Deutsch</span>. The names come from the category's "native_names" in tools.json ({name: language
    tag}); a category without them gives plain escaped text, as before."""
    c = next((c for c in cfg["categories"] if c["slug"] == cat), {})
    names = {html.escape(k, quote=True): v for k, v in (c.get("native_names") or {}).items()}
    out = html.escape(text, quote=True)
    return re.sub("|".join(map(re.escape, names)), lambda m: f'<span lang="{html.escape(names[m.group(0)], quote=True)}">{m.group(0)}</span>', out) if names else out


def nav_menus(cfg, cat, tools):
    """The bar's menus: [(anchor on the category page, title, [(kind, slug, name)])], sections in tools.json order (only
    those with tools). Each lists its loose tools, then its series: ("series", slug, title), or, for a series with
    "nav_tools", its tools. kind is "tool" or "series". A category without sections gets one menu for its loose tools
    and series links ("Tools"), then one per series with "nav_tools", named after the series and leading to its heading
    on the category page (languages/#s-language-frames)."""
    series = [s for s in cfg.get("series", []) if s["category"] == cat]
    in_ser = lambda s: [t for t in tools if t.get("series") == s["slug"]]
    named = lambda s: [("tool", t["slug"], name_in_series(t, s)) for t in in_ser(s)]
    secs = [x for x in cfg.get("sections", []) if x["category"] == cat]
    if not secs:
        items = [("tool", t["slug"], t["name"]) for t in tools if not t.get("series")]
        items += [("series", s["slug"], s["title"]) for s in series if in_ser(s) and not s.get("nav_tools")]
        return ([("all", "Tools", items)] if items else []) + [("s-" + s["slug"], s["title"], named(s)) for s in series if s.get("nav_tools") and in_ser(s)]
    out = []
    for sec in secs:
        mine = lambda x: x.get("section") == sec["slug"]
        items = [("tool", t["slug"], t["name"]) for t in tools if not t.get("series") and mine(t)]
        for s in series:
            if mine(s) and in_ser(s):
                items += named(s) if s.get("nav_tools") else [("series", s["slug"], s["title"])]
        if items:
            out.append((sec["slug"], sec["title"], items))
    return out


def child_categories(cfg, cat):
    """The categories that name cat as their "parent", in tools.json order; [] for every other category."""
    return [c for c in cfg["categories"] if c.get("parent") == cat]


def nav_family(cfg, cat, tools):
    """(the parent category, its children that have a page) for a parent or one of its children: the menu that joins
    their pages, named by the parent's "nav_label". A child has a page once it has a tool (tools: every tool, the one
    being prepared included). None for any other category, and while no child has a page."""
    c = next((c for c in cfg["categories"] if c["slug"] == cat), {})
    parent = nav_category(cfg, c.get("parent") or cat)
    has = {t.get("category") for t in tools}
    kids = [k for k in child_categories(cfg, parent["slug"]) if k["slug"] in has] if parent else []
    return (parent, kids) if kids else None


# A category's text fields; its description alone may hold CHILD_KEY, which build_hub.py swaps for its children's titles.
CAT_TEXT = ("title", "tagline", "description", "note", "nav_label", "nav_noun")
CHILD_KEY = "{{children}}"
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")   # one folder name; used with fullmatch


def hub_page(slug):
    """True when <slug>/index.html is a page build_hub.py wrote for that address (a category's or a series'): it names the
    address as its own, whatever the site's domain was then, and lacks the head block prepare_tool.py gives a tool."""
    f = ROOT / slug / "index.html"
    if not f.is_file():
        return False
    text = f.read_bytes().decode("utf-8", "replace")
    return bool(re.search(rf'<link rel="canonical" href="https?://[^"/]+/{re.escape(slug)}/">', text)) and "<!-- tool4that:head -->" not in text


def folder_free(slug):
    """True when a category may live at <slug>/: nothing is there, or a page build_hub.py wrote, or a folder without a
    page of its own that is empty or holds prepared tools (electrician/course/, before the first build or after the
    last tool left tools.json)."""
    d = ROOT / slug
    if not d.exists() or hub_page(slug):
        return True
    if not d.is_dir() or (d / "index.html").exists():
        return False
    return not any(d.iterdir()) or any("<!-- tool4that:head -->" in f.read_bytes().decode("utf-8", "replace") for f in d.glob("*/index.html"))


def category_problems(cfg):
    """Why a category, its "parent", or a section shared by two categories cannot be built, or []. build_hub.py and
    add_tools.py both stop on any before they read further."""
    out, cats = [], {}
    for i, c in enumerate(cfg["categories"], 1):
        slug = c.get("slug")
        w = f'category "{slug}":' if slug else f'category {i} ("{c.get("title") or "untitled"}"):'
        for k in ("slug", "title", "tagline", "description"):
            if not isinstance(c.get(k), str) or not c[k].strip(): out.append(f'{w} needs a "{k}"')
        if not isinstance(slug, str) or not slug.strip():
            continue
        if not SLUG_RE.fullmatch(slug): out.append(f'{w} its slug is one folder name: lower-case letters, digits, and single hyphens, without a slash (a child sits beside its parent, as "electrician" does)')
        elif slug in cats: out.append(f'{w} "{cats[slug].get("title")}" and "{c.get("title")}" both have this slug; give one of them its own')
        elif not folder_free(slug): out.append(f'{w} the folder {slug}/ already holds something other than a page of the hub; choose another slug')
        cats.setdefault(slug, c)
    for kind, key in (("tool", "tools"), ("series", "series"), ("section", "sections")):
        for x in cfg.get(key, []):
            held = [k for k, v in x.items() if CHILD_KEY in json.dumps(v)]
            if held: out.append(f'{kind} "{x.get("slug")}": {", ".join(held)} holds {CHILD_KEY}, which works in the "description" of a category with children alone; write the words out')
    for c in cats.values():
        w, kids = f'category "{c["slug"]}":', [k for k in child_categories(cfg, c["slug"]) if k.get("slug")]
        for k in CAT_TEXT:
            text = str(c.get(k) or "")
            if "{{" in (text.replace(CHILD_KEY, "") if kids and k == "description" else text):
                out.append(f'{w} "{k}" holds a key the build has no name for; {CHILD_KEY} works in the "description" of a category with children alone')
        if kids:
            named = ", ".join(f'"{k["slug"]}"' for k in kids)
            own = [f'"{s["slug"]}"' for s in cfg.get("sections", []) if s.get("category") == c["slug"]]
            if own: out.append(f'{w} is the parent of {named}, so it holds no sections; move {", ".join(own)} to one of its children, or take "parent" out of them')
            if not c.get("nav_label"): out.append(f'{w} is the parent of {named}, so it needs a "nav_label", the name of the menu that lists them')
        if "parent" not in c:
            continue
        p = cats.get(c["parent"]) if isinstance(c["parent"], str) else None
        if p is None: out.append(f'{w} unknown parent {json.dumps(c["parent"])}; name a category that tools.json lists, or take "parent" out')
        elif "parent" in p: out.append(f'{w} its parent "{p["slug"]}" has a parent of its own; name a category without one')
        if not c.get("nav_label"): out.append(f'{w} has a parent, so it needs a "nav_label", the short name its site bar shows')
    # two categories may share a section slug (each trade can have its own Learning); the names ledger holds one title a slug
    titles = {}
    for s in cfg.get("sections", []):
        first = titles.setdefault(s["slug"], s)
        if s["title"] != first["title"]:
            out.append(f'section "{s["slug"]}" of "{s.get("category")}": titled "{s["title"]}", and "{first.get("category")}" titles it "{first["title"]}"; '
                       f'one slug keeps one title ({{{{section:{s["slug"]}}}}} names it), so give both the same title or this one its own slug')
    return out


def nav_block(cfg, cat, here, current, tool_page=False, extra_tool=None):
    """The site bar for one page, as a <!-- tool4that:nav --> block.
    cat: the category slug; here: the site path of the page's folder ("lockdown-range/windows/", "cyber/");
    current: ("tool", slug), ("series", slug), or ("category", slug); tool_page: NAV_SCRIPT and the NAV_ACTS buttons
    (NAV_PAGE_SCRIPT for a bar without such a button), and the address a downloaded copy points its links at (hub
    pages get NAV_HUB_SCRIPT); extra_tool: a tool
    tools.json doesn't list yet (from add_tools.py). A category with a "parent", and the parent itself, end the row with
    one more menu (nav_family): the parent's page, then each child that has one. The page's own category is marked there
    (aria-current "page" on that very page, "true" on its tools' pages), while the green line stays with the tool's own
    menu. The parent's own link carries its title, since its "nav_label" names that menu."""
    c = nav_category(cfg, cat)
    e = lambda s: html.escape(s, quote=True)
    label, up = c["title"] if child_categories(cfg, cat) else c["nav_label"], "../" * here.count("/")
    tools = [extra_tool if extra_tool and t["slug"] == extra_tool["slug"] else t for t in cfg["tools"]]
    if extra_tool and extra_tool not in tools:
        tools.append(extra_tool)
    family = nav_family(cfg, cat, tools)
    tools = [t for t in tools if t.get("category") == cat]
    cur = lambda kind, slug: ' aria-current="page"' if current == (kind, slug) else ""
    link = lambda path, text, attrs="": f'<a{attrs} href="{e(up + path)}">{native_names(cfg, cat, text)}</a>'
    # the menu of the current page: its tool's entry, or, for a tool of a series listed as one link, its series
    owner = current
    if current[0] == "tool":
        t = next((t for t in tools if t["slug"] == current[1]), {})
        s = next((s for s in cfg.get("series", []) if s["slug"] == t.get("series")), None)
        if s and not s.get("nav_tools"):
            owner = ("series", s["slug"])
    group = lambda pid, title, href, lis, cls="": (
        f'<li class="t4t-nav-g{cls}"><a class="t4t-nav-t" href="{e(up + href)}">{e(title)}</a>'
        f'<span class="t4t-nav-h">{e(title)}</span><ul class="t4t-nav-panel" id="t4t-nav-p-{e(pid)}">{lis}</ul></li>')
    # a menu's own link, for a page without script: its place on the category page. The "Tools" menu of a category without
    # sections has no heading there, so it leads to the page itself.
    sectioned = any(s["category"] == cat for s in cfg.get("sections", []))
    place = lambda slug: cat + "/" + ("" if slug == "all" and not sectioned else "#" + slug)
    groups, any_act = [], False
    for slug, title, items in nav_menus(cfg, cat, tools):
        lis = "".join(f'<li>{link(s + "/", name, cur(kind, s))}</li>' for kind, s, name in items)
        if tool_page:
            acts = [(text, act) for tool, text, act in NAV_ACTS if any(k == "tool" and s == tool for k, s, _ in items)]
            if acts:
                any_act = True
                lis += '<li class="t4t-nav-more"><ul>' + "".join(f'<li><button type="button" data-t4t-nav-act="{e(act)}">{e(text)}</button></li>'
                                                                 + (NAV_OUT if act == "copy-code" else "") for text, act in acts) + "</ul></li>"
        here_cls = " t4t-nav-here" if any((k, s) == owner for k, s, _ in items) else ""
        groups.append(group(slug, title, place(slug), lis, here_cls))
    if family:
        parent, kids = family
        mine = lambda s: cur("category", s) or (' aria-current="true"' if s == cat else "")
        groups.append(group("c-" + parent["slug"], parent["nav_label"], parent["slug"] + "/",
                            "".join(f'<li>{link(x["slug"] + "/", x["title"], mine(x["slug"]))}</li>' for x in [parent] + kids)))
    base = f' data-t4t-nav-base="{e(SITE + "/" + here)}"' if tool_page else ""
    bar = (f'<div class="t4t-nav" id="t4t-nav"{base}><style>{NAV_CSS}</style><nav class="t4t-nav-in" aria-label="{e(label)}">'
           + link(cat + "/", label, ' class="t4t-nav-top"' + cur("category", cat))
           + f'<a class="t4t-nav-mb" href="{e(up + cat + "/")}">Menu</a>'
           + '<ul class="t4t-nav-gs" id="t4t-nav-gs">' + "".join(groups) + "</ul></nav>"
           + f"<script>{NAV_HUB_SCRIPT if not tool_page else NAV_SCRIPT if any_act else NAV_PAGE_SCRIPT}</script></div>")
    return "<!-- tool4that:nav -->" + bar + "<!-- /tool4that:nav -->\n"


def tool_place(cfg, slug, a=None):
    """(category, the tool as the bar should list it, or None when tools.json has it) for a tool page; the command
    line's --category/--series/--section win, since add_tools.py writes them to tools.json after preparing."""
    t = next((t for t in cfg["tools"] if t["slug"] == slug), None)
    if a is None or not a.category:
        return (t or {}).get("category"), None
    return a.category, {**(t or {}), "slug": slug, "name": a.name, "category": a.category, "series": a.series, "section": a.section}


def give_open(root=ROOT):
    """True while give.json lists an active or planned cause (build_hub.py's rule for showing the give page)."""
    p = root / "give.json"
    try:
        g = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        return False
    causes = g.get("causes") if isinstance(g, dict) else None
    return isinstance(causes, list) and any(isinstance(c, dict) and c.get("status") in ("active", "planned") for c in causes)
GIVE_LINKED = give_open()
# The footer's Give back link: an absolute address, so a downloaded copy still reaches it. Each footer link gets
# vertical padding (inline, so the line keeps its height) for a 44 px target; no inline display, so a page's own
# rule can still hide a link (Baseline hides a.t4t-nav-home during an attempt, and the give link carries that class
# on a page with the site bar; NAV_SCRIPT's online() leaves an absolute address as it is).
FOOT_LINK_PAD = "padding:13px 4px"

# ---- The privacy card (site.json "privacy_notice") ----------------------------------------------------------------
# site.json is the owner's file for site-wide text: the privacy card here, and the series acknowledgements that
# build_hub.py renders. Neither script rewrites it, so text stays exactly as typed. The card is a notice, not a consent
# banner: the site collects nothing, so it offers no choice, only one button. privacy_block() is the same markup on
# every page (tool pages through foot_block, hub pages through build_hub.py's foot), and PN_SCRIPT the same text on
# every page, so it adds one fixed hash to each page's policy and a change to the words never changes a hash. With
# "on": false the block is empty and every page has its bytes from before the card.
#   - Markup: <div id="t4t-pn" hidden> holding the card (a <section> labelled by its heading: a region landmark, last in
#     the page, so the keyboard reaches it after the page's own controls, or first with Shift+Tab from the address bar).
#     With script off the hidden attribute keeps it away: nothing can remember a dismissal then, so it would return on
#     every page, and with script off nothing is stored anyway.
#   - PN_SCRIPT (ES5): shows the card unless localStorage holds t4t.privacy-notice; Got it, or Esc with focus inside the
#     card, stores the key and hides it (where storage is blocked it simply hides for that page view) and gives focus
#     back to the element that had it before the card. It never moves focus on its own and traps nothing; keys pressed
#     in the card stay away from the tool's shortcuts. The card is fixed (position: fixed), so page content never
#     moves; the outer div, in flow at the end of <body>, takes the card's height while it shows, so the end of the
#     page can still scroll clear of it. The card sits above any fixed or sticky bar at the bottom of the viewport
#     (a tool's tab bar, answer bar, or floating button: elementsFromPoint at points at most 20 px apart over the
#     card's box), and moves to the next spot (bottom left, bottom right, top left, top right) when a bar it can't
#     rise above (a side rail) or the focused element lies under it; html's scroll-padding keeps a focused element
#     scrolled clear of it. Re-checked on resize, scroll, focus, and load (at most every 100 ms).
#   - PN_CSS: one style block scoped under #t4t-pn, reset with all: revert (the tool's CSS never reaches it, as with
#     the site bar); light and dark in the house pattern (the page's data-theme when it sets one, otherwise the system
#     theme); 44 px button; fades in only without prefers-reduced-motion; never printed; z-index 80 (over sticky
#     headers and bars, under the tools' dialogs at 100 and the open site bar at 90).
PN_KEY = "t4t.privacy-notice"
PN_TEXT_KEYS = ("heading", "text", "button")
ACK_KEYS = ("text", "link_words", "give_cause")


def site_problems(s):
    """What is wrong with site.json, one line each (empty when it is fine)."""
    if not isinstance(s, dict):
        return ["site.json: must be one JSON object"]
    out = [f'site.json: unknown key "{k}" (keys that start with _ are notes)' for k in s if k not in ("privacy_notice", "acknowledgements") and not k.startswith("_")]
    pn = s.get("privacy_notice")
    if pn is not None:
        if not isinstance(pn, dict):
            out.append('site.json: "privacy_notice" must be an object')
        else:
            out += [f'site.json privacy_notice: unknown key "{k}"' for k in pn if k not in ("on", "never_store", "never_store_text") + PN_TEXT_KEYS and not k.startswith("_")]
            ns = pn.get("never_store", [])
            if not isinstance(ns, list) or not all(isinstance(x, str) and x for x in ns):
                out.append('site.json privacy_notice: "never_store" must be a list of tool slugs')
            if "never_store_text" in pn and (not isinstance(pn["never_store_text"], str) or not pn["never_store_text"].strip() or "\n" in pn["never_store_text"]):
                out.append('site.json privacy_notice: "never_store_text" must be a line of text (or leave it out)')
            if not isinstance(pn.get("on"), bool):
                out.append('site.json privacy_notice: "on" must be true or false')
            out += [f'site.json privacy_notice: needs "{k}", a line of text' for k in PN_TEXT_KEYS
                    if not isinstance(pn.get(k), str) or not pn[k].strip() or "\n" in pn[k]]
    acks = s.get("acknowledgements", {})
    if not isinstance(acks, dict):
        return out + ['site.json: "acknowledgements" must be an object (series slug: note)']
    for slug, a in acks.items():
        if slug.startswith("_"):
            continue
        w = f'site.json acknowledgement "{slug}"'
        if not isinstance(a, dict):
            out.append(f"{w}: must be an object"); continue
        out += [f'{w}: unknown key "{k}"' for k in a if k not in ACK_KEYS and not k.startswith("_")]
        out += [f'{w}: needs "{k}", a line of text' for k in ACK_KEYS if not isinstance(a.get(k), str) or not a[k].strip() or "\n" in a[k]]
        if isinstance(a.get("text"), str) and isinstance(a.get("link_words"), str) and a["link_words"] and a["text"].count(a["link_words"]) != 1:
            out.append(f'{w}: "link_words" must appear exactly once in "text"')
    return out


def site_config(root=ROOT):
    """(site.json as one object, its problems); ({}, []) when there is no site.json."""
    p = root / "site.json"
    if not p.is_file():
        return {}, []
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as err:
        return {}, [f"site.json: not valid JSON ({err})"]
    return s, site_problems(s)
SITE_CFG, SITE_BAD = site_config()
PN = SITE_CFG.get("privacy_notice") if not SITE_BAD else None
PN_ON = bool(PN) and PN.get("on") is True
_PN_DARK = ("#t4t-pn section{background:#18222D;color:#E2E9F0;border-color:#5C6F86;color-scheme:dark}"
            "#t4t-pn button{background:#8CC4F2;border-color:#8CC4F2;color:#0B1320}"
            "#t4t-pn button:hover{background:#B5DAF7;border-color:#B5DAF7}#t4t-pn button:focus-visible{outline-color:#8CC4F2}")
PN_CSS = (
    "#t4t-pn,#t4t-pn *{all:revert;box-sizing:border-box}#t4t-pn[hidden]{display:none!important}"
    "#t4t-pn section{position:fixed;z-index:80;left:12px;bottom:12px;display:flex;flex-wrap:wrap;align-items:flex-end;gap:2px 12px;"
    "width:min(27rem,calc(100% - 24px));margin:0;padding:12px 14px 14px;background:#FFFFFF;color:#17212B;border:1px solid #7F93AD;"
    "border-radius:10px;box-shadow:0 6px 24px rgba(0,0,0,.22);font:400 15px/1.45 system-ui,-apple-system,\"Segoe UI\",Roboto,Arial,sans-serif;"
    "text-align:left;letter-spacing:normal;color-scheme:light}"
    "#t4t-pn h2{flex:1 0 100%;margin:0;font-size:16px;font-weight:700;line-height:1.3}#t4t-pn p{flex:1 1 10rem;min-width:0;margin:0}"
    "#t4t-pn button{flex:none;min-width:44px;min-height:44px;margin:0 0 0 auto;padding:0 16px;border:2px solid #13223A;border-radius:8px;"
    "background:#13223A;color:#FFFFFF;font:inherit;font-weight:700;cursor:pointer}"
    "#t4t-pn button:hover{background:#2B4A78;border-color:#2B4A78}#t4t-pn button:focus-visible{outline:3px solid #1F5C9E;outline-offset:2px}"
    "@media (prefers-color-scheme:dark){" + _PN_DARK.replace("#t4t-pn ", ':root:not([data-theme="light"]) #t4t-pn ') + "}"
    + _PN_DARK.replace("#t4t-pn ", ':root[data-theme="dark"] #t4t-pn ') +
    "@media (max-width:480px){#t4t-pn section{left:8px;width:calc(100% - 16px)}}"
    "@media (prefers-reduced-motion:no-preference){#t4t-pn section{animation:t4t-pn .25s ease-out}}"
    "@keyframes t4t-pn{from{opacity:0;transform:translateY(10px)}}"
    "@media print{#t4t-pn{display:none!important}}"
)
PN_SCRIPT = (
    "(function(){var d=document,w=window,o=d.getElementById('t4t-pn'),K='" + PN_KEY + "',ls=null;if(!o)return;"
    "try{ls=w.localStorage;if(ls.getItem(K))return;}catch(e){ls=null;}"
    "var c=o.querySelector('section'),r=d.documentElement,s=r.style,P=['scrollPaddingBottom','scrollPaddingTop'],"
    "keep=[s[P[0]],s[P[1]]],q=0,last=null,G=12;"
    # the page's bars inside a box of the viewport: fixed elements, and sticky ones while stuck to the viewport or taller
    # than a third of it (a side rail before it sticks; a table's sticky header scrolling past doesn't count), found at
    # points at most 20 px apart (a 40 px round button still shows); an overlay that covers nearly the whole viewport
    # doesn't count; each element is looked at once
    "function bars(x,y,cw,h){var H=w.innerHeight,W=r.clientWidth,f=[],z=[],m=Math.ceil(cw/20),u=Math.ceil(h/20),i,j,l,n,e,k,p;"
    "if(!d.elementsFromPoint)return f;"
    "for(i=0;i<=m;i++)for(j=0;j<=u;j++){l=d.elementsFromPoint(x+2+(cw-4)*i/m,y+2+(h-4)*j/u);"
    "for(n=0;n<l.length;n++){e=l[n];if(z.indexOf(e)>=0||o.contains(e))continue;z.push(e);p=getComputedStyle(e);k=e.getBoundingClientRect();"
    "if((p.position==='fixed'||p.position==='sticky'&&(k.height>H/3||p.bottom!=='auto'&&Math.abs(H-parseFloat(p.bottom)-k.bottom)<2"
    "||p.top!=='auto'&&Math.abs(parseFloat(p.top)-k.top)<2))&&(k.width<W*.9||k.height<H*.9))f.push(e);}}"
    "return f;}"
    # the card's spot: bottom left, bottom right, top left, top right, the first where it covers no bar and not the
    # focused element; a bar along that edge of the viewport (in its half) lifts the card clear of it instead
    "function fit(){q=0;if(o.hidden)return;c.style.left='';c.style.top='auto';c.style.bottom=G+'px';"
    "var H=w.innerHeight,W=r.clientWidth,m=c.getBoundingClientRect().left,cw=c.offsetWidth,h=c.offsetHeight,a=d.activeElement,"
    "spot=null,first=null,i,t,x,g,y,n,l,j,k,v,bad;"
    "if(!a||a===d.body||o.contains(a)||!a.getBoundingClientRect)a=null;"
    "for(i=0;i<4&&!spot;i++){t=i>1;x=i%2?W-cw-m:m;if(i%2&&x<m+cw)continue;g=G;bad=0;"
    "for(n=0;n<4;n++){y=t?g:H-g-h;l=bars(x,y,cw,h);v=g;"
    "for(j=0;j<l.length;j++){k=l[j].getBoundingClientRect();if(t?k.bottom<H/2:k.top>H/2)v=Math.max(v,(t?k.bottom:H-k.top)+G);else bad=1;}"
    "if(bad||v===g)break;g=v;}"
    "y=t?g:H-g-h;if(y<0||y+h>H)bad=1;"
    "if(!bad&&a){k=a.getBoundingClientRect();if(k.width&&k.right>x&&k.left<x+cw&&k.bottom>y&&k.top<y+h)bad=1;}"
    "if(!first)first=[x,t,g];if(!bad)spot=[x,t,g];}"
    "spot=spot||first;x=spot[0];t=spot[1];g=spot[2];"
    "c.style.left=x+'px';c.style.top=t?g+'px':'auto';c.style.bottom=t?'auto':g+'px';"
    "v=(g+h+G)+'px';s[P[+t]]=v;s[P[1-t]]=keep[1-t];o.style.height=t?'0':v;}"
    "function later(){if(!q)q=setTimeout(fit,100);}"
    # focus outside the card: remember it (closing gives it back), and place the card clear of it
    "function seen(e){if(!o.contains(e.target))last=e.target;later();}"
    "function bye(){var f=o.contains(d.activeElement);try{if(ls)ls.setItem(K,'1');}catch(e){}"
    "o.hidden=true;clearTimeout(q);s[P[0]]=keep[0];s[P[1]]=keep[1];"
    "d.removeEventListener('focusin',seen,true);w.removeEventListener('resize',later);w.removeEventListener('scroll',later,true);"
    "if(f&&last&&d.contains(last))try{last.focus({preventScroll:true});}catch(e){}}"
    "c.querySelector('button').addEventListener('click',bye);"
    "c.addEventListener('keydown',function(e){if(e.key==='Escape'||e.key==='Esc'){e.preventDefault();bye();}e.stopPropagation();});"
    "c.addEventListener('keyup',function(e){e.stopPropagation();});c.addEventListener('keypress',function(e){e.stopPropagation();});"
    "d.addEventListener('focusin',seen,true);w.addEventListener('resize',later);w.addEventListener('scroll',later,true);"
    "w.addEventListener('load',later);o.hidden=false;fit();})();"
)

# A tool that promises to store nothing (privacy_notice "never_store": its slug; Team Roster) gets PN_SCRIPT without its
# one write: there Got it and Esc hide the card for that page view only, and a dismissal stored on another page is still
# read, so the card stays away there too. It is a second fixed text, so it adds a second hash on those pages alone and
# every other page keeps its bytes. Those pages show "never_store_text" in place of "text" when it is given.
PN_WRITE = "try{if(ls)ls.setItem(K,'1');}catch(e){}"
assert PN_SCRIPT.count(PN_WRITE) == 1
PN_SCRIPT_NOSTORE = PN_SCRIPT.replace(PN_WRITE, "")
PN_NEVER = set(PN.get("never_store", [])) if PN else set()


def privacy_block(slug=None):
    """The privacy card (site.json "privacy_notice"): markup, style, and PN_SCRIPT, the same on every page; empty when
    it is off. Tool pages carry it inside their footer block, hub pages at the end of <body>. A tool listed in
    "never_store" gets PN_SCRIPT_NOSTORE and "never_store_text"."""
    if not PN_ON:
        return ""
    e = lambda s: html.escape(s, quote=True)
    never = slug in PN_NEVER
    text, script = (PN.get("never_store_text", PN["text"]), PN_SCRIPT_NOSTORE) if never else (PN["text"], PN_SCRIPT)
    return (f'<div id="t4t-pn" hidden><style>{PN_CSS}</style><section aria-labelledby="t4t-pn-h"><h2 id="t4t-pn-h">{e(PN["heading"])}</h2>'
            f'<p>{e(text)}</p><button type="button">{e(PN["button"])}</button></section><script>{script}</script></div>')


def foot_block(cfg, slug, cat):
    """The footer link: to the category page for a tool with the site bar ("More free Cyber tools", or with the
    category's "nav_noun", "More free language tools"; NAV_ONLINE points it online from a downloaded copy), otherwise to
    the hub. While give.json lists an active or planned cause, a quiet "Give back"
    link with a small heart follows it (GIVE_LINKED); otherwise the block is exactly as before. While site.json's
    privacy_notice is on, the privacy card follows (privacy_block), so its script is pinned like any other."""
    home, nav = "../" * len(slug.split("/")), nav_category(cfg, cat) if cat else None
    pad = f' style="{FOOT_LINK_PAD}"' if GIVE_LINKED else ""
    back = f'<a class="t4t-nav-home" href="{home}{cat}/"{pad}>More free {html.escape(nav.get("nav_noun") or nav["nav_label"])} tools</a>' if nav else f'<a href="{home}"{pad}>More free tools at Tool4That</a>'
    if GIVE_LINKED:
        cls = ' class="t4t-nav-home"' if nav else ""
        back += f'<span aria-hidden="true"> &middot; </span><a{cls} href="{SITE}/give/"{pad}><span aria-hidden="true">&#9829;&#xFE0E; </span>Give back</a>'
    return ('<!-- tool4that:foot --><p style="text-align:center;margin:28px 0 22px;font:14px/1.4 system-ui,-apple-system,Segoe UI,Arial,sans-serif">'
            f'{back}</p>{privacy_block(slug)}<!-- /tool4that:foot -->\n')


def page_hashes(page):
    return sorted({sha256_csp(b) for b in executable_scripts(page)})


def nav_refresh(cfg, t, page):
    """A published page of tool t with its site bar, footer block (links and the privacy card), and system colors as
    tools.json, give.json, site.json, and SYS_PALETTE have them now, and its policy's script hashes brought along: the
    same bytes a full re-prepare with the tool's usual options gives, without the source or those options. A page
    with none of the bar, the colors, or the footer block (one prepare_tool.py didn't write) comes back as it is.
    Raises ValueError for a page with some of them that prepare_tool.py didn't write, one whose policy no longer
    matches its scripts, or a tool whose "system" is outside SYSTEMS."""
    cat, nav = t.get("category"), nav_category(cfg, t.get("category"))
    if not nav and not NAV_MARK.search(page) and not SYS_MARK.search(page) and not FOOT_MARK.search(page):
        # a page without the footer block, the bar, or the colors (one prepare_tool.py didn't write, such as Maxed &
        # Matched, built by its own pipeline) comes back as it is
        return page
    if "<!-- tool4that:head -->" not in page or not FOOT_MARK.search(page) or not CSP_META.search(page):
        raise ValueError("isn't a page prepare_tool.py wrote (its tool4that head, policy, or foot is missing); prepare it from source")
    pinned = [x for d in CSP_META.search(page).group(2).split("; ") if d.startswith("script-src ") for x in d.split()[1:]]
    if sorted(x for x in pinned if x.startswith("'sha256-")) != page_hashes(page):
        raise ValueError("its policy's script hashes don't match its scripts; prepare it from source")
    new = NAV_MARK.sub("", page)
    if nav:
        at = nav_at(new)
        if at is None:
            raise ValueError("has no <body> tag")
        new = new[:at] + nav_block(cfg, cat, t["slug"] + "/", ("tool", t["slug"]), tool_page=True) + new[at:]
    new = FOOT_MARK.sub(lambda m: foot_block(cfg, t["slug"], cat), new, count=1)
    # the system colors: the block sits right after the head block, where main() writes it
    new = SYS_MARK.sub("", new)
    system = t.get("system") if nav else None
    if system:
        if system not in SYSTEMS:
            raise ValueError(f'has the system "{system}" in tools.json; use one of: ' + ", ".join(SYSTEMS))
        at = new.find(HEAD_END)
        if at < 0:
            raise ValueError("isn't a page prepare_tool.py wrote (the end of its tool4that head block is missing); prepare it from source")
        new = new[:at + len(HEAD_END)] + sys_block(system) + new[at + len(HEAD_END):]
    m = CSP_META.search(new)
    parts = m.group(2).split("; ")
    i = next((i for i, d in enumerate(parts) if d.startswith("script-src ")), None)
    rest = [x for x in parts[i].split()[1:] if not x.startswith("'sha256-")] if i is not None else []
    tokens = page_hashes(new) + rest
    if i is None and tokens:
        parts.insert(1, "")
        i = 1
    if i is not None:
        parts[i:i + 1] = ["script-src " + " ".join(tokens)] if tokens else []
    return new[:m.start(2)] + "; ".join(parts) + new[m.end(2):]


def tool_files(cfg):
    """(published .html file, its tool) for every tool page in tools.json: each main file and each .html extra."""
    return [(f, t) for t in cfg["tools"] for f in [t["file"]] + [x["file"] for x in t.get("extras", []) if x["file"].lower().endswith(".html")]]


def refresh_nav(files):
    """--refresh-nav [FILE ...]: bring the site bar, footer, and system colors of published tool pages up to date in
    place (every tool page in tools.json when no FILE is named). Re-run safe; pages already up to date are left
    untouched."""
    if SITE_BAD:
        sys.exit("site.json problems, nothing written:\n  " + "\n  ".join(SITE_BAD))
    pages = dict(tool_files(CFG))
    named = []
    for f in files:
        try:
            named.append(Path(f).resolve().relative_to(ROOT).as_posix())
        except ValueError:
            named.append(f)
    bad = [f for f in named if f not in pages]
    if bad:
        sys.exit("Not a tool page in tools.json: " + ", ".join(bad))
    done, same, failed = 0, 0, 0
    for f in named or list(pages):
        old = (ROOT / f).read_text(encoding="utf-8")
        try:
            new = nav_refresh(CFG, pages[f], old)
        except ValueError as err:
            print(f"NOT WRITTEN {f}: {err}")
            failed += 1
            continue
        if new == old:
            same += 1
            continue
        (ROOT / f).write_text(new, encoding="utf-8", newline="\n")
        print(f"Refreshed {f}: {len(new.encode()):,} bytes.")
        done += 1
    print(f"{done} page(s) refreshed, {same} already up to date" + (f", {failed} not written" if failed else "") + ". Next: run build_hub.py.")
    sys.exit(1 if failed else 0)


# ---- The progress code and Record ----------------------------------------------------------------------
CODEC = ROOT / "design" / "progress-code.js"
PROGRESS_SLUG = "record"
# Team Roster: built from Record's template with the same page data and codec block (build_progress_page.py)
ROSTER_SLUG = "team-roster"
DONE_BLOCK = re.compile(r"/\*@t4t-done\*/([\s\S]*?)/\*@/t4t-done\*/")
MASTERY_BLOCK = re.compile(r"/\*@t4t-mastery\*/([\s\S]*?)/\*@/t4t-mastery\*/")
PROGRESS_BLOCK = re.compile(r"/\*@progress-code\*/([\s\S]*?)/\*@/progress-code\*/")
CP_DATA = re.compile(r'<script type="application/json" id="cp-data">([\s\S]*?)</script\s*>', re.I)
SLOT_RANGE = re.compile(r"^(.*)\.(\d+)-(\d+)$")


def codec_part(text, name):
    """The text between /*@name*/ and /*@/name*/, or None unless the text holds exactly one such part."""
    found = re.findall(r"/\*@" + name + r"\*/([\s\S]*?)/\*@/" + name + r"\*/", text)
    return found[0] if len(found) == 1 else None


def codec_parts():
    """(encode, decode): the two marked parts of design/progress-code.js, read only when needed, byte for byte."""
    if not CODEC.is_file():
        sys.exit("design/progress-code.js is missing: it holds the progress code decoder")
    text = CODEC.read_bytes().decode("utf-8")
    enc, dec = codec_part(text, "encode"), codec_part(text, "decode")
    if enc is None or dec is None:
        sys.exit("design/progress-code.js needs exactly one /*@encode*/ part and one /*@decode*/ part")
    return enc, dec


def check_codec():
    """--check-codec: exit 0 when design/progress-code.js's encode part equals CODE_ENC byte for byte."""
    enc, _ = codec_parts()
    if enc == CODE_ENC:
        print(f"Codec matches: design/progress-code.js's encode part equals CODE_ENC ({len(CODE_ENC.encode()):,} bytes).")
        sys.exit(0)
    at = next((i for i, (a, b) in enumerate(zip(enc, CODE_ENC)) if a != b), min(len(enc), len(CODE_ENC)))
    sys.exit(f"Codec differs at character {at}: design/progress-code.js has {enc[at:at + 40]!r}, CODE_ENC has "
             f"{CODE_ENC[at:at + 40]!r}. Make the two the same text.")


def slot_ids(items):
    """A slot list expanded: "a.N-M" stands for a.N to a.M, "~" (or a registry entry marked "retired") for a retired
    slot (None); registry entries ({"id": ...}) are read too."""
    out = []
    for x in items:
        if isinstance(x, dict):
            out.append(None if x.get("retired") else x.get("id"))
        elif x == "~":
            out.append(None)
        elif isinstance(x, str) and SLOT_RANGE.match(x):
            a, n, m = SLOT_RANGE.match(x).groups()
            out += [f"{a}.{i}" for i in range(int(n), int(m) + 1)]
        else:
            out.append(x)
    return out


def done_record(block):
    """{"g", "k", "ids" (expanded)} from a tool's /*@t4t-done*/ block: its first JSON object that starts {"g": and holds
    an integer "g" and the slot list "ids" ("k" is None when the object lacks it), or None."""
    at = block.find('{"g":')
    if at < 0:
        return None
    try:
        o, _ = json.JSONDecoder().raw_decode(block, at)
    except ValueError:
        return None
    if not isinstance(o.get("g"), int) or not isinstance(o.get("ids"), list):
        return None
    return {"g": o["g"], "k": o.get("k"), "ids": slot_ids(o["ids"])}


def done_segment(block):
    """(g, expanded slot ids) from a tool's /*@t4t-done*/ block (see done_record), or None."""
    r = done_record(block)
    return (r["g"], r["ids"]) if r else None


def page_entries(data):
    """{g: {"k", "href", "ids" (expanded)}} from Record's page data: every object holding an integer "g" and
    a list "ids" (or "slots"), first one per g, those in a top-level "segments" list first; "href" is the tool's site
    path ("lockdown-range/windows/")."""
    out = {}
    def walk(x):
        if isinstance(x, dict):
            ids = x.get("ids", x.get("slots"))
            if isinstance(x.get("g"), int) and isinstance(ids, list) and x["g"] not in out:
                out[x["g"]] = {"k": x.get("k"), "href": x.get("href"), "ids": slot_ids(ids)}
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    if isinstance(data, dict):
        walk(data.get("segments"))
    walk(data)
    return out


def mastery_classes(block):
    """The class letters (one per slot, "-" for a retired slot) from a tool's /*@t4t-mastery*/ block: the "t" of the
    JSON object that follows the last "(T4T_DONE," in it, or None when that object is missing, unreadable, or has no
    string "t"."""
    at = block.rfind("(T4T_DONE,")
    if at < 0:
        return None
    at += len("(T4T_DONE,")
    while at < len(block) and block[at].isspace():
        at += 1
    try:
        o, _ = json.JSONDecoder().raw_decode(block, at)
    except ValueError:
        return None
    return o["t"] if isinstance(o, dict) and isinstance(o.get("t"), str) else None


def page_segments(data):
    """{g: expanded slot ids} from Record's page data (see page_entries)."""
    return {g: e["ids"] for g, e in page_entries(data).items()}


def progress_problems(cfg):
    """Why Record and the Cyber tools are out of step (build_hub.py refuses to build while any holds), or []
    while tools.json doesn't list the page yet:
      - design/progress-code.js's encode part must equal CODE_ENC (the encoder the site bar carries), and the page's
        /*@progress-code*/ block must hold CODE_ENC and design/progress-code.js's decode part, each between its
        /*@encode*/ or /*@decode*/ markers;
      - every segment in the page data must belong to a tool in tools.json (its "href", else its "k" with the first dot
        read as a slash), and that tool's page and each of its .html extras (Defense Ladder's grade downloads) must
        carry one /*@t4t-done*/ block with the same g, the same k, and the same slot list, and one /*@t4t-mastery*/
        block whose mastery data (the JSON object after "(T4T_DONE,") reads and lists one expected-time class per slot
        in its "t" (the helper's text is checked for identity in the kit, by test_mastery.js);
      - no other page of the category may carry a /*@t4t-done*/ or a /*@t4t-mastery*/ block;
      - Team Roster, once tools.json lists it, carries the same /*@progress-code*/ block and the same page data
        as Record, byte for byte and value for value (both come from one build of one template)."""
    t = next((t for t in cfg["tools"] if t["slug"] == PROGRESS_SLUG), None)
    if not t:
        return []
    enc, dec = codec_parts()
    f = t["file"]
    page = (ROOT / f).read_bytes().decode("utf-8")
    out = []
    if enc != CODE_ENC:
        out.append("design/progress-code.js: its encode part differs from CODE_ENC in prepare_tool.py "
                   "(py -I prepare_tool.py --check-codec shows where)")
    blocks = PROGRESS_BLOCK.findall(page)
    if len(blocks) != 1:
        out.append(f"{f}: carries {len(blocks)} /*@progress-code*/ blocks (exactly one expected)")
    else:
        if codec_part(blocks[0], "encode") != CODE_ENC:
            out.append(f"{f}: its progress code encoder differs from CODE_ENC in prepare_tool.py")
        if codec_part(blocks[0], "decode") != dec:
            out.append(f"{f}: its progress code decoder differs from design/progress-code.js")
    m = CP_DATA.search(page)
    try:
        segs = page_entries(json.loads(m.group(1))) if m else None
    except ValueError:
        segs = None
    if segs is None:
        out.append(f'{f}: its <script type="application/json" id="cp-data"> page data is missing or unreadable')
        segs = {}
    files = dict(tool_files(cfg))
    by_slug = {x["slug"]: x for x in cfg["tools"]}
    claimed = set()
    for g in sorted(segs):
        s = segs[g]
        tag = f" ({s['k']})" if s["k"] else ""
        slug = (s["href"] or "").strip("/") or (s["k"] or "").replace(".", "/", 1)
        tool = by_slug.get(slug)
        if not slug:
            out.append(f"{f}: segment {g} has neither an href nor a k, so no tool page carries it")
            continue
        if not tool or tool is t:
            out.append(f"{f}: segment {g}{tag} names {slug}, which tools.json doesn't list as a tool page")
            continue
        for name in [n for n, x in files.items() if x is tool]:
            claimed.add(name)
            if not (ROOT / name).is_file():
                out.append(f"{name}: is missing, but {f} lists it as segment {g}{tag}; prepare it again from its current source")
                continue
            text = (ROOT / name).read_bytes().decode("utf-8")
            found = DONE_BLOCK.findall(text)
            r = done_record(found[0]) if len(found) == 1 else None
            mastery = MASTERY_BLOCK.findall(text)
            classes = mastery_classes(mastery[0]) if len(mastery) == 1 else None
            if not mastery:
                out.append(f"{name}: carries no /*@t4t-mastery*/ block, but {f} lists it as segment {g}{tag}; "
                           "prepare it again from its current source")
            elif len(mastery) != 1:
                out.append(f"{name}: carries {len(mastery)} /*@t4t-mastery*/ blocks (exactly one expected)")
            elif classes is None:
                out.append(f'{name}: its /*@t4t-mastery*/ block holds no readable (T4T_DONE,{{"t":…}}) mastery data; '
                           "prepare it again from its current source")
            elif len(classes) != len(s["ids"]):
                out.append(f"{name}: its /*@t4t-mastery*/ block lists {len(classes)} classes for {len(s['ids'])} slots; "
                           "prepare it again from its current source")
            if not found:
                out.append(f"{name}: carries no /*@t4t-done*/ block, but {f} lists it as segment {g}{tag}; "
                           "prepare it again from its current source")
            elif len(found) != 1:
                out.append(f"{name}: carries {len(found)} /*@t4t-done*/ blocks (exactly one expected)")
            elif r is None:
                out.append(f'{name}: its /*@t4t-done*/ block holds no {{"g":…,"k":…,"ids":[…]}} slot list')
            elif r["g"] != g or r["k"] != s["k"]:
                out.append(f"{name}: its /*@t4t-done*/ block is segment {r['g']}" + (f" ({r['k']})" if r["k"] else " without a k")
                           + f", but {f} lists this page as "
                           f"segment {g}{tag}")
            elif r["ids"] != s["ids"]:
                out.append(f"{name}: its slot list for segment {g} ({len(r['ids'])} slots) differs from {f}'s ({len(s['ids'])} slots)")
    ro = next((x for x in cfg["tools"] if x["slug"] == ROSTER_SLUG), None)
    if ro and (ROOT / ro["file"]).is_file():
        rp = (ROOT / ro["file"]).read_bytes().decode("utf-8")
        way = "rebuild both (build_progress_page.py, then add_tools.py manifests/learning.json)"
        if PROGRESS_BLOCK.findall(rp) != blocks[:1] or len(blocks) != 1:
            out.append(f"{ro['file']}: its /*@progress-code*/ block differs from {f}'s; {way}")
        rm = CP_DATA.search(rp)
        try:
            same = bool(m and rm) and json.loads(rm.group(1)) == json.loads(m.group(1))
        except ValueError:
            same = False
        if not same:
            out.append(f"{ro['file']}: its cp-data page data differs from {f}'s; {way}")
    for name, tool in files.items():
        if name in claimed or name == f or tool.get("category") != t.get("category") or not (ROOT / name).is_file():
            continue
        text = (ROOT / name).read_bytes().decode("utf-8")
        found = DONE_BLOCK.findall(text)
        if found:
            r = done_record(found[0])
            what = (f"segment {r['g']}" + (f" ({r['k']})" if r["k"] else "")) if r else "a segment"
            out.append(f"{name}: carries a /*@t4t-done*/ block for {what}, but {f} lists no segment for this page"
                       + (f" (segment {r['g']} is missing from {f})" if r and r["g"] not in segs else ""))
        if MASTERY_BLOCK.search(text):
            out.append(f"{name}: carries a /*@t4t-mastery*/ block, but {f} lists no segment for this page")
    return out


# ---- System colors: the copies other files carry ------------------------------------------------------------------
# SYS_LABELS, SYS_PALETTE, and each tool's "system" in tools.json are the one source. Five kinds of file carry a copy
# of a name, a letter, or a mapping, each written by a builder from that source or held in a tool's own script:
#   - a manifest's "system" per tool (add_tools.py copies it into tools.json);
#   - the Concept Codex's page data: each app's "sys", "sysNames", and "sysMarks" (build_study_map.py);
#   - Record's page data: each segment's "sys", "sysNames", "sysMarks", and each Defense Ladder group's "sys", which
#     repeats its unit's sys: key in the published course page (build_progress_page.py);
#   - the /*@t4t-sys-labels*/ block of a tool whose own script writes system chips and marks (SYS_LABEL_TOOLS).
# sys_problems lists every copy that disagrees, and build_hub.py refuses to build while it lists any, so a change to
# the source reaches every page or the build says which builder to run.
SM_DATA = re.compile(r'<script type="application/json" id="sm-data">([\s\S]*?)</script\s*>', re.I)
SYS_LABELS_BLOCK = re.compile(r"/\*@t4t-sys-labels\*/([\s\S]*?)/\*@/t4t-sys-labels\*/")
STUDY_MAP_SLUG, COURSE_SLUG = "concept-codex", "defense-ladder"
# the tools whose own script writes system chips and marks: every page of theirs carries the names and letters as one
# JSON object between /*@t4t-sys-labels*/ and /*@/t4t-sys-labels*/, equal to sys_labels()
SYS_LABEL_TOOLS = ("defense-ladder", "net-drills/trouble-tickets")
# a course unit as its page data opens it, with its system when it names one (the place build_progress_items.py reads)
COURSE_UNIT = re.compile(r"\{id:'([a-z]+\d+)',title:'(?:\\.|[^'\\])*'(?:,bloom:'[A-Za-z]+')?(?:,sys:('[a-z]+'|\[[^\]]*\]))?")


def sys_labels():
    """{system: [chip name, letter mark]} for every system with a name: the object a /*@t4t-sys-labels*/ block holds."""
    return {s: list(SYS_LABELS[s]) for s in SYSTEMS if SYS_LABELS[s][0]}


def sys_labels_text():
    """sys_labels() as the one line a source carries inside its /*@t4t-sys-labels*/ block."""
    return json.dumps(sys_labels(), separators=(",", ":"))


def sys_problems(cfg):
    """Why a copy of the system mapping or of the chip names is out of step with tools.json and SYS_LABELS (see the
    comment above), as a list of lines that each name the file and the way back; [] when every copy agrees."""
    out = []
    by_slug = {t["slug"]: t for t in cfg["tools"]}
    names = {s: SYS_LABELS[s][0] for s in SYSTEMS if SYS_LABELS[s][0]}
    marks = {s: SYS_LABELS[s][1] for s in SYSTEMS if SYS_LABELS[s][1]}

    # manifests: a tool's "system" (its own, else the manifest's default) equals tools.json's
    for mf in sorted((ROOT / "manifests").glob("*.json")):
        try:
            man = json.loads(mf.read_text(encoding="utf-8"))
        except ValueError:
            out.append(f"manifests/{mf.name}: unreadable JSON")
            continue
        for t in man.get("tools", []):
            entry = by_slug.get(t.get("slug"))
            want = t.get("system", man.get("defaults", {}).get("system"))
            if entry is not None and want != entry.get("system"):
                out.append(f'manifests/{mf.name}: {t["slug"]} has "system": {json.dumps(want)}, tools.json has '
                           f'{json.dumps(entry.get("system"))}; give both the same value')

    def page_json(slug, pattern, what):
        t = by_slug.get(slug)
        if not t or not (ROOT / t["file"]).is_file():
            return None, None
        m = pattern.search((ROOT / t["file"]).read_bytes().decode("utf-8"))
        try:
            return t["file"], json.loads(m.group(1)) if m else None
        except ValueError:
            out.append(f'{t["file"]}: its {what} page data is unreadable')
            return t["file"], None

    # the Concept Codex: each app's system, the names, and the letters
    f, data = page_json(STUDY_MAP_SLUG, SM_DATA, "sm-data")
    way = "rebuild the Concept Codex (build_study_map.py, then add_tools.py manifests/learning.json)"
    if f and data is None:
        out.append(f"{f}: its sm-data page data is missing; {way}")
    elif f:
        for slug, app in sorted((data.get("tools") or {}).items()):
            want = by_slug.get(slug, {}).get("system")
            if nav_category(cfg, by_slug.get(slug, {}).get("category")) and app.get("sys") != want:
                out.append(f'{f}: lists {slug} as "{app.get("sys")}", tools.json has "{want}"; {way}')
        if data.get("sysNames") != names or data.get("sysMarks") != marks:
            out.append(f"{f}: its system names or letters differ from SYS_LABELS; {way}")

    # Record: each segment's system, the names, and each course group's system against the course page
    f, data = page_json(PROGRESS_SLUG, CP_DATA, "cp-data")
    way = "rebuild Record (build_progress_items.py --write, build_progress_page.py, then add_tools.py manifests/learning.json)"
    if f and data is not None:
        course = by_slug.get(COURSE_SLUG)
        units = None
        if course and (ROOT / course["file"]).is_file():
            units = {}
            for m in COURSE_UNIT.finditer((ROOT / course["file"]).read_bytes().decode("utf-8")):
                v = m.group(2)
                units[m.group(1)] = None if v is None else (re.findall(r"'([a-z]+)'", v) if v.startswith("[") else v.strip("'"))
        for s in data.get("segments", []):
            slug = (s.get("href") or "").strip("/") or (s.get("k") or "").replace(".", "/", 1)
            want = by_slug.get(slug, {}).get("system")
            if slug in by_slug and s.get("sys") != want:
                out.append(f'{f}: lists {slug} as "{s.get("sys")}", tools.json has "{want}"; {way}')
            if slug == COURSE_SLUG and units is not None:
                for g in s.get("groups", []):
                    if g.get("id") in units and g.get("sys") != units[g["id"]]:
                        out.append(f'{f}: lists unit {g["id"]} as {json.dumps(g.get("sys"))}, {course["file"]} has '
                                   f'{json.dumps(units[g["id"]])}; {way}')
        if data.get("sysNames") != names or data.get("sysMarks") != marks:
            out.append(f"{f}: its system names or letters differ from SYS_LABELS; {way}")

    # tools that write chips from their own script: the names and letters they carry
    want, files = sys_labels(), tool_files(cfg)
    for name, t in files:
        if not nav_category(cfg, t.get("category")) or not (ROOT / name).is_file():
            continue
        found = SYS_LABELS_BLOCK.findall((ROOT / name).read_bytes().decode("utf-8"))
        fix = f"its source takes /*@t4t-sys-labels*/{sys_labels_text()}/*@/t4t-sys-labels*/; then prepare it again"
        if not found and t["slug"] in SYS_LABEL_TOOLS:
            out.append(f"{name}: carries no /*@t4t-sys-labels*/ block (its script writes system chips); {fix}")
        for block in found:
            try:
                got = json.loads(block)
            except ValueError:
                got = None
            if got != want:
                out.append(f"{name}: its system names or letters ({' '.join(block.split())[:120]}) differ from SYS_LABELS; {fix}")
    return out


def executable_scripts(page):
    """Bodies of inline scripts the browser will run (skips src= scripts and data blocks like JSON-LD)."""
    out = []
    for m in SCRIPT.finditer(page):
        attrs, body = m.group(1), m.group(2)
        if re.search(r"\bsrc\s*=", attrs, re.I):
            continue
        t = SCRIPT_TYPE.search(attrs)
        if t and t.group(1).lower() not in RUNS:
            continue
        out.append(body)
    return out


DATA_BLOCK = re.compile(r'<script type="application/octet-stream" id="(vendor-[a-z]+)">')
JS_TYPES = {"application/ecmascript", "application/javascript", "application/x-ecmascript", "application/x-javascript",
            "text/ecmascript", "text/javascript", "text/javascript1.0", "text/javascript1.1", "text/javascript1.2",
            "text/javascript1.3", "text/javascript1.4", "text/javascript1.5", "text/jscript", "text/livescript",
            "text/x-ecmascript", "text/x-javascript", "module"}


class PageTags(HTMLParser):
    """Every start tag of every element as a browser reads it: attribute names in lower case, values unescaped, the
    first of any repeated attribute kept, and each script's text kept as written."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self._body = [], None

    def handle_starttag(self, tag, attrs):
        first = {}
        for k, v in attrs:
            first.setdefault(k, v or "")
        self.tags.append({"tag": tag, "attrs": first, "raw": self.get_starttag_text(), "body": [] if tag == "script" else None})
        self._body = self.tags[-1]["body"]

    def handle_data(self, data):
        if self._body is not None:
            self._body.append(data)

    def handle_endtag(self, tag):
        self._body = None


def script_runs(attrs):
    """The browser's rule: type trimmed of whitespace (or text/ + language when type is absent); an empty or absent
    type, a JavaScript type, or module runs, and every other type is data."""
    if "type" in attrs:
        kind = attrs["type"].strip(" \t\n\r\f").lower()
    elif attrs.get("language"):
        kind = "text/" + attrs["language"].strip(" \t\n\r\f").lower()
    else:
        kind = ""
    return kind == "" or kind in JS_TYPES, kind


def data_block_problems(page, pins):
    """With blob: in script-src, page code can run what it decodes from a data block, so the refusal checks above
    (which read the page text) see only the base64. The page's loader takes the element carrying a vendor-* id, so
    every place encoded code could sit counts, read the way the browser reads it:
      - each data block is exactly <script type="application/octet-stream" id="vendor-NAME"> holding base64 that decodes
        to a pinned file, each pin appears exactly once, and each vendor-* id belongs to one data block;
      - every other element of any kind keeps clear of vendor-* ids and of octet-stream in its attributes;
      - every other non-running script block is JSON-LD;
      - this check and the script hashing above agree on which scripts run;
      - outside the data blocks' own tags, vendor- and octet-stream appear only inside the page's running scripts."""
    p = PageTags()
    p.feed(page)
    p.close()
    out, seen, ids, running, inside = [], [], [], [], {"vendor-": 0, "octet-stream": 0}
    for t in p.tags:
        attrs, raw = t["attrs"], t["raw"]
        el = attrs.get("id", "")
        block = t["tag"] == "script" and DATA_BLOCK.fullmatch(raw)
        label = f"<{t['tag']}> " + (f"id {el}" if el else "without an id")
        if block:
            for k in inside:
                inside[k] += raw.lower().count(k)
            ids.append(block.group(1))
            body = "".join(t["body"])
            try:
                data = base64.b64decode(re.sub(r"\s+", "", body), validate=True)
            except ValueError:
                out.append(f"carries a data block ({label}) that holds something other than base64")
                continue
            h = hashlib.sha256(data).hexdigest()
            seen.append(h)
            if h not in pins:
                out.append(f"carries a data block ({label}, sha256 {h}) outside the --pin-block list")
            continue
        if el.strip(" \t\n\r\f").lower().startswith("vendor-"):
            out.append(f"carries an element ({label}) with a data block's id; with --allow-script-blob, vendor-* ids belong to the data blocks alone")
        elif any("octet-stream" in v.lower() for v in attrs.values()):
            out.append(f"carries an element ({label}) marked octet-stream outside the exact data-block form {DATA_BLOCK.pattern}")
        if t["tag"] != "script":
            continue
        runs, kind = script_runs(attrs)
        if runs:
            if "src" not in attrs:
                running.append("".join(t["body"]))
            continue
        if "octet-stream" in kind:
            out.append(f"carries a data block ({label}) outside the exact form {DATA_BLOCK.pattern}")
        elif kind != "application/ld+json":
            out.append(f"carries a script block of type {kind} ({label}); with --allow-script-blob, data blocks are application/octet-stream and pinned")
    if running != executable_scripts(page):
        out.append("holds scripts that a browser reads differently from the script hashing (an attribute or tag form it reads another way)")
    for k, n in inside.items():
        n += sum(b.lower().count(k) for b in running)
        if page.lower().count(k) != n:
            out.append(f"mentions {k} outside its data blocks and running scripts ({page.lower().count(k) - n} time(s)), in a form this check reads differently from a browser")
    out += [f"carries the data-block id {i} {ids.count(i)} times (exactly once expected)" for i in sorted(set(ids)) if ids.count(i) != 1]
    out += [f"carries the pinned file {h} {seen.count(h)} times (exactly once expected)" for h in sorted(pins) if seen.count(h) != 1]
    return out


def sha256_csp(body):
    # Browsers hash the script text after the HTML parser normalizes CRLF/CR to LF.
    norm = body.replace("\r\n", "\n").replace("\r", "\n")
    return "'sha256-" + base64.b64encode(hashlib.sha256(norm.encode("utf-8")).digest()).decode() + "'"


def main():
    ap = argparse.ArgumentParser(description="Prepare a single-file HTML tool for Tool4That.")
    ap.add_argument("source"); ap.add_argument("slug")
    ap.add_argument("--name", required=True); ap.add_argument("--description", required=True)
    ap.add_argument("--icon", default="🧰", help="one emoji for the browser tab icon")
    ap.add_argument("--force", action="store_true", help="write the page even if checks fail (review the warnings!)")
    ap.add_argument("--allow-script", action="append", default=[], metavar="URL", help="allow scripts from this exact https address prefix")
    ap.add_argument("--accept-runtime-fallback", action="store_true", help="accept guarded window.claude use that falls back when absent")
    ap.add_argument("--frame-guard", action="store_true", help="add a guard that refuses to run inside another site's frame")
    ap.add_argument("--allow-connect", action="append", default=[], metavar="URL", help="allow fetching data from this exact https address prefix")
    ap.add_argument("--allow-wasm", action="store_true", help="allow WebAssembly ('wasm-unsafe-eval'); still no eval of JavaScript")
    ap.add_argument("--allow-worker-blob", action="store_true", help="allow a web worker started from a blob: address")
    ap.add_argument("--allow-connect-data", action="store_true", help="add data: to connect-src (an engine decoding its own embedded WebAssembly); data: never reaches the network")
    ap.add_argument("--allow-script-blob", action="store_true", help="add blob: to script-src (libraries the page decodes from its own embedded data blocks, each checked against --pin-block)")
    ap.add_argument("--pin-block", action="append", default=[], metavar="SHA256", help="with --allow-script-blob: the SHA-256 of one file the page carries as a data block (repeat for each)")
    ap.add_argument("--out", default="index.html", metavar="NAME", help="file name to write inside SLUG/ (default index.html)")
    ap.add_argument("--category", help="the tool's category slug (add_tools.py passes it; otherwise read from tools.json)")
    ap.add_argument("--series", help="with --category: the tool's series slug")
    ap.add_argument("--section", help="with --category: the tool's section slug")
    ap.add_argument("--system", choices=SYSTEMS, help="a Cyber tool's system, for its system colors (add_tools.py passes it; otherwise read from tools.json)")
    a = ap.parse_args()
    if SITE_BAD:
        sys.exit("site.json problems, nothing written:\n  " + "\n  ".join(SITE_BAD))
    pins = {h.lower() for h in a.pin_block}
    if any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in pins):
        sys.exit("--pin-block takes a SHA-256 in hex (64 characters).")
    if a.allow_script_blob and not pins:
        sys.exit("--allow-script-blob needs the SHA-256 of each embedded file it may run: add one --pin-block SHA256 per data block.")
    if pins and not a.allow_script_blob:
        sys.exit("--pin-block goes with --allow-script-blob.")
    if not re.fullmatch(r"[\w.-]+\.html", a.out) or a.out.startswith("."):
        sys.exit(f"--out must be a plain .html file name: {a.out}")

    a.name = resolve_names(a.name, where="--name")
    a.description = resolve_names(a.description, where="--description")
    page = MARK.sub("", resolve_names(Path(a.source).read_text(encoding="utf-8"), where=a.source))
    page = re.sub(r'<meta\s+http-equiv\s*=\s*["\']Content-Security-Policy["\'][^>]*>\s*', "", page, flags=re.I)
    problems = [why for rx, why in BLOCKERS if re.search(rx, page, re.I)]
    if a.accept_runtime_fallback:
        problems = [w for w in problems if "claude.ai-only" not in w]
    if a.allow_script_blob:
        problems += data_block_problems(page, pins)
    for u in a.allow_script:
        if not re.match(r"https://[\w.-]+/", u):
            sys.exit(f"--allow-script must be an https:// address: {u}")
    for u in a.allow_connect:
        if not re.match(r"https://[\w.-]+/", u):
            sys.exit(f"--allow-connect must be an https:// address: {u}")
    for why in problems:
        print(f"CHECK FAILED: the page {why}.")
    if problems and not a.force:
        sys.exit("Not written. Make the page self-contained, or re-run with --force after reviewing.")
    if not re.search(r"<head\b[^>]*>", page, re.I) or not re.search(r"</body\s*>", page, re.I):
        sys.exit("Not written: the page needs <head> and </body>.")

    slug = a.slug.strip("/")
    url = f"{SITE}/{slug}/"
    if a.frame_guard:
        guard = ("<script>if(window.top!==window.self){document.addEventListener('DOMContentLoaded',function(){var m=document.createElement('main');"
                 "m.setAttribute('style','max-width:520px;margin:12vh auto;padding:28px;font:16px/1.5 system-ui,sans-serif;text-align:center');"
                 "var h=document.createElement('h1');h.textContent='Open this tool in its own tab';var p=document.createElement('p');"
                 "p.textContent=\"To protect your data, this tool doesn't run inside another website.\";var a=document.createElement('a');"
                 "a.href=location.href.split('#')[0];a.target='_blank';a.rel='noopener noreferrer';a.textContent='Open it directly';"
                 "m.append(h,p,a);document.body.replaceChildren(m);});throw new Error('framed');}</script>\n")
        bm = re.search(r"<body\b[^>]*>\s*", page, re.I)
        page = page[:bm.end()] + guard + page[bm.end():]
    cat, extra_tool = tool_place(CFG, slug, a)
    if not cat:
        print(f"Note: {slug} isn't in tools.json yet, so it gets no site bar. For a Cyber tool, pass --category cyber "
              "(plus --series or --section), or prepare it again once tools.json lists it.")
    nav = nav_category(CFG, cat) if cat else None
    # the system colors go to a tool of a category with the site bar; a tool of any other category gets none
    system = tool_system(CFG, slug, a) if nav else None
    if system is not None and system not in SYSTEMS:
        sys.exit(f'Not written: tools.json gives {slug} the system "{system}"; use one of: ' + ", ".join(SYSTEMS) + ".")
    if nav and not system:
        print('Note: system colors left out. Give the tool a "system" in tools.json (windows, unix, cisco, all, or none), or pass --system.')
    if nav:
        # the site bar, script included, goes in before the hashes are worked out, so the policy pins its script
        at, before = nav_at(page), len(executable_scripts(page))
        if at is None:
            sys.exit("Not written: the page needs <body>.")
        page = page[:at] + nav_block(CFG, cat, slug + "/", ("tool", slug), tool_page=True, extra_tool=extra_tool) + page[at:]
        if len(executable_scripts(page)) != before + 1:
            sys.exit("Not written: the site bar's script didn't land as one script of its own (check the page's <body> tag).")
    # the footer block (with the privacy card's script while it is on) goes in before the hashes are worked out too
    foot = foot_block(CFG, slug, cat)
    body_end = list(re.finditer(r"</body\s*>", page, re.I))[-1]
    page = page[:body_end.start()] + foot + page[body_end.start():]
    hashes = page_hashes(page)
    scripts = " ".join(hashes + (["'wasm-unsafe-eval'"] if a.allow_wasm else []) + sorted(a.allow_script) + (["blob:"] if a.allow_script_blob else []))
    csp = "default-src 'none'; " + (f"script-src {scripts}; " if scripts else "") + \
          (f"connect-src {' '.join((['data:'] if a.allow_connect_data else []) + sorted(a.allow_connect))}; " if a.allow_connect or a.allow_connect_data else "") + \
          ("worker-src blob:; " if a.allow_worker_blob else "") + \
          "style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
    icon = "data:image/svg+xml," + urllib.parse.quote(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>{a.icon}</text></svg>", safe="")
    e = lambda s: html.escape(s, quote=True)
    tags = [f'<meta http-equiv="Content-Security-Policy" content="{csp}">', '<meta name="referrer" content="no-referrer">']
    if not re.search(r'<meta\s+name\s*=\s*["\']description', page, re.I):
        tags.append(f'<meta name="description" content="{e(a.description)}">')
    tags += [f'<link rel="canonical" href="{url}">']
    if not re.search(r'rel\s*=\s*["\'](?:shortcut\s+)?icon', page, re.I):
        tags.append(f'<link rel="icon" href="{icon}">')
    tags += [f'<meta property="og:type" content="website">', f'<meta property="og:site_name" content="Tool4That">',
             f'<meta property="og:title" content="{e(a.name)}">', f'<meta property="og:description" content="{e(a.description)}">',
             f'<meta property="og:url" content="{url}">', f'<meta property="og:image" content="{SITE}/og-image.png">',
             '<meta name="twitter:card" content="summary_large_image">']
    block = "<!-- tool4that:head -->\n" + "\n".join(tags) + "\n<!-- /tool4that:head -->\n"
    # the head block goes in right after the charset tag, and the system-color block right after it, before the
    # page's own <style>, so the page's CSS wins any tie
    at = head_at(page)
    page = page[:at] + block + (sys_block(system) if system else "") + page[at:]

    out = ROOT / slug / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"Wrote {out.relative_to(ROOT)}: {len(hashes)} script(s) pinned, " + (f"{len(pins)} data block(s) pinned, " if pins else "") + f"{len(page.encode()):,} bytes.")
    if a.out == "index.html":
        print('Next: add it to tools.json (leave "sha256" and "updated" empty), then run build_hub.py.')
    else:
        print(f"Next: list {slug}/{a.out} under the tool's \"extras\" in tools.json, then run build_hub.py.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--refresh-nav"]:
        refresh_nav(sys.argv[2:])
    elif sys.argv[1:] == ["--check-codec"]:
        check_codec()
    elif sys.argv[1:] == ["--sys-palette"]:
        sys_palette()
    elif sys.argv[1:] == ["--names"]:
        print(json.dumps(name_ledger(), indent=1))
    else:
        main()
