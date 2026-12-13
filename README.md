<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#1d2b26">
<title>MarkItDown in your browser</title>
<style>
:root{--ground:#e9eeea;--ink:#16221d;--pine:#1d2b26;--mint:#b7e3cf;--line:#c3cfc8;--alert:#a8321f;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--ground:#121a17;--ink:#e3ece7;--pine:#0b110f;--mint:#7fc4a6;--line:#2c3b35;--alert:#ff8a73;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--ground);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:20px 16px 48px}
h1{font:700 2rem/1.1 "Iowan Old Style",Georgia,serif;margin:8px 0 4px}
.sub{margin:0 0 20px;opacity:.75}
#drop{display:block;border:2px dashed var(--ink);border-radius:14px;padding:28px 16px;text-align:center;cursor:pointer}
#drop.over{background:var(--mint);color:#16221d}
#drop b{display:block;font-size:1.1rem}
#drop input{display:none}
#files{margin:8px 0;padding:0;list-style:none;font-size:.9rem}
button{font:inherit;font-weight:600;padding:12px 16px;border-radius:10px;border:1px solid var(--ink);background:transparent;color:inherit;cursor:pointer}
button.go{background:var(--pine);color:#fff;border-color:var(--pine);width:100%;margin-top:4px}
@media (prefers-color-scheme:dark){button.go{background:var(--mint);color:#0b110f;border-color:var(--mint)}}
button:disabled{opacity:.5;cursor:default}
button:focus-visible,textarea:focus-visible,#drop:focus-within{outline:3px solid var(--mint);outline-offset:2px}
#status{min-height:1.5em;margin:8px 0 0;font-size:.9rem}
.res{margin-top:24px;border-top:1px solid var(--line);padding-top:12px}
.res h2{font-size:1rem;margin:0 0 8px;word-break:break-all}
textarea{width:100%;min-height:240px;padding:12px;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;font:.85rem/1.5 ui-monospace,Menlo,Consolas,monospace;resize:vertical}
.acts{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.err{color:var(--alert)}
.note{font-size:.85rem;opacity:.7;margin-top:24px}
</style></head>
<body><main>
<h1>MarkItDown</h1>
<p class="sub">Turn PDF, Word, PowerPoint, Excel and HTML into Markdown. Runs in this tab; your files never leave your device.</p>

<label id="drop"><b>Choose files</b>or drop them here
<input id="pick" type="file" multiple></label>
<ul id="files"></ul>

<button class="go" id="go" disabled>Loading converter...</button>
<p id="status" role="status">Starting up. The first visit downloads about 40 MB, then it is cached.</p>
<div id="out"></div>
<p class="note">Needs an internet connection the first time. Web page and YouTube links are not supported in this browser version.</p>

<script src="https://cdn.jsdelivr.net/pyodide/v0.27.2/full/pyodide.js"></script>
<script>
const $ = s => document.querySelector(s);
const st = $('#status'), go = $('#go'), out = $('#out'), list = $('#files'), drop = $('#drop');
let files = [], py = null;
const tick = () => new Promise(r => setTimeout(r, 30));

const SETUP = `
import sys, types
m = types.ModuleType("magika")
class Magika:
    def identify_stream(self, s):
        return types.SimpleNamespace(status="error")
m.Magika = Magika
sys.modules["magika"] = m
sys.modules["pypdfium2"] = types.ModuleType("pypdfium2")
from markitdown import MarkItDown
_md = MarkItDown()
def convert(path):
    return _md.convert(path).text_content
`;

async function boot() {
  try {
    st.textContent = 'Loading Python...';
    py = await loadPyodide();
    st.textContent = 'Loading libraries (1/2)...';
    await py.loadPackage(['micropip', 'lxml', 'pandas', 'openpyxl', 'pillow', 'cryptography', 'beautifulsoup4', 'requests']);
    st.textContent = 'Loading MarkItDown (2/2)...';
    // markitdown and pdfplumber are installed without dependencies: their native
    // helpers (magika/onnxruntime, pypdfium2) have no browser build and are stubbed in SETUP.
    await py.runPythonAsync(`
import micropip
await micropip.install(["markdownify", "defusedxml", "charset-normalizer"])
await micropip.install("markitdown==0.1.7", deps=False)
missing = []
for label, pkgs, deps in [("Word", ["mammoth"], True), ("PowerPoint", ["python-pptx", "XlsxWriter"], True), ("PDF", ["pdfminer.six"], True), ("PDF", ["pdfplumber"], False)]:
    try:
        await micropip.install(pkgs, deps=deps)
    except Exception:
        if label not in missing:
            missing.append(label)
`);
    const missing = py.globals.get('missing').toJs();
    await py.runPythonAsync(SETUP);
    st.textContent = missing.length ? 'Ready. Not available in this browser: ' + missing.join(', ') + '.' : 'Ready.';
    go.textContent = 'Convert to Markdown';
    go.disabled = false;
  } catch (e) {
    st.innerHTML = '';
    const p = document.createElement('span'); p.className = 'err';
    const local = !/^https?:$/.test(location.protocol);
    p.textContent = 'Could not load the converter: ' + (e && e.message ? e.message : e) + ' ' +
      (local ? 'This page was opened as a saved file. Open it from a web address (https://...) instead, for example GitHub Pages.'
             : 'Check your connection and reload the page.');
    st.appendChild(p);
    go.textContent = 'Converter unavailable';
  }
}

function show() {
  list.innerHTML = '';
  files.forEach(f => { const li = document.createElement('li'); li.textContent = f.name; list.appendChild(li); });
}
$('#pick').onchange = e => { files = [...e.target.files]; show(); };
['dragover', 'dragenter'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => { files = [...e.dataTransfer.files]; show(); });

function mdName(name) { return name.replace(/[^\w.-]+/g, '_').replace(/\.[^.]*$/, '') + '.md'; }
function download(name, text) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }));
  a.download = mdName(name);
  a.click();
}

async function convertOne(f) {
  const ext = (f.name.match(/\.[^.]+$/) || [''])[0].toLowerCase();
  const path = '/tmp/in_' + Date.now() + ext;
  py.FS.writeFile(path, new Uint8Array(await f.arrayBuffer()));
  try {
    return { name: f.name, markdown: py.globals.get('convert')(path) };
  } catch (e) {
    const lines = String(e.message).trim().split('\n');
    return { name: f.name, error: lines[lines.length - 1] };
  } finally {
    try { py.FS.unlink(path); } catch (_) {}
  }
}

function render(r) {
  const d = document.createElement('section'); d.className = 'res';
  const h = document.createElement('h2'); h.textContent = r.name; d.appendChild(h);
  if (r.error) {
    const p = document.createElement('p'); p.className = 'err';
    p.textContent = 'Could not convert: ' + r.error; d.appendChild(p);
  } else {
    const ta = document.createElement('textarea'); ta.value = r.markdown; d.appendChild(ta);
    const a = document.createElement('div'); a.className = 'acts';
    const mk = (t, fn) => { const b = document.createElement('button'); b.textContent = t; b.onclick = fn; a.appendChild(b); };
    mk('Copy', async () => { await navigator.clipboard.writeText(ta.value); st.textContent = 'Copied.'; });
    mk('Download .md', () => download(r.name, ta.value));
    if (navigator.share) mk('Share', () => navigator.share({ title: r.name, text: ta.value }).catch(() => {}));
    d.appendChild(a);
  }
  out.appendChild(d);
}

go.onclick = async () => {
  if (!files.length) { st.textContent = 'Choose a file first.'; return; }
  go.disabled = true; out.innerHTML = '';
  for (const f of files) {
    st.textContent = 'Converting ' + f.name + '...';
    await tick();
    render(await convertOne(f));
  }
  st.textContent = '';
  go.disabled = false;
};

boot();
</script>
</main></body></html>
