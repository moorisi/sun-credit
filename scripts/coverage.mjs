import assert from "node:assert/strict";
import { createHash } from "node:crypto";

export const day = "2024-06-21";
export const coordinates = { HEL: [60.17, 24.94], LIS: [38.72, -9.14], NYC: [40.71, -74.01] };
export const sites = Object.keys(coordinates);
export const args = [day, sites];
export const source = "https://aa.usno.navy.mil/api/rstt/oneday";
export const sha = value => createHash("sha256").update(value).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

const minute = time => {
  assert.match(time, /^(?:[01]\d|2[0-3]):[0-5]\d$/);
  const [hours, minutes] = time.split(":").map(Number);
  return hours * 60 + minutes;
};

async function acquire(site) {
  const coords = coordinates[site].map(number => number.toFixed(2)).join(",");
  const url = `${source}?date=${day}&coords=${coords}&tz=0`;
  const response = await fetch(url, { signal: AbortSignal.timeout(22_000) });
  assert(response.ok, `USNO HTTP ${response.status}`);
  const { type, geometry, properties } = await response.json();
  assert.equal(type, "Feature");
  assert.deepEqual(geometry, { coordinates: coordinates[site].toReversed(), type: "Point" });
  const { data } = properties;
  assert.deepEqual([data.year, data.month, data.day], day.split("-").map(Number));
  assert.equal(data.tz, 0);
  assert.equal(data.isdst, false);
  const get = kind => {
    const matches = data.sundata.filter(item => item.phen === kind);
    assert.equal(matches.length, 1);
    return minute(matches[0].time);
  };
  const rise = get("Rise"), set = get("Set");
  assert.notEqual(rise, set);
  return { site, rise, set };
}

function* permutations(values) {
  if (!values.length) yield [];
  for (const [index, value] of values.entries()) {
    for (const rest of permutations(values.filter((_, i) => i !== index))) yield [value, ...rest];
  }
}

function independentlyCover(observations) {
  const names = observations.map(item => item.site);
  const minutes = Array.from({ length: 1440 }, (_, time) => observations
    .filter(({ rise, set }) => ((time - rise + 1440) % 1440) < ((set - rise + 1440) % 1440))
    .map(item => item.site));
  const credit_units = Object.fromEntries(names.map(site => [site, 0]));
  const exclusive_minutes = { ...credit_units };
  const segments = [];
  let covered_minutes = 0, longest_gap_minutes = 0, gap = 0, permutations_seen = 0;
  // Compute Shapley marginal gains directly from each possible coalition order.
  for (const order of permutations(names)) {
    for (const active of minutes) {
      const first = order.find(site => active.includes(site));
      if (first) credit_units[first]++;
    }
    permutations_seen++;
  }
  for (const site of names) credit_units[site] = credit_units[site] * 840 / permutations_seen;
  for (const [start, active] of minutes.entries()) {
    const previous = segments.at(-1);
    if (previous?.sites.join() === active.join()) previous.end++;
    else segments.push({ start, end: start + 1, sites: active });
    if (active.length === 1) exclusive_minutes[active[0]]++;
    if (active.length) {
      covered_minutes++;
      gap = 0;
    } else longest_gap_minutes = Math.max(longest_gap_minutes, ++gap);
  }
  assert.equal(Object.values(credit_units).reduce((sum, value) => sum + value, 0), covered_minutes * 840);
  return { covered_minutes, longest_gap_minutes, credit_scale: 840, credit_units, exclusive_minutes, segments };
}

export async function independentlyEvaluate() {
  const observations = await Promise.all(sites.map(acquire));
  const result = independentlyCover(observations);
  assert.equal(result.covered_minutes, 1417);
  assert.equal(result.longest_gap_minutes, 23);
  assert.deepEqual(result.credit_units, { HEL: 497980, LIS: 287560, NYC: 404740 });
  const outages = [["NYC"], ["HEL", "LIS"]].map(offline => {
    const revised = independentlyCover(observations.filter(row => !offline.includes(row.site)));
    return canonical({ offline, lost_minutes: result.covered_minutes - revised.covered_minutes, ...revised });
  });
  assert.deepEqual(outages.map(view => view.lost_minutes), [266, 511]);
  return { record: canonical({ day, source, observations, ...result }), outages };
}
