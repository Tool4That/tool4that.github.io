// Tests for the Cyber progress code (design/progress-code.js). Run from the repository root:
//   node design/progress-code.test.js [--table]      (--table also prints the length table of finished courses)
// It runs prepare_tool.py --check-codec with the Python in PYTHON (default: py on Windows, python3 elsewhere), and it
// checks the codec against the kit's page-word check when ../tool4that-src-dlbackup/curriculum/build_study_map.py is
// there (or the file named in T4T_WORD_CHECK); without it, that one check is skipped and says so. The registry beside
// that file (progress_items.json), when present, is compared with the course model of the length proof (section 6).
// The writer makes CY2; CY1 samples come from OLD below, a frozen copy of the CY1 writer. Section 5c reads the codec as
// committed before Placement Check (git df9a393) from this checkout's history, and says SKIP where git or that commit is
// absent.
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
const ROOT = path.resolve(__dirname, '..');
const FILE = path.join(__dirname, 'progress-code.js');
const C = require(FILE);
let fails = 0, passes = 0;
function check(ok, what, info) {
  if (ok) passes++; else fails++;
  console.log((ok ? 'PASS  ' : 'FAIL  ') + what + (info ? '  (' + info + ')' : ''));
}
const src = fs.readFileSync(FILE, 'utf8');
const part = name => { const m = src.match(new RegExp('/\\*@' + name + '\\*/([\\s\\S]*?)/\\*@/' + name + '\\*/')); return m ? m[1] : null; };
const ENC = part('encode'), DEC = part('decode');
const KIT = process.env.T4T_WORD_CHECK || path.join(ROOT, '..', 'tool4that-src-dlbackup', 'curriculum', 'build_study_map.py');

// OLD: the CY1 writer as it was released (mul, check, gam, dense, runs, encode, group), frozen here for CY1 samples.
// It never changes again.
const OLD = (function () {
  var A = '0123456789ABCDEFGHJKMNPQRSTVWXYZ', has = Object.prototype.hasOwnProperty;
  function mul(x) { var r = 0, y = 30; while (y) { if (y & 1) r ^= x; y >>= 1; x <<= 1; if (x & 32) x ^= 37; } return r; }
  function check(s) { var r = 0, i; for (i = 0; i < s.length; i++) r = mul(r) ^ A.indexOf(s.charAt(i)); return A.charAt(mul(r)); }
  function trim(s) { return String(s).replace(/0+$/, ''); }
  function seg(g, s) { return typeof g === 'number' && g === Math.floor(g) && g >= 1 && g <= 63 && typeof s === 'string' && /^[012]*$/.test(s) && trim(s).length <= 4095; }
  function gam(b, v) { var s = v.toString(2), i; for (i = 1; i < s.length; i++) b.push(0); for (i = 0; i < s.length; i++) b.push(s.charAt(i) === '1' ? 1 : 0); }
  function dense(s) { var b = [], i, c; for (i = 0; i < s.length; i++) { c = s.charAt(i); b.push(c === '0' ? 0 : 1); if (c !== '0') b.push(c === '2' ? 1 : 0); } return b; }
  function runs(s) { var b = [], i = 0, j, c, p = -1; while (i < s.length) { c = +s.charAt(i); j = i; while (j < s.length && +s.charAt(j) === c) j++; if (p < 0) b.push(c >> 1, c & 1); else b.push(c > 3 - p - c ? 1 : 0); gam(b, j - i); p = c; i = j; } return b; }
  function encode(rec) {
    var b = [], gs = [], k, i, s, d, r, p = 0, o = '';
    for (k in rec) if (has.call(rec, k) && /^[1-9]\d?$/.test(k) && seg(+k, rec[k]) && trim(rec[k])) gs.push(+k);
    gs.sort(function (x, y) { return x - y; });
    if (gs.length) gam(b, gs.length + 1);
    for (i = 0; i < gs.length; i++) { s = trim(rec[gs[i]]); gam(b, gs[i] - p); p = gs[i]; gam(b, s.length); d = dense(s); r = runs(s); b.push(r.length < d.length ? 1 : 0); b = b.concat(r.length < d.length ? r : d); }
    while (b.length % 5) b.push(0);
    for (i = 0; i < b.length; i += 5) o += A.charAt(b[i] * 16 + b[i + 1] * 8 + b[i + 2] * 4 + b[i + 3] * 2 + b[i + 4]);
    return 'CY1-' + o + check('1' + o);
  }
  function group(c) { return c.slice(0, 4) + c.slice(4).replace(/(.{5})(?=.)/g, '$1 '); }
  return { mul: mul, check: check, encode: encode, group: group };
})();
const cy1Encode = OLD.encode, cy1Group = OLD.group;

