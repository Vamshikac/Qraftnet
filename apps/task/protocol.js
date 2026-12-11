const roundSettings = Object.freeze({
  durationMs: 20000, columns: 6, targets: 6, antennaOnly: 8, stripesOnly: 8, neither: 2,
  layout: "balanced-v1",
});
const roundsPerPlanet = 3;
const seed = 48271;
export const rules = Object.freeze(Object.fromEntries([
  ["two-striped", 2, true], ["one-plain", 1, false], ["two-plain", 2, false], ["one-striped", 1, true],
].map(([id, antennae, striped]) => [id, Object.freeze({
  id, antennae, striped,
  text: `Find every alien with ${antennae === 2 ? "two antennae" : "one antenna"} and a ${striped ? "striped" : "plain"} belly.`,
})])));
const missionRules = ["two-striped", "one-plain", "two-plain", "one-striped"];
const shapes = ["round", "square", "triangle", "oval", "jelly", "star"];
const colors = ["mint", "lilac", "peach"];
const planets = [
  ["lumen", "Planet Lumen", "Your first rescue is beneath Lumen’s glowing rings."],
  ["aqua", "Planet Aqua", "Skim the ocean clouds to reach Aqua’s rescue site."],
  ["ember", "Planet Ember", "Follow the warm glow to Ember’s rescue site."],
  ["nebula", "Planet Nebula", "Navigate the starlit haze for your last rescue."],
];

function buildBlocks(varied = false) {
  const frequencies = Array(roundSettings.targets + roundSettings.antennaOnly
    + roundSettings.stripesOnly + roundSettings.neither).fill(0);
  let candidateSeed = seed;
  return planets.map(([id, name, briefing], planetIndex) => {
    const ruleId = missionRules[planetIndex];
    return Object.freeze({
      id, name, briefing, ...(varied ? { ruleId } : {}),
      rounds: Object.freeze(Array.from({ length: roundsPerPlanet }, (_, index) => {
        let best = null;
        for (let i = 0; i < 32; i++) {
          const config = { ...roundSettings, id: `${id}-${index + 1}`, seed: candidateSeed,
            ...(varied ? { layout: "balanced-v2", ruleId, colorRotation: (planetIndex + index) % colors.length } : {}) };
          candidateSeed = candidateSeed * 16807 % 2147483647;
          const positions = makeBoard(config).flatMap((item, position) => item.target ? [position] : []);
          // Adding a target costs more at a position that already appears often.
          const cost = positions.reduce((sum, position) => sum + frequencies[position], 0);
          if (!best || cost < best.cost) best = { config, positions, cost };
        }
        best.positions.forEach(position => frequencies[position]++);
        return Object.freeze(best.config);
      })),
    });
  });
}

export const fixedProtocol = Object.freeze({
  version: "astro-rescue-0.2",
  seed,
  rule: rules["two-striped"].text,
  blocks: Object.freeze(buildBlocks()),
});

export const protocol = Object.freeze({
  version: "astro-rescue-0.3",
  seed,
  rules,
  blocks: Object.freeze(buildBlocks(true)),
});

export const practice = Object.freeze({
  id: "practice", seed: 883, columns: 4, targets: 2, antennaOnly: 2, stripesOnly: 2, neither: 2,
});

function balanced(items, columns, rule) {
  const rows = items.length / columns;
  const rowCounts = Array(rows).fill(0);
  const quadrantCounts = [0, 0, 0, 0];
  items.forEach((item, index) => {
    if (item.antennae !== rule.antennae || item.striped !== rule.striped) return;
    const row = Math.floor(index / columns);
    rowCounts[row]++;
    quadrantCounts[2 * Number(row >= rows / 2) + Number(index % columns >= columns / 2)]++;
  });
  const spread = counts => Math.max(...counts) - Math.min(...counts);
  return spread(rowCounts) <= 1 && spread(quadrantCounts) <= 1;
}

export function makeRuleCheck(ruleId, seed) {
  const rule = rules[ruleId];
  if (!rule) throw new RangeError("Invalid comprehension rule");
  return Array.from({ length: 4 }, (_, index) => {
    const category = (index + seed) % 4;
    return { id: `check-${index + 1}`, antennae: category & 1 ? 3 - rule.antennae : rule.antennae,
      striped: category & 2 ? !rule.striped : rule.striped, color: "mint", shape: "round",
      target: category === 0 };
  });
}

export function makeBoard(config) {
  const { seed, columns, targets, antennaOnly, stripesOnly, neither } = config;
  if (!Number.isInteger(seed) || seed <= 0 || seed >= 2147483647
      || !Number.isInteger(columns) || columns < 1
      || ![targets, antennaOnly, stripesOnly, neither].every(n => Number.isInteger(n) && n >= 0 && n % 2 === 0)
      || targets === 0 || (targets + antennaOnly + stripesOnly + neither) % columns !== 0) {
    throw new RangeError("Invalid balanced board configuration");
  }
  const rows = (targets + antennaOnly + stripesOnly + neither) / columns;
  if (config.layout !== undefined && (!["balanced-v1", "balanced-v2"].includes(config.layout) || rows % 2 || columns % 2)) {
    throw new RangeError("Balanced layout requires even row and column counts");
  }
  const varied = config.layout === "balanced-v2";
  const rule = rules[varied ? config.ruleId : "two-striped"];
  const rotation = config.colorRotation;
  if (!rule || (varied && (targets !== 6 || antennaOnly !== 8 || stripesOnly !== 8 || neither !== 2
      || !Number.isInteger(rotation) || rotation < 0 || rotation >= colors.length))) {
    throw new RangeError("Invalid varied mission configuration");
  }
  const template = [];
  const otherAntennae = 3 - rule.antennae;
  if (varied) {
    // Each shape and colour pair has one target and three distractors.
    shapes.forEach((shape, index) => {
      const color = colors[(index + rotation) % colors.length];
      const extra = (index + seed) % 3;
      for (const [antennae, striped] of [
        [rule.antennae, rule.striped], [rule.antennae, !rule.striped], [otherAntennae, rule.striped],
        [extra === 0 ? rule.antennae : otherAntennae, extra === 1 ? rule.striped : !rule.striped],
      ]) template.push({ antennae, striped, color, shape });
    });
  } else {
    for (const [count, antennae, striped] of [
      [targets, 2, true], [antennaOnly, 2, false], [stripesOnly, 1, true], [neither, 1, false],
    ]) {
      for (let i = 0; i < count; i++) template.push({ antennae, striped, color: i % 2 ? "lilac" : "mint" });
    }
  }
  let state = seed;
  for (let attempt = 0; attempt < 10000; attempt++) {
    const items = template.slice();
    for (let i = items.length - 1; i > 0; i--) {
      state = state * 16807 % 2147483647;
      const j = Math.floor(state / 2147483647 * (i + 1));
      [items[i], items[j]] = [items[j], items[i]];
    }
    if (!config.layout || balanced(items, columns, rule)) {
      return items.map((item, index) => ({ ...item, id: `cell-${index + 1}`,
        target: item.antennae === rule.antennae && item.striped === rule.striped }));
    }
  }
  throw new RangeError("Could not generate a balanced layout for the configured quotas");
}
