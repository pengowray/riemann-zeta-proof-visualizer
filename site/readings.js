// Hand-written wordings of the four definitions in Statements.lean, which are the same in every version,
// and the renderer that puts each wording under its definition with matching parts paired for hover.
//
// For each definition:
//   lean     the definition's source as pieces, in order: [text, key]. Whitespace between pieces is free.
//            A piece with no key (brackets that only group) is paired with nothing.
//   words    the definition word for word, as pieces: a plain string, or [text, keys]. A piece of the
//            wording and a piece of the Lean are paired when they share a key (keys are space-separated).
//   meaning  what the definition says, in ordinary mathematical English.
// If the source fetched from GitHub does not match `lean` exactly, the definition is shown without its wording.
import { renderLean } from "./speech.js";

const HEAD = (name) => [["def", "def"], [name, "name"], [": Prop", "prop"], [":=", "is"]];
const HEAD_WORDS = (name) => [["Define", "def"], " ", [name, "name"], " ", ["to be", "is"], " ", ["the statement", "prop"], ": "];
// ∀ (N : ℕ) [NeZero N] (χ : DirichletCharacter ℂ N)
const N_CHI = [["∀", "all"], ["("], ["N", "N"], [": ℕ", "NN"], [")"], ["[NeZero N]", "nz"], ["("], ["χ", "chi"], [": DirichletCharacter ℂ N", "chiT"], [")"]];
const N_CHI_WORDS = (next) => [["for every", "all"], " ", ["natural number", "NN"], " ", ["N", "N"], " ", ["that is not 0", "nz"], [next, "all"], " ", ["Dirichlet character", "chiT"], " ", ["χ", "chi"], " ", ["modulo N with complex values", "chiT"]];
const L = [["DirichletCharacter.LFunction", "L"], ["χ", "chi"], ["s", "s"]];
const L_WORDS = [["the L-function of", "L"], " ", ["χ", "chi"], " ", ["at", "L"], " ", ["s", "s"]];
const re = (k) => ["the real part of s", k];
// 0 < s.re → s.re < 1 → L χ s = 0 → s.re = 1 / 2
const STRIP = [["0", "z1"], ["<", "lt1"], ["s.re", "re1"], ["→", "i1"], ["s.re", "re2"], ["<", "lt2"], ["1", "one"], ["→", "i2"], ...L, ["=", "eqL"], ["0", "z2"], ["→", "i3"], ["s.re", "re3"], ["=", "eq"], ["1 / 2", "half"]];
const STRIP_WORDS = [["if", "i1 i2 i3"], " ", ["0", "z1"], " ", ["is less than", "lt1"], " ", re("re1"), ["; and", "i1"], " ", re("re2"), " ", ["is less than", "lt2"], " ", ["1", "one"], ["; and", "i2"], " ", ...L_WORDS, " ", ["equals", "eqL"], " ", ["0", "z2"], ["; then", "i3"], " ", re("re3"), " ", ["equals", "eq"], " ", ["1/2", "half"], "."];

