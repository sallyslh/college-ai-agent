import { Fragment, type ReactNode } from "react";

// A small, dependency-free renderer for the light markdown the agent
// actually produces (bold text, "-"/numbered lists, paragraphs). Not a
// general markdown parser -- just enough so responses don't show raw
// asterisks and dashes.

// Real bug found via manual testing: a reply mixes Arabic (RTL) and
// English (LTR) content constantly -- a course name, a short technical
// list like "(HTML, CSS, JS و backend)". Setting dir="rtl" on the bubble
// (see Message.tsx/textDirection.ts) fixed the ORDERING -- English text
// now sits in its correct logical position -- but a long line can still
// WRAP in the middle of one of these embedded phrases, stranding one
// word at one edge of a line and the rest at the opposite edge of the
// next line (e.g. "...Node" ending one line, "و MongoDB..." starting the
// next). That's a real, jarring visual break even though the underlying
// order is correct. Wrapping each such embedded run in a non-breaking
// span keeps it intact as one unit -- it either fits on the current line
// or moves whole to the next one, never splits mid-phrase.
const ARABIC_CHAR_RE = /[؀-ۿ]/;
const LATIN_CHAR_RE = /[A-Za-z0-9]/;

// Very short Arabic connector words that commonly glue two English terms
// together in exactly this codebase's own reply style (e.g. "front-end و
// back-end", "Node و React") -- only absorbed into a non-breaking run
// when they sit strictly BETWEEN two Latin words, so a real connector
// joining two ordinary Arabic clauses is never affected.
const SHORT_CONNECTOR_WORDS = new Set(["و", "أو"]);

// Real bug found via manual testing: the clustering below had no size cap,
// so a message that's a long RUN of plain Latin text (a full English
// sentence, or an Arabic-detected voice transcript that came back in
// English -- see backend/app/services/speech_to_text.py) got its entire
// line merged into ONE non-breaking span. white-space: nowrap on a whole
// paragraph disables wrapping completely, so the line overflowed straight
// out of the message bubble instead of wrapping at word boundaries like
// normal text. This cap keeps the original fix intact for what it was
// actually meant for -- a short embedded technical phrase ("HTML, CSS, JS
// و backend") staying on one line -- without ever swallowing an entire
// English paragraph into a single unbreakable run.
const MAX_CLUSTER_WORDS = 6;

function isLatinWord(word: string): boolean {
  return LATIN_CHAR_RE.test(word) && !ARABIC_CHAR_RE.test(word);
}

function wrapLatinRuns(text: string, keyPrefix: string): ReactNode[] {
  const tokens = text.split(/(\s+)/);
  const nodes: ReactNode[] = [];
  let i = 0;
  let key = 0;

  while (i < tokens.length) {
    const token = tokens[i];

    if (token.trim() === "" || !isLatinWord(token)) {
      nodes.push(<Fragment key={`${keyPrefix}-${key++}`}>{token}</Fragment>);
      i++;
      continue;
    }

    // Greedily extend the run through alternating whitespace + (another
    // Latin word, or a short connector that's itself followed by another
    // Latin word) -- so the whole cluster stays one non-breaking unit.
    // Capped at MAX_CLUSTER_WORDS (see its own docstring) so this only
    // ever protects a short embedded phrase, never an entire paragraph.
    let clusterEnd = i;
    let j = i;
    let wordCount = 1;
    while (wordCount < MAX_CLUSTER_WORDS && j + 2 < tokens.length && tokens[j + 1].trim() === "") {
      const nextWord = tokens[j + 2];
      if (isLatinWord(nextWord)) {
        clusterEnd = j + 2;
        j += 2;
        wordCount += 1;
        continue;
      }
      if (
        SHORT_CONNECTOR_WORDS.has(nextWord) &&
        j + 4 < tokens.length &&
        tokens[j + 3].trim() === "" &&
        isLatinWord(tokens[j + 4])
      ) {
        clusterEnd = j + 4;
        j += 4;
        wordCount += 1;
        continue;
      }
      break;
    }

    // A lone word never needed the non-breaking wrapper in the first
    // place -- it's only there to keep MULTIPLE words together as one
    // unit. Plain text handles this fine on its own (see .message-bubble's
    // overflow-wrap: break-word for the case where the lone word is itself
    // unusually long).
    if (wordCount === 1) {
      nodes.push(<Fragment key={`${keyPrefix}-${key++}`}>{token}</Fragment>);
    } else {
      nodes.push(
        <span key={`${keyPrefix}-${key++}`} style={{ whiteSpace: "nowrap" }}>
          {tokens.slice(i, clusterEnd + 1).join("")}
        </span>
      );
    }
    i = clusterEnd + 1;
  }

  return nodes;
}

function renderInline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i}>{wrapLatinRuns(part.slice(2, -2), `b${i}`)}</strong>
    ) : (
      <Fragment key={i}>{wrapLatinRuns(part, `p${i}`)}</Fragment>
    )
  );
}

const BULLET_RE = /^\s*[-*]\s+/;
const NUMBERED_RE = /^\s*\d+[.)]\s+/;

export function renderMarkdown(text: string): ReactNode {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (BULLET_RE.test(line)) {
      const items: string[] = [];
      while (i < lines.length && BULLET_RE.test(lines[i])) {
        items.push(lines[i].replace(BULLET_RE, ""));
        i++;
      }
      blocks.push(
        <ul key={key++}>
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    if (NUMBERED_RE.test(line)) {
      const items: string[] = [];
      while (i < lines.length && NUMBERED_RE.test(lines[i])) {
        items.push(lines[i].replace(NUMBERED_RE, ""));
        i++;
      }
      blocks.push(
        <ol key={key++}>
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>
      );
      continue;
    }

    if (line.trim() === "") {
      i++;
      continue;
    }

    const paraLines: string[] = [];
    while (i < lines.length && lines[i].trim() !== "" && !BULLET_RE.test(lines[i]) && !NUMBERED_RE.test(lines[i])) {
      paraLines.push(lines[i]);
      i++;
    }
    blocks.push(
      <p key={key++}>
        {paraLines.map((l, idx) => (
          <Fragment key={idx}>
            {idx > 0 && <br />}
            {renderInline(l)}
          </Fragment>
        ))}
      </p>
    );
  }

  return blocks;
}
