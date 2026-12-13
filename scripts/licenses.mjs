import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const releases = [
  { name: "jszip", version: "3.10.1", declared: "(MIT OR GPL-3.0-or-later)",
    labels: ["mit", "gpl-3.0-or-later"], accepts: allowed => allowed.has("mit") || allowed.has("gpl-3.0-or-later") },
  { name: "pako", version: "2.1.0", declared: "(MIT AND Zlib)",
    labels: ["mit", "zlib"], accepts: allowed => allowed.has("mit") && allowed.has("zlib") },
  { name: "dompurify", version: "3.2.6", declared: "(MPL-2.0 OR Apache-2.0)",
    labels: ["mpl-2.0", "apache-2.0"], accepts: allowed => allowed.has("mpl-2.0") || allowed.has("apache-2.0") },
];

export const sha = input => createHash("sha256").update(input).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") {
    assert(Number.isSafeInteger(Number(value)));
    return Number(value);
  }
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

async function readDeclaration({ name, version, declared }) {
  const source = `https://registry.npmjs.org/${name}/${version}`;
  const response = await fetch(source, { signal: AbortSignal.timeout(18000) });
  assert(response.ok, `npm HTTP ${response.status} for ${name}`);
  const data = await response.json();
  assert.equal(data.name, name);
  assert.equal(data.version, version);
  const tokenize = text => text.replace(/[()]/g, " $& ").trim().split(/\s+/).join(" ").toLowerCase();
  assert.equal(tokenize(data.license), tokenize(declared));
  const expression = tokenize(data.license).split(" ").map(token => ["and", "or"].includes(token) ? token.toUpperCase() : token).join(" ");
  return { name, version, expression, source };
}

function minimalOptions(prefix, already = []) {
  const current = new Set(already.map(label => label.toLowerCase()));
  const labels = [...new Set(prefix.flatMap(release => release.labels))].sort().filter(label => !current.has(label));
  const choices = Array.from({ length: 1 << labels.length }, (_, mask) => labels.filter((_, i) => mask & (1 << i)));
  const feasible = choices.filter(choice => prefix.every(release => release.accepts(new Set([...current, ...choice]))));
  return feasible.filter(choice => !feasible.some(other => other.length < choice.length && other.every(label => choice.includes(label))))
    .sort((a, b) => a.length - b.length || String(a).localeCompare(String(b), "en"));
}

export async function independentlyEvaluate() {
  const observations = await Promise.all(releases.map(readDeclaration));
  const steps = [{ label: "deploy" }];
  const bundles = [];
  for (const [i, release] of releases.entries()) {
    const claims = observations.slice(0, i + 1).sort((a, b) => a.name.localeCompare(b.name, "en"));
    const id = sha(JSON.stringify(claims.map(claim => [claim.name, claim.version, claim.expression])));
    const record = canonical({ id, claims, profiles: minimalOptions(releases.slice(0, i + 1)) });
    steps.push({ label: release.name, method: "extend", args: [bundles.at(-1)?.id ?? "", release.name, release.version], record });
    bundles.push(record);
  }
  const samples = [[0, []], [1, ["GPL-3.0-or-later", "Zlib"]], [2, ["MIT", "Zlib"]], [2, ["MIT", "Zlib", "Apache-2.0"]]];
  const reviews = samples.map(([index, allowed]) => {
    const options = minimalOptions(releases.slice(0, index + 1), allowed);
    return { id: bundles[index].id, allowed, result: canonical({ qualifies: options[0].length === 0,
      minimum_missing: options[0].length, minimal_additions: options }) };
  });
  return { steps, bundles, reviews };
}
