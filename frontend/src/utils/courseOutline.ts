import type { OutlineModule } from "../types";

// Several real courses only have one merged "Content"/"Overview" chunk from
// ingestion (no per-topic section labels in the source doc), which used to
// render as a single wall of text. The heading structure is usually still
// there as plain lines followed by bullet lists -- this recovers it so
// every course gets broken into readable sections the same way.

export interface OutlineSection {
  title: string;
  paragraphs: string[];
  bullets: string[];
}

const BULLET_RE = /^[•◦‣▪●○*-]\s*/;
const NUMBERED_RE = /^\d+[.)]\s+/;
// Word/PDF text extraction sometimes leaves raw Wingdings/Symbol-font
// codepoints (Private Use Area) where a bullet glyph should be -- these
// source docs use them for both real list bullets and, confusingly,
// section headings, so they're ambiguous rather than a definite bullet.
const PUA_MARKER_RE = /^[\u{E000}-\u{F8FF}]\s*/u;

const BOILERPLATE_RE = [
  /^prepared by/i,
  /^email address:/i,
  /^mobile number:/i,
  /^page\s+\d+\s+of\s+\d+$/i,
  /^`+$/,
];

function isDefiniteBullet(line: string): boolean {
  return BULLET_RE.test(line) || NUMBERED_RE.test(line);
}

function stripBullet(line: string): string {
  return line.replace(BULLET_RE, "").replace(NUMBERED_RE, "").trim();
}

// Strips a leading marker of any kind (real bullet or ambiguous PUA glyph)
// and reports which it was, so callers can decide how to treat the rest.
function stripMarker(line: string): { core: string; hadPuaMarker: boolean } {
  if (isDefiniteBullet(line)) return { core: stripBullet(line), hadPuaMarker: false };
  if (PUA_MARKER_RE.test(line)) return { core: line.replace(PUA_MARKER_RE, "").trim(), hadPuaMarker: true };
  return { core: line, hadPuaMarker: false };
}

function isBoilerplate(line: string): boolean {
  return BOILERPLATE_RE.some((re) => re.test(line));
}

function cleanLines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0 && !isBoilerplate(line));
}

// PDF/Word extraction wraps long bullet text onto a following line with no
// bullet marker of its own -- that wrapped remainder must not be mistaken
// for a heading just because the *next* real bullet happens to follow it.
// Genuine headings are short title-case phrases; wrapped continuations
// read as lowercase-started or mid-sentence fragments.
function looksLikeTitle(line: string): boolean {
  return /^[A-Z0-9"']/.test(line) && !/[.,;!?]$/.test(line);
}

// A line (with any leading marker already stripped) reads as a heading if
// it's short and either ends with ":" or is immediately followed by a
// definitely-bulleted list.
function isHeadingCandidate(core: string, nextLine: string | undefined): boolean {
  if (core.length === 0 || core.length > 70 || isDefiniteBullet(core)) return false;
  if (core.endsWith(":")) return true;
  return nextLine !== undefined && nextLine.length > 0 && isDefiniteBullet(nextLine) && looksLikeTitle(core);
}

function pushToSection(section: OutlineSection, line: string): void {
  if (isDefiniteBullet(line)) section.bullets.push(stripBullet(line));
  else if (line.length > 0) section.paragraphs.push(line);
}

// Splits one merged, generically-labeled module into several titled
// sections by recovering heading lines from the raw text.
function splitGenericModule(module: OutlineModule): OutlineSection[] {
  const lines = cleanLines(module.text);
  const sections: OutlineSection[] = [];
  let current: OutlineSection = { title: "Overview", paragraphs: [], bullets: [] };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const next = lines[i + 1];
    const { core, hadPuaMarker } = stripMarker(line);
    const isDefBullet = isDefiniteBullet(line);

    if (!isDefBullet && isHeadingCandidate(core, next)) {
      sections.push(current);
      const colonIdx = core.indexOf(":");
      const title = (colonIdx > -1 ? core.slice(0, colonIdx) : core).trim();
      const remainder = colonIdx > -1 ? core.slice(colonIdx + 1).replace(/\s+/g, " ").trim() : "";
      current = { title, paragraphs: [], bullets: [] };
      if (remainder) pushToSection(current, remainder);
      continue;
    }

    if (core.length === 0) continue;
    if (isDefBullet || hadPuaMarker) current.bullets.push(core);
    else current.paragraphs.push(core);
  }
  sections.push(current);

  return sections.filter((s) => s.paragraphs.length > 0 || s.bullets.length > 0);
}

// Named modules already have a real, backend-assigned title -- trust it,
// just clean up boilerplate and separate bullets from prose.
function toCleanSection(module: OutlineModule): OutlineSection {
  const section: OutlineSection = { title: module.section ?? "Overview", paragraphs: [], bullets: [] };
  for (const line of cleanLines(module.text)) {
    const { core, hadPuaMarker } = stripMarker(line);
    if (core.length === 0) continue;
    if (isDefiniteBullet(line) || hadPuaMarker) section.bullets.push(core);
    else section.paragraphs.push(core);
  }
  return section;
}

const GENERIC_LABELS = new Set(["", "content", "overview"]);

export function buildOutlineSections(modules: OutlineModule[]): OutlineSection[] {
  return modules.flatMap((module) => {
    const label = (module.section ?? "").trim().toLowerCase();
    return GENERIC_LABELS.has(label) ? splitGenericModule(module) : [toCleanSection(module)];
  });
}
