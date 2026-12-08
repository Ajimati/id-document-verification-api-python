/**
 * Turns raw /document/read and /document/liveness responses into simple,
 * display-ready objects. Plain JavaScript with no Node or DOM imports: the CLI
 * examples and the browser page both use it (the web server serves it at /lib/parse.js).
 */

/** /document/read status numbers. */
export const STATUS = { 1: "pass", 0: "fail", 2: "skip" };
/** /document/liveness status strings. */
const STATUS_STR = { success: "pass", fail: "fail", notChecked: "skip" };

export const CHECK_LABELS = {
  docType: "Document type recognized",
  expiry: "Document not expired",
  imageQA: "Image quality",
  mrz: "MRZ consistent",
  portrait: "Portrait comparison",
  security: "Security features",
  text: "Text fields valid",
  vds: "Visible digital seal",
};

export const QUALITY_LABELS = {
  bounds: "Fully in frame",
  focus: "In focus",
  glares: "No glare",
  occlusion: "Nothing covering",
  perspective: "Straight-on angle",
  resolution: "Resolution",
};

/** The OCR fields most apps need, in display order. */
export const KEY_FIELDS = [
  "surnameAndGivenNames", "surname", "givenNames", "documentNumber", "dateOfBirth", "sex",
  "nationality", "dateOfIssue", "dateOfExpiry", "issuingStateName", "address", "documentStatus",
];

/** "dateOfBirth" -> "Date of birth" */
export const humanize = (k) =>
  String(k)
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase())
    .replace(/\b(mrz|id|dl|dob)\b/gi, (w) => w.toUpperCase());

/** KEY_FIELDS minus surname / givenNames when the combined name is present (avoids repeating it). */
export function keyFieldsOf(fields) {
  const skip = fields.surnameAndGivenNames ? ["surname", "givenNames"] : [];
  return KEY_FIELDS.filter((k) => fields[k] && !skip.includes(k));
}

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const scalar = (v) => typeof v === "string" || typeof v === "number";

/**
 * @returns {{
 *   recognised: boolean, documentName?: string, country?: string, score?: number, errorCode?: number,
 *   fields: Record<string,string>, mrz: Record<string,string>, barcode: Record<string,string>,
 *   checks: {key:string,label:string,status:"pass"|"fail"|"skip",reason?:string}[],
 *   verified: boolean|null,
 *   quality: {key:string,label:string,value:number}[], qualityOk: boolean|null,
 *   images: {name:string,b64:string,page:number,type:number|null,rect:object|null}[],
 *   portrait: string|null,
 * }}
 */
export function parseRead(res) {
  const flat = (o) =>
    Object.fromEntries(Object.entries(obj(o)).filter(([k, v]) => scalar(v) && String(v) !== "" && !["mdata", "validState"].includes(k)).map(([k, v]) => [k, String(v)]));

  const v = obj(res.verification);
  const images = (Array.isArray(res.images) ? res.images : [])
    .map((im) => ({
      name: im.name ?? "Image",
      b64: im.image ?? "",
      page: im.pageIndex ?? 0,
      type: im.type ?? null,
      rect: im.rect ?? null,
    }))
    .filter((im) => im.b64);

  return {
    recognised: !!res.documentName,
    documentName: res.documentName,
    country: res.countryName,
    score: res.score,
    errorCode: res.errorCode,
    fields: flat(res.ocr),
    mrz: flat(res.mrz),
    barcode: flat(res.barcode),
    checks: Object.entries(obj(v.checks)).map(([key, c]) => ({
      key,
      label: CHECK_LABELS[key] ?? humanize(key),
      status: STATUS[obj(c).result] ?? "skip",
      reason: obj(c).reason,
    })),
    verified: v.result === undefined ? null : v.result === 1,
    quality: Object.entries(obj(obj(res.imageQuality).checks)).map(([key, value]) => ({
      key,
      label: QUALITY_LABELS[key] ?? humanize(key),
      value: Number(value),
    })),
    qualityOk: res.imageQuality?.result === undefined ? null : res.imageQuality.result === 1,
    images,
    portrait: images.find((im) => /^portrait$/i.test(im.name))?.b64 ?? null,
  };
}

/**
 * @returns {{
 *   supported: boolean, authentic: boolean, overall?: string, label?: string, documentName?: string,
 *   pages: {index:number, overall:string, label?:string,
 *           groups:{key:string,title:string,status:"pass"|"fail"|"skip",score:number|null,
 *                   checks:{key:string,title:string,status:string}[]}[]}[],
 *   failed: string[],
 * }}
 */
export function parseLiveness(res) {
  const sec = obj(res.security);
  const pages = (Array.isArray(sec.pages) ? sec.pages : []).map((p) => ({
    index: p.pageIndex ?? 0,
    overall: p.overall,
    label: p.label,
    groups: Object.entries(p)
      .filter(([k, g]) => !["pageIndex", "overall", "label"].includes(k) && g && typeof g === "object")
      .map(([key, g]) => ({
        key,
        title: g.title ?? humanize(key),
        status: STATUS_STR[g.result] ?? "skip",
        score: typeof g.score === "number" ? g.score : null,
        checks: Object.entries(obj(g.checks)).map(([ck, c]) => ({
          key: ck,
          title: obj(c).title ?? humanize(ck),
          status: STATUS_STR[obj(c).result] ?? "skip",
        })),
      })),
  }));
  const supported = sec.overall === "success" || sec.overall === "fail";
  return {
    supported,
    authentic: sec.overall === "success",
    overall: sec.overall,
    label: sec.label,
    documentName: res.documentName,
    pages,
    failed: pages.flatMap((p) =>
      p.groups.flatMap((g) => [
        ...(g.status === "fail" ? [g.title] : []),
        ...g.checks.filter((c) => c.status === "fail").map((c) => `${g.title}: ${c.title}`),
      ]),
    ),
  };
}

/** True when a YYYY-MM-DD (or similar) date is in the past. */
export function isPast(date) {
  const t = Date.parse(date);
  return Number.isFinite(t) && t < Date.now();
}

/**
 * Combine both results into one onboarding decision.
 * APPROVE: recognised, not expired, genuine. REVIEW: unsure. REJECT: clearly fails.
 */
export function decide(read, live) {
  const reasons = [];
  if (!read.recognised) reasons.push("document not recognised");
  const expired = read.checks.find((c) => c.key === "expiry")?.status === "fail" || isPast(read.fields.dateOfExpiry);
  if (expired) reasons.push("document expired");
  const mrzFail = read.checks.find((c) => c.key === "mrz")?.status === "fail";
  if (mrzFail) reasons.push("MRZ does not match the printed fields");
  if (live && live.supported && !live.authentic) reasons.push(`not genuine (${live.failed.join("; ") || live.label})`);
  if (live && !live.supported) reasons.push("authenticity not checkable for this document");
  if (read.qualityOk === false) reasons.push("poor image quality");

  const hard = !read.recognised || (live?.supported && !live.authentic) || mrzFail;
  return { decision: hard ? "REJECT" : reasons.length ? "REVIEW" : "APPROVE", reasons };
}
