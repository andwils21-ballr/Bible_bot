#!/usr/bin/env python3
"""Build the navigable reading site into docs/ (GitHub Pages serves it free).

Left rail = books, click a book = its chapters, click a chapter = read it.
Output is a shell page plus one JSON file per book, so the rail never reloads.
Stdlib only. Run from the repo root:  python3 build_site.py
"""
import hashlib
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
BOOKS_DIR = os.path.join(ROOT, "books")
DOCS = os.path.join(ROOT, "docs")


def parse_chapter(path):
    """Split a chapter file into its frontmatter dict and body text."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    meta = {}
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    else:
        body = text
    return meta, body.strip()


VERSE_RE = re.compile(r"^\*\*(\d+)\*\*\s+(.*)$", re.S)


def inline(s):
    """Escape, then re-apply the only inline markup the spec allows."""
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", s)
    # [text](#/joshua/s1/4): a note pointing into the site, such as the map
    s = re.sub(r"\[([^\]]+)\]\((#/[^)\s]+)\)", r'<a href="\2">\1</a>', s)
    return s.replace("  \n", "<br>\n")


def split_notes(body):
    """Return (prose, note_items). Lists only ever occur under `## Notes`, and a
    note may run to several paragraphs, so the notes are parsed line by line
    rather than by blank-line blocks — otherwise a note with a second paragraph
    swallows every note after it."""
    marker = re.search(r"^## Notes\s*$", body, re.M)
    if not marker:
        return body, []
    prose, rest = body[:marker.start()], body[marker.end():]
    items, cur = [], None
    for line in rest.splitlines():
        if line.startswith("- "):              # a new note begins
            if cur is not None:
                items.append(cur)
            cur = [line[2:].strip()]
        elif cur is None:
            continue                            # nothing open yet
        elif not line.strip():
            cur.append("")                      # paragraph break inside a note
        else:
            if cur and cur[-1] == "":
                cur.append(line.strip())        # start of a continuation para
            else:
                cur[-1] = (cur[-1] + " " + line.strip()).strip()
    if cur is not None:
        items.append(cur)
    # each item is a list of paragraphs
    return prose, [[p for p in it if p] for it in items]


def to_html(body):
    """Render the narrow Markdown subset the spec permits."""
    prose, notes = split_notes(body)
    out = []
    for block in re.split(r"\n\s*\n", prose):
        block = block.strip()
        if not block or block == "---":
            continue
        if block.startswith("# "):
            out.append(f"<h1>{inline(block[2:])}</h1>")
        elif block.startswith("## "):
            out.append(f"<h2>{inline(block[3:].strip())}</h2>")
        else:
            m = VERSE_RE.match(block)
            if m:
                n, rest = m.group(1), m.group(2)
                out.append(
                    f'<p class="v" id="v{n}">'
                    f'<a class="vn" href="#v{n}">{n}</a>{inline(rest)}</p>'
                )
            else:
                out.append(f"<p>{inline(block)}</p>")
    if notes:
        out.append('<h2 class="notes-head">Notes</h2>')
        lis = "".join(
            "<li>" + "".join(f"<p>{inline(p)}</p>" for p in item) + "</li>"
            for item in notes
        )
        out.append(f'<ul class="notes">{lis}</ul>')
    return "\n".join(out)


def to_speech(body):
    """Plain text for the read-aloud player: the rendering only.

    Stops at the Notes heading — the notes are written to be read, not heard,
    and are full of transliterated Hebrew that is meaningless spoken aloud.
    Returns a list of chunks, one per verse or heading, so the player can speak
    them one at a time and highlight as it goes."""
    chunks = []
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block or block == "---":
            continue
        if block.startswith("## "):
            if block[3:].strip().lower() == "notes":
                break                      # everything after this is notes
            chunks.append({"id": "", "text": block[3:].strip()})
        elif block.startswith("# "):
            chunks.append({"id": "", "text": block[2:].strip()})
        elif block.startswith("- "):
            continue
        else:
            m = VERSE_RE.match(block)
            text = m.group(2) if m else block
            # Later verses run on inside one block (the blessing, Numbers 6:24-26):
            # drop their bold numbers so the player does not read them aloud.
            text = re.sub(r"[ ]{2,}\n\*\*\d+\*\*[ ]+", " ", text).replace("  \n", " ")
            text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
            text = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"\1", text)
            if m:
                chunks.append({"id": "v" + m.group(1), "text": text})
            elif chunks and chunks[-1]["id"]:
                # A paragraph with no verse number continues the verse above:
                # the lines of a song after "and they said:". Skipping it once
                # left Exodus 15:1 and 15:21 announcing a song and never singing.
                chunks[-1]["text"] += " " + text
    return chunks


def main():
    manifest = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)

    rail = []
    visuals = {}        # title -> entry; one list of every chart, in book order
    for book in manifest["books"]:
        folder = os.path.join(BOOKS_DIR, f"{book['order']}-{book['slug']}")
        chapters, supps = [], []
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if not name.endswith(".md"):
                    continue
                meta, body = parse_chapter(os.path.join(folder, name))
                if meta.get("kind") == "supplement":
                    # A chart or table that belongs to this book and sits after
                    # its last chapter. The body is trusted HTML from the repo,
                    # passed through as-is; its CSS is scoped under .supp.
                    supps.append({
                        "n": int(meta.get("order", 1)),
                        "title": meta.get("title", ""),
                        "html": body.strip(),
                        "about": meta.get("about", ""),
                    })
                    continue
                chapters.append({
                    "n": int(meta.get("chapter", 0)),
                    "title": meta.get("title", ""),
                    "status": meta.get("status", "rendered"),
                    "html": to_html(body),
                    "speech": to_speech(body),
                })
            chapters.sort(key=lambda c: c["n"])
            supps.sort(key=lambda c: c["n"])
        with open(os.path.join(DOCS, "data", f"{book['slug']}.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"book": book, "chapters": chapters,
                       "supplements": supps}, f, ensure_ascii=False)
        for c in supps:
            # A chart that belongs to two books is the same file in both, with
            # the same title: list it once, and name both books.
            v = visuals.setdefault(c["title"], {"title": c["title"],
                                                "about": c["about"], "books": []})
            v["books"].append({"slug": book["slug"], "title": book["title"],
                               "n": c["n"]})
        rail.append({**book, "done": len([c for c in chapters
                                          if c["status"] == "rendered"])})

    with open(os.path.join(DOCS, "data", "manifest.json"), "w",
              encoding="utf-8") as f:
        json.dump({"books": rail, "visuals": list(visuals.values())}, f,
                  ensure_ascii=False, indent=1)

    # A fingerprint of the data, added to every data URL, so a browser holding
    # an old copy of a book fetches the new one as soon as the content changes.
    h = hashlib.sha1()
    data_dir = os.path.join(DOCS, "data")
    for name in sorted(os.listdir(data_dir)):
        with open(os.path.join(data_dir, name), "rb") as f:
            h.update(f.read())
    with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
        f.write(SHELL.replace("__BUILD__", h.hexdigest()[:12]))

    done = sum(b["done"] for b in rail)
    total = sum(b["chapters"] for b in rail)
    print(f"docs/ built — {done}/{total} chapters rendered "
          f"({done / total * 100:.1f}%)" if total else "docs/ built")


SHELL = r"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,">
<title>The Ethiopian Canon — A Close Rendering</title>
<style>
  :root{
    --bg:#fbfaf7; --ink:#20211f; --muted:#6c6a63; --rule:#e2ded4;
    --accent:#7a5c2e; --panel:#f4f1ea;
  }
  @media (prefers-color-scheme:dark){
    :root{ --bg:#16171a; --ink:#e8e5dd; --muted:#9a968c; --rule:#2e3035;
           --accent:#c8a86a; --panel:#1d1f23; }
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
       font:16px/1.65 Georgia,'Iowan Old Style',serif}
  #wrap{display:flex;min-height:100vh}
  nav{width:270px;flex:none;border-right:1px solid var(--rule);
      background:var(--panel);overflow-y:auto;height:100vh;position:sticky;top:0}
  nav h1{font-size:14px;letter-spacing:.09em;text-transform:uppercase;
         color:var(--muted);margin:0;padding:20px 18px 12px;font-weight:600}
  nav a{display:block;padding:6px 18px;color:var(--ink);text-decoration:none;
        font-size:14.5px;border-left:3px solid transparent}
  nav a:hover{background:rgba(122,92,46,.09)}
  nav a.on{border-left-color:var(--accent);color:var(--accent);font-weight:700}
  nav a .ct{float:right;color:var(--muted);font-size:12px;font-weight:400}
  nav a.pending{color:var(--muted)}
  nav a.mk{background:rgba(200,168,106,.22);border-left-color:var(--accent)}
  nav a.mk::before{content:"\2605\00a0";color:var(--accent)}
  nav a.vis{border-top:1px solid var(--rule);margin-top:8px;padding:12px 18px 18px}
  nav{padding-bottom:76px}          /* so the read-aloud bar never covers the last entry */
  main{flex:1;min-width:0;padding:44px 6vw 140px;max-width:820px}
  /* a supplement is a chart, not a reading column - let it have the room */
  main.wide{max-width:1500px;padding-left:3vw;padding-right:3vw}
  .chips{display:flex;flex-wrap:wrap;gap:7px;margin:0 0 30px}
  .chips a{display:block;min-width:40px;text-align:center;padding:7px 10px;
           border:1px solid var(--rule);border-radius:4px;text-decoration:none;
           color:var(--ink);font-size:14px}
  .chips a:hover{border-color:var(--accent);color:var(--accent)}
  .chips a.on{background:var(--accent);border-color:var(--accent);color:var(--bg)}
  h1{font-size:30px;font-weight:600;margin:0 0 6px;letter-spacing:-.01em}
  h2{font-size:17px;font-weight:600;color:var(--accent);margin:34px 0 14px;
     letter-spacing:.01em}
  h2.notes-head{border-top:1px solid var(--rule);padding-top:26px;margin-top:48px}
  p.v{margin:0 0 13px;text-indent:0}
  a.vn{color:var(--muted);font:600 11px/1 ui-sans-serif,system-ui,sans-serif;
       vertical-align:super;margin-right:6px;text-decoration:none}
  a.vn:hover{color:var(--accent)}
  ul.notes{font-size:14.5px;color:var(--muted);padding-left:20px}
  ul.notes li{margin:0 0 16px}
  ul.notes li p{margin:0 0 9px}
  ul.notes li p:last-child{margin-bottom:0}
  ul.notes strong{color:var(--ink)}
  .lede{color:var(--muted);margin:0 0 34px;font-size:15px}
  .pager{display:flex;gap:10px;align-items:stretch;margin:48px 0 0;
         border-top:1px solid var(--rule);padding-top:22px}
  .pager a{flex:1;display:flex;flex-direction:column;justify-content:center;
           gap:3px;padding:14px 16px;border:1px solid var(--rule);
           border-radius:6px;text-decoration:none;color:var(--ink);
           font:14px/1.3 ui-sans-serif,system-ui,sans-serif}
  .pager a:hover{border-color:var(--accent)}
  .pager a.up{flex:0 0 auto;justify-content:center;text-align:center;
              color:var(--muted)}
  .pager a.nx{text-align:right}
  .pager small{color:var(--muted);font-size:12px;letter-spacing:.06em;
               text-transform:uppercase}
  .pager b{font-weight:600;font-size:16px}
  .stub{border:1px dashed var(--rule);padding:22px;color:var(--muted);
        border-radius:5px}
  p.v.speaking{background:rgba(122,92,46,.14);border-radius:3px;
               box-shadow:0 0 0 4px rgba(122,92,46,.14)}
  #player{position:fixed;left:0;right:0;bottom:0;z-index:20;display:none;
          gap:12px;align-items:center;padding:10px 14px;
          background:var(--panel);border-top:1px solid var(--rule);
          font:14px/1 ui-sans-serif,system-ui,sans-serif}
  #player.on{display:flex}
  #player button{font:inherit;cursor:pointer;border:1px solid var(--rule);
                 background:var(--bg);color:var(--ink);border-radius:6px;
                 padding:11px 16px;min-width:88px}
  #player button.primary{background:var(--accent);border-color:var(--accent);
                         color:var(--bg);font-weight:700}
  #player label{color:var(--muted);display:flex;align-items:center;gap:6px}
  #player select{font:inherit;padding:8px;border-radius:6px;
                 border:1px solid var(--rule);background:var(--bg);color:var(--ink)}
  #pvoice{max-width:44vw;text-overflow:ellipsis}
  #pvoicewrap[hidden]{display:none}
  .chips a.last{outline:2px solid var(--accent);outline-offset:1px}
  .chips a.mk{outline:2px solid var(--accent);outline-offset:1px;font-weight:700}
  .mkbar{margin:0 0 14px;font-size:14px;color:var(--muted)}
  .mkbar button{font:inherit;cursor:pointer;border:1px solid var(--rule);
    background:var(--bg);color:var(--ink);border-radius:6px;padding:7px 12px;
    margin-right:8px}
  .mkbar button:hover{border-color:var(--accent);color:var(--accent)}
  .chips a.sup{min-width:0;font-style:italic}
  .vlist a{display:block;padding:14px 16px;margin:0 0 10px;text-decoration:none;
           border:1px solid var(--rule);border-radius:6px;color:var(--ink)}
  .vlist a:hover{border-color:var(--accent)}
  .vlist b{display:block;font-size:17px;font-weight:600;color:var(--accent)}
  .vlist span{display:block;font-size:15px;line-height:1.5;margin:2px 0 5px}
  .vlist small{color:var(--muted);font:12.5px/1.4 ui-sans-serif,system-ui,sans-serif}
  .supp{margin:0 0 30px}
  .supp img{max-width:100%}
  a.resume{display:inline-block;padding:11px 16px;border-radius:8px;
    background:var(--accent);color:#fff;text-decoration:none;font-weight:600}
  p.v{cursor:pointer}
  #ptxt{flex:1;color:var(--muted);overflow:hidden;text-overflow:ellipsis;
        white-space:nowrap}
  @media(max-width:760px){
    #player{flex-wrap:wrap;gap:8px;padding:8px 10px}
    #player button{flex:1 1 auto;min-width:0;padding:13px 10px}
    #player label{font-size:13px}
    #ptxt{display:none}
    nav{max-height:30vh}
    #wrap{display:block}
    nav{width:auto;height:auto;position:static;border-right:0;
        border-bottom:1px solid var(--rule);max-height:42vh;padding-bottom:0}
    main{padding:28px 20px 190px}
  }
</style>
<div id="wrap"><nav id="rail"></nav><main id="view"></main></div>
<div id="player">
  <button id="pprev" title="Previous verse">&#9664;&#9664;</button>
  <button id="pplay" class="primary">Read aloud</button>
  <button id="pfwd" title="Next verse">&#9654;&#9654;</button>
  <button id="pstop">Stop</button>
  <label id="pvoicewrap">Voice
    <select id="pvoice"></select>
  </label>
  <label>Speed
    <select id="prate">
      <option value="0.8">0.8</option><option value="0.9">0.9</option>
      <option value="1" selected>1.0</option><option value="1.1">1.1</option>
      <option value="1.25">1.25</option><option value="1.5">1.5</option>
    </select>
  </label>
  <label><input type="checkbox" id="pnext" checked> Keep going</label>
  <span id="ptxt"></span>
</div>
<script>
let BOOKS=[], VIS=[], cache={};      // VIS: every chart, listed under #/visuals
const rail=document.getElementById('rail'), view=document.getElementById('view');

function markHash(){ return (say('mark')||'').split('|')[0]; }   // the bookmark you set
function focusSlug(){ return (markHash()||say('last')||'').split('/')[1]; }
function drawRail(slug){
  const mk=focusSlug();     // your set bookmark's book, else the book last read
  rail.innerHTML='<h1>The Ethiopian Canon</h1>'+BOOKS.map(b=>
    `<a href="#/${b.slug}" class="${b.slug===slug?'on':''}${b.slug===mk?' mk':''}${b.done?'':' pending'}">`+
    `${b.order}. ${b.title}<span class="ct">${b.done||'—'}</span></a>`).join('')+
    `<a href="#/visuals" class="vis${slug==='visuals'?' on':''}">Visuals`+
    `<span class="ct">${VIS.length}</span></a>`;
}
async function load(slug){
  if(!cache[slug]) cache[slug]=await (await fetch(`data/${slug}.json?v=__BUILD__`)).json();
  return cache[slug];
}
function pager(d,cur){
  const list=d.chapters, i=list.findIndex(c=>c.n==cur);
  if(i<0) return '';
  const prev=list[i-1], next=list[i+1], slug=d.book.slug, title=d.book.title;
  const cell=(c,cls,label)=>c
    ? `<a class="${cls}" href="#/${slug}/${c.n}"><small>${label}</small>`+
      `<b>${title} ${c.n}</b></a>`
    : '';
  const sup=next?null:(d.supplements||[])[0];   // past the last chapter: the chart
  return '<div class="pager">'+
    cell(prev,'pv','Previous')+
    `<a class="up" href="#/${slug}"><small>All</small><b>${title}</b></a>`+
    (sup?`<a class="nx" href="#/${slug}/s${sup.n}"><small>Next</small>`+
         `<b>${sup.title}</b></a>`
        :cell(next,'nx','Next'))+
    '</div>';
}

function nextStop(slug,ch){          // where "keep going" goes when a chapter ends
  const d=cache[slug]; if(!d) return null;
  const list=d.chapters, i=list.findIndex(c=>String(c.n)===String(ch));
  if(i<0) return null;
  if(list[i+1]) return `#/${slug}/${list[i+1].n}`;
  const s=(d.supplements||[])[0];
  return s?`#/${slug}/s${s.n}`:null;   // no next chapter and no chart: stop
}

function chips(d,cur){
  if(!d.chapters.length) return '';
  const last=(say('last')||'').split('/');            // #/slug/ch
  const lastSlug=last[1], lastCh=last[2];
  const nums=d.chapters.map(c=>{
    const here = c.n==cur ? ' on' : '';
    const seen = (d.book.slug===lastSlug && String(c.n)===lastCh) ? ' last' : '';
    const mk = markHash()==='#/'+d.book.slug+'/'+c.n ? ' mk' : '';
    return `<a href="#/${d.book.slug}/${c.n}" class="${here}${seen}${mk}">`+
           `${c.status==='need_source'?'—':c.n}</a>`;
  }).join('');
  const sups=(d.supplements||[]).map(s=>{
    const id='s'+s.n, here = id===String(cur) ? ' on' : '';
    return `<a href="#/${d.book.slug}/${id}" class="sup${here}">${s.title}</a>`;
  }).join('');
  const bar=/^\d+$/.test(String(cur||''))
    ? `<div class="mkbar" id="mkbar">${mkBtn(d.book.slug,cur)}</div>` : '';
  return bar+'<div class="chips">'+nums+sups+'</div>';
}
function mkBtn(slug,ch){            // the "set bookmark" button for this chapter
  const here='#/'+slug+'/'+ch, m=markHash(), [,ms,mc]=m.split('/');
  if(m===here) return '<button onclick="clearMark()">&#9733; Bookmark is here &middot; clear</button>';
  const b=BOOKS.find(x=>x.slug===ms);
  return `<button onclick="setMark()">&#9734; ${b?'Move bookmark here':'Set bookmark here'}</button>`+
    (b?`<span>Now at <a href="${m}">${b.title} ${mc}</a></span>`:'');
}
function refreshMark(){
  const [,slug,ch]=location.hash.split('/');
  drawRail(slug);
  const bar=document.getElementById('mkbar'); if(bar) bar.innerHTML=mkBtn(slug,ch);
  document.querySelectorAll('.chips a').forEach(a=>
    a.classList.toggle('mk',a.getAttribute('href')===markHash()));
}
function setMark(){ keep('mark',location.hash); refreshMark(); }
function clearMark(){ try{localStorage.removeItem('mark')}catch(e){} refreshMark(); }
function showChart(top,s,foot){       // draw a chart between its links
  view.innerHTML=top+(s?`<div class="supp">${s.html}</div>`
                       :'<p class="stub">Not found.</p>')+foot;
  // innerHTML leaves a script inert; a chart that moves (the Joshua map) needs it run
  view.querySelectorAll('.supp script').forEach(o=>{
    const n=document.createElement('script');
    for(const a of o.attributes) n.setAttribute(a.name,a.value);
    n.textContent=o.textContent; o.replaceWith(n);
  });
  window.scrollTo(0,0); stop(); P.q=[]; bar.classList.remove('on');
}
const inBooks=v=>v.books.map(b=>`<a href="#/${b.slug}">${b.title}</a>`).join(' and ');
async function visuals(ch){            // the Visuals tab: its list, then one at a time
  // Addresses are #/visuals/s1, s2... in book order. Keep the s: the Genesis map
  // reads the address, and shows its print version without it.
  if(!ch){
    view.innerHTML=`<h1>Visuals</h1><p class="lede">${VIS.length} charts, maps and `+
      'pictures. Each one also comes after the last chapter of its book.</p>'+
      '<div class="vlist">'+VIS.map((v,i)=>`<a href="#/visuals/s${i+1}"><b>${v.title}</b>`+
        `<span>${v.about}</span><small>${v.books.map(b=>b.title).join(' and ')}</small></a>`
      ).join('')+'</div>';
    window.scrollTo(0,0);
    if(innerWidth<=760) view.scrollIntoView({block:'start'});
    return;
  }
  const i=Number(ch.slice(1))-1, v=VIS[i], b=v&&v.books[0];
  const s=b&&(await load(b.slug)).supplements.find(x=>x.n===b.n);
  const cell=(j,cls,label)=>VIS[j]
    ? `<a class="${cls}" href="#/visuals/s${j+1}"><small>${label}</small><b>${VIS[j].title}</b></a>`:'';
  showChart('<div class="chips">'+VIS.map((x,j)=>
      `<a href="#/visuals/s${j+1}" class="sup${j===i?' on':''}">${x.title}</a>`).join('')+'</div>',
    s,(v?`<p class="lede">Goes with ${inBooks(v)}.</p>`:'')+'<div class="pager">'+
      cell(i-1,'pv','Previous')+'<a class="up" href="#/visuals"><small>All</small><b>Visuals</b></a>'+
      cell(i+1,'nx','Next')+'</div>');
  const c=view.querySelector('.supp');       // on a phone, start at the chart itself
  if(innerWidth<=760 && c) c.scrollIntoView({block:'start'});
}
async function route(){
  const [,slug,ch]=(location.hash||'').replace(/^#/,'').split('/');
  view.classList.toggle('wide',/^s\d+$/.test(ch||''));   // charts get the full width
  drawRail(slug);
  if(!ch){ stop(); bar.classList.remove('on'); }
  if(!slug){
    const done=BOOKS.reduce((a,b)=>a+b.done,0),
          all=BOOKS.reduce((a,b)=>a+b.chapters,0);
    view.innerHTML='<h1>A Close Rendering</h1><p class="lede">'+
      'The Ethiopian Orthodox Tewahedo canon, rendered chapter by chapter with '+
      'attention to what English normally loses. Choose a book at left.</p>'+
      `<p class="lede">${done} of ${all} chapters rendered.</p>`+resumeLink();
    return;
  }
  if(slug==='visuals') return visuals(ch);
  const d=await load(slug);
  if(!ch){
    view.innerHTML=`<h1>${d.book.title}</h1><p class="lede">`+
      (d.chapters.length?`${d.chapters.length} of ${d.book.chapters} chapters`
                        :'Not yet begun.')+'</p>'+chips(d);
    return;
  }
  if(/^s\d+$/.test(ch)){                              // a supplement, not a chapter
    const sl=d.supplements||[], si=sl.findIndex(x=>'s'+x.n===ch), s=sl[si];
    const sp=sl[si-1], sn=sl[si+1];                  // Genesis has two: a chart, then a map
    showChart(chips(d,ch),s,`<div class="pager">`+
      (sp ? `<a class="pv" href="#/${slug}/s${sp.n}"><small>Previous</small><b>${sp.title}</b></a>`
      : d.chapters.length
        ? `<a class="pv" href="#/${slug}/${d.chapters[d.chapters.length-1].n}">`+
          `<small>Previous</small><b>${d.book.title} `+
          `${d.chapters[d.chapters.length-1].n}</b></a>` : '')+
      `<a class="up" href="#/${slug}">`+
      `<small>All</small><b>${d.book.title}</b></a>`+
      (s && sn ? `<a class="nx" href="#/${slug}/s${sn.n}"><small>Next</small><b>${sn.title}</b></a>` : '')+
      `</div>`);
    keep('last','#/'+slug+'/'+ch);
    return;
  }
  const c=d.chapters.find(x=>x.n==ch);
  view.innerHTML=chips(d,ch)+(c?c.html:'<p class="stub">Not yet rendered.</p>')
             +pager(d,ch);
  window.scrollTo(0,0);
  const wasPlaying=P.on;
  stop(); P.q=(c&&c.speech)||[]; P.i=0;
  bar.classList.toggle('on',P.q.length>0);
  keep('last',location.hash);
  if(innerWidth<=760) view.scrollIntoView({block:'start'});  // skip past the rail
  if(wasPlaying && P.q.length) setTimeout(play,350);   // chapter auto-advance
}

/* ---- read aloud -------------------------------------------------------- */
const P={q:[],i:0,on:false,lock:null,tick:null,voices:[],tok:0,retry:0,u:null};
const el=id=>document.getElementById(id);
const bar=el('player'), bPlay=el('pplay'), bStop=el('pstop'),
      bPrev=el('pprev'), bFwd=el('pfwd'),
      selRate=el('prate'), cbNext=el('pnext'), out=el('ptxt'),
      selVoice=el('pvoice'), voiceWrap=el('pvoicewrap');

function say(t){ try{return localStorage.getItem(t)}catch(e){return null} }
function keep(t,v){ try{localStorage.setItem(t,v)}catch(e){} }

async function wake(want){
  try{
    if(want && 'wakeLock' in navigator && !P.lock)
      P.lock=await navigator.wakeLock.request('screen');
    if(!want && P.lock){ P.lock.release(); P.lock=null; }
  }catch(e){}
}

function stop(){
  P.on=false; P.tok++; speechSynthesis.cancel(); clearInterval(P.tick); P.tick=null;
  document.querySelectorAll('p.v.speaking').forEach(n=>n.classList.remove('speaking'));
  bPlay.textContent='Read aloud'; out.textContent=''; wake(false);
}

function speakAt(n){
  if(!P.on) return;
  if(n>=P.q.length){                       // chapter finished
    const [,slug,ch]=(location.hash||'').replace(/^#/,'').split('/');
    const nx=(cbNext.checked && slug && ch)?nextStop(slug,ch):null;
    if(nx) location.hash=nx;                       // route() restarts playback
    else stop();
    return;
  }
  P.i=n; const chunk=P.q[n];
  document.querySelectorAll('p.v.speaking').forEach(x=>x.classList.remove('speaking'));
  if(chunk.id){
    const node=document.getElementById(chunk.id);
    if(node){ node.classList.add('speaking');
      node.scrollIntoView({block:'center',behavior:'smooth'}); }
  }
  out.textContent=chunk.text.slice(0,90);
  const u=new SpeechSynthesisUtterance(chunk.text);
  const v=P.voices.find(x=>x.name===selVoice.value);
  if(v){ u.voice=v; u.lang=v.lang; }
  u.rate=parseFloat(selRate.value);
  const tok=++P.tok;                       // this utterance's ticket
  let started=false;
  u.onstart=()=>{ started=true; P.retry=0; };
  // Safari and Chrome sometimes end or interrupt a new utterance at once when
  // it follows a cancel(); that is not the verse finishing, so say it again
  // instead of moving on (this was the skip to the verse after the one tapped)
  const done=e=>{
    if(tok!==P.tok) return;
    const cut=e && (e.error==='interrupted' || e.error==='canceled');
    if((!started || cut) && P.retry<2){
      P.retry++; setTimeout(()=>{ if(tok===P.tok) speakAt(n); },250); return;
    }
    P.retry=0; speakAt(n+1);
  };
  u.onend=()=>done(); u.onerror=done;
  P.u=u;                                   // keep it alive, or its events can be lost
  speechSynthesis.speak(u);
}

function play(){
  if(!P.q.length) return;
  P.on=true; bPlay.textContent='Pause'; wake(true);
  // desktop Chrome stops long speech after a while; nudging it keeps it alive.
  // Not on iPhone or iPad, where the nudge itself can end the verse early
  clearInterval(P.tick);
  if(!/iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent) || /Chrome/.test(navigator.userAgent) && !/CriOS/.test(navigator.userAgent))
    P.tick=setInterval(()=>{ if(P.on && speechSynthesis.speaking && !speechSynthesis.paused)
                               { speechSynthesis.pause(); speechSynthesis.resume(); } },9000);
  speakAt(P.i);
}

bPlay.onclick=()=>{ if(P.on){ P.on=false; P.tok++; speechSynthesis.cancel();
                              clearInterval(P.tick); bPlay.textContent='Resume';
                              wake(false); } else play(); };
bStop.onclick=()=>{ P.i=0; stop(); };

// step one verse at a time, and start playing if we were not
function jump(n){
  if(!P.q.length) return;
  n=Math.max(0,Math.min(n,P.q.length-1));
  const tok=++P.tok;                       // void the utterance we are killing
  speechSynthesis.cancel();
  P.i=n; P.retry=0;
  // give the browser a moment to finish cancelling before the next verse,
  // or it may swallow the new one too
  setTimeout(()=>{ if(tok!==P.tok) return; if(P.on) speakAt(n); else play(); },150);
}
bPrev.onclick=()=>jump(P.i-1);
bFwd .onclick=()=>jump(P.i+1);

// tap any verse to hear it from there
view.addEventListener('click',e=>{
  if(String(getSelection())) return;           // let people select text
  const p=e.target.closest('p.v'); if(!p||!p.id) return;
  const n=P.q.findIndex(c=>c.id===p.id);
  if(n>=0) jump(n);
});
selRate.onchange=()=>{ keep('rate',selRate.value); if(P.on) jump(P.i); };
cbNext.onchange=()=>keep('next',cbNext.checked?'1':'0');
function loadVoices(){
  // English first, then the rest; the list is whatever this phone has installed
  const all=speechSynthesis.getVoices()||[];
  P.voices=all.slice().sort((a,b)=>{
    const ea=/^en/i.test(a.lang)?0:1, eb=/^en/i.test(b.lang)?0:1;
    return ea-eb || a.name.localeCompare(b.name);
  });
  voiceWrap.hidden = P.voices.length<2;      // nothing to choose between
  if(!P.voices.length) return;
  const want=say('voice');
  selVoice.innerHTML=P.voices.map(v=>
    `<option value="${v.name.replace(/"/g,'&quot;')}">${v.name} (${v.lang})</option>`
  ).join('');
  if(want && P.voices.some(v=>v.name===want)) selVoice.value=want;
}
selVoice.onchange=()=>{ keep('voice',selVoice.value); if(P.on) jump(P.i); };
loadVoices();
speechSynthesis.onvoiceschanged=loadVoices;   // most browsers load them late

if(say('rate')) selRate.value=say('rate');
if(say('next')==='0') cbNext.checked=false;

function resumeLink(){
  const one=(h,label)=>{
    if(!h) return '';
    const [,slug,ch]=h.split('/'); if(!slug||!ch) return '';
    const b=BOOKS.find(x=>x.slug===slug); if(!b) return '';
    const s=VIS.find(v=>v.books.some(x=>x.slug===slug && 's'+x.n===ch));
    return `<p class="lede"><a class="resume" href="${h}">`+
           `${label} &middot; ${b.title} ${s?'&middot; '+s.title:ch}</a></p>`;
  };
  const m=markHash(), l=say('last');
  return one(m,'Your bookmark')+(l&&l!==m?one(l,'Continue reading'):'');
}

// remember how far down the chapter we were
let restoring=false;
addEventListener('scroll',()=>{
  if(restoring) return;
  const h=location.hash; if(h.split('/').length<3||/^#\/visuals/.test(h)) return;
  keep('pos', h+'|'+Math.round(scrollY));
},{passive:true});
function restoreScroll(){
  const v=say('pos'); if(!v) return;
  const [h,y]=v.split('|');
  if(h!==location.hash) return;
  restoring=true;
  scrollTo(0,Number(y)||0);
  setTimeout(()=>{restoring=false;},400);
}

addEventListener('hashchange',route);
(async()=>{
  const m=await (await fetch('data/manifest.json?v=__BUILD__')).json();
  BOOKS=m.books; VIS=m.visuals||[];
  // a fresh open goes to the bookmarked chapter, unless the link names a chapter
  const back=(location.hash||'').split('/').length<3 && location.hash!=='#/visuals'
             && (markHash()||say('last'));
  if(back && back!==location.hash){ history.replaceState(null,'',back); }
  await route();
  if(back) restoreScroll();
})();
</script>
"""

if __name__ == "__main__":
    main()
