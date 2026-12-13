export const protocol = Object.freeze({
  version: "astro-rescue-0.1",
  rule: "Find every alien with two antennae and a striped belly.",
  blocks: Object.freeze([
    Object.freeze({ id: "lumen", seed: 48271, durationMs: 45000, columns: 6,
      targets: 6, antennaOnly: 8, stripesOnly: 8, neither: 2 }),
  ]),
});

export const practice = Object.freeze({
  id: "practice", seed: 883, columns: 4, targets: 2, antennaOnly: 2, stripesOnly: 2, neither: 2,
});

export function makeBoard(config) {
  const { seed, columns, targets, antennaOnly, stripesOnly, neither } = config;
  if (!Number.isInteger(seed) || seed <= 0 || seed >= 2147483647
      || !Number.isInteger(columns) || columns < 1
      || ![targets, antennaOnly, stripesOnly, neither].every(n => Number.isInteger(n) && n >= 0 && n % 2 === 0)
      || targets === 0 || (targets + antennaOnly + stripesOnly + neither) % columns !== 0) {
    throw new RangeError("Invalid balanced board configuration");
  }
  let state = seed;
  const items = [];
  for (const [count, antennae, striped] of [
    [targets, 2, true], [antennaOnly, 2, false], [stripesOnly, 1, true], [neither, 1, false],
  ]) {
    for (let i = 0; i < count; i++) items.push({ antennae, striped, color: i % 2 ? "lilac" : "mint" });
  }
  for (let i = items.length - 1; i > 0; i--) {
    state = state * 16807 % 2147483647;
    const j = Math.floor(state / 2147483647 * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items.map((item, index) => ({ ...item, id: `cell-${index + 1}`,
    target: item.antennae === 2 && item.striped }));
}
