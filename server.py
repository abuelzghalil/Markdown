"""MarkItDown GUI server, run inside the Android app (Chaquopy) or on a desktop."""
import os
import sys
import tempfile
import threading
import types


def _shims():
    """Stand-ins for two native libs that have no Android build.
    magika (file-type sniffing, needs onnxruntime): MarkItDown falls back to file extensions.
    pypdfium2 (page rendering): MarkItDown's PDF path only needs pdfminer/pdfplumber text."""
    force = bool(os.environ.get("FORCE_SHIMS"))
    try:
        if force:
            raise ImportError
        import magika  # noqa: F401
    except ImportError:
        m = types.ModuleType("magika")

        class Magika:
            def identify_stream(self, _stream):
                return types.SimpleNamespace(status="error")

        m.Magika = Magika
        sys.modules["magika"] = m
    try:
        if force:
            raise ImportError
        import pypdfium2  # noqa: F401
    except ImportError:
        sys.modules["pypdfium2"] = types.ModuleType("pypdfium2")


_shims()

from flask import Flask, jsonify, request  # noqa: E402
from markitdown import MarkItDown  # noqa: E402

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
md = MarkItDown()


@app.get("/")
def index():
    return PAGE


@app.post("/convert")
def convert():
    results = []
    url = (request.form.get("url") or "").strip()
    if url:
        try:
            results.append({"name": url, "markdown": md.convert(url).text_content})
        except Exception as e:  # noqa: BLE001
            results.append({"name": url, "error": str(e)})
    for f in request.files.getlist("files"):
        suffix = os.path.splitext(f.filename or "")[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            f.save(tmp.name)
        try:
            results.append({"name": f.filename, "markdown": md.convert(tmp.name).text_content})
        except Exception as e:  # noqa: BLE001
            results.append({"name": f.filename, "error": str(e)})
        finally:
            os.unlink(tmp.name)
    return jsonify(results)


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#1d2b26">
<title>MarkItDown</title>
<style>
:root{--ground:#e9eeea;--ink:#16221d;--pine:#1d2b26;--mint:#b7e3cf;--line:#c3cfc8;--alert:#a8321f;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--ground:#121a17;--ink:#e3ece7;--pine:#0b110f;--mint:#7fc4a6;--line:#2c3b35;--alert:#ff8a73;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--ground);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:20px 16px 48px}
h1{font:700 2rem/1.1 "Iowan Old Style",Georgia,serif;margin:8px 0 4px}
.sub{margin:0 0 20px;opacity:.75}
#drop{display:block;border:2px dashed var(--ink);border-radius:14px;padding:28px 16px;text-align:center;cursor:pointer;background:transparent}
#drop.over{background:var(--mint);color:#16221d}
#drop b{display:block;font-size:1.1rem}
#drop input{display:none}
.row{display:flex;gap:8px;margin:12px 0}
input[type=url]{flex:1;min-width:0;padding:12px;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;font:inherit}
button{font:inherit;font-weight:600;padding:12px 16px;border-radius:10px;border:1px solid var(--ink);background:transparent;color:inherit;cursor:pointer}
button.go{background:var(--pine);color:#fff;border-color:var(--pine);width:100%;margin-top:4px}
@media (prefers-color-scheme:dark){button.go{background:var(--mint);color:#0b110f;border-color:var(--mint)}}
button:disabled{opacity:.5}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--mint);outline-offset:2px}
#files{margin:8px 0;padding:0;list-style:none;font-size:.9rem}
.res{margin-top:24px;border-top:1px solid var(--line);padding-top:12px}
.res h2{font-size:1rem;margin:0 0 8px;word-break:break-all}
textarea{width:100%;min-height:240px;padding:12px;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;font:.85rem/1.5 ui-monospace,Menlo,Consolas,monospace;resize:vertical}
.acts{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.err{color:var(--alert)}
#status{min-height:1.5em;margin:8px 0 0;font-size:.9rem}
</style></head>
<body><main>
<h1>MarkItDown</h1>
<p class="sub">Turn PDF, Word, PowerPoint, Excel, HTML and more into Markdown, on this device.</p>

<label id="drop"><b>Choose files</b>or drop them here
<input id="pick" type="file" multiple></label>
<ul id="files"></ul>

<div class="row"><input id="url" type="url" placeholder="Or paste a web page or YouTube link"></div>
<button class="go" id="go">Convert to Markdown</button>
<p id="status" role="status"></p>
<div id="out"></div>

<script>
const $=s=>document.querySelector(s);
let files=[];
const drop=$('#drop'),list=$('#files'),out=$('#out'),st=$('#status');
function show(){list.innerHTML='';files.forEach(f=>{const li=document.createElement('li');li.textContent=f.name;list.appendChild(li)})}
$('#pick').onchange=e=>{files=[...e.target.files];show()};
['dragover','dragenter'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.add('over')}));
['dragleave','drop'].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.remove('over')}));
drop.addEventListener('drop',e=>{files=[...e.dataTransfer.files];show()});
function download(name,text){if(window.Android){const n=name.replace(/[^\w.-]+/g,'_').replace(/\.[^.]*$/,'')+'.md';Android.save(n,text);st.textContent='Saved '+n+' to Downloads.';return}const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/markdown'}));a.download=name.replace(/[^\w.-]+/g,'_').replace(/\.[^.]*$/,'')+'.md';a.click()}
$('#go').onclick=async()=>{
  const url=$('#url').value.trim();
  if(!files.length&&!url){st.textContent='Choose a file or paste a link first.';return}
  const fd=new FormData();files.forEach(f=>fd.append('files',f));if(url)fd.append('url',url);
  $('#go').disabled=true;st.textContent='Converting...';out.innerHTML='';
  try{
    const res=await (await fetch('/convert',{method:'POST',body:fd})).json();
    st.textContent='';
    res.forEach(r=>{
      const d=document.createElement('section');d.className='res';
      const h=document.createElement('h2');h.textContent=r.name;d.appendChild(h);
      if(r.error){const p=document.createElement('p');p.className='err';p.textContent='Could not convert: '+r.error;d.appendChild(p)}
      else{
        const ta=document.createElement('textarea');ta.value=r.markdown;d.appendChild(ta);
        const a=document.createElement('div');a.className='acts';
        const mk=(t,fn)=>{const b=document.createElement('button');b.textContent=t;b.onclick=fn;a.appendChild(b)};
        mk('Copy',async()=>{window.Android?Android.copy(ta.value):await navigator.clipboard.writeText(ta.value);st.textContent='Copied.'});
        mk('Download .md',()=>download(r.name,ta.value));
        if(window.Android)mk('Share',()=>Android.share(ta.value));else if(navigator.share)mk('Share',()=>navigator.share({title:r.name,text:ta.value}).catch(()=>{}));
        d.appendChild(a);
      }
      out.appendChild(d);
    });
  }catch(e){st.textContent='Something went wrong. Check that the server is still running in Termux.'}
  $('#go').disabled=false;
};
</script>
</main></body></html>
"""

def start(port=8765):
    threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=int(port), threaded=True, use_reloader=False),
        daemon=True,
    ).start()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8765")))
