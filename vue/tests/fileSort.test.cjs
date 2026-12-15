const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')
const { test } = require('node:test')
const { runInNewContext } = require('node:vm')
const ts = require('typescript')
const { reactive } = require('vue')

// Load a fileSort.ts variant with its runtime imports stubbed (i18n is only
// used for labels; shuffle is lodash's).
const load = (file) => {
  const source = ts.transpileModule(readFileSync(join(__dirname, file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 }
  }).outputText
  const exportsObj = {}
  const stubs = {
    '@/i18n': { t: (k) => k },
    'lodash-es': { shuffle: (a) => a.slice() },
    'vue3-ts-util': {}
  }
  runInNewContext(source, {
    exports: exportsObj,
    require: (m) => stubs[m],
    Intl,
    Date
  })
  return exportsObj
}
const current = load('../src/page/fileTransfer/fileSort.ts')
// the implementation before the key-precompute change, kept as the oracle
const legacy = load('./helpers/fileSortLegacy.ts')

const methods = ['date-asc', 'date-desc', 'name-asc', 'name-desc', 'size-asc', 'size-desc', 'created-time-asc', 'created-time-desc']

const makeFiles = (n, seed = 1) => {
  let s = seed
  const rnd = () => ((s = (s * 1103515245 + 12345) % 2147483648) / 2147483648)
  const names = ['a', 'B', 'b', 'ä', 'Zeta', '10', '9', 'img', 'IMG', 'é', '_x', '']
  const files = []
  for (let i = 0; i < n; i++) {
    const day = 1 + Math.floor(rnd() * 3) // lots of ties
    const date = rnd() < 0.05 ? 'garbage' : `2026-12-0${day} 1${Math.floor(rnd() * 3)}:00:00`
    files.push({
      type: rnd() < 0.1 ? 'dir' : 'file',
      name: names[Math.floor(rnd() * names.length)] + Math.floor(rnd() * 5),
      date,
      created_time: rnd() < 0.05 ? '' : date,
      bytes: Math.floor(rnd() * 4) * 1000,
      fullpath: `/x/${i}`
    })
  }
  return files
}

test('sortFiles matches the previous implementation for every method (ties, NaN dates, dirs)', () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    const files = makeFiles(400, seed)
    for (const m of methods) {
      const want = legacy.sortFiles(files, m).map((f) => f.fullpath)
      const got = current.sortFiles(files, m).map((f) => f.fullpath)
      assert.deepEqual(got, want, `${m} seed ${seed}`)
    }
  }
})

test('sortFiles does not mutate its input and keeps dirs first', () => {
  const files = makeFiles(50)
  const before = files.map((f) => f.fullpath)
  const out = current.sortFiles(files, 'name-asc')
  assert.deepEqual(files.map((f) => f.fullpath), before)
  const firstFile = out.findIndex((f) => f.type !== 'dir')
  assert.ok(out.slice(firstFile).every((f) => f.type !== 'dir'))
})

test('perf: 10k reactive files, report legacy vs current (informational)', () => {
  const files = reactive(makeFiles(10000, 7))
  const time = (fn) => {
    fn()
    const runs = []
    for (let i = 0; i < 5; i++) {
      const t0 = performance.now(); fn(); runs.push(performance.now() - t0)
    }
    return runs.sort((a, b) => a - b)[2]
  }
  for (const m of ['date-desc', 'name-asc']) {
    const a = time(() => legacy.sortFiles(files, m))
    const b = time(() => current.sortFiles(files, m))
    console.log(`  sortFiles ${m} 10k reactive: legacy ${a.toFixed(1)} ms, current ${b.toFixed(1)} ms`)
  }
})
