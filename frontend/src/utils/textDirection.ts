// Real bug found via manual testing: chat bubbles never set an explicit
// text direction, so the browser guesses one from its own heuristics and
// defaults to LTR when it guesses wrong -- an Arabic reply then renders
// with its base paragraph direction wrong, which visibly misplaces
// sentence-final punctuation and any embedded English fragment (a course
// name, a technical term) to the wrong side, regardless of how correctly
// the text itself is spaced. Setting a real dir="rtl" on the bubble fixes
// this at the root: with the correct BASE direction set explicitly, the
// Unicode bidi algorithm correctly embeds the remaining English runs
// within it instead of guessing the whole paragraph is LTR.
//
// Mirrors backend/app/services/language.py's is_arabic() -- same Arabic
// Unicode block, same "contains any Arabic character" definition (not
// "starts with one"). That distinction matters here: a reply commonly
// opens with a bolded English course name before its (majority Arabic)
// reason text, so a "first strong character" heuristic like the HTML
// dir="auto" attribute would misjudge the whole line as LTR from that
// leading English word alone.
const ARABIC_RE = /[؀-ۿ]/;

export function isArabicText(text: string): boolean {
  return ARABIC_RE.test(text);
}

export function textDirection(text: string): "rtl" | "ltr" {
  return isArabicText(text) ? "rtl" : "ltr";
}
