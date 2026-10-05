import assert from 'node:assert/strict';
import test from 'node:test';
import { captureEscapeStep, evaluateStackHighFidelity as evaluate, projectReferenceStack,
  normalizeProject, incrementalPulseSweep, composeBeam, makeCandidate, retentionAtTime,
  PROJECT_INPUT_LIMITS } from '../lib/onoa-core.js';

test('simultaneous capture/escape has a nonzero equilibrium and composes over time', () => {
  const capacity = 9, capture = .03, escape = .01, initial = .7;
  const equilibrium = capacity * capture / (capture + escape);
  assert.equal(captureEscapeStep(initial, capacity, 0, 0, 100), initial);
  assert.equal(captureEscapeStep(initial, capacity, capture, escape, 0), initial);
  assert.ok(Math.abs(captureEscapeStep(initial, capacity, capture, escape, 1e7) - equilibrium) < 1e-12);
  let split = initial;
  for (let i = 0; i < 12; i++) split = captureEscapeStep(split, capacity, capture, escape, 100 / 12);
  assert.ok(Math.abs(split - captureEscapeStep(initial, capacity, capture, escape, 100)) < 1e-12);
  assert.ok(captureEscapeStep(0, capacity, capture, escape, 1e-6) > 0);
  assert.equal(captureEscapeStep(0, capacity, 0, escape, 100), 0);
});

test('1 ns to 1 s programming converges instead of collapsing for pure and N-rich TOX', () => {
  for (const [geometry, nitrogen, pgmBiasV] of [['planar', 0, 21], ['cylinder', 0, 21], ['planar', 50, 15]]) {
    const stack = projectReferenceStack({}); stack.dtox.profileNAtPercent.fill(nitrogen);
    const times = [.001, 1, 10, 50, 100, 200, 500, 1000, 10000, 1e6];
    let previous = 0;
    for (const pgmPulseUs of times) {
      const p = { geometry, pgmBiasV, pgmPulseUs };
      const r = evaluate(stack, p), charge = r.physics.program.responseV;
      assert.ok(Number.isFinite(charge) && charge >= previous - 1e-4, `${geometry}/${nitrogen}/${pgmPulseUs}: ${previous} → ${charge}`);
      assert.ok(charge <= r.physics.program.cap.electronV + 1e-9);
      assert.ok(r.physics.program.trace.every(row => row.feedbackIterations <= 24));
      if ([10, 10000, 1e6].includes(pgmPulseUs)) {
        const refined = evaluate(stack, p, { programSteps: 48 }).physics.program.responseV;
        assert.ok(Math.abs(charge / refined - 1) < .015, 'bounded time-step refinement error');
      }
      previous = charge;
    }
    assert.ok(previous > 1, 'continuing injection must not disappear at long pulse widths');
  }
});

test('both retention endpoints respond to temperature without a shared cold clamp', () => {
  const stack = projectReferenceStack({}); let previousEarly = 101, previousLate = 101;
  for (const temperatureC of [-40, 0, 25, 65, 85, 105, 150, 200, 250]) {
    const { metrics: m } = evaluate(stack, { temperatureC });
    assert.ok(m.retention10sPct < previousEarly && m.retention10yPct < previousLate);
    assert.ok(m.retention10yPct < m.retention10sPct && m.retention10sPct < 100);
    assert.ok(m.retention10yPct > 0);
    assert.ok(Math.abs(retentionAtTime(m, 10) - m.mw10sV) < 1e-4);
    assert.ok(Math.abs(retentionAtTime(m, 315576000) - m.mw10yV) < 1e-4);
    const curve = [0, .001, 1, 10, 1e4, 1e8, 315576000].map(t => retentionAtTime(m, t));
    assert.ok(curve.every((q, i) => Number.isFinite(q) && q >= 0 && (!i || q <= curve[i - 1])));
    previousEarly = m.retention10sPct; previousLate = m.retention10yPct;
  }
});

test('TOX holes use the same trap level measured from VB, not the CB distance', () => {
  const stack = projectReferenceStack({}); stack.dtox.profileNAtPercent.fill(20);
  for (const bin of evaluate(stack, {}).physics.material.rows.filter(row => row.kind === 'dtox')) {
    assert.ok(Math.abs(bin.electronDepthEV + bin.holeDepthEV - bin.bandgapEV) < 1e-12);
    assert.ok(bin.holeDepthEV > bin.electronDepthEV);
  }
});

test('beam slots are distinct physical inputs before per-layer truncation', () => {
  const p = normalizeProject({}), a = projectReferenceStack(p), b = structuredClone(a);
  b.dtox.thicknessNm = 5;
  const originals = [makeCandidate('dtox', a, p), makeCandidate('dtox', b, p)].sort((a, b) => b.metrics.score - a.metrics.score);
  const best = originals[0], distinct = originals[1];
  const copies = Array.from({ length: 8 }, (_, i) => ({ ...best, id: `copy-${i}` }));
  const result = composeBeam([...copies, distinct], p, { perLayer: 2, beamWidth: 5 });
  assert.equal(result.results.length, 2);
  assert.ok(result.results.some(row => row.parentIds.includes(distinct.id)));
  assert.equal(result.results.filter(row => row.parentIds.some(id => id.startsWith('copy-'))).length, 1);
});

test('supported input bounds are explicit; unsupported ps/temperature/radius are not claimed as tested', () => {
  const p = normalizeProject({ radiusNm: 5, temperatureC: 300, pgmPulseUs: 1e-6, isppMaxV: 35 });
  assert.equal(p.radiusNm, PROJECT_INPUT_LIMITS.radiusNm[0]);
  assert.equal(p.temperatureC, PROJECT_INPUT_LIMITS.temperatureC[1]);
  assert.equal(p.pgmPulseUs, PROJECT_INPUT_LIMITS.pgmPulseUs[0]);
  assert.equal(p.isppMaxV, 30);
});

test('reported ISPP slope is the actual finite difference, without a forced unit ceiling', () => {
  const sweep = incrementalPulseSweep(projectReferenceStack({}), { isPulseStepV: .5 });
  const measured = Math.max(...sweep.program.slice(1).map((p, i) => Math.abs((p.deltaVthV - sweep.program[i].deltaVthV) / (p.gateV - sweep.program[i].gateV))));
  assert.ok(Math.abs(measured - sweep.maxIsppSlope.slopeVPerV) < 1e-5);
  assert.ok(sweep.maxIsppSlope.slopeVPerV > 1, 'do not hide an uncalibrated compact response by clipping the graph');
});