// 1. One encoder source: CODE_ENC in prepare_tool.py equals the encode part, and the part runs on its own
{
  const py = process.env.PYTHON || (process.platform === 'win32' ? 'py' : 'python3');
  const r = cp.spawnSync(py, ['-I', 'prepare_tool.py', '--check-codec'], { cwd: ROOT, encoding: 'utf8', env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }) });
  check(r.status === 0, 'prepare_tool.py --check-codec: the encode part equals CODE_ENC byte for byte', ((r.stdout || '') + (r.stderr || '') + (r.error ? r.error.message : '')).trim());
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cy2-'));
  const one = path.join(dir, 'encode.js'), both = path.join(dir, 'both.js');
  fs.writeFileSync(one, ENC); fs.writeFileSync(both, ENC + DEC);
  const a = cp.spawnSync(process.execPath, ['--check', one], { encoding: 'utf8' });
  const b = cp.spawnSync(process.execPath, ['--check', both], { encoding: 'utf8' });
  check(a.status === 0, 'node --check passes on the encode part alone', a.stderr.trim());
  check(b.status === 0, 'node --check passes on the encode and decode parts together', b.stderr.trim());
  const vm = require('vm'), box = {};
  vm.runInNewContext(ENC + DEC + ';this.C=T4T_CODE;', box);
  check(typeof box.C.encode === 'function' && typeof box.C.read === 'function', 'the two parts alone define T4T_CODE with encode and read');
  vm.runInNewContext(ENC + ';this.E=T4T_CODE;', box);
  check(['A', 'mul', 'check', 'trim', 'encode', 'group', 'rec', 'held', 'max', 'how', 'heldHow', 'collect', 'place', 'ac', 'items'].every(k => k in box.E) && !('read' in box.E) && !('placeRead' in box.E),
    'the encode part alone gives A, mul, check, trim, encode, group, rec, held, max, how, heldHow, collect, place, ac, and items (and no read or placeRead)', Object.keys(box.E).join(', '));
  check(typeof box.C.place === 'function' && typeof box.C.placeRead === 'function', 'the two parts together give place and placeRead');
  check(!/\blet\b|\bconst\b|=>|`/.test(ENC + DEC), 'the codec is ES5: var only, no arrow functions or template strings');
  check(!/\beval\s*\(|new\s+Function/.test(ENC + DEC), 'the codec runs no code from strings');
  const odd = src.match(/[^\t\n\r\x20-\x7e]/);
  check(/^[\t\n\r\x20-\x7e]*$/.test(src), 'design/progress-code.js holds only ASCII, so the reader\'s character classes stay written as \\u escapes',
    odd ? 'U+' + odd[0].charCodeAt(0).toString(16).toUpperCase().padStart(4, '0') + ' at character ' + odd.index : '');
  check(Buffer.byteLength(ENC) < 7300, 'the encode part the site bar carries stays near 7,200 bytes (6,407 before Placement Check)', Buffer.byteLength(ENC) + ' bytes');
  fs.rmSync(dir, { recursive: true, force: true });
}

// helpers: one seeded generator (no randomness from the clock)
function makeRnd(seed) { let s = seed; return () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648; }
const rnd = makeRnd(20261124);
const trimD = s => String(s).replace(/0+$/, '');
const norm1 = rec => JSON.stringify(Object.keys(rec).map(Number).sort((x, y) => x - y)
  .map(g => [g, trimD(rec[g])]).filter(x => x[1]));
const same = (a, b) => norm1(a) === norm1(b);
// what the writer keeps of a mastery list: values in range for their digit, zero elsewhere, as long as the digits
// (level is the code's detail level: 2 carries time step 2 as 1, 3 carries every time step as 0, and 4 also carries
// clean repeats as 2 and the help step of an item to retry as 0)
const normHow = (d, h, level) => {
  d = trimD(d); const out = [];
  for (let i = 0; i < d.length; i++) {
    let v = (h || [])[i]; const top = d[i] === '2' ? 72 : d[i] === '1' ? 12 : 0;
    v = Number.isInteger(v) && v > 0 && v <= top ? v : 0;
    if (level > 2 && d[i] === '2' && v) v -= (v - 1) % 3; else if (level > 1 && d[i] === '2' && v && (v - 1) % 3 === 2) v -= 1;
    if (level > 3 && d[i] === '2' && v) v = v - 3 * Math.floor((v - 1) / 3 % 3) + 6;
    if (level > 3 && d[i] === '1' && v) v -= (v - 1) % 4;
    out.push(v);
  }
  return out;
};
// (the writer carries at most 8,191 slots in all: it leaves out the segment that would pass that, and every one after it)
const capped = (rec, gs) => { let u = 0; const out = []; for (const g of gs) { u += trimD(rec[g]).length; if (u > 8191) break; out.push(g); } return out; };
const norm = (rec, how, level) => JSON.stringify(capped(rec, Object.keys(rec).map(Number).sort((x, y) => x - y).filter(g => trimD(rec[g]))).map(g => [g, trimD(rec[g]), normHow(rec[g], (how || {})[g], level)]));
const got = r => JSON.stringify(Object.keys(r.records).map(Number).sort((x, y) => x - y).map(g => [g, r.records[g], r.mastery[g]]));
const states = (n, kind) => {
  let s = '';
  for (let i = 0; i < n; i++) {
    if (kind === 'one') s += '2';
    else if (kind === 'alt') s += i % 2 ? '1' : '2';
    else if (kind === 'runs') s += rnd() < 0.93 && s ? s.slice(-1) : String(Math.floor(rnd() * 3));
    else s += String(Math.floor(rnd() * 3));
  }
  return s;
};
// facts beside the digits: every touched slot ('all'), about 70% of them ('some'), or none
const facts = (d, kind) => d.split('').map(c => c === '0' || kind === 'none' || (kind === 'some' && rnd() < 0.3) ? 0 : c === '2' ? 1 + Math.floor(rnd() * 72) : 1 + Math.floor(rnd() * 12));
function randomRecords() {
  const rec = {}, k = Math.floor(rnd() * 7);
  for (let j = 0; j < k; j++) {
    const g = 1 + Math.floor(rnd() * 63), n = 1 + Math.floor(rnd() * (rnd() < 0.05 ? 4095 : 400));
    rec[g] = states(n, ['one', 'alt', 'runs', 'mix'][Math.floor(rnd() * 4)]);
  }
  return rec;
}
function randomSet() {
  const rec = randomRecords(), how = {};
  for (const g in rec) if (rnd() < 0.85) how[g] = facts(rec[g], ['all', 'some', 'none'][Math.floor(rnd() * 3)]);
  return { rec, how };
}
// a learner part-way through the course (its 12 segments as they stood before Phase 6's 62 Capstone slots; the lengths
// in section 6 add them): cy1Sample gives the digits alone, sample adds mastery facts
const SEG = { 1: 662, 2: 84, 3: 92, 4: 71, 5: 53, 6: 47, 7: 140, 8: 117, 9: 146, 10: 182, 11: 60, 12: 67 };
function cy1Sample() {
  const rec = {};
  for (const g in SEG) {
    if (rnd() < 0.4) continue;
    const n = SEG[g], t = Math.floor(rnd() * n), pr = 0.5 + rnd() * 0.5, cl = rnd() < 0.5;
    let s = '';
    for (let i = 0; i < n; i++) s += (cl ? i < t : rnd() < t / n) ? (rnd() < pr ? '2' : '1') : '0';
    rec[g] = s;
  }
  return rec;
}
function sample() {
  const rec = cy1Sample(), how = {};
  for (const g in rec) how[g] = facts(rec[g], rnd() < 0.2 ? 'some' : 'all');
  return { rec, how };
}

// 2. Encode, then read back
{
  // CY1: the released writer's codes still read, with version 1 and no mastery key
  const edge = [{}, { 1: '2' }, { 1: '1' }, { 63: '2' }, { 63: '1' }, { 1: '2'.repeat(4095) }, { 1: '1'.repeat(4095) },
    { 2: '0'.repeat(4094) + '2' }, { 5: states(4095, 'alt') }, { 1: '12', 63: '21' }, { 1: '000' }, { 7: '' },
    { 1: '2', 2: '1', 3: '2', 4: '1', 62: '2', 63: '1' }];
  let bad = 0;
  const sets = edge.concat(Array.from({ length: 2000 }, randomRecords));
  for (const rec of sets) {
    const back = C.read(cy1Group(cy1Encode(rec)));
    if (back.kind !== 'ok' || back.version !== 1 || 'mastery' in back || !same(back.records, rec)) bad++;
  }
  check(bad === 0, 'CY1: codes from the released writer read to the same records for ' + sets.length + ' record sets (empty, one slot, g 63, n 4095, one state, alternating, random), version 1, no mastery key', bad + ' differ');
  check(cy1Encode({}) === 'CY1-Y' && C.read('CY1-Y').kind === 'ok' && C.read('CY1-Y').version === 1 && norm1(C.read('CY1-Y').records) === '[]', 'CY1: the empty code CY1-Y still reads as empty');
  const g1 = cy1Group(cy1Encode({ 1: states(300, 'mix') }));
  check(/^CY1-[0-9A-Z]{5}( [0-9A-Z]{5})* ?[0-9A-Z]{0,5}$/.test(g1) && C.read(g1).kind === 'ok', 'CY1: a code in groups of five reads', g1.slice(0, 30) + '...');
  // CY2
  const edge2 = [{ rec: {}, how: {} }, { rec: { 1: '2' }, how: {} }, { rec: { 1: '2' }, how: { 1: [72] } }, { rec: { 63: '1' }, how: { 63: [12] } },
    { rec: { 1: '2'.repeat(4095) }, how: { 1: Array(4095).fill(37) } }, { rec: { 2: '0'.repeat(4094) + '2' }, how: { 2: Array(4094).fill(0).concat([1]) } },
    { rec: { 5: states(4095, 'alt') }, how: {} }, { rec: { 1: '12', 63: '21' }, how: { 1: [5, 40], 63: [72, 12] } }, { rec: { 1: '000' }, how: { 1: [3, 3, 3] } }, { rec: { 7: '' }, how: {} },
    { rec: { 1: '2', 2: '1', 3: '2', 4: '1', 62: '2', 63: '1' }, how: { 3: [1], 4: [1] } }, { rec: { 4: '221' }, how: { 4: [99, -1, 13] } }, { rec: { 4: '221' }, how: { 4: ['7', 2.5, null] } }];
  let bad2 = 0, nondet = 0, n = 0;
  for (const set of edge2.concat(Array.from({ length: 1500 }, randomSet))) {
    const code = C.encode(set.rec, set.how), back = C.read(C.group(code));
    n++;
    if (back.kind !== 'ok' || back.version !== 2 || got(back) !== norm(set.rec, set.how, back.detail)) { bad2++; if (bad2 < 4) console.log('   differs: ' + code.slice(0, 60) + ' ' + back.kind); }
    if (C.encode(JSON.parse(JSON.stringify(set.rec)), JSON.parse(JSON.stringify(set.how))) !== code) nondet++;
  }
  check(bad2 === 0, 'CY2: encode then read gives the same records and mastery for ' + n + ' sets (empty, one slot, g 63, n 4095, values out of range dropped, random), each at the detail level it was written with', bad2 + ' differ');
  check(nondet === 0, 'CY2: the same data always gives the same code', nondet + ' differ');
  check(C.encode({}) === 'CY2-SZ' && C.read('CY2-SZ').kind === 'ok' && C.read('CY2-SZ').version === 2 && got(C.read('CY2-SZ')) === '[]', 'CY2: the empty code is CY2-SZ and reads as empty');
  const g = C.group(C.encode({ 1: states(300, 'mix') }, {}));
  check(/^CY2-[0-9A-Z]{10}( [0-9A-Z]{10})* ?[0-9A-Z]{0,10}$/.test(g) && !/ $/.test(g), 'CY2: group() shows the code in groups of ten after CY2-', g.slice(0, 40) + '...');
  check(C.read(C.encode({ 1: '2' }, { 1: [72] })).mastery[1][0] === 72 && C.read(C.encode({ 1: '2' })).mastery[1][0] === 0, 'CY2: a slot without facts reads as 0, not measured');
  // the worked examples of the format's description
  const ex = [[{}, {}, undefined, 'CY2-SZ'], [{ 1: '2' }, {}, undefined, 'CY2-A5FSA1'], [{ 1: '2' }, { 1: [37] }, undefined, 'CY2-A7FY2DR'],
    [{ 12: '2212' }, { 12: [37, 27, 12, 38] }, undefined, 'CY2-A1NRR9WDPF JFMR3H'], [{ 1: '2' }, { 1: [37] }, { 2: [1, 0, 1, 1, 0, 1] }, 'CY2-E7FY37PGNC']];
  const exGot = ex.map(([r, h, x]) => C.group(C.encode(r, h, x)));
  check(exGot.every((c, i) => c === ex[i][3]), 'CY2: the worked examples give their codes', exGot.join(', '));
  const e4 = C.read('CY2-A1NRR9WDPF JFMR3H');
  check(e4.kind === 'ok' && e4.records[12] === '2212' && e4.mastery[12].join() === '37,27,12,38' && e4.detail === 1 && !e4.coarse, 'CY2: the four-slot example reads back its digits and values');
}

// 3. Typo detection on 20 sample codes, CY1 and CY2
const ok = x => C.read(x).kind === 'ok';
function typos(name, make, doubles) {
  let sub = 0, subOk = 0, sw = 0, swOk = 0, cut = 0, cutOk = 0, ins = 0, insOk = 0, del = 0, delOk = 0, two = 0, twoOk = 0, chars = 0;
  for (let k = 0; k < 20; k++) {
    const code = make();
    chars += code.length;
    for (let i = 0; i < code.length; i++) {
      for (let j = 0; j < 32; j++) {
        const c = C.A[j];
        if (c !== code[i]) { sub++; if (ok(code.slice(0, i) + c + code.slice(i + 1))) subOk++; }
        if (i >= 4 && j % 8 === k % 8) { ins++; if (ok(code.slice(0, i) + c + code.slice(i))) insOk++; }
      }
      if (i + 1 < code.length && code[i] !== code[i + 1]) { sw++; if (ok(code.slice(0, i) + code[i + 1] + code[i] + code.slice(i + 2))) swOk++; }
      cut++; if (ok(code.slice(0, i))) cutOk++;
      if (i >= 4) { del++; if (ok(code.slice(0, i) + code.slice(i + 1))) delOk++; }
    }
    for (let r = 0; r < doubles; r++) {
      const a = 4 + Math.floor(rnd() * (code.length - 4)), b = 4 + Math.floor(rnd() * (code.length - 4));
      if (a === b) continue;
      const x = code.split('');
      x[a] = C.A[(C.A.indexOf(x[a]) + 1 + Math.floor(rnd() * 31)) % 32];
      x[b] = C.A[(C.A.indexOf(x[b]) + 1 + Math.floor(rnd() * 31)) % 32];
      two++; if (ok(x.join(''))) twoOk++;
    }
  }
  check(subOk === 0, name + ': every single-character change of 20 sample codes is refused', sub + ' tried, ' + subOk + ' read; ' + chars + ' characters in all');
  check(swOk === 0, name + ': every swap of two different neighboring characters is refused', sw + ' tried, ' + swOk + ' read');
  check(cutOk === 0, name + ': every truncation is refused', cut + ' tried, ' + cutOk + ' read');
  // the same in the grouped form people copy, where the reader also tries shorter runs that end at a group space
  let gsub = 0, gsubOk = 0, gsw = 0, gswOk = 0, gcut = 0, gcutOk = 0;
  for (let k = 0; k < 6; k++) {
    const grp = (name === 'CY1' ? cy1Group : C.group)(make());
    for (let i = 0; i < grp.length; i++) {
      if (grp[i] === ' ' || grp[i] === '-') continue;
      for (let j = 0; j < 32; j++) { const c = C.A[j]; if (c !== grp[i] && !(i < 3)) { gsub++; if (ok(grp.slice(0, i) + c + grp.slice(i + 1))) gsubOk++; } }
      if (i >= 4 && i + 1 < grp.length && grp[i + 1] !== ' ' && grp[i] !== grp[i + 1]) { gsw++; if (ok(grp.slice(0, i) + grp[i + 1] + grp[i] + grp.slice(i + 2))) gswOk++; }
      if (i >= 5) { gcut++; if (ok(grp.slice(0, i))) gcutOk++; }
    }
  }
  check(gsubOk === 0 && gswOk === 0 && gcutOk === 0, name + ': in the grouped form too, every single-character change, neighbor swap, and truncation of 6 sample codes is refused',
    gsub + ' changes, ' + gsw + ' swaps, ' + gcut + ' truncations tried; ' + (gsubOk + gswOk + gcutOk) + ' read');
  const pct = (a, b) => (100 * a / b).toFixed(3) + '%';
  console.log('INFO  ' + name + ' single insertions read as valid: ' + insOk + ' of ' + ins + ' (' + pct(insOk, ins) + '); single deletions: ' + delOk + ' of ' + del +
    ' (' + pct(delOk, del) + '); two random changes: ' + twoOk + ' of ' + two + ' (' + pct(twoOk, two) + ')');
  return { ins, insOk, del, delOk };
}
{
  typos('CY1', () => cy1Encode(cy1Sample()), 500);
  const t2 = typos('CY2', () => { const s = sample(); return C.encode(s.rec, s.how); }, 2000);
  check(t2.insOk === 0 && t2.delOk === 0, 'CY2: every single insertion and deletion tried is refused (the section lengths pin the character count)', t2.ins + ' insertions, ' + t2.del + ' deletions');
  // two changes pass both check characters only when 31 characters apart (or a multiple) with one error value
  let far = 0, farOk = 0; const s0 = sample(), c0 = C.encode(s0.rec, s0.how);
  for (let a = 4; a + 31 < c0.length - 2; a += 7) for (let e = 1; e < 32; e++) {
    const x = c0.split(''); x[a] = C.A[C.A.indexOf(x[a]) ^ e]; x[a + 31] = C.A[C.A.indexOf(x[a + 31]) ^ e];
    far++; if (ok(x.join(''))) farOk++;
  }
  console.log('INFO  CY2 two changes 31 characters apart with the same error value (the one pattern both check characters pass): ' + farOk + ' of ' + far + ' read');
}

// 4. Lenient reading, and the other kinds of text
{
  // CY1
  const rec = { 1: states(120, 'mix'), 9: states(40, 'runs') }, code = cy1Encode(rec), g = cy1Group(code);
  const reads = x => { const r = C.read(x); return r.kind === 'ok' && r.version === 1 && same(r.records, rec); };
  check(reads(code.toLowerCase()), 'CY1: lower case reads');
  check(reads(g) && reads('  ' + g.replace(/ /g, '\n') + '\n'), 'CY1: group spaces, other spaces, and line breaks read');
  check(reads(code.slice(0, 4) + code.slice(4).replace(/(.{3})/g, '$1-')), 'CY1: hyphens inside the payload read');
  check(reads(code.replace(/^CY1-/, 'CYl-')), 'CY1: an l typed for the 1 in CY1 reads');
  const samples = Array.from({ length: 400 }, randomRecords).map(r => cy1Encode(r));
  const withO = samples.find(c => /0/.test(c.slice(4))), withOne = samples.find(c => /1/.test(c.slice(4)));
  check(C.read(withO.slice(0, 4) + withO.slice(4).replace(/0/g, 'O')).kind === 'ok', 'CY1: O typed for 0 reads');
  check(C.read(withOne.slice(0, 4) + withOne.slice(4).replace(/1/g, 'I')).kind === 'ok' && C.read(withOne.slice(0, 4) + withOne.slice(4).replace(/1/g, 'L')).kind === 'ok', 'CY1: I and L typed for 1 read');
  check(reads('"' + g + '"') && reads('\u201c' + g + '\u201d') && reads('Code: ' + g + '.') && reads('My progress code is ' + g), 'CY1: a code inside quotes, after "Code:", or inside a sentence reads');
  check(reads(code.replace('CY1-', 'CY1\u2013')), 'CY1: a dash a word processor typed after CY1 reads');
  const u = code.slice(0, 6) + 'U' + code.slice(7);
  check(C.read(u).kind === 'damaged', 'CY1: U inside the code is damaged');
  check(C.read(code.slice(0, 6) + '*' + code.slice(7)).kind === 'damaged', 'CY1: another character inside the code ends it early, so the rest reads as damaged');
  check(C.read('CY3-ABCDE').kind === 'newer' && C.read('cy12-x').kind === 'newer', 'CY3- and later read as newer');
  check(C.read('CY2-ABCDE').kind === 'damaged', 'CY2-ABCDE reads as damaged');
  check(C.read('CY0-ABCDE').kind === 'damaged', 'CY0- reads as damaged');
  const body1 = cy1Encode({ 3: '2212' }).slice(4), body2 = C.encode({ 3: '2212' }, { 3: [37, 27, 12, 38] }).slice(4);
  check(C.read('CY1-' + body1).kind === 'ok' && C.read('CY2-' + body1).kind === 'damaged', 'a CY1 body under CY2- reads as damaged (the version digit seeds the checks)');
  check(C.read('CY2-' + body2).kind === 'ok' && C.read('CY1-' + body2).kind === 'damaged', 'a CY2 body under CY1- reads as damaged');
  check(C.read('DL1-f1q.f2m-1x9k2a').kind === 'dl' && C.read('Code: DL1-f1q-abc').kind === 'dl', 'a Defense Ladder code reads as one');
  check(C.read('DL1-a.se9cy1-1x9k2a').kind === 'dl' && C.read('DL1-a.se9cy2-1x9k2a').kind === 'dl', 'a Defense Ladder code whose ids hold "cy1-" or "cy2-" still reads as a Defense Ladder code');
  check(C.read('hello there').kind === 'other' && C.read('').kind === 'other' && C.read(null).kind === 'other', 'other text reads as other');
  check(C.read('CY1-').kind === 'damaged' && C.read('CY1-  ').kind === 'damaged', 'CY1- alone is damaged');
  check(C.read(g + ' '.repeat(20001 - g.length)).kind === 'long' && C.read(g + ' '.repeat(19990 - g.length)).kind === 'ok', 'a paste over 20,000 characters is refused, one under it reads');
}
{
  // CY2
  const s = { rec: { 1: states(120, 'mix'), 9: states(40, 'runs') } }; s.how = { 1: facts(s.rec[1], 'all'), 9: facts(s.rec[9], 'some') };
  const code = C.encode(s.rec, s.how), g = C.group(code), want = norm(s.rec, s.how);
  const reads = x => { const r = C.read(x); return r.kind === 'ok' && r.version === 2 && got(r) === want; };
  check(reads(code.toLowerCase()), 'CY2: lower case reads');
  check(reads(g) && reads('  ' + g.replace(/ /g, '\n') + '\n'), 'CY2: group spaces, other spaces, and line breaks read');
  check(reads(code.slice(0, 4) + code.slice(4).replace(/(.{3})/g, '$1-')), 'CY2: hyphens inside the body read');
  check(reads(code.slice(0, 4) + code.slice(4).replace(/(.{5})(?=.)/g, '$1 ')), 'CY2: a code someone regrouped in fives reads');
  check(reads(code.replace(/^CY2-/, 'CY 2-')), 'CY2: a space typed inside the prefix reads');
  check(reads('"' + g + '"') && reads('\u201c' + g + '\u201d') && reads('Code: ' + g + '.') && reads('My progress code is ' + g) && reads(code.replace('CY2-', 'CY2\u2013')),
    'CY2: a code inside quotes, after "Code:", inside a sentence, or with a typed dash reads');
  check(reads(code.slice(0, 4) + code.slice(4).replace(/0/g, 'O').replace(/1/g, 'l')) && reads(code.slice(0, 4) + code.slice(4).replace(/1/g, 'I')), 'CY2: O typed for 0, and l or I typed for 1, read');
  check(C.read(code.slice(0, 6) + 'U' + code.slice(7)).kind === 'damaged' && C.read(code.slice(0, 6) + '*' + code.slice(7)).kind === 'damaged', 'CY2: U or another character inside the code reads as damaged');
  check(C.read('CY2-').kind === 'damaged' && C.read('CY2-A').kind === 'damaged' && C.read('CY2-  ').kind === 'damaged', 'CY2- alone, or with one character, is damaged');
  check(C.read(g + ' '.repeat(20001 - g.length)).kind === 'long' && reads(g + ' '.repeat(19990 - g.length)), 'CY2: a paste over 20,000 characters is refused, one under it reads');
}

// 4b. The code inside a longer paste: words after it, invisible characters from chat apps, and quoted email lines
const mulW = (x, y) => { let r = 0; y = y || 30; while (y) { if (y & 1) r ^= x; y >>= 1; x <<= 1; if (x & 32) x ^= 37; } return r; };
function pasted(name, enc, grp, rec, how) {
  const code = enc(rec, how), g = grp(code), first = C.read(code);
  const want = name === 'CY1' ? norm1(rec) : got(first);
  const view = r => name === 'CY1' ? norm1(r.records) : got(r);
  const reads = x => { const r = C.read(x); return r.kind === 'ok' && view(r) === want; };
  const other = enc({ 2: '2' }, { 2: [37] });
  const pastes = [
    ['a sign-off on the next line', g + '\nMahalo, Kai'],
    ['words after it on the same line', g + ' from Kai'],
    ['a word made of code letters after it', g + ' OK'],
    ['a sentence around it that ends in a full stop', 'Here is my code: ' + g + '. Thanks!'],
    ['a label in brackets after it', g + ' (Freshman)'],
    ['Windows line breaks for the group spaces', g.replace(/ /g, '\r\n')],
    ['no-break spaces for the group spaces', g.replace(/ /g, '\u00a0')],
    ['ideographic spaces for the group spaces', g.replace(/ /g, '\u3000')],
    ['zero-width spaces (U+200B) for the group spaces', g.replace(/ /g, '\u200b')],
    ['soft hyphens (U+00AD) for the group spaces', g.replace(/ /g, '\u00ad')],
    ['zero-width joiners and non-joiners (U+200C, U+200D) inside it', g.replace(/ /g, '\u200c').replace(/(.{9})/, '$1\u200d')],
    ['word joiners (U+2060) and a byte order mark (U+FEFF) inside it', '\ufeff' + g.replace(/ /g, '\u2060')],
    ['a list bullet before it', '- ' + g],
    ['a name and a colon before it', 'Kai: ' + g],
    ['a name and a comma before it', 'Leilani, ' + g],
    ['quoted email lines ("> ")', '> ' + g.replace(/ /g, '\n> ')],
    ['twice-quoted email lines (">> " and "> > ")', '>> ' + g.replace(/ /g, '\n> > ')],
    ['a second code after it (the first one reads)', g + '\n' + grp(other)],
    ['lower case without spaces, then a word', code.toLowerCase() + ' thanks'],
  ];
  for (const [what, text] of pastes) check(reads(text), name + ': reads with ' + what);
  const typo = code.slice(0, 9) + C.A[(C.A.indexOf(code[9]) + 7) % 32] + code.slice(10);
  check(C.read(grp(typo) + ' from Kai').kind === 'damaged' && C.read(grp(typo) + '\nMahalo').kind === 'damaged', name + ': a code with a typo, followed by words, still reads as damaged');
  check(C.read(grp(code).slice(0, -3) + ' thanks').kind === 'damaged', name + ': a code cut short, followed by a word, still reads as damaged');
  // a shorter run never stops between two groups of the code, so a typo can't make the start of a code read alone
  const G = name === 'CY1' ? 5 : 10;
  let full = null;
  for (let k = 0; k < 600 && !full; k++) {
    const x = randomSet(), c = enc(x.rec, x.how);
    if (c.length > 30 && (c.length - 4) % G === 0) full = c;
  }
  const fg = grp(full), fr = C.read(full), fwant = name === 'CY1' ? norm1(fr.records) : got(fr);
  const readsFull = x => { const r = C.read(x); return r.kind === 'ok' && view(r) === fwant; };
  check(readsFull(fg + ' OK') && readsFull(fg + ' thx') && readsFull(fg + ' thanks') && readsFull(fg + '\nMahalo'),
    name + ': a code whose last group has ' + G + ' characters reads with OK, a lower-case word, or a longer word after it');
  check(readsFull(fg + '\nKate') && readsFull(fg + ' Ty') && readsFull(fg + '\n- Sam') && readsFull(fg + '\nMana'),
    name + ': it reads with a name in both letter cases after it (Kate, Ty, Sam, Mana), which never counts as a group');
  check(C.read(fg + ' THX').kind === 'damaged' && C.read(fg + ' 42').kind === 'damaged',
    name + ': it reads as damaged with a short upper-case word of code characters or a number after it, which looks like one more group (copy the code alone)');
  const c2 = C.encode({ 2: '2' }, { 2: [37] }), c1 = cy1Encode({ 2: '2' });
  check(readsFull(fg + '\n' + C.group(c2)) && readsFull(fg + ' ' + C.group(c2)) && readsFull(fg + '\n' + cy1Group(c1)) && readsFull(fg + ' ' + c1) && readsFull(fg + ' CY1-Y') && readsFull(fg + ' CY2-SZ'),
    name + ': a code whose last group is full reads with another code after it (CY2 or CY1), on the next line or the same line');
  // a typo typed in lower case makes its group mixed-case; the stop rule still never lets a shorter code read
  let lsub = 0, lsubOk = 0;
  for (let k = 0; k < 4; k++) {
    const x = sample(), lg = grp(enc(x.rec, x.how));
    for (let i = 4; i < lg.length; i++) {
      if (lg[i] === ' ') continue;
      for (const c of C.A) if (c !== lg[i] && /[A-Z]/.test(c)) { lsub++; if (C.read(lg.slice(0, i) + c.toLowerCase() + lg.slice(i + 1) + ' Ty').kind === 'ok') lsubOk++; }
    }
  }
  check(lsubOk === 0, name + ': a typo typed in lower case inside a grouped code, then a name, is refused', lsub + ' tried, ' + lsubOk + ' read');
  // the retry costs one pass over the paste: 20,000 characters of short words after the prefix read in well under a second
  const pre = name + '-', v = name === 'CY1' ? 1 : 2;
  const t0 = Date.now(), junk = C.read(pre + 'A '.repeat(9990)), ms0 = Date.now() - t0;
  check(junk.kind === 'damaged' && ms0 < 1000, name + ': a 20,000-character paste of short words after ' + pre + ' reads as damaged, quickly', ms0 + ' ms');
  // the worst case: words picked so that every word end passes the check characters (one character a word for CY1,
  // two for CY2, the two checks of all that comes before)
  let crafted = pre, p = v, q = v;
  while (crafted.length < 19990) {
    if (v === 1) { const c = C.A[mulW(p)]; crafted += c + ' '; p = mulW(p) ^ C.A.indexOf(c); continue; }
    const a = C.A[mulW(p)], b = C.A[mulW(q, 29)], pa = mulW(p) ^ C.A.indexOf(a), qa = mulW(q, 29) ^ C.A.indexOf(a);
    crafted += a + b + ' '; p = mulW(pa) ^ C.A.indexOf(b); q = mulW(qa, 29) ^ C.A.indexOf(b);
  }
  const t1 = Date.now(), cr = C.read(crafted), ms1 = Date.now() - t1;
  check(cr.kind !== 'long' && ms1 < 1000, name + ': a crafted 20,000-character paste where every word end passes the check reads in well under a second', crafted.length + ' characters, ' + ms1 + ' ms, ' + cr.kind);
  return { fg, full };
}
{
  check(C.read('CY1-Y\nthanks').kind === 'ok' && norm1(C.read('CY1-Y\nthanks').records) === '[]' && C.read('CY2-SZ\nthanks').kind === 'ok' && got(C.read('CY2-SZ\nthanks')) === '[]',
    'the empty codes CY1-Y and CY2-SZ read with a word on the next line');
  check(C.read('cy1-y').kind === 'ok' && C.read('cy2-sz').kind === 'ok', 'the empty codes typed in lower case read');
  const rec = { 1: '2212201', 7: '2'.repeat(30) + '1', 12: '0012' };
  pasted('CY1', r => cy1Encode(r), cy1Group, rec);
  const { fg } = pasted('CY2', (r, h) => C.encode(r, h), C.group, rec, { 1: [37, 1, 12, 72, 40, 0, 5], 7: facts(rec[7], 'all'), 12: [0, 0, 3, 38] });
  // a full code with crafted words after it, each passing both checks of everything before it: each run tried costs
  // no decoding unless its length fits the framing
  const body = fg.replace(/ /g, '').slice(4) + 'THANKS';
  let p = 2, q = 2;
  for (const ch of body) { p = mulW(p) ^ C.A.indexOf(ch); q = mulW(q, 29) ^ C.A.indexOf(ch); }
  let tail = ' thanks';
  while (fg.length + tail.length < 19990) {
    const a = C.A[mulW(p)], b = C.A[mulW(q, 29)], pa = mulW(p) ^ C.A.indexOf(a), qa = mulW(q, 29) ^ C.A.indexOf(a);
    tail += ' ' + a.toLowerCase() + b.toLowerCase(); p = mulW(pa) ^ C.A.indexOf(b); q = mulW(qa, 29) ^ C.A.indexOf(b);
  }
  const t2 = Date.now(), r2 = C.read(fg + tail), ms2 = Date.now() - t2;
  check(r2.kind === 'ok' && got(r2) === got(C.read(fg)) && ms2 < 1000, 'CY2: a full code followed by crafted words that each pass both checks reads as itself, in well under a second', ms2 + ' ms, ' + r2.kind);
}

// 4c. collect(): records, held entries, a g claimed twice, and the mastery beside them
{
  const store = o => ({ length: Object.keys(o).length, key: i => Object.keys(o)[i], getItem: k => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : null) });
  const r = (k, gg, s) => JSON.stringify({ v: 1, g: gg, k, s });
  const held = JSON.stringify({ v: 1, held: { 12: '22', 40: '0201', 3: '1' } });
  const a = C.collect(store({ 't4t.done.net-drills.trouble-tickets': r('net-drills.trouble-tickets', 12, '12'), 't4t.done.lockdown-drills.windows-server': r('lockdown-drills.windows-server', 3, '02'), 't4t.done.held': held }));
  check(!a.clash && same(a.rec, { 3: '12', 12: '22', 40: '0201' }), 'held entries merge into their records by maximum (control)', JSON.stringify(a.rec));
  const b = C.collect(store({ 't4t.done.net-drills.trouble-tickets': r('net-drills.trouble-tickets', 12, '12'), 't4t.done.net-drills.config-audit': r('net-drills.config-audit', 12, '2222'),
    't4t.done.lockdown-drills.windows-server': r('lockdown-drills.windows-server', 3, '02'), 't4t.done.held': held }));
  check(b.clash && same(b.rec, { 3: '12', 40: '0201' }), 'two keys that claim one g leave it out, and a held entry for that g stays out too', JSON.stringify(b.rec));
  const mm = (k, g, m, p) => JSON.stringify({ v: 1, g, k, m, p: p || {} });
  const tt = 'net-drills.trouble-tickets', ws = 'lockdown-drills.windows-server', ca = 'net-drills.config-audit';
  // entry: [verdicts, first right at, hints, reveal, clean repeats, time step, seconds, total seconds, carried]
  const c = C.collect(store({
    ['t4t.done.' + tt]: r(tt, 12, '2212'), ['t4t.mastery.' + tt]: mm(tt, 12, { 0: [1, 1, 0, 0, 0, 0, 12, 12, 0], 1: [4, 3, 2, 0, 5, 2, 200, 900, 0], 2: [2, 0, 1, 1, 0, 0, 0, 40, 0], 3: [1, 1, 0, 0, 0, 1, 50, 50, 0] }),
    ['t4t.done.' + ws]: r(ws, 3, '02'), 't4t.done.held': JSON.stringify({ v: 1, held: { 40: '0201', 3: '1' } }), 't4t.mastery.held': JSON.stringify({ v: 1, held: { 40: [0, 40, 0, 5] } }) }));
  check(!c.clash && JSON.stringify(c.rec) === JSON.stringify({ 3: '12', 12: '2212', 40: '0201' }), 'collect: done records and held digits as in CY1', JSON.stringify(c.rec));
  check(JSON.stringify(c.how[12]) === JSON.stringify([37, 1 + 2 + 6 + 18, 1 + 3 + 4, 38]), 'collect: mastery entries pack to their steps (first time 36, a reveal as help step 3, tries capped at 3, repeats capped at 2)', JSON.stringify(c.how[12]));
  check(c.how[3] === undefined && JSON.stringify(c.how[40]) === '[0,40,0,5]', 'collect: a tool without a mastery record has none; held mastery rides with held digits', JSON.stringify(c.how));
  const d = C.collect(store({ ['t4t.done.' + tt]: r(tt, 12, '21'), ['t4t.mastery.' + tt]: mm(tt, 12, { 0: [1, 0, 0, 0, 0, 0, 0, 5, 0], 1: [2, 2, 0, 0, 0, 0, 9, 30, 0], 5: [1, 1, 0, 0, 0, 0, 3, 3, 0] }) }));
  check(JSON.stringify(d.how[12]) === '[0,0]', 'collect: an entry that disagrees with its digit (right without a first right, to retry with one) reads as not measured', JSON.stringify(d.how[12]));
  const e = C.collect(store({ ['t4t.done.' + tt]: r(tt, 12, '2'), ['t4t.mastery.' + tt]: mm('other', 12, { 0: [1, 1, 0, 0, 0, 0, 1, 1, 0] }) }));
  check(JSON.stringify(e.how[12]) === '[]', 'collect: a mastery record for another k is left out');
  const f = C.collect(store({ ['t4t.done.' + tt]: r(tt, 12, '22'), ['t4t.mastery.' + tt]: mm(tt, 12, { 0: [1, 1, 0, 0, 0, 0, 1, 1, 0], 1: [1, 1, 0], 2: 'x' }),
    ['t4t.done.' + ca]: r(ca, 12, '2'), ['t4t.mastery.' + ca]: mm(ca, 12, { 0: [1, 1, 0, 0, 0, 0, 1, 1, 0] }), ['t4t.mastery.' + ws]: '{not json' }));
  check(f.clash && f.how[12] === undefined && f.rec[12] === undefined, 'collect: a g that two keys claim carries no mastery either', JSON.stringify(f.how));
  const h = C.collect(store({ ['t4t.done.' + tt]: r(tt, 12, '22'), ['t4t.mastery.' + tt]: mm(tt, 12, { 0: [1, 1, 0, 0, 0, 0, 1, 1, 0], 1: [1, 1, 0] }), ['t4t.done.' + ws]: r(ws, 3, '2'), ['t4t.mastery.' + ws]: '{not json' }));
  check(JSON.stringify(h.how[12]) === '[37,0]' && JSON.stringify(h.how[3]) === '[]', 'collect: an entry shorter than its fields reads as not measured, and an unreadable record as none', JSON.stringify(h.how));
  const code = C.group(C.encode(c.rec, c.how)), back = C.read(code);
  check(back.kind === 'ok' && back.mastery[12].join() === '37,27,8,38' && back.mastery[40].join() === '0,40,0,5' && back.mastery[3].join() === '0,0', 'collect, encode, read: the code carries what the store holds', code);
  // Placement Check's results ride beside the records: place and placeN, from t4t.place.<system> alone
  const pr = (k, b, r, a, more) => JSON.stringify(Object.assign({ v: 1, k, b, r, a, n: 1, q: 0 }, more || {}));
  check(c.place === null && c.placeN === 0, 'collect: a store without placement results gives place null and placeN 0', JSON.stringify([c.place, c.placeN]));
  const pstore = { ['t4t.done.' + tt]: r(tt, 12, '2212'), 't4t.place.windows': pr('windows', 1, 2, [14, 25], { d: { pool: 'x', used: 900, items: [['f14q.4', 2]] } }), 't4t.place.cisco': pr('cisco', 2, 4, []),
    't4t.place.unix': pr('windows', 0, 0, []), 't4t.place.run': JSON.stringify({ v: 1, k: 'unix' }) };
  const p = C.collect(store(pstore));
  check(p.placeN === 2 && JSON.stringify(p.place) === JSON.stringify(C.place(store(pstore))) && same(p.rec, { 12: '2212' }), 'collect: place equals C.place for the same store and placeN counts the valid records (a unix key holding a windows record and the attempt in progress count for nothing)', p.placeN + ' ' + (p.place || []).join(''));
  check(JSON.stringify(C.place({ getItem: k => (Object.prototype.hasOwnProperty.call(pstore, k) ? pstore[k] : null) })) === JSON.stringify(p.place), 'place reads getItem alone');
  const pcode = C.encode(p.rec, p.how, p.place ? { 2: p.place } : undefined), pback = C.read(pcode);
  check(pback.kind === 'ok' && pback.skipped.length === 0 && JSON.stringify(C.placeRead(pback.sections[2])) === JSON.stringify({ windows: { b: 1, r: 2, a: [14, 25] }, unix: null, cisco: { b: 2, r: 4, a: [] } }) && pback.records[12] === '2212',
    'collect, encode, read: the code carries the placement results, read back by placeRead, with skipped empty', C.group(pcode));
}

// 5. Structure: valid check characters over a broken bit layout still read as damaged
const gam = v => { const s = v.toString(2); return Array(s.length - 1).fill(0).concat(s.split('').map(Number)); };
{
  // CY1. k: the segment count written first (Elias-gamma of k + 1); bits: everything after it
  const fromBits = (bits, k) => {
    const b = gam((k === undefined ? 1 : k) + 1).concat(bits); while (b.length % 5) b.push(0);
    let o = ''; for (let i = 0; i < b.length; i += 5) o += C.A[b[i] * 16 + b[i + 1] * 8 + b[i + 2] * 4 + b[i + 3] * 2 + b[i + 4]];
    return 'CY1-' + o + C.check('1' + o);
  };
  const dense = s => [].concat(...s.split('').map(c => c === '0' ? [0] : [1, c === '2' ? 1 : 0]));
  const seg = (dg, s) => gam(dg).concat(gam(s.length), [0], dense(s));
  const good = seg(3, '2120012'), head = gam(2).length;
  check(C.read(fromBits(good)).kind === 'ok' && C.read(fromBits(good.concat(seg(2, '12')), 2)).kind === 'ok', 'CY1: hand-built valid layouts read (control)');
  const padded = good.concat(Array(5 - (head + good.length) % 5 + 5).fill(0));
  check(C.read(fromBits(padded)).kind === 'damaged', 'CY1: padding of 5 or more bits is damaged');
  const onePad = good.slice(); while ((head + onePad.length) % 5 !== 4) onePad.push(0); onePad.push(1);
  check((head + onePad.length) % 5 === 0 && C.read(fromBits(onePad)).kind === 'damaged', 'CY1: padding with a 1 in it is damaged');
  check(C.read(fromBits(good, 2)).kind === 'damaged' && C.read(fromBits(good.concat(seg(2, '12')), 1)).kind === 'damaged', 'CY1: a segment count that differs from the segments is damaged');
  check(C.read(fromBits(good, 0)).kind === 'damaged' && C.read(fromBits([], 0)).kind === 'damaged', 'CY1: a segment count of 0 with a payload is damaged (the empty code has no payload)');
  check(C.read(fromBits(gam(2).concat(gam(5), [1, 1, 0], gam(9)))).kind === 'damaged', 'CY1: a run past n is damaged');
  check(C.read(fromBits(gam(2).concat(gam(5), [1, 1, 1], gam(5)))).kind === 'damaged', 'CY1: a first run of state 3 is damaged');
  check(C.read(fromBits(seg(64, '2'))).kind === 'damaged' && C.read(fromBits(seg(40, '2').concat(seg(24, '2')))).kind === 'damaged', 'CY1: g over 63 is damaged');
  check(C.read(fromBits(Array(12).fill(0).concat([1], Array(12).fill(0), seg(1, '2')))).kind === 'damaged', 'CY1: a g of 0 (no 1 bit within 12 bits) is damaged');
  check(C.read(fromBits(gam(1).concat(gam(4096), [0], dense('2'.repeat(4096))))).kind === 'damaged', 'CY1: n over 4095 is damaged');
  check(C.read(fromBits(seg(1, '2120')).slice(0)).kind === 'damaged', 'CY1: a segment ending in an untouched slot is damaged');
  check(C.read(fromBits(seg(1, '000'))).kind === 'damaged', 'CY1: an all-zero segment is damaged');
  check(C.read(fromBits(gam(1).concat(gam(20), [0], [1, 1, 1, 1]))).kind === 'damaged', 'CY1: bits that run out mid-segment are damaged');
  const big = cy1Encode({ 4: '2'.repeat(400) });
  check(C.read(big, { 4: 143 }).kind === 'damaged' && C.read(big, { 4: 144 }).kind === 'ok' && C.read(big).kind === 'ok', 'CY1: on a page that knows the segment, n over its slots plus 256 is damaged');
}
{
  // CY2: sections framed by hand, with both check characters valid
  const fromBits = b => { b = b.slice(); while (b.length % 5) b.push(0); let o = ''; for (let i = 0; i < b.length; i += 5) o += C.A[b[i] * 16 + b[i + 1] * 8 + b[i + 2] * 4 + b[i + 3] * 2 + b[i + 4]]; return 'CY2-' + o + C.check('2' + o) + C.check('2' + o, 29); };
  const sect = (rec, how, d) => { const io = C.ac(), segs = Object.keys(rec).map(Number).sort((a, b) => a - b).map(g => [g, rec[g], (how || {})[g] || []]); C.items(io, segs, d || 1); return io.end(); };
  const frame = secs => { let b = gam(secs.length + 1), p = 0; for (const [tag, bits] of secs) { b = b.concat(gam(tag - p), gam(bits.length + 1), bits); p = tag; } return b; };
  const it = sect({ 3: '2120012' }, { 3: [72, 5, 1, 0, 0, 3, 40] });
  check(C.read(fromBits(frame([[1, it]]))).kind === 'ok', 'CY2: a hand-built layout reads (control)');
  check(C.read(fromBits(frame([[1, it]]).concat([0, 0, 0, 0, 0, 0, 0, 0, 0, 0]))).kind === 'damaged', 'CY2: padding of 5 or more bits is damaged');
  const one = frame([[1, it]]); while (one.length % 5 !== 4) one.push(0); one.push(1);
  check(C.read(fromBits(one)).kind === 'damaged', 'CY2: padding with a 1 in it is damaged');
  check(C.read(fromBits(gam(3).concat(frame([[1, it]]).slice(gam(2).length)))).kind === 'damaged', 'CY2: a section count above the sections present is damaged');
  check(C.read(fromBits(gam(1).concat(frame([[1, it]]).slice(gam(2).length)))).kind === 'damaged', 'CY2: a section count of 0 with a body is damaged');
  check(C.read(fromBits(gam(2).concat(gam(1), gam(it.length + 40), it))).kind === 'damaged', 'CY2: a section length that runs past the body is damaged');
  check(C.read(fromBits(gam(2).concat(gam(64), gam(3), [1, 1]))).kind === 'damaged', 'CY2: a tag above 63 is damaged');
  check(C.read(fromBits(frame([[1, it.concat([0])]]))).kind === 'damaged' && C.read(fromBits(frame([[1, it.slice(0, -1)]]))).kind === 'damaged', 'CY2: an items section one bit longer or shorter than the writer makes is damaged');
  const flip = it.slice(); flip[flip.length - 1] ^= 1;
  check(C.read(fromBits(frame([[1, flip]]))).kind !== 'ok' || got(C.read(fromBits(frame([[1, flip]])))) !== got(C.read(fromBits(frame([[1, it]])))), 'CY2: a changed last bit never reads as the same data');
  const r2 = C.read(fromBits(frame([[1, it], [3, [1, 0, 1, 1, 0, 1]]])));
  check(r2.kind === 'ok' && JSON.stringify(r2.sections[3]) === '[1,0,1,1,0,1]' && r2.skipped.join() === '3' && r2.records[3] === '2120012', 'CY2: a section with a tag this reader does not know (3) is skipped and handed back, and the items still read');
  const r2p = C.read(fromBits(frame([[1, it], [2, [1, 0, 1, 1, 0, 1]], [3, [1]]])));
  check(r2p.kind === 'ok' && JSON.stringify(r2p.sections[2]) === '[1,0,1,1,0,1]' && r2p.skipped.join() === '3' && r2p.records[3] === '2120012', 'CY2: tag 2 is a tag this reader knows: its bits come back in sections[2], it stays out of skipped (even when placeRead cannot take them), and tag 3 beside it is still listed');
  const viaEncode = C.read(C.encode({ 3: '2120012' }, { 3: [72, 5, 1, 0, 0, 3, 40] }, { 2: [1, 0, 1, 1, 0, 1], 9: [] }));
  check(viaEncode.kind === 'ok' && viaEncode.skipped.join() === '9' && viaEncode.sections[9].length === 0 && viaEncode.sections[2].join('') === '101101', 'CY2: encode() carries extra sections by tag, an empty one included');
  const notTag = C.read(C.encode({ 3: '2' }, {}, { 1: [1, 1], 0: [1], 64: [1], x: [1] }));
  check(notTag.kind === 'ok' && notTag.skipped.length === 0 && notTag.records[3] === '2', 'CY2: encode() leaves out extra sections outside tags 2 to 63');
  check(C.read(fromBits(frame([[2, [1, 1]]]))).kind === 'ok' && got(C.read(fromBits(frame([[2, [1, 1]]])))) === '[]', 'CY2: a code with only another section reads, with no records');
  check(C.read(C.encode({}, {}, { 2: [1, 1, 0] })).sections[2].join('') === '110', 'CY2: encode() with only another section gives a code that reads');
  const lv = d => C.read(fromBits(frame([[1, sect({ 3: '22' }, { 3: [39, 72] }, d)]])));
  check(lv(1).detail === 1 && lv(1).coarse === false && lv(1).mastery[3].join() === '39,72', 'CY2: detail level 1 carries time in three steps, exactly');
  check(lv(2).detail === 2 && lv(2).coarse === true && lv(2).mastery[3].join() === '38,71', 'CY2: detail level 2 reads as coarse, with time step 2 carried as 1');
  check(lv(3).detail === 3 && lv(3).coarse === true && lv(3).mastery[3].join() === '37,70', 'CY2: detail level 3 reads as coarse, with time left out (every time step reads 0)');
  const lv4 = C.read(fromBits(frame([[1, sect({ 3: '2211' }, { 3: [39, 1, 12, 6] }, 4)]])));
  check(lv4.detail === 4 && lv4.coarse === true && lv4.mastery[3].join() === '43,7,9,5', 'CY2: detail level 4 reads as coarse, with time and clean repeats left out (time step 0, clean repeats 2) and an item to retry carrying its tries alone (help step 0)', lv4.mastery && lv4.mastery[3].join());
  let l4 = 0, l4bad = 0;
  for (let k = 0; l4 < 300; k++) {
    const s = randomSet(), rec = {};
    for (const g in s.rec) if (trimD(s.rec[g])) rec[g] = trimD(s.rec[g]);
    if (!Object.keys(rec).length) continue;
    const r = C.read(fromBits(frame([[1, sect(rec, s.how, 4)]])));
    l4++; if (r.kind !== 'ok' || got(r) !== norm(rec, s.how, 4)) l4bad++;
  }
  check(l4bad === 0, 'CY2: 300 random sets written at detail level 4 read back to their data at that level', l4bad + ' of ' + l4 + ' differ');
  const lvl5 = (() => { const io = C.ac(); io.n(5, 63); io.n(1, 63); return io.end(); })();
  check(C.read(fromBits(frame([[1, lvl5]]))).kind === 'newer', 'CY2: a detail level this reader does not know (5) reads as newer');
  const big = C.encode({ 4: '2'.repeat(400) }, {});
  check(C.read(big, { 4: 143 }).kind === 'damaged' && C.read(big, { 4: 144 }).kind === 'ok' && C.read(big).kind === 'ok', 'CY2: on a page that knows the segment, n over its slots plus 256 is damaged');
  let refused = false; try { sect({ 3: '2120' }, {}); } catch (e) { refused = true; }
  check(refused && C.read(C.encode({ 3: '2120' })).records[3] === '212', 'CY2: a segment that ends in an untouched slot never reaches a code (the writer trims it, and the stream walk refuses it)');
  // crafted bits behind valid check characters: garbage in the items section
  let junkOk = 0, junkN = 0;
  for (let k = 0; k < 3000; k++) { const n = 20 + Math.floor(rnd() * 300), bits = Array.from({ length: n }, () => rnd() < 0.5 ? 1 : 0); junkN++; if (C.read(fromBits(frame([[1, bits]]))).kind === 'ok') junkOk++; }
  console.log('INFO  CY2 random bits framed as an items section with valid check characters: ' + junkOk + ' of ' + junkN + ' read (each is a code a writer can make)');
  // one read costs little whatever the paste: a stream may carry at most 8,191 slots in all
  const KNOWN = Object.fromEntries(Object.entries(SEG).map(([g, n]) => [g, n]));
  const fill = (n, last) => '0'.repeat(n - 1) + last;
  const at8191 = C.read(fromBits(frame([[1, sect({ 13: fill(4095, '2'), 14: fill(4095, '1'), 15: '2' })]]))), at8192 = C.read(fromBits(frame([[1, sect({ 13: fill(4095, '2'), 14: fill(4095, '1'), 15: '02' })]])));
  check(at8191.kind === 'ok' && at8192.kind === 'damaged', 'CY2: a stream of 8,191 slots in all reads, and one of 8,192 reads as damaged', at8191.kind + ', ' + at8192.kind);
  const past = C.read(C.encode({ 13: fill(4095, '2'), 14: fill(4095, '1'), 15: '02', 16: '2' }, {}));
  check(past.kind === 'ok' && Object.keys(past.records).join() === '13,14', 'CY2: the writer never passes 8,191 slots: it leaves out the segment that would, and every one after it (no course comes near)', past.kind + ' ' + Object.keys(past.records || {}).join());
  // the review's shape: segments 13 to 63 of 4,094 untouched slots and one right one (about 208,000 slots from about
  // 1,000 characters), with one bit more, so it fails only after its items are read; then the class view's join loop
  // reads it again with each of 400 lines below it
  const dense = {}; for (let g = 13; g <= 63; g++) dense[g] = fill(4095, '2');
  const io = C.ac(); C.items(io, Object.keys(dense).map(Number).map(g => [g, dense[g], []]), 1);
  const bad = fromBits(frame([[1, io.end().concat([0])]]));
  let t = Date.now(); const once = C.read(bad, KNOWN), ms = Date.now() - t;
  check(once.kind === 'damaged' && ms < 50, 'CY2: the review\'s crafted code (' + bad.length + ' characters, about 208,000 slots behind it) reads as damaged at once', ms + ' ms');
  let text = bad, kinds = {}, walks = 0; t = Date.now();
  const walk0 = C.items; C.items = function () { walks++; return walk0.apply(this, arguments); };
  for (let j = 0; j < 400; j++) { text += '\nZ'; const r = C.read(text, KNOWN); kinds[r.kind] = (kinds[r.kind] || 0) + 1; }
  C.items = walk0;
  const ms2 = Date.now() - t;
  check(ms2 < 1000 && kinds.damaged === 400 && walks === 0, 'CY2: read 400 more times as the class view joins a line at a time below it, it stays damaged, takes under a second in all, and never decodes the run that failed again', ms2 + ' ms, ' + JSON.stringify(kinds) + ', ' + walks + ' stream walks');
}

// 5b. Tag 2, Placement Check's results: place (the writer) and placeRead (the reader)
const PK = ['windows', 'unix', 'cisco'];
const pStore = o => ({ getItem: k => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : null) });
const pRec = (k, b, r, a) => JSON.stringify({ v: 1, k, b, r, a, n: 1, q: 0 });
// a plain second writer, from the layout in the header comment: what place() must give for entries e ({b, r, a} or null)
const pBits = E => {
  const b = [0, 0], put = (v, w) => { for (let k = w - 1; k >= 0; k--) b.push((v >> k) & 1); };
  for (const e of E) { if (!e) { b.push(0); continue; } b.push(1); put(e.b, 2); put(e.a.length, 3); for (const x of e.a) put(x, 7); }
  for (const e of E) if (e) put(e.r, 3);
  return E.some(e => e) ? b : null;
};
const pFrame = secs => { let b = gam(secs.length + 1), p = 0; for (const [tag, bits] of secs) { b = b.concat(gam(tag - p), gam(bits.length + 1), bits); p = tag; } return b; };
const pCode = b => { b = b.slice(); while (b.length % 5) b.push(0); let o = ''; for (let i = 0; i < b.length; i += 5) o += C.A[b[i] * 16 + b[i + 1] * 8 + b[i + 2] * 4 + b[i + 3] * 2 + b[i + 4]]; return 'CY2-' + o + C.check('2' + o) + C.check('2' + o, 29); };
{
  // every combination: each system not taken, or taken with every strength, every reach, and zero to four areas
  // (ids 0, 50, and 127 among them)
  const AREAS = [[], [0], [127], [50, 0], [0, 50, 127], [127, 50, 0, 1], [3, 99, 64, 127]];
  const one = [null];
  for (let b = 0; b <= 2; b++) for (let r = 0; r <= 4; r++) for (const a of AREAS) one.push({ b, r, a });
  const texts = PK.map(k => one.map(e => (e ? pRec(k, e.b, e.r, e.a) : null)));
  let n = 0, bad = 0, top = 0, nulls = 0, first = '';
  for (let i = 0; i < one.length; i++) for (let j = 0; j < one.length; j++) for (let k = 0; k < one.length; k++) {
    const st = {}, E = [one[i], one[j], one[k]], ix = [i, j, k];
    for (let s = 0; s < 3; s++) if (E[s]) st['t4t.place.' + PK[s]] = texts[s][ix[s]];
    const bits = C.place(pStore(st)), want = pBits(E);
    n++;
    if (!want) { if (bits !== null) bad++; nulls++; continue; }
    top = Math.max(top, bits ? bits.length : 0);
    const back = bits && C.placeRead(bits);
    const ok = bits && bits.join('') === want.join('') && back && PK.every((s, x) => JSON.stringify(back[s]) === JSON.stringify(E[x]));
    if (!ok) { bad++; if (!first) first = JSON.stringify(E); }
  }
  check(bad === 0 && nulls === 1, 'place and placeRead there and back for every combination of taken systems, strengths, reaches, and zero to four areas (' + n + ' stores), each bit as the layout says; no result gives null', bad + ' differ ' + first);
  check(top === 113, 'the writer\'s largest placement section is 113 bits (format, three full entries of four areas, three reaches)', top + ' bits');
  // five area ids in a record write four; ids out of range, repeated, or not whole numbers are passed over
  const five = C.placeRead(C.place(pStore({ 't4t.place.unix': pRec('unix', 2, 3, [9, 8, 7, 6, 5]) })));
  check(JSON.stringify(five) === JSON.stringify({ windows: null, unix: { b: 2, r: 3, a: [9, 8, 7, 6] }, cisco: null }), 'five area ids in a record write the first four', JSON.stringify(five));
  const odd = C.placeRead(C.place(pStore({ 't4t.place.unix': pRec('unix', 1, 1, [128, -1, 2.5, '7', null, 7, 7, NaN, 1e9, 4]) })));
  check(JSON.stringify(odd && odd.unix) === '{"b":1,"r":1,"a":[7,4]}', 'area ids outside 0 to 127, repeated, or not whole numbers are left out of the section', JSON.stringify(odd));
  // an invalid record is left out: each rule of a valid record broken once
  const badRecs = [['not JSON', '{x'], ['v 2', JSON.stringify({ v: 2, k: 'cisco', b: 1, r: 1, a: [] })], ['k of another system', pRec('unix', 1, 1, [])],
    ['b 3', pRec('cisco', 3, 1, [])], ['b "1"', pRec('cisco', '1', 1, [])], ['b 1.5', pRec('cisco', 1.5, 1, [])], ['r 5', pRec('cisco', 1, 5, [])], ['r -1', pRec('cisco', 1, -1, [])],
    ['r 2.5', pRec('cisco', 1, 2.5, [])], ['a not a list', pRec('cisco', 1, 1, { 0: 3 })], ['a missing', JSON.stringify({ v: 1, k: 'cisco', b: 1, r: 1 })], ['null', 'null'], ['a number', '5']];
  const leftOut = badRecs.filter(([, raw]) => { const c = C.collect(Object.assign(pStore({ 't4t.place.cisco': raw }), { length: 0, key: () => null })); return c.place !== null || c.placeN !== 0 || C.place(pStore({ 't4t.place.cisco': raw })) !== null; });
  check(leftOut.length === 0, 'an invalid record is left out (' + badRecs.map(x => x[0]).join(', ') + ')', leftOut.map(x => x[0]).join(', '));
  const throwing = { getItem: () => { throw new Error('off'); } };
  check(C.place(throwing) === null, 'a store whose getItem throws gives no placement section');
  // the reader refuses what a writer of format 0 never makes, and passes over bits after the last reach
  const full = C.place(pStore({ 't4t.place.windows': pRec('windows', 2, 4, [1, 2, 3, 4]), 't4t.place.unix': pRec('unix', 0, 0, []), 't4t.place.cisco': pRec('cisco', 1, 2, [127]) }));
  const fullE = { windows: { b: 2, r: 4, a: [1, 2, 3, 4] }, unix: { b: 0, r: 0, a: [] }, cisco: { b: 1, r: 2, a: [127] } };
  check(JSON.stringify(C.placeRead(full)) === JSON.stringify(fullE), 'placeRead reads a section with all three systems (control)');
  let cut = 0;
  for (let L = 0; L < full.length; L++) if (C.placeRead(full.slice(0, L)) !== null) cut++;
  check(cut === 0, 'a section cut short by any number of bits reads as null (one bit short among them)', cut + ' of ' + full.length + ' read');
  const fmt1 = full.slice(); fmt1[1] = 1; const fmt2 = full.slice(); fmt2[0] = 1;
  check(C.placeRead(fmt1) === null && C.placeRead(fmt2) === null, 'a format of 1 or 2 reads as null');
  const s3 = full.slice(); s3[3] = 1; s3[4] = 1;          // windows strength: bits 3 and 4
  check(C.placeRead(s3) === null, 'a strength of 3 reads as null');
  const n6 = pBits([{ b: 1, r: 1, a: [] }, null, null]); n6.splice(5, 3, 1, 1, 0); const n7 = pBits([{ b: 1, r: 1, a: [] }, null, null]); n7.splice(5, 3, 1, 1, 1);
  check(C.placeRead(n6.concat(Array(49).fill(0))) === null && C.placeRead(n7.concat(Array(56).fill(0))) === null, 'an area count of 6 or 7 reads as null, whatever follows');
  // format 0; windows taken, strength 1, five areas (5 to 9); unix and cisco still to take; windows reach 3
  const n5 = [0, 0, 1, 0, 1, 1, 0, 1].concat(...[5, 6, 7, 8, 9].map(x => x.toString(2).padStart(7, '0').split('').map(Number)), [0], [0], [0, 1, 1]);
  check(JSON.stringify(C.placeRead(n5)) === JSON.stringify({ windows: { b: 1, r: 3, a: [5, 6, 7, 8, 9] }, unix: null, cisco: null }), 'a reader takes five areas (a later writer may carry them)', JSON.stringify(C.placeRead(n5)));
  const r5 = pBits([{ b: 1, r: 4, a: [] }, null, null]); r5[r5.length - 3] = 1; r5[r5.length - 1] = 1;   // reach 5
  check(C.placeRead(r5) === null, 'a reach above 4 reads as null');
  check(JSON.stringify(C.placeRead(full.concat([1, 0, 1, 1, 0, 1, 1, 1]))) === JSON.stringify(fullE), 'bits after the last reach are passed over');
  check(C.placeRead([]) === null && C.placeRead(null) === null && C.placeRead(undefined) === null && JSON.stringify(C.placeRead([0, 0, 0, 0, 0])) === '{"windows":null,"unix":null,"cisco":null}',
    'no bits, or none given, read as null; a format-0 section with no system taken reads as three still to take');
  // in a code: tag 2 alone, tag 2 beside the items, and tag 2 beside a tag this reader does not know
  const alone = C.read(C.group(C.encode({}, {}, { 2: full })));
  check(alone.kind === 'ok' && got(alone) === '[]' && alone.skipped.length === 0 && JSON.stringify(C.placeRead(alone.sections[2])) === JSON.stringify(fullE), 'a code may hold tag 2 alone: it reads with no records, skipped empty, and the results', C.group(C.encode({}, {}, { 2: full })));
  const both = C.read(C.encode({ 1: '2210012' }, { 1: [37] }, { 2: full, 3: [1, 0] }));
  check(both.kind === 'ok' && both.records[1] === '2210012' && both.skipped.join() === '3' && JSON.stringify(C.placeRead(both.sections[2])) === JSON.stringify(fullE), 'a code with items, tag 2, and tag 3: tag 3 is listed in skipped, tag 2 is not');
  // damage to the section: every single changed character, every swap of two neighbors, every dropped or added
  // character of codes that carry it is refused, or reads to the same records, mastery, and results
  let tries = 0, refused = 0, same0 = 0, differs = 0;
  const rr = makeRnd(77), view = r => r.kind === 'ok' ? JSON.stringify([got(r), C.placeRead(r.sections[2]), r.skipped]) : r.kind;
  for (let s = 0; s < 24; s++) {
    const E = PK.map(() => (rr() < 0.25 ? null : { b: Math.floor(rr() * 3), r: Math.floor(rr() * 5), a: Array.from({ length: Math.floor(rr() * 5) }, (_, x) => (x * 37 + Math.floor(rr() * 30)) % 128).filter((x, i, a) => a.indexOf(x) === i) }));
    const st = {}; PK.forEach((k, x) => { if (E[x]) st['t4t.place.' + k] = pRec(k, E[x].b, E[x].r, E[x].a); });
    const bits = C.place(pStore(st)); if (!bits) continue;
    const rec = s % 2 ? { 4: states(30, 'mix') } : {}, code = C.encode(rec, {}, { 2: bits }), want = view(C.read(code));
    const variants = [];
    for (let i = 4; i < code.length; i++) {
      for (const ch of C.A) if (ch !== code[i]) variants.push(code.slice(0, i) + ch + code.slice(i + 1));
      if (i + 1 < code.length && code[i] !== code[i + 1]) variants.push(code.slice(0, i) + code[i + 1] + code[i] + code.slice(i + 2));
      variants.push(code.slice(0, i) + code.slice(i + 1));
      variants.push(code.slice(0, i) + C.A[Math.floor(rr() * 32)] + code.slice(i));
    }
    for (const v of variants) { tries++; const r = C.read(v); if (r.kind !== 'ok') refused++; else if (view(r) === want) same0++; else differs++; }
  }
  check(differs === 0, 'damage to a code that carries placement results (every changed character, swap of neighbors, dropped character, and an added one at each place) is refused or reads the same', tries + ' damaged codes: ' + refused + ' refused, ' + same0 + ' read the same, ' + differs + ' read otherwise');
  // bits changed behind valid check characters (what no typing makes): the reader takes the section or gives null,
  // and never fails or reads past it
  let flips = 0, odd2 = 0;
  for (let i = 0; i < full.length; i++) { const f = full.slice(); f[i] ^= 1; const r = C.read(pCode(pFrame([[2, f]]))); flips++; if (r.kind !== 'ok' || r.skipped.length) odd2++; else { const x = C.placeRead(r.sections[2]); if (x !== null && !PK.every(k => x[k] === null || (x[k].b <= 2 && x[k].r <= 4 && x[k].a.length <= 5 && x[k].a.every(v => v >= 0 && v <= 127)))) odd2++; } }
  check(odd2 === 0, 'every bit of a full section flipped behind valid check characters still frames: placeRead gives null or results in range', flips + ' flips, ' + odd2 + ' otherwise');
}

// 5c. The codec as committed before Placement Check (git df9a393, Phase 6): every code it writes reads the same with
// this reader, this writer gives its codes byte for byte when no placement result is stored, and its reader takes a
// code with placement results as it takes any section it does not know (ok, the records and mastery as written, the
// bits in sections[2], and 2 listed in skipped, so its My Cyber progress says the code also carries a part that page
// learns about in a later update)
{
  const g = cp.spawnSync('git', ['-C', ROOT, 'show', 'df9a393:design/progress-code.js'], { encoding: 'utf8', maxBuffer: 1 << 24 });
  if (g.status !== 0 || !g.stdout) console.log('SKIP  the codec as committed at df9a393 is not in this checkout\'s history (' + ((g.stderr || '') + (g.error ? g.error.message : '')).trim().split('\n')[0] + ')');
  else {
    const box = {}; require('vm').runInNewContext(g.stdout + ';this.O=T4T_CODE;', box); const O = box.O;
    const view = (r, drop2) => r.kind !== 'ok' ? r.kind : JSON.stringify({ v: r.version, rec: r.records, m: r.mastery || null, c: r.coarse, d: r.detail, s: r.sections || null, k: r.skipped ? r.skipped.filter(t => !(drop2 && t === 2)) : null });
    const rc = makeRnd(1129); let n = 0, diff = 0, enc = 0, cy1 = 0;
    const edge = [{ rec: {}, how: {} }, { rec: { 1: '2' }, how: { 1: [72] } }, { rec: { 63: '1' }, how: { 63: [12] } }, { rec: { 1: '2'.repeat(4095) }, how: { 1: Array(4095).fill(37) } },
      { rec: { 1: '12', 63: '21' }, how: { 1: [5, 40], 63: [72, 12] } }, { rec: { 4: '221' }, how: { 4: [99, -1, 13] } }];
    const sets = edge.concat(Array.from({ length: 600 }, randomSet), Array.from({ length: 30 }, sample));
    for (let i = 0; i < sets.length; i++) {
      const s = sets[i], extra = i % 3 === 1 ? { 2: Array.from({ length: 1 + Math.floor(rc() * 140) }, () => (rc() < 0.5 ? 1 : 0)) } : i % 3 === 2 ? { 9: [1, 0, 1] } : undefined;
      const code = O.encode(s.rec, s.how, extra);
      for (const text of [code, O.group(code)]) { n++; if (view(C.read(text), true) !== view(O.read(text), true)) diff++; }
      if (!extra && C.encode(s.rec, s.how) !== code) enc++;
      const one = cy1Encode(s.rec); n++; if (view(C.read(one)) !== view(O.read(one))) cy1++;
    }
    check(diff === 0 && cy1 === 0, 'every CY1 and CY2 code the committed codec writes (' + n + ', grouped and not, some with a tag 2 or tag 9 section) reads to identical records, mastery, detail, and sections with this reader (tag 2 alone leaves skipped)', diff + ' CY2 and ' + cy1 + ' CY1 differ');
    check(enc === 0, 'with no placement result stored, this writer gives the committed writer\'s codes byte for byte', enc + ' differ');
    const st = { 't4t.done.defense-ladder': JSON.stringify({ v: 1, g: 1, k: 'defense-ladder', s: '2210012' }), 't4t.place.windows': pRec('windows', 1, 2, [14, 25]), 't4t.place.cisco': pRec('cisco', 2, 4, [3]) };
    const store = Object.assign(pStore(st), { length: Object.keys(st).length, key: i => Object.keys(st)[i] });
    const c = C.collect(store), code = C.group(C.encode(c.rec, c.how, { 2: c.place })), old = O.read(code), now = C.read(code);
    check(old.kind === 'ok' && old.records[1] === '2210012' && old.skipped.join() === '2' && old.sections[2].join('') === c.place.join('') && now.skipped.length === 0 && JSON.stringify(now.records) === JSON.stringify(old.records),
      'the committed reader takes a code with placement results as one with a section it does not know: ok, the same records, the bits in sections[2], and 2 in skipped', code);
    const oc = O.collect(store);
    check(O.group(O.encode(oc.rec, oc.how)) === C.group(C.encode(c.rec, c.how)), 'the committed bar\'s code for a store with placement results equals this writer\'s code without them (the results stay home until the bar updates)');
  }
}

// 6. Lengths
// The course model: the registry's shape, {g: {fam, runs: [{n, hint, grp}]}}: the 12 segments before Phase 6 (1,721 slots)
// with `extra` Capstone slots appended to Defense Ladder (Phase 6 adds 62: 1,783 slots). hint: the share of a run's items that offer hints or a shown answer.
function course(extra) {
  const Cs = {};
  // Defense Ladder: 164 quizzes (113 of one item, 51 unit quizzes; 580 items), 26 match, 38 spot, 17 order, 1 typein
  const dl = [], sizes = [];
  for (let i = 0; i < 51; i++) sizes.push(i < 3 ? 18 : 8 + (i - 3 < 29 ? 1 : 0));
  const act = [].concat(Array(26).fill('m'), Array(38).fill('p'), Array(17).fill('o'), ['y']);
  let qi = 0, ai = 0;
  const single = () => { dl.push({ n: 1, hint: 0, grp: 'q' + qi++ }); };
  const activity = () => { const a = act[ai++]; dl.push({ n: 1, hint: a === 'o' || a === 'y' ? 1 : 0, grp: 'a' + ai }); };
  for (let u = 0; u < 51; u++) {
    for (let k = 0; k < 2 && qi < 113; k++) single();
    if (ai < act.length) activity();
    if (ai < act.length && u % 2) activity();
    dl.push({ n: sizes[u], hint: 0, grp: 'Q' + u });
  }
  while (qi < 113) single();
  while (ai < act.length) activity();
  for (let i = 0; i < 4 && extra; i++) dl.push({ n: Math.floor(extra / 4) + (i < extra % 4 ? 1 : 0), hint: 0, grp: 'cap' + i });
  Cs[1] = { fam: 'dl', runs: dl };
  const drill = (steps, typed, spot, judge, imp) => ({ fam: 'drill', runs: [{ n: steps, hint: typed / steps, grp: null }, { n: spot, hint: 0, grp: null }, { n: judge, hint: 0, grp: null }, { n: imp, hint: 0, grp: null }] });
  Cs[2] = drill(51, 14, 15, 16, 2); Cs[3] = drill(57, 26, 17, 16, 2); Cs[4] = drill(38, 1, 9, 20, 4); Cs[5] = drill(33, 27, 8, 10, 2); Cs[6] = drill(24, 3, 9, 12, 2);
  const range = (a, b, c, l4) => ({ fam: 'range', runs: [{ n: a, hint: 1, grp: 'r1' }, { n: b, hint: 1, grp: 'r2' }, { n: c, hint: 1, grp: 'r3' }, { n: l4, hint: 1, grp: 'r4' }] });
  Cs[7] = range(26, 30, 33, 51); Cs[8] = range(20, 22, 25, 50); Cs[9] = range(28, 34, 45, 39);
  Cs[10] = { fam: 'cli', runs: [11, 12, 17, 50, 14, 16, 62].map((n, i) => ({ n, hint: 1, grp: 'm' + i })) };
  Cs[11] = { fam: 'audit', runs: [[12, 1], [6, 0], [9, 1], [7, 0], [8, 1], [5, 0], [7, 1], [6, 0]].map((x, i) => ({ n: x[0], hint: x[1], grp: 'c' + (i >> 1) })) };
  Cs[12] = { fam: 'tickets', runs: [{ n: 42, hint: 0, grp: null }, { n: 25, hint: 0, grp: null }] };
  for (const g in SEG) { const n = Cs[g].runs.reduce((a, r) => a + r.n, 0), want = SEG[g] + (+g === 1 ? extra || 0 : 0); if (n !== want) throw new Error('course(): segment ' + g + ' has ' + n + ' slots, expected ' + want); }
  return Cs;
}
const slotsOf = Cs => Object.keys(Cs).reduce((a, g) => a + Cs[g].runs.reduce((x, r) => x + r.n, 0), 0);
// Learner profiles. first: share right on the first attempt; hardGroup: share of groups where that share drops to 60%
// of itself; groupCorr: how often an item takes its group's time step and clean-repeat count; time, hints, reps: odds
// per step. uniform draws every fact evenly from what the item allows (the longest finished course any learner gives).
const U3 = [1 / 3, 1 / 3, 1 / 3], U4 = [.25, .25, .25, .25];
const PROFILES = {
  steady: { first: .85, hardGroup: .1, unmeasured: 0, groupCorr: .7, time: [.75, .18, .07], hints: { range: [.7, .15, .08, .07], cli: [.8, 0, 0, .2], other: [.85, .05, .02, .08] }, reps: { drill: [.4, .35, .25], tickets: [.6, .25, .15], other: [.88, .09, .03] } },
  average: { first: .7, hardGroup: .2, unmeasured: 0, groupCorr: .6, time: [.6, .27, .13], hints: { range: [.5, .2, .12, .18], cli: [.6, 0, 0, .4], other: [.7, .1, .05, .15] }, reps: { drill: [.3, .35, .35], tickets: [.5, .3, .2], other: [.8, .14, .06] } },
  struggling: { first: .5, hardGroup: .3, unmeasured: 0, groupCorr: .5, time: [.4, .33, .27], hints: { range: [.3, .2, .15, .35], cli: [.4, 0, 0, .6], other: [.5, .15, .1, .25] }, reps: { drill: [.25, .35, .4], tickets: [.4, .3, .3], other: [.7, .2, .1] } },
  erratic: { first: .5, hardGroup: .5, unmeasured: 0, groupCorr: .2, time: [.4, .3, .3], hints: { range: U4, cli: [.5, 0, 0, .5], other: U4 }, reps: { drill: U3, tickets: U3, other: [.5, .3, .2] } },
  'half measured': { first: .7, hardGroup: .2, unmeasured: .5, groupCorr: .6, time: [.6, .27, .13], hints: { range: [.5, .2, .12, .18], cli: [.6, 0, 0, .4], other: [.7, .1, .05, .15] }, reps: { drill: [.3, .35, .35], tickets: [.5, .3, .2], other: [.8, .14, .06] } },
  unmeasured: { first: .7, hardGroup: 0, unmeasured: 1, groupCorr: 0, time: U3, hints: { other: U4 }, reps: { other: U3 } },
  perfect: { first: 1, hardGroup: 0, unmeasured: 0, groupCorr: 1, time: [1, 0, 0], hints: { other: [1, 0, 0, 0] }, reps: { other: [0, 0, 1] } },
  uniform: { first: .5, hardGroup: 0, unmeasured: 0, groupCorr: 0, time: U3, hints: { cli: [.5, 0, 0, .5], other: U4 }, reps: { other: U3 } },
};
// a learner with every slot right under profile P -> {rec: {g: digits}, how: {g: [v]}}
function finished(Cs, P, r) {
  const pick = ps => { let x = r(), i = 0; while (i < ps.length - 1 && x >= ps[i]) { x -= ps[i]; i++; } return i; };
  const rec = {}, how = {};
  for (const g in Cs) {
    const fam = Cs[g].fam, hs = P.hints[fam] || P.hints.other, rs = P.reps[fam] || P.reps.other;
    let s = ''; const m = [];
    for (const run of Cs[g].runs) {
      const gTime = pick(P.time), gRep = pick(rs), hard = r() < P.hardGroup;
      for (let i = 0; i < run.n; i++) {
        s += '2';
        if (r() < P.unmeasured) { m.push(0); continue; }
        const f = r() < (hard ? P.first * 0.6 : P.first) ? 1 : 0, h = r() < run.hint ? pick(hs) : 0;
        const c = run.grp && r() < P.groupCorr ? gRep : pick(rs), t = run.grp && r() < P.groupCorr ? gTime : pick(P.time);
        m.push(1 + t + 3 * c + 9 * h + 36 * f);
      }
    }
    rec[g] = s; how[g] = m;
  }
  return { rec, how };
}
// any learner: every slot drawn from untouched, to retry, and right at the odds given, facts even
function mixed(Cs, odds, r) {
  const rec = {}, how = {};
  for (const g in Cs) {
    let s = ''; const m = [];
    for (const run of Cs[g].runs) for (let i = 0; i < run.n; i++) {
      const x = r(), st = x < odds[0] ? 0 : x < odds[0] + odds[1] ? 1 : 2, hint = r() < run.hint;
      s += st;
      if (st === 2) m.push(1 + Math.floor(r() * 3) + 3 * Math.floor(r() * 3) + 9 * (hint ? Math.floor(r() * 4) : 0) + 36 * Math.floor(r() * 2));
      else if (st === 1) m.push(1 + (hint ? Math.floor(r() * 4) : 0) + 4 * Math.floor(r() * 3));
      else m.push(0);
    }
    rec[g] = s; how[g] = m;
  }
  return { rec, how };
}
// The adversary (from the Phase 4 review): every slot's digit and facts picked, one slot at a time, to cost the most
// against the coder's own models at a chosen detail level (with a randomized search around that choice), so any mix
// of untouched, to-retry, and right items. Its facts are those the tools can produce (the page data's help flags:
// stepped hints and a shown answer, a shown answer alone, or no help), or, with `any`, every value the writer keeps.
// No learner produces such data; it shows how close the limit comes. The proof below covers every record.
const PAGE_DATA = path.join(path.dirname(KIT), '..', 'learning', 'cyber-progress-data.json');
const STEPPED = { c: 1, n: 1, l: 1, k: 1, d: 1 };          // expected-time classes whose help includes stepped hints
// the slots of today's course with their help class (null: retired; 0 no help; 1 a shown answer only; 2 hints and a
// shown answer), from the page data when the kit is on this computer, else from course()
function helpClasses() {
  if (fs.existsSync(PAGE_DATA)) {
    try {
      const d = JSON.parse(fs.readFileSync(PAGE_DATA, 'utf8'));
      return { from: 'the page data', segs: d.segments.map(s => ({ g: s.g, cls: s.mx.split('').map((x, i) => x === '-' ? null : s.mh.charAt(i) === '1' ? (STEPPED[x] ? 2 : 1) : 0) })) };
    } catch (e) { /* the course model below */ }
  }
  const Cs = course(0);
  return { from: 'course()', segs: Object.keys(Cs).map(Number).sort((a, b) => a - b).map(g => ({ g, cls: [].concat(...Cs[g].runs.map(r => Array.from({ length: r.n }, (x, i) => r.hint >= 1 || i / r.n < r.hint ? (['range', 'audit'].includes(Cs[g].fam) ? 2 : 1) : 0))) })) };
}
const HELP = helpClasses();
// the step values a slot of help class c can hold beside digit dg (3: every value)
function allowed(c, dg) {
  const out = [0];
  if (dg === '2') for (let f = 0; f < 2; f++) for (let h = 0; h < 4; h++) for (let cc = 0; cc < 3; cc++) for (let t = 0; t < 3; t++) {
    if (c === 0 && h) continue; if (c === 1 && h && h < 3) continue; if (c === 1 && h === 3 && f) continue;
    out.push(1 + t + 3 * cc + 9 * h + 36 * f);
  }
  if (dg === '1') for (let n = 1; n < 4; n++) for (let h = 0; h < 4; h++) { if (c === 0 && h) continue; if (c === 1 && h && h < 3) continue; if (c === 1 && h === 3 && n < 2) continue; out.push(1 + h + 4 * (n - 1)); }
  return out;
}
const p0 = m => Math.floor(4096 * m[0] / (m[0] + m[1])) / 4096;
const cost = (m, b) => -Math.log2(b ? 1 - p0(m) : p0(m));
const upd = (m, b) => { m[b] += 2; if (m[0] + m[1] > 128) { m[0] = (m[0] + 1) >> 1; m[1] = (m[1] + 1) >> 1; } };
// one slot through the models as items() walks it at detail level d: its cost in bits, and with go the models move
// (within one slot each model is met at most once, so the cost needs no copy of the models)
function walk(M, x, s, v, d, go) {
  let bits = 0;
  const b = (m, bit) => { bits += cost(m, bit); if (go) upd(m, bit); return bit; };
  b(M.T[x.ps], s ? 1 : 0); if (s) b(M.R[x.ps], s > 1 ? 1 : 0); if (go) x.ps = s;
  if (!s) return bits;
  b(M.Me[x.pm], v ? 1 : 0); if (go) x.pm = v ? 1 : 0;
  if (!v) return bits;
  const y = v - 1;
  if (s > 1) {
    let t = y % 3, c = (y - t) / 3 % 3; const h = (y - y % 9) / 9 % 4, f = y < 36 ? 0 : 1;
    if (d === 2 && t === 2) t = 1; if (d > 2) t = 0; if (d > 3) c = 2;
    b(M.F[x.pf], f); b(M.H[x.ph], h ? 1 : 0); if (h) { b(M.H[4 + x.ph], h > 1 ? 1 : 0); if (h > 1) b(M.H[8 + x.ph], h > 2 ? 1 : 0); }
    if (d < 4) { b(M.Cl[x.pc], c ? 1 : 0); if (c) b(M.Cl[3 + x.pc], c > 1 ? 1 : 0); }
    if (d < 3) { b(M.B[x.pb], t ? 1 : 0); if (t && d < 2) b(M.B[3 + x.pb], t > 1 ? 1 : 0); }
    if (go) { x.pf = f; x.ph = h; x.pc = c; x.pb = t; }
  } else {
    let h = y % 4; const c = (y - h) / 4;
    if (d > 3) h = 0;
    b(M.N[x.pn], c ? 1 : 0); if (c) b(M.N[3 + x.pn], c > 1 ? 1 : 0);
    if (d < 4) { b(M.Hr[x.pq], h ? 1 : 0); if (h) { b(M.Hr[4 + x.pq], h > 1 ? 1 : 0); if (h > 1) b(M.Hr[8 + x.pq], h > 2 ? 1 : 0); } }
    if (go) { x.pn = c; x.pq = h; }
  }
  return bits;
}
const models = () => { const mk = n => Array.from({ length: n }, () => [1, 1]); return { T: mk(3), R: mk(3), Me: mk(2), F: mk(2), H: mk(12), Cl: mk(6), B: mk(6), N: mk(6), Hr: mk(12) }; };
// segs: [{g, cls}]; digits: the states it may pick; any: every value the writer keeps, whatever the help class
function greedy(segs, d, digits, eps, seed, any) {
  const r = makeRnd(seed), M = models(), rec = {}, how = {};
  for (const S of segs) {
    const x = { ps: 0, pm: 1, pf: 1, ph: 0, pc: 0, pb: 0, pn: 0, pq: 0 }; let dg = ''; const hw = [];
    S.cls.forEach((c, i) => {
      let cands = [];
      if (c === null) cands.push(['0', 0]);
      else for (const s of digits) for (const v of allowed(any ? 3 : c, s)) if (s !== '0' || !v) cands.push([s, v]);
      if (i === S.cls.length - 1) { cands = cands.filter(z => z[0] !== '0'); if (!cands.length) cands.push(['2', 0]); }
      let best = cands[0], bc = -1;
      for (const z of cands) { const k = walk(M, x, +z[0], z[1], d, false) + (r() < eps ? r() : 0); if (k > bc) { bc = k; best = z; } }
      walk(M, x, +best[0], best[1], d, true); dg += best[0]; hw.push(best[1]);
    });
    rec[S.g] = dg; how[S.g] = hw;
  }
  return { rec, how };
}
// the help classes of the slots before Phase 6 (SEG), then `extra` Capstone slots after Defense Ladder's: the page
// data's own Capstone slots as far as it holds them (since Phase 6, 62), then quiz items with no help
const withCapstone = extra => HELP.segs.map(S => {
  const n = SEG[S.g] || S.cls.length;
  if (S.g !== 1) return { g: S.g, cls: S.cls.slice(0, n) };
  const cap = S.cls.slice(n, n + extra);
  return { g: S.g, cls: S.cls.slice(0, n).concat(cap, Array(extra - cap.length).fill(0)) };
});
// a code built at detail level d whatever its length, with a placement section of `bits` bits: its length as copied
function lengthAt(rec, how, d, bits) {
  const gs = Object.keys(rec).map(Number).sort((a, b) => a - b).filter(g => trimD(rec[g]));
  const io = C.ac(); C.items(io, gs.map(g => [g, trimD(rec[g]), how[g] || []]), d);
  const st = io.end(); let b = gam(3).concat(gam(1), gam(st.length + 1), st, gam(1), gam(bits + 1), Array(bits).fill(1));
  while (b.length % 5) b.push(0);
  let o = ''; for (let i = 0; i < b.length; i += 5) o += C.A[b[i] * 16 + b[i + 1] * 8 + b[i + 2] * 4 + b[i + 3] * 2 + b[i + 4]];
  return C.group('CY2-' + o + C.check('2' + o) + C.check('2' + o, 29)).length;
}
// every adversary run at one slot count: the writer's longest code as copied (and the level it used), and the longest
// at each detail level built whatever its length
function adversaries(extra, bits, any) {
  const segs = withCapstone(extra), out = { top: 0, level: 0, at: [0, 0, 0, 0, 0], unread: 0, runs: 0, codes: [], stepped: 0 };
  for (const digits of [['2'], ['1', '2'], ['0', '1', '2']]) for (const d of [1, 2, 3, 4]) for (const eps of [0, 0.3]) {
    const L = greedy(segs, d, digits, eps, 17 + d, any), code = C.encode(L.rec, L.how, { 2: Array(bits).fill(1) }), r = C.read(code), n = C.group(code).length;
    out.runs++;
    if (r.kind !== 'ok' || got(r) !== norm(L.rec, L.how, r.detail)) { out.unread++; continue; }
    if (n > out.top) { out.top = n; out.level = r.detail; }
    const ls = [0, 1, 2, 3, 4].map(k => k ? lengthAt(L.rec, L.how, k, bits) : 0);
    for (let k = 1; k <= 4; k++) out.at[k] = Math.max(out.at[k], ls[k]);
    if (ls[3] >= 2000 && r.detail === 4) out.stepped++;
    out.codes.push(L);
  }
  return out;
}

// The proof that detail level 4 always fits. One adaptive model, met n times by any sequence of bits, costs at most
// what a fixed code with chance q for a 0 costs those bits, plus EPS a decision, plus a constant E(q). E(q) is worked
// out exactly over the model's every state (its counts from [1, 1], adding 2, halving past 128) by dynamic
// programming, for every n up to the slots in the course (each model is met at most once a slot). Summed over the
// models, a code's items section costs at most: per slot, the costliest path through the fixed codes (each decision
// plus EPS) for any digit and any value, plus the models' E, plus the even-odds framing, plus 4 bits for the coder's
// end and its rounding (24-bit range, so under 0.0001 bit a decision). The fixed codes are free to choose; these
// make the bound tight. Any record of the course's segments fits under it, whatever its digits and values.
const EPS = 0.02;
const Q4 = { T: 247, R: 1100, Me: 1006, F: [2048], H: [1007, 1353, 2048], N: [1353, 2048] };   // 4096ths
const ONE = (() => {
  const id = new Map(), list = [[1, 1]], nx = [[], []], c = [[], []], at = (a, b) => a * 1024 + b;
  id.set(at(1, 1), 0);
  const step = (m, bit) => { const n = m.slice(); n[bit] += 2; return n[0] + n[1] > 128 ? [(n[0] + 1) >> 1, (n[1] + 1) >> 1] : n; };
  for (let i = 0; i < list.length; i++) for (const bit of [0, 1]) { const n = step(list[i], bit), k = at(n[0], n[1]); if (!id.has(k)) { id.set(k, list.length); list.push(n); } }
  list.forEach((m, i) => { const q = Math.floor(4096 * m[0] / (m[0] + m[1])) / 4096; for (const bit of [0, 1]) { const n = step(m, bit); nx[bit].push(id.get(at(n[0], n[1]))); c[bit].push(-Math.log2(bit ? 1 - q : q)); } });
  return { n: list.length, nx, c };
})();
const E_SEEN = new Map();
function E(k, N) {
  if (E_SEEN.has(k + ' ' + N)) return E_SEEN.get(k + ' ' + N);
  const l = [-Math.log2(k / 4096), -Math.log2(1 - k / 4096)];
  let V = new Float64Array(ONE.n), W = new Float64Array(ONE.n), e = 0;
  for (let n = 1; n <= N; n++) {
    for (let s = 0; s < ONE.n; s++) { const a = ONE.c[0][s] - l[0] - EPS + V[ONE.nx[0][s]], b = ONE.c[1][s] - l[1] - EPS + V[ONE.nx[1][s]]; W[s] = a > b ? a : b; }
    const t = V; V = W; W = t; if (V[0] > e) e = V[0];
  }
  E_SEEN.set(k + ' ' + N, e);
  return e;
}
const gbits = v => 2 * Math.floor(Math.log2(v)) + 1;
// counts: {g: slots}; bits: the placement section. Gives the bound as copied and its parts
function proof(counts, bits) {
  const N = Object.values(counts).reduce((a, n) => a + n, 0), lam = k => [-Math.log2(k / 4096) + EPS, -Math.log2(1 - k / 4096) + EPS];
  const chainMax = ks => { let m = 0; for (let i = ks.length - 1; i >= 0; i--) { const [a, b] = lam(ks[i]); m = Math.max(a, b + m); } return m; };
  const [t0, t1] = lam(Q4.T), [r0, r1] = lam(Q4.R), [m0, m1] = lam(Q4.Me);
  const right = chainMax(Q4.F) + chainMax(Q4.H), retry = chainMax(Q4.N);
  const slot = Math.max(t0, t1 + r1 + m0, t1 + r1 + m1 + right, t1 + r0 + m0, t1 + r0 + m1 + retry);
  const ks = [[Q4.T, 3], [Q4.R, 3], [Q4.Me, 2], [Q4.F[0], 2]].concat(Q4.H.map(k => [k, 4]), Q4.N.map(k => [k, 3]));
  const models = ks.reduce((a, [k, n]) => a + n * E(k, N), 0);
  const gs = Object.keys(counts).map(Number);
  // d, K, and per segment its g gap (at most g) and n; one more segment of any size as margin
  const frame = gbits(4) + gbits(gs.length + 1) + gs.reduce((a, g) => a + gbits(g) + gbits(counts[g]), 0) + gbits(63) + gbits(4095);
  const stream = Math.ceil(N * slot + models + frame + 4);
  let body = gbits(3) + gbits(1) + gbits(stream + 1) + stream + gbits(1) + gbits(bits + 1) + bits; body = Math.ceil(body / 5) * 5;
  const chars = 4 + body / 5 + 2;
  return { slots: N, slot, models, frame, stream, copied: chars + Math.ceil((chars - 4) / 10) - 1 };
}
const countsWith = extra => { const o = {}; for (const g in SEG) o[g] = SEG[g] + (+g === 1 ? extra : 0); return o; };
{
  // CY1 is no longer written: one length check keeps the frozen copy exercised
  const top = cy1Encode(Object.fromEntries(Object.entries(SEG).map(([g, n]) => [g, states(n, 'alt')]))).length;
  check(top <= 740, 'CY1: the longest code at today\'s counts stays near 710 characters (the frozen writer)', top + ' characters');
  // CY2: a fully finished course stays under 2,000 characters as copied
  const ALLOW = 160, COURSE = course(0), FULL = course(ALLOW);
  // the reserve the proof carries for tag 2: format, then three entries of taken, strength, areas, and five area ids
  // (Phase 4's sizing). Placement Check's writer needs 113 bits at most (four areas, then three reaches), inside it
  const PLACE = 2 + 3 * (1 + 2 + 3 + 5 * 7);
  check(PLACE === 125, 'the length proof reserves 125 bits for the placement section');
  const FULLP = C.place(pStore({ 't4t.place.windows': pRec('windows', 2, 4, [127, 126, 125, 124]), 't4t.place.unix': pRec('unix', 2, 4, [1, 2, 3, 4]), 't4t.place.cisco': pRec('cisco', 2, 4, [5, 6, 7, 8]) }));
  check(FULLP.length === 2 + 3 * (1 + 2 + 3 + 4 * 7) + 3 * 3 && FULLP.length === 113 && FULLP.length <= PLACE, 'the writer\'s largest placement section, 113 bits, sits inside the 125-bit reserve, so the proof below stands as it is', FULLP.length + ' bits');
  // the course model against the registry, when the kit is on this computer
  const reg = path.join(path.dirname(KIT), 'progress_items.json');
  if (fs.existsSync(reg)) {
    let total = null;
    try { total = JSON.parse(fs.readFileSync(reg, 'utf8')).segments.reduce((a, s) => a + (s.slots || []).length, 0); } catch (e) { total = null; }
    if (total === null) console.log('INFO  the registry ' + reg + ' is unreadable, so the course model was not compared with it');
    else if (total >= slotsOf(COURSE) && total <= slotsOf(FULL)) console.log('INFO  the registry holds ' + total + ' slots: the ' + slotsOf(COURSE) + ' course() models and ' + (total - slotsOf(COURSE)) + ' Capstone slots, inside the allowance of ' + ALLOW + ' (' + slotsOf(FULL) + ')');
    else if (total + ALLOW !== slotsOf(FULL)) console.log('INFO  the registry holds ' + total + ' slots; with the allowance of ' + ALLOW + ' that is ' + (total + ALLOW) + ', but course() in this test models ' + slotsOf(FULL) +
      ': update SEG and course() to the registry, then read the length checks below again (Capstone slots past the allowance need the length proof run again)');
    else console.log('INFO  the registry holds ' + total + ' slots, as course() models; with the allowance of ' + ALLOW + ': ' + slotsOf(FULL));
  } else console.log('SKIP  comparing the course model with the registry (' + reg + ' is not on this computer)');
  const table = [], N = 40;
  let unread = 0;
  for (const name in PROFILES) {
    const r = makeRnd(4242); let sum = 0, top2 = 0, coarse = 0;
    for (let k = 0; k < N; k++) {
      const L = finished(FULL, PROFILES[name], r), extra = { 2: Array(PLACE).fill(1) };
      const code = C.encode(L.rec, L.how, extra), len = C.group(code).length, back = C.read(code);
      if (back.kind !== 'ok' || got(back) !== norm(L.rec, L.how, back.detail) || back.skipped.length || back.sections[2].join('') !== extra[2].join('')) unread++;
      sum += len; top2 = Math.max(top2, len); if (back.coarse) coarse++;
    }
    table.push([name, Math.floor(sum / N + 0.5), top2, coarse]);
  }
  for (const [name, mean, t, coarse] of table) console.log('INFO  finished course, ' + name + ': mean ' + mean + ', longest ' + t + ' characters as copied' + (coarse ? '; time in two steps in ' + coarse + ' of ' + N : ''));
  check(unread === 0, 'every finished-course sample reads back to its data at the detail level it was written with, its 125-bit section handed back in sections[2]', unread + ' differ');
  check(table.every(x => x[2] < 2000), 'a fully finished course (1,881 slots: the 1,721 before Phase 6 and 160 more, with the largest placement section) stays under 2,000 characters as copied, for every profile, the uniform one included', table.map(x => x[0] + ' ' + x[2]).join('; '));
  check(table.filter(x => ['steady', 'average', 'half measured', 'unmeasured', 'perfect'].includes(x[0])).every(x => x[3] === 0), 'the steady, average, half measured, unmeasured, and perfect profiles keep time in three steps');
  check(table.filter(x => ['erratic', 'uniform'].includes(x[0])).every(x => x[3] === N), 'the erratic and uniform profiles carry time in two steps, which keeps them under the limit');
  const today = makeRnd(7); let t0 = 0; for (let k = 0; k < 10; k++) { const L = finished(COURSE, PROFILES.average, today); t0 = Math.max(t0, C.group(C.encode(L.rec, L.how)).length); }
  console.log('INFO  finished course at the 1,721 slots before Phase 6, average profile: longest ' + t0 + ' characters as copied');
  // other shapes: a beginner, a learner half way, and the longest code any mix of states can make at these counts
  const partial = (C0, share, P, r) => { const L = finished(C0, P, r); for (const g in L.rec) { const n = Math.floor(L.rec[g].length * share); L.rec[g] = L.rec[g].slice(0, n).replace(/2/g, () => r() < 0.85 ? '2' : '1'); L.how[g] = L.how[g].slice(0, n).map((v, i) => L.rec[g][i] === '1' ? 1 + (v % 4) : v); } return L; };
  const rb = makeRnd(11), beg = partial(FULL, 0.15, PROFILES.average, rb), half = partial(FULL, 0.5, PROFILES.average, rb);
  console.log('INFO  beginner (15% of each tool): ' + C.group(C.encode(beg.rec, beg.how)).length + '; half way: ' + C.group(C.encode(half.rec, half.how)).length + ' characters as copied');
  let any = 0, anyBad = 0; const rm = makeRnd(99);
  for (const odds of [[0, .2, .8], [0, .1, .9], [0, .3, .7], [.1, .2, .7], [0, .5, .5], [1 / 3, 1 / 3, 1 / 3]]) for (let k = 0; k < 6; k++) {
    const L = mixed(FULL, odds, rm), code = C.encode(L.rec, L.how, { 2: Array(PLACE).fill(1) }), back = C.read(code);
    if (back.kind !== 'ok' || got(back) !== norm(L.rec, L.how, back.detail)) anyBad++;
    any = Math.max(any, C.group(code).length);
  }
  console.log('INFO  the longest code found for any mix of untouched, to retry, and right with even odds on every fact: ' + any + ' characters as copied');
  check(any < 2000 && anyBad === 0, 'random mixes of states and facts at these counts stay under 2,000 characters as copied, and each reads back', any + ' characters; ' + anyBad + ' differ');
  // the adversary at the 1,721 slots before Phase 6, at 1,783 (with Phase 6's 62 Capstone slots), and at the 1,881-slot
  // allowance
  console.log('INFO  the adversary\'s help classes come from ' + HELP.from);
  const adv = {};
  for (const [extra, slots] of [[0, '1,721'], [62, '1,783'], [ALLOW, '1,881']]) for (const any of [false, true]) {
    const a = adversaries(extra, PLACE, any); adv[extra + (any ? 'any' : '')] = a;
    console.log('INFO  adversary, ' + slots + ' slots, ' + (any ? 'every value' : 'values the tools produce') + ': the writer\'s longest ' + a.top + ' characters as copied (detail level ' + a.level + '); built at levels 1 to 4 whatever their length: ' + a.at.slice(1).join(', '));
  }
  check(Object.values(adv).every(a => !a.unread), 'every adversary code reads back to its data at the detail level it was written with', Object.values(adv).map(a => a.unread).join(', '));
  check(Object.values(adv).every(a => a.top < 2000), 'the adversary\'s codes stay under 2,000 characters as copied at 1,721, 1,783, and 1,881 slots, with the largest placement section, any mix of states included', Object.keys(adv).map(k => k + ' ' + adv[k].top).join('; '));
  check(adv[ALLOW + 'any'].stepped > 0 && adv[ALLOW].stepped > 0, 'at 1,881 slots some adversary codes pass 1,999 characters at level 3, values the tools produce among them, and the writer steps those down to level 4', adv[ALLOW].stepped + ' and ' + adv[ALLOW + 'any'].stepped + ' codes');
  // the proof
  const pr = {};
  for (const extra of [0, 62, ALLOW]) { pr[extra] = proof(countsWith(extra), PLACE); console.log('INFO  proof at detail level 4, ' + pr[extra].slots + ' slots: at most ' + pr[extra].copied + ' characters as copied (' + pr[extra].slot.toFixed(3) + ' bits a slot, models ' + pr[extra].models.toFixed(1) + ', framing ' + pr[extra].frame + ', stream at most ' + pr[extra].stream + ' bits)'); }
  check(pr[ALLOW].copied < 2000, 'proof: at detail level 4 every record of up to 1,881 slots (today\'s segments, 160 more slots, and a segment more of margin) with the 125-bit placement section stays under 2,000 characters as copied, whatever its digits and values', pr[ALLOW].copied + ' characters at most');
  let over = 0, seen = 0;
  for (const extra of [0, 62, ALLOW]) for (const L of adv[extra + 'any'].codes.concat(adv[extra].codes)) { seen++; if (lengthAt(L.rec, L.how, 4, PLACE) > pr[extra].copied) over++; }
  check(over === 0, 'proof: every adversary code built at level 4 measures at or under the bound', seen + ' codes, ' + over + ' over');
  // the worst case with Placement Check's largest real section (113 bits): the proof's bound, and the writer's longest
  // adversary code carrying that section, at 1,783 slots (today) and 1,881 (the allowance)
  const worst = {};
  for (const [extra, slots] of [[62, '1,783'], [ALLOW, '1,881']]) {
    const b = proof(countsWith(extra), FULLP.length);
    let top = 0, bad = 0;
    for (const L of adv[extra + 'any'].codes.concat(adv[extra].codes)) {
      const code = C.encode(L.rec, L.how, { 2: FULLP }), r = C.read(code);
      if (r.kind !== 'ok' || got(r) !== norm(L.rec, L.how, r.detail) || r.skipped.length || JSON.stringify(C.placeRead(r.sections[2])) !== JSON.stringify(C.placeRead(FULLP))) bad++;
      top = Math.max(top, C.group(code).length);
    }
    worst[extra] = { b: b.copied, top, bad };
    console.log('INFO  with the largest placement section (113 bits), ' + slots + ' slots: the proof bounds detail level 4 at ' + b.copied + ' characters as copied (' + pr[extra].copied + ' with the 125-bit reserve); the writer\'s longest adversary code is ' + top + ' characters');
  }
  check([62, ALLOW].every(x => worst[x].b <= pr[x].copied && worst[x].b < 2000 && worst[x].top < 2000 && !worst[x].bad), 'with a full 113-bit placement section, every record at 1,783 and 1,881 slots stays under 2,000 characters as copied (the proof\'s bound and the adversary\'s longest), and each adversary code reads back with its results',
    [62, ALLOW].map(x => 'bound ' + worst[x].b + ', longest ' + worst[x].top + (worst[x].bad ? ', ' + worst[x].bad + ' differ' : '')).join('; '));
  if (process.argv.includes('--table')) { console.log('\n| Learner | Mean | Longest | Time steps |\n| --- | --- | --- | --- |'); for (const [name, mean, t, coarse] of table) console.log('| ' + name + ' | ' + mean + ' | ' + t + ' | ' + (coarse === 0 ? 'three' : coarse === N ? 'two' : 'two in ' + coarse + ' of ' + N) + ' |'); }
}

// 7. Words: no rounding call (Math.floor(x + 0.5) does that job), and the kit's page-word check passes over the codec
{
  const rounding = new RegExp('Math\\.' + 'r' + 'ound');
  check(!rounding.test(src), 'the codec calls no Math rounding function by name');
  if (fs.existsSync(KIT)) {
    const py = fs.readFileSync(KIT, 'utf8'), m = py.match(/^BANNED = re\.compile\(((?:\s*r"[^"]*")+)\s*,\s*re\.I\)/m);
    if (m) {
      const words = new RegExp(m[1].match(/r"([^"]*)"/g).map(x => x.slice(2, -1)).join(''), 'i');
      check(!words.test(src), 'the codec passes the kit\'s page-word check', (src.match(words) || [''])[0]);
      check(!words.test(fs.readFileSync(__filename, 'utf8')), 'this test file passes it too', (fs.readFileSync(__filename, 'utf8').match(words) || [''])[0]);
    } else check(false, 'the kit\'s page-word check is readable', KIT);
  } else console.log('SKIP  the kit\'s page-word check (' + KIT + ' is not on this computer)');
}

console.log((fails ? 'FAILED' : 'PASSED') + ': ' + passes + ' passed, ' + fails + ' failed');
process.exit(fails ? 1 : 0);
