// Small helpers shared by the demo page.
export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => [...el.querySelectorAll(s)];
export const esc = (s) =>
  String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

/** Call the local proxy (/api/...). Returns { ok, status, ms, data }. Never throws. */
export async function api(path, { method, body, json } = {}) {
  const t = performance.now();
  const init = { method: method ?? (body || json ? "POST" : "GET") };
  if (json !== undefined) {
    init.headers = { "content-type": "application/json" };
    init.body = JSON.stringify(json);
  } else if (body) init.body = body;
  try {
    const res = await fetch("/api" + path, init);
    const text = await res.text();
    let data;
    try { data = JSON.parse(text); } catch { data = text; }
    return { ok: res.ok, status: res.status, ms: Math.round(performance.now() - t), data };
  } catch (e) {
    return { ok: false, status: 0, ms: 0, data: { message: e.message } };
  }
}

/** Pretty JSON for display, with base64 and landmark lists shortened. */
export function rawJson(data) {
  return esc(
    JSON.stringify(
      data,
      (k, v) =>
        typeof v === "string" && v.length > 120 ? `${v.slice(0, 40)}... (${v.length} chars)` :
        k === "landmark_68" && Array.isArray(v) ? `[${v.length} points]` : v,
      2,
    ),
  );
}

/** Error box for a failed call, or "" when ok. */
export function errorBox(r) {
  if (r.ok) return "";
  const msg = r.data?.message || r.data?.error || "Request failed";
  return `<div class="summary bad"><b>Error ${r.status}</b> ${esc(r.data?.error ?? "")}<br>${esc(msg)}</div>`;
}

/** Collapsible raw response with timing. */
export function rawBlock(r) {
  return `<div class="meta">HTTP ${r.status} | ${r.ms} ms</div>
    <details><summary>Raw JSON response</summary><pre>${rawJson(r.data)}</pre></details>`;
}

/** Tabs: <nav id="tabs"><button data-tab="id"> + <section id="id">. */
export function initTabs(onShow) {
  $("#tabs").addEventListener("click", (e) => {
    const tab = e.target.dataset.tab;
    if (!tab) return;
    $$("#tabs button, main > section").forEach((el) => el.classList.remove("active"));
    e.target.classList.add("active");
    $("#" + tab).classList.add("active");
    onShow?.(tab);
  });
}

/** Show a thumbnail under each file input when a file is picked. */
export function previewFileInputs(root = document) {
  $$("input[type=file]", root).forEach((inp) => {
    if (inp.multiple) return;
    const img = document.createElement("img");
    img.className = "thumb";
    inp.after(img);
    inp.addEventListener("change", () => {
      const f = inp.files[0];
      img.style.display = f ? "block" : "none";
      if (f) img.src = URL.createObjectURL(f);
    });
  });
}

/** Put a sample image (URL) into a file input, as if the user picked it. */
export async function setSample(input, url) {
  const blob = await (await fetch(url)).blob();
  const dt = new DataTransfer();
  dt.items.add(new File([blob], url.split("/").pop(), { type: blob.type }));
  input.files = dt.files;
  input.dispatchEvent(new Event("change"));
}
