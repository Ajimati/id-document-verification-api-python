import { $, api, esc, errorBox, rawBlock, initTabs, previewFileInputs, setSample } from "./common.js";
import { KEY_FIELDS, decide, humanize, isPast, keyFieldsOf, parseLiveness, parseRead } from "/lib/parse.js";

const SAMPLES = [
  { label: "Nevada driver license", front: "doc-nv-license-front.jpg", back: "doc-nv-license-back.jpg" },
  { label: "US passport card", front: "doc-passport-card-front.jpg", back: "doc-passport-card-back.jpg" },
  { label: "US passport", front: "doc-passport.jpg" },
];

const TOOLS = {
  read: { title: "Read document", ep: "POST /document/read", blurb: "Classify the ID and read printed fields, MRZ and barcode, with image crops and checks.", run: "Read document" },
  liveness: { title: "Document liveness", ep: "POST /document/liveness", blurb: "Is this a genuine physical original, or a screen, a photocopy or an edited image?", run: "Check authenticity" },
  verify: { title: "Full check", ep: "both endpoints", blurb: "Runs read + liveness in parallel and combines them into one decision.", run: "Run full check" },
};

initTabs();

// Build the three panels from one template.
for (const [id, t] of Object.entries(TOOLS)) {
  const section = $("#" + id);
  section.append($("#form-tpl").content.cloneNode(true));
  const form = $("form", section);
  $("h2", form).textContent = t.title;
  $(".hint", form).innerHTML = `<code class="ep">${esc(t.ep)}</code> ${esc(t.blurb)}`;
  $(".btn", form).textContent = t.run;
  $(".docsamples", form).innerHTML = SAMPLES.map((s, i) => `<button type="button" data-i="${i}">${esc(s.label)}${s.back ? " (front + back)" : ""}</button>`).join("");
  previewFileInputs(form);

  $(".docsamples", form).addEventListener("click", async (e) => {
    const s = SAMPLES[e.target.dataset.i];
    if (!s) return;
    await setSample(form.front, `/samples/${s.front}`);
    if (s.back) await setSample(form.back, `/samples/${s.back}`);
    else { form.back.value = ""; form.back.dispatchEvent(new Event("change")); }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const out = $(".out", section);
    const btn = $(".btn", form);
    btn.disabled = true;
    out.innerHTML = '<p class="hint">Working... (documents take a few seconds)</p>';
    const files = [form.front.files[0], form.back.files[0]].filter(Boolean);
    const call = (path) => {
      const fd = new FormData();
      files.forEach((f) => fd.append("images", f));
      return api(path, { body: fd });
    };
    try {
      if (id === "read") out.innerHTML = renderRead(await call("/document/read"));
      if (id === "liveness") out.innerHTML = renderLiveness(await call("/document/liveness"));
      if (id === "verify") {
        const [r, l] = await Promise.all([call("/document/read"), call("/document/liveness")]);
        out.innerHTML = renderVerify(r, l);
      }
    } finally {
      btn.disabled = false;
    }
  });
}

/* ------------------------------------------------------------ helpers */
const ICON = { pass: "OK", fail: "FAIL", skip: "-" };
const jpeg = (b64) => `data:image/jpeg;base64,${b64}`;
const kv = (rows) =>
  rows.length ? `<table class="kv">${rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>` : "";
const statusCell = (status, text) => `<span class="st-${status}">${ICON[status]} ${esc(text)}</span>`;
const fmt = (v) => esc(v).replace(/\n|\^/g, "<br>");

/* --------------------------------------------------------------- read */
function renderRead(r) {
  if (!r.ok) return errorBox(r) + rawBlock(r);
  const d = parseRead(r.data);
  if (!d.recognised) return `<div class="summary bad"><b class="big">Not recognised</b><br>Try a sharper, straight-on photo with the whole document in frame.</div>${rawBlock(r)}`;

  const f = d.fields;
  const name = f.surnameAndGivenNames ?? [f.givenNames, f.surname].filter(Boolean).join(" ");
  const keyRows = keyFieldsOf(f).filter((k) => k !== "surnameAndGivenNames").map((k) => [
    humanize(k),
    fmt(f[k]) + (k === "dateOfExpiry" && isPast(f[k]) ? ' <span class="pill bad">Expired</span>' : ""),
  ]);
  const otherRows = Object.entries(f).filter(([k]) => !KEY_FIELDS.includes(k)).map(([k, v]) => [humanize(k), fmt(v)]);
  const pages = d.images.filter((im) => im.type === 207 || /^document/i.test(im.name));
  const crops = d.images.filter((im) => !pages.includes(im));

  return `
    <div class="summary ${d.verified === false ? "bad" : ""}">
      <div class="head">
        ${d.portrait ? `<img class="portrait" src="${jpeg(d.portrait)}" alt="Portrait">` : ""}
        <div><b class="big">${esc(name || "Unknown holder")}</b><br>${esc(d.documentName)}<br>
          <span class="hint">${esc(d.country)} | score ${d.score ?? "-"}${d.verified !== null ? ` | ${d.verified ? "verified" : "not verified"}` : ""}</span></div>
      </div>
    </div>
    <div class="two">
      <div>
        <h3>Holder & document</h3>${kv(keyRows)}
        ${d.checks.length ? `<h3>Checks</h3>${kv(d.checks.map((c) => [c.label, statusCell(c.status, c.reason ?? c.status)]))}` : ""}
        ${d.quality.length ? `<h3>Image quality</h3>${kv(d.quality.map((q) => [q.label, statusCell(q.value >= 0.9 ? "pass" : q.value > 0 ? "skip" : "fail", q.value === 1 ? "ok" : String(q.value))]))}` : ""}
      </div>
      <div>
        ${Object.keys(d.mrz).length ? `<h3>MRZ</h3>${kv(Object.entries(d.mrz).map(([k, v]) => [humanize(k), fmt(v)]))}` : ""}
        ${Object.keys(d.barcode).length ? `<h3>Barcode</h3>${kv(Object.entries(d.barcode).map(([k, v]) => [humanize(k), fmt(v)]))}` : ""}
        ${otherRows.length ? `<h3>Other fields</h3>${kv(otherRows)}` : ""}
      </div>
    </div>
    ${pages.map((pg) => pageWithZones(pg, d.images.filter((im) => im.page === pg.page && im.rect && !pages.includes(im)))).join("")}
    ${crops.length ? `<h3>Extracted images</h3><div class="crops">${crops.map((im) => `<figure><img src="${jpeg(im.b64)}" alt=""><figcaption>${esc(im.name)}</figcaption></figure>`).join("")}</div>` : ""}
    ${rawBlock(r)}`;
}