export const READINGS = {
  RiemannZetaZerosOnLine: {
    lean: [...HEAD("RiemannZetaZerosOnLine"),
      ["∀", "all"], ["s", "s"], [": ℂ", "sC"], [",", "all"],
      ["riemannZeta", "zeta"], ["s", "s"], ["=", "eqz"], ["0", "z1"], ["→", "i1"],
      ["("], ["¬", "not"], ["∃", "ex"], ["n", "n"], [": ℕ", "nN"], [",", "ex"],
      ["s", "s"], ["=", "eq2"], ["-2", "m2"], ["*", "times"], ["(", "sum"], ["(", "cast"], ["n", "n"], [": ℂ", "cast"], [")", "cast"], ["+", "plus"], ["1", "p1"], [")", "sum"], [")"],
      ["→", "i2"], ["s", "s"], ["≠", "ne"], ["1", "one"], ["→", "i3"], ["s.re", "re3"], ["=", "eq"], ["1 / 2", "half"]],
    words: [...HEAD_WORDS("RiemannZetaZerosOnLine"),
      ["for every", "all"], " ", ["complex number", "sC"], " ", ["s", "s"], ": ",
      ["if", "i1 i2 i3"], " ", ["the Riemann zeta function at", "zeta"], " ", ["s", "s"], " ", ["equals", "eqz"], " ", ["0", "z1"],
      ["; and", "i1"], " ", ["there is", "ex"], " ", ["no", "not"], " ", ["natural number", "nN"], " ", ["n", "n"], " ", ["such that", "ex"], " ",
      ["s", "s"], " ", ["equals", "eq2"], " ", ["−2", "m2"], " ", ["times", "times"], " ", ["the sum of", "sum"], " ", ["n", "n"], " ", ["(as a complex number)", "cast"], " ", ["and", "plus"], " ", ["1", "p1"],
      ["; and", "i2"], " ", ["s", "s"], " ", ["is not equal to", "ne"], " ", ["1", "one"],
      ["; then", "i3"], " ", re("re3"), " ", ["equals", "eq"], " ", ["1/2", "half"], "."],
    meaning: "Every zero of the Riemann zeta function has real part ½, apart from the trivial zeros −2, −4, −6, … (<i>n</i> counts from 0) and the point 1. Mathlib's <code>RiemannHypothesis</code> is the same statement.",
  },
  DirichletLNonvanishingRightOfHalf: {
    lean: [...HEAD("DirichletLNonvanishingRightOfHalf"), ...N_CHI, ["("], ["s", "s"], [": ℂ", "sC"], [")"], [",", "all"],
      ["1 / 2", "half"], ["<", "lt"], ["s.re", "re1"], ["→", "i1"],
      ["("], ["χ", "chi"], ["≠", "ne1"], ["1", "triv"], ["∨", "or"], ["s", "s"], ["≠", "ne2"], ["1", "one"], [")"],
      ["→", "i2"], ...L, ["≠", "neL"], ["0", "z1"]],
    words: [...HEAD_WORDS("DirichletLNonvanishingRightOfHalf"), ...N_CHI_WORDS(", every"), [", and every", "all"], " ", ["complex number", "sC"], " ", ["s", "s"], ": ",
      ["if", "i1 i2"], " ", ["1/2", "half"], " ", ["is less than", "lt"], " ", re("re1"),
      ["; and", "i1"], " ", ["either", "or"], " ", ["χ", "chi"], " ", ["is not equal to", "ne1"], " ", ["1, the trivial character modulo N,", "triv"], " ", ["or", "or"], " ", ["s", "s"], " ", ["is not equal to", "ne2"], " ", ["the number 1", "one"],
      ["; then", "i2"], " ", ...L_WORDS, " ", ["is not equal to", "neL"], " ", ["0", "z1"], "."],
    meaning: "For every Dirichlet character χ, <i>L</i>(<i>s</i>, χ) is not 0 when the real part of <i>s</i> is greater than ½. Nothing is stated at <i>s</i> = 1 for the trivial character.",
  },
  DirichletLZerosOnLine: {
    lean: [...HEAD("DirichletLZerosOnLine"), ...N_CHI, ["("], ["s", "s"], [": ℂ", "sC"], [")"], [",", "all"], ...STRIP],
    words: [...HEAD_WORDS("DirichletLZerosOnLine"), ...N_CHI_WORDS(", every"), [", and every", "all"], " ", ["complex number", "sC"], " ", ["s", "s"], ": ", ...STRIP_WORDS],
    meaning: "For every Dirichlet character χ, every zero of <i>L</i>(<i>s</i>, χ) with real part strictly between 0 and 1 has real part ½. This is the Generalized Riemann Hypothesis for Dirichlet <i>L</i>-functions.",
  },
  PrimitiveDirichletLZerosOnLine: {
    lean: [...HEAD("PrimitiveDirichletLZerosOnLine"), ...N_CHI, [",", "all"], ["χ.IsPrimitive", "prim"], ["→", "i0"],
      ["∀", "all2"], ["s", "s"], [": ℂ", "sC"], [",", "all2"], ...STRIP],
    words: [...HEAD_WORDS("PrimitiveDirichletLZerosOnLine"), ...N_CHI_WORDS(", and every"), ": ",
      ["if", "i0"], " ", ["χ is primitive", "prim"], [", then", "i0"], " ", ["for every", "all2"], " ", ["complex number", "sC"], " ", ["s", "s"], ": ", ...STRIP_WORDS],
    meaning: "The same statement as <code>DirichletLZerosOnLine</code>, for primitive Dirichlet characters only.",
  },
};

const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

/** Where each piece of `lean` is in `source`, as marks for renderLean, or null when the source differs. */
function marksFor(source, lean) {
  const marks = [];
  let at = 0;
  for (const [text, k] of lean) {
    const re = new RegExp("\\s*(" + text.split(" ").map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s*") + ")", "y");
    re.lastIndex = at;
    const m = re.exec(source);
    if (!m) return null;
    at = re.lastIndex;
    if (k) marks.push({ start: at - m[1].length, end: at, k });
  }
  return source.slice(at).trim() ? null : marks;
}

/**
 * Statements.lean as HTML: the file in order, with each definition that has a wording followed by
 * that wording and its meaning. With the wordings hidden (see .explained in style.css) the blocks
 * join up and read as the plain file.
 */
export function renderStatements(text) {
  const lines = text.split("\n");
  const out = [];
  let plain = [];
  const flush = () => { if (plain.length) out.push(`<pre class="lean">${renderLean(plain.join("\n"))}</pre>`); plain = []; };
  for (let i = 0; i < lines.length; i++) {
    const name = lines[i].match(/^def\s+(\S+)/)?.[1];
    const reading = name && READINGS[name];
    if (!reading) { plain.push(lines[i]); continue; }
    let j = i;
    while (j + 1 < lines.length && lines[j + 1].trim()) j++;
    const source = lines.slice(i, j + 1).join("\n");
    const marks = marksFor(source, reading.lean);
    if (!marks) { console.warn(`Statements: the source of ${name} differs from the text its wording was written for`); plain.push(lines[i]); continue; }
    flush();
    const words = reading.words.map((w) => (typeof w === "string" ? esc(w) : `<span data-k="${w[1]}">${esc(w[0])}</span>`)).join("");
    // a definition's own lines carry no data-say: the hand-written wording below replaces the automatic one
    out.push(`<div class="def-block"><pre class="lean">${renderLean(source, marks).replace(/ data-say="[^"]*"/g, "")}</pre>
      <dl class="reading"><dt>Word for word</dt><dd class="words">${words}</dd><dt>Meaning</dt><dd>${reading.meaning}</dd></dl></div>`);
    i = j;
  }
  flush();
  return out.join("");
}

// Pointing at (or tapping) a piece marks every piece of the same definition that shares a key with it.
function pair(target) {
  document.querySelectorAll(".def-block .paired").forEach((el) => el.classList.remove("paired"));
  const el = target?.closest?.(".def-block [data-k]");
  if (!el) return;
  const keys = el.dataset.k.split(" ");
  for (const other of el.closest(".def-block").querySelectorAll("[data-k]")) {
    if (other.dataset.k.split(" ").some((k) => keys.includes(k))) other.classList.add("paired");
  }
}
document.addEventListener("pointerover", (e) => pair(e.target));
document.addEventListener("click", (e) => pair(e.target));
