// Small arithmetic helpers used only to DRAW pictures (factor trees, pairs). Grading and every
// number the learner is told still come from the server's authored content and checks.
export function primeFactors(n) {
  const out = [];
  let rest = n;
  for (let d = 2; d * d <= rest; d += 1) {
    while (rest % d === 0) { out.push(d); rest /= d; }
  }
  if (rest > 1) out.push(rest);
  return out;
}

export function isPrime(n) {
  return n > 1 && primeFactors(n).length === 1;
}

// Greedy pairing of equal primes: returns { pairs: [[p,p],...], alone: [p,...] }.
export function pairUp(factors) {
  const counts = new Map();
  for (const f of factors) counts.set(f, (counts.get(f) ?? 0) + 1);
  const pairs = [];
  const alone = [];
  for (const [prime, count] of [...counts.entries()].sort((a, b) => a[0] - b[0])) {
    for (let i = 0; i < Math.floor(count / 2); i += 1) pairs.push([prime, prime]);
    if (count % 2) alone.push(prime);
  }
  return { pairs, alone };
}

export function superscript(n) {
  const map = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
  return String(n).split("").map((d) => map[d]).join("");
}

// 2 × 2 × 3 → "2² × 3"
export function indexForm(factors) {
  const counts = new Map();
  for (const f of factors) counts.set(f, (counts.get(f) ?? 0) + 1);
  return [...counts.entries()].sort((a, b) => a[0] - b[0]).map(([p, c]) => (c > 1 ? `${p}${superscript(c)}` : String(p))).join(" × ");
}