/** A page crop with its extracted zones outlined (rects are in page-image pixels). */
function pageWithZones(pg, zones) {
  const id = "pg" + Math.random().toString(36).slice(2);
  // Size the overlay after the image loads, using its natural size.
  setTimeout(() => {
    const img = document.getElementById(id);
    if (!img) return;
    const place = () => {
      const sx = img.clientWidth / img.naturalWidth, sy = img.clientHeight / img.naturalHeight;
      img.parentElement.querySelectorAll(".zone").forEach((z) => {
        const [l, t, r, b] = z.dataset.rect.split(",").map(Number);
        Object.assign(z.style, { left: `${l * sx}px`, top: `${t * sy}px`, width: `${(r - l) * sx}px`, height: `${(b - t) * sy}px` });
      });
    };
    img.complete ? place() : (img.onload = place);
  });
  return `<h3>${pg.page === 0 ? "Front" : "Back"}: detected zones</h3>
    <div class="page-wrap"><img id="${id}" src="${jpeg(pg.b64)}" alt="">
      ${zones.map((z) => `<div class="zone" data-rect="${z.rect.left},${z.rect.top},${z.rect.right},${z.rect.bottom}"><span>${esc(z.name)}</span></div>`).join("")}
    </div>`;
}

/* ----------------------------------------------------------- liveness */
function renderLiveness(r) {
  if (!r.ok) return errorBox(r) + rawBlock(r);
  const d = parseLiveness(r.data);
  if (!d.supported) return `<div class="summary bad"><b class="big">Not checkable</b><br>No supported document was recognised for authenticity checks.</div>${rawBlock(r)}`;
  return `
    <div class="summary ${d.authentic ? "" : "bad"}"><b class="big">${d.authentic ? "Genuine document" : "Not genuine"}</b>
      <br>${esc(d.label)} | ${esc(d.documentName ?? "")}
      ${d.failed.length ? `<br>Failed: ${esc(d.failed.join("; "))}` : ""}</div>
    ${d.pages.map((p) => `
      <h3>${p.index === 0 ? "Front" : "Back"}: ${statusCell(p.overall === "success" ? "pass" : p.overall === "fail" ? "fail" : "skip", p.label ?? p.overall)}</h3>
      ${kv(p.groups.flatMap((g) => [
        [g.title, g.score !== null ? `<b>${g.score}%</b>` : statusCell(g.status, g.status)],
        ...g.checks.map((c) => ["- " + c.title, statusCell(c.status, c.status)]),
      ]))}`).join("")}
    ${rawBlock(r)}`;
}

/* ------------------------------------------------------------- verify */
function renderVerify(r, l) {
  if (!r.ok) return errorBox(r) + rawBlock(r);
  if (!l.ok) return errorBox(l) + rawBlock(l);
  const read = parseRead(r.data);
  const live = parseLiveness(l.data);
  const { decision, reasons } = decide(read, live);
  const f = read.fields;
  const tone = decision === "APPROVE" ? "" : "bad";
  return `
    <div class="summary ${tone}"><b class="big">${decision}</b>${reasons.length ? `<br>${esc(reasons.join("; "))}` : "<br>Recognised, valid and genuine."}</div>
    <div class="head">
      ${read.portrait ? `<img class="portrait" src="${jpeg(read.portrait)}" alt="">` : ""}
      ${kv([
        ["Document", esc(read.documentName ?? "not recognised")],
        ["Holder", esc(f.surnameAndGivenNames ?? [f.givenNames, f.surname].filter(Boolean).join(" "))],
        ["Number", esc(f.documentNumber ?? "-")],
        ["Date of birth", esc(f.dateOfBirth ?? "-")],
        ["Expires", esc(f.dateOfExpiry ?? "-")],
        ["Genuine", live.supported ? statusCell(live.authentic ? "pass" : "fail", live.label) : statusCell("skip", "not checkable")],
        ...read.checks.map((c) => [c.label, statusCell(c.status, c.reason ?? c.status)]),
      ])}
    </div>
    <div class="meta">read ${r.ms} ms | liveness ${l.ms} ms (in parallel)</div>
    <details><summary>Raw /document/read</summary><pre>${esc(JSON.stringify(r.data, short, 2))}</pre></details>
    <details><summary>Raw /document/liveness</summary><pre>${esc(JSON.stringify(l.data, short, 2))}</pre></details>`;
}

function short(k, v) {
  return typeof v === "string" && v.length > 120 ? `${v.slice(0, 40)}... (${v.length} chars)` : v;
}
