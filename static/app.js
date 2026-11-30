"use strict";
const $ = (id) => document.getElementById(id);
let active = null;
let busy = false;

async function request(path, options = {}) {
  const result = await fetch(path, options);
  if (!result.ok) {
    let detail;
    try { detail = (await result.json()).detail; } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : "Something went wrong. Please try again.");
  }
  if (result.status === 204) return null;
  return result.json();
}

function notice(text) { $("notice").textContent = text; }
function setBusy(value) {
  busy = value;
  $("send").disabled = value || !active;
  $("question").disabled = value || !active;
  $("file").disabled = value;
  $("demo").disabled = value;
  $("remove").disabled = value;
}
function renderDocument(doc) {
  active = doc;
  $("document-card").hidden = !doc;
  $("file-name").textContent = doc?.name || "";
  $("file-meta").textContent = doc ? `${doc.pages} pages · ${doc.chunks} indexed passages` : "";
  $("chat-caption").textContent = doc ? `Searching ${doc.name}` : "Upload a document to get started.";
  $("messages").replaceChildren();
  if (doc) addMessage("answer", "Your document is ready. Ask a specific question and I’ll retrieve relevant passages with page references.");
  else $("messages").append(emptyState.cloneNode(true));
  setBusy(false);
}
const emptyState = $("empty").cloneNode(true);
async function loadDocument(loader) {
  if (busy) return;
  setBusy(true); notice("");
  try {
    const doc = await loader();
    if (active) await request("/api/documents/" + active.id, {method:"DELETE"}).catch(() => {});
    renderDocument(doc);
  } catch (error) { notice(error.message); }
  finally { setBusy(false); }
}
function upload(file) {
  if (!file) return;
  if (file.size > 12 * 1024 * 1024) { notice("Choose a PDF smaller than 12 MB."); return; }
  loadDocument(() => request("/api/documents?filename=" + encodeURIComponent(file.name), {
    method: "POST", body: file, headers: {"Content-Type":"application/pdf"}
  }));
}
$("file").addEventListener("change", (event) => { upload(event.target.files[0]); event.target.value = ""; });
$("demo").addEventListener("click", () => loadDocument(() => request("/api/demo",{method:"POST"})));
$("remove").addEventListener("click", async () => {
  if (!active || busy) return;
  try { await request("/api/documents/" + active.id, {method:"DELETE"}); renderDocument(null); notice(""); }
  catch (error) { notice(error.message); }
});
const drop = $("dropzone");
drop.addEventListener("keydown", e => { if (["Enter", " "].includes(e.key) && !busy) { e.preventDefault(); $("file").click(); } });
["dragenter","dragover"].forEach(event => drop.addEventListener(event, e => { e.preventDefault(); drop.classList.add("dragover"); }));
["dragleave","drop"].forEach(event => drop.addEventListener(event, e => { e.preventDefault(); drop.classList.remove("dragover"); }));
drop.addEventListener("drop", e => upload(e.dataTransfer.files[0]));

function addMessage(type, text, sources=[], mode="evidence") {
  $("messages").querySelector(".empty")?.remove();
  const node = document.createElement("article");
  node.className = "message " + type;
  if (type === "answer") {
    const tag = document.createElement("small");
    tag.textContent = mode === "local-ai" ? "DOCUMIND · LOCAL AI" : mode === "evidence-fallback" ? "DOCUMIND · EVIDENCE FALLBACK" : "DOCUMIND · EVIDENCE";
    node.append(tag);
  }
  const body=document.createElement("div"); body.textContent=text; node.append(body);
  for (const source of sources) {
    const detail=document.createElement("details"); detail.className="source";
    const title=document.createElement("summary"); title.textContent="Page " + source.page + " · matched passage";
    const quote=document.createElement("p"); quote.textContent=source.excerpt;
    detail.append(title,quote); node.append(detail);
  }
  $("messages").append(node); $("messages").scrollTop=$("messages").scrollHeight;
  return node;
}

async function ask(question) {
  if (!active || busy || question.trim().length < 2) return;
  notice(""); setBusy(true); $("question").value="";
  addMessage("question", question);
  const pending=addMessage("answer","Searching your document…");
  try {
    const result=await request("/api/ask", {method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({document_id:active.id,question,mode:$("mode").value})});
    pending.remove(); addMessage("answer",result.answer,result.sources,result.mode);
  } catch(error) { pending.remove(); notice(error.message); }
  finally { setBusy(false); $("question").focus(); }
}

$("ask-form").addEventListener("submit", e => { e.preventDefault(); ask($("question").value.trim()); });
$("messages").addEventListener("click", async e => {
  const button=e.target.closest("[data-q]"); if (!button || busy) return;
  if (!active) await loadDocument(() => request("/api/demo",{method:"POST"}));
  if (active) ask(button.dataset.q);
});
$("mode").addEventListener("change", () => { $("engine-label").textContent = $("mode").value === "local-ai" ? "Local AI mode" : "Evidence mode"; });
request("/api/status").then(data => { $("mode-control").hidden = !data.local_ai; }).catch(() => {});
