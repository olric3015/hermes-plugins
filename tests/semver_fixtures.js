// Collects the version and range strings from npm semver's own test fixtures, for
// tests/test_semver_ref.py. The fixtures' expected answers are not used: every string is asked
// of the real package with default options (tests/semver_oracle.js), whatever options the
// fixture tested it with, so loose-mode inputs show how the default mode refuses them.
// Usage: node tests/semver_fixtures.js <path to a node-semver checkout>
'use strict'
const path = require('path')
const dir = path.join(process.argv[2], 'test', 'fixtures')
const load = (name) => require(path.join(dir, name))
const str = (x) => typeof x === 'string'

const pairs = []
for (const name of ['range-include.js', 'range-exclude.js']) {
  for (const [r, v] of load(name)) {
    if (str(r) && str(v)) pairs.push([r, v])
  }
}
const ranges = load('range-parse.js').map(([r]) => r).filter(str)
const vpairs = []
for (const name of ['comparisons.js', 'equality.js']) {
  for (const [a, b] of load(name)) {
    if (str(a) && str(b)) vpairs.push([a, b])
  }
}
const versions = [
  ...load('valid-versions.js').map(([v]) => v),
  ...load('invalid-versions.js').map(([v]) => v),
].filter(str)

process.stdout.write(JSON.stringify({ pairs, ranges, vpairs, versions }))
