// Answers semver questions with npm's real semver package, for tests/test_semver_ref.py.
// Usage: node tests/semver_oracle.js <path to the semver package> < cases.json > answers.json
// Each case is {kind, ...}; each answer is the package's result, or {error} when it throws.
'use strict'
const semver = require(process.argv[2])
const Range = require(`${process.argv[2]}/classes/range`)

const run = (c) => {
  switch (c.kind) {
    case 'valid': return semver.valid(c.v)
    case 'compare': return semver.compare(c.a, c.b)
    case 'compareBuild': return semver.compareBuild(c.a, c.b)
    case 'diff': return semver.diff(c.a, c.b)
    case 'sort': return semver.sort(c.list.slice())
    case 'range': return new Range(c.r).range
    case 'satisfies': return semver.satisfies(c.v, c.r)
    case 'maxSatisfying': return semver.maxSatisfying(c.list, c.r)
    case 'minVersion': { const m = semver.minVersion(c.r); return m ? m.version : null }
    default: throw new Error(`unknown kind ${c.kind}`)
  }
}

let input = ''
process.stdin.setEncoding('utf8')
process.stdin.on('data', (d) => { input += d })
process.stdin.on('end', () => {
  const out = JSON.parse(input).map((c) => {
    try {
      return { value: run(c) }
    } catch (e) {
      return { error: String(e && e.message) }
    }
  })
  process.stdout.write(JSON.stringify({ version: semver.SEMVER_SPEC_VERSION, package: require(`${process.argv[2]}/package.json`).version, answers: out }))
})
