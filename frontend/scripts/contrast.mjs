// WCAG contrast check for every text/background pair the UI uses.
// Run: npm run contrast
const pairs = [
  ["body text on cream", "#2D2220", "#F3E9DD", 4.5],
  ["body text on card", "#2D2220", "#FBF5EE", 4.5],
  ["muted text on cream", "#6E5B53", "#F3E9DD", 4.5],
  ["muted text on card", "#6E5B53", "#FBF5EE", 4.5],
  ["plum link on card", "#6B3E5C", "#FBF5EE", 4.5],
  ["terracotta heading on card (large)", "#C0573E", "#FBF5EE", 3],
  ["button text on deep terracotta", "#FFFAF4", "#A4472F", 4.5],
  ["high risk pill", "#FFFAF4", "#A23B2E", 4.5],
  ["medium risk pill", "#2D2220", "#D08A2E", 4.5],
  ["low risk pill", "#2D2220", "#A38F80", 4.5],
  ["plum chip text", "#FFFAF4", "#6B3E5C", 4.5],
  ["mustard badge", "#2D2220", "#D9A033", 4.5],
];

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const lin = (c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

let failed = 0;
for (const [name, fg, bg, min] of pairs) {
  const r = ratio(fg, bg);
  const ok = r >= min;
  if (!ok) failed++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${r.toFixed(2)}:1  (needs ${min})  ${name}`);
}
process.exit(failed ? 1 : 0);
