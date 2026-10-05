import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeProject, projectReferenceStack, evaluateStackHighFidelity as evaluate,
  incrementalPulseSweep, scoreMetrics, scoreScreeningMetrics, paretoFlags, makeCandidate,
  rerankCandidates, createPackage, readPackage, importDtoxSnapshot, chargeScoreValue } from '../lib/onoa-core.js';
import { bipolarChargeStep, sourceCaptureWeights, gateElectronSupply } from '../lib/ers-transport.js';

const near = (a, b, tolerance = 1e-9) => assert.ok(Math.abs(a-b) <= tolerance, a+' vs '+b);
const reference = project => projectReferenceStack(project || {});

test('planar EOT remains compatible; effective EOT matches channel-area capacitance for graded cylinders', () => {
  const old = [];
  for (const radiusNm of [10,15,30,55,500]) {
    const p = {geometry:'cylinder',radiusNm}, stack = reference(p);
    stack.dtox.profileNAtPercent = Array.from({length:41},(_,i)=>i);
    const r = evaluate(stack,p);
    near(r.metrics.effectiveEotNm, 8.8541878128e-14*3.9/r.metrics.capacitanceFcm2*1e7, .000051);
    old.push(r.metrics.equivalentSiO2Nm);
    assert.ok(r.metrics.effectiveEotNm < r.metrics.equivalentSiO2Nm);
  }
  assert.ok(old.every(value=>value===old[0]));
  const p = evaluate(reference(),{geometry:'planar'}).metrics;
  assert.equal(p.effectiveEotNm,p.equivalentSiO2Nm);
});

test('evicting transient material grids preserves candidate physics and retained profiles', () => {
  const retained = [];
  for (let i=0;i<12;i++) {
    const stack=reference();stack.dtox.profileNAtPercent=Array(41).fill(i);
    retained.push(makeCandidate('dtox',stack,{}, {name:'Cache '+i}));
  }
  for (const candidate of [retained[0],retained[5],retained[11]]) {
    const again=evaluate(candidate.stack,candidate.project);
    assert.deepEqual(again.metrics,candidate.metrics);
    assert.deepEqual(again.stack.dtox.profileNAtPercent,candidate.stack.dtox.profileNAtPercent);
  }
});

test('bipolar local solver conserves neutralization, has bounded equilibrium and composes across zero', () => {
  for (const [q,ge,gh,escape] of [[2,.1,.4,.01],[-2,.5,.1,.03],[0,1e8,3e8,0],[3,0,0,.05]]) {
    let split=q;
    for(let i=0;i<48;i++) split=bipolarChargeStep(split,5,3,ge,gh,escape,100/48);
    near(split,bipolarChargeStep(q,5,3,ge,gh,escape,100),1e-10);
  }
  near(bipolarChargeStep(2,5,3,0,.5,0,2),1); // one hole neutralizes one electron
  near(bipolarChargeStep(-2,5,3,.5,0,0,2),-1);
  near(bipolarChargeStep(2,5,3,0,0,.1,1e7),0);
  near(bipolarChargeStep(0,5,3,1,2,0,1e7),-1.5);
  near(bipolarChargeStep(0,5,3,3,1,0,1e7),10/3);
  assert.equal(bipolarChargeStep(0,0,0,0,0,0,100),0);
});

test('injection direction is explicit for both carriers, not reversed by the word hole', () => {
  const bins=Array.from({length:11},(_,i)=>({zNm:i+.5,dzNm:1,electronCapacityCm2:1,holeCapacityCm2:1,electronDensityE18:1,holeDensityE18:1,electronDepthEV:.7,holeDepthEV:.7,energySigmaEV:.1}));
  const electrons=sourceCaptureWeights(bins,'electron','channel'), holes=sourceCaptureWeights(bins,'hole','channel'), gate=sourceCaptureWeights(bins,'electron','gate');
  assert.deepEqual(electrons,holes);
  assert.ok(holes[0]>holes.at(-1)); assert.ok(gate[0]<gate.at(-1));
  near(holes.reduce((s,v)=>s+v,0),1);
});

test('gate WKB recovers a single triangular FN barrier without double counting its exponent', () => {
  const phi=3, mass=.5, voltage=12, dz=.01;
  const material={rows:Array.from({length:1000},(_,i)=>({kind:'aloBox',zNm:(i+.5)*dz,dzNm:dz,electricalNm:dz/10,cboEV:phi-.65}))};
  const p=normalizeProject({geometry:'planar',gateElectronMassRelative:mass});
  const result=gateElectronSupply(material,p,voltage), field=voltage/(10e-7);
  near(result.action,10.246*Math.sqrt(mass)*2/3*phi**1.5/(voltage/10),1e-8);
  near(result.currentAcm2,1.54e-6*field**2/(mass*phi)*Math.exp(-result.action),1e-8);
  assert.equal(gateElectronSupply(material,p,0).currentAcm2,0);
  assert.equal(gateElectronSupply(material,{...p,gateInjectionScale:0},voltage).currentAcm2,0);
  assert.ok(gateElectronSupply(material,{...p,gateElectronBarrierOffsetEV:1.65},voltage).currentAcm2<result.currentAcm2);
});

test('gate reinjection suppresses ERS in a low-barrier thin-BOX sensitivity case', () => {
  const p={ctfDtoxThicknessNm:8,dtoxSioBoxThicknessNm:1,dtoxAloBoxThicknessNm:1,ersBiasV:-20,
    gateElectronBarrierOffsetEV:0,gateElectronMassRelative:.2};
  const stack=reference(p);stack.aloBox.profileSecondaryPercent=Array(11).fill(100);
  const off=evaluate(stack,{...p,gateInjectionScale:0}), on=evaluate(stack,p);
  assert.ok(on.metrics.fixedErsDeltaVthV>off.metrics.fixedErsDeltaVthV+.1);
  assert.ok(on.metrics.eraseDiagnostics.gateElectronCurrentAcm2>0);
  assert.equal(on.metrics.fixedPgmDeltaVthV,off.metrics.fixedPgmDeltaVthV);
  assert.equal(on.metrics.retention10yPct,off.metrics.retention10yPct);
  const harder=evaluate(stack,{...p,gateElectronBarrierOffsetEV:2});
  assert.ok(harder.metrics.fixedErsDeltaVthV<on.metrics.fixedErsDeltaVthV);
});

test('spatial ERS stays finite and within local capacities from 1 ns to 10 s', () => {
  for(const geometry of ['planar','cylinder'])for(const ersPulseUs of [.001,100,1e7]){
    const p={geometry,ersPulseUs}, r=evaluate(reference(p),p), er=r.physics.erase;
    near(er.signedOccupied.reduce((s,q)=>s+q,0),er.deltaVthV,1e-10);
    er.chargeBins.forEach((b,i)=>{
      const unit=1.602176634e-19/er.state.capacitanceFcm2*b.electronCoupling;
      const q=er.signedOccupied[i];
      assert.ok(Number.isFinite(q));
      assert.ok(q<=b.electronCapacityCm2*unit+1e-10);
      assert.ok(q>=-b.holeCapacityCm2*unit-1e-10);
    });
    assert.ok(er.trace.every(row=>row.feedbackIterations<=18));
    for(const key of ['electronCentroidNm','holeCentroidNm'])if(er.diagnostics[key]!==null)assert.ok(er.diagnostics[key]>=0&&er.diagnostics[key]<=22);
    const refined=evaluate(reference(p),p,{programSteps:48});
    assert.ok(Math.abs(r.metrics.fixedErsDeltaVthV-refined.metrics.fixedErsDeltaVthV)<.04);
  }
});

test('ISPE carries the spatial state and diagnostics through consecutive pulses', () => {
  const p={isppStartV:21,isppMaxV:21,ispeStartV:0,ispeMaxV:-25,isPulseStepV:1};
  const r=incrementalPulseSweep(reference(p),p);
  assert.equal(r.erase[0].deltaVthV,r.program.at(-1).deltaVthV);
  assert.equal(r.final.deltaVthV,r.erase.at(-1).deltaVthV);
  assert.ok(r.eraseDiagnostics.holeSheetCm2>0);
  assert.ok(r.eraseDiagnostics.holeCentroidNm>0);
});

test('Memory Window is optional and consistently changes score, normalized screening and Pareto', () => {
  const common={pgmRequiredV:20,ersRequiredV:20,pgmTargetReached:true,ersTargetReached:true,retention10yPct:85};
  const a={...common,mw0V:2.5,fixedPgmDeltaVthV:2.5,fixedErsDeltaVthV:-3.5,memoryWindowV:6};
  const b={...common,mw0V:2.8,fixedPgmDeltaVthV:2.8,fixedErsDeltaVthV:-.5,memoryWindowV:3.3};
  const rows=[{metrics:a},{metrics:b}];
  const pgm=normalizeProject(), window=normalizeProject({chargeScoreMode:'window'});
  assert.ok(scoreMetrics(a,pgm).score<scoreMetrics(b,pgm).score);
  assert.ok(scoreMetrics(a,window).score>scoreMetrics(b,window).score);
  assert.deepEqual(paretoFlags(rows,pgm),[false,true]);
  assert.deepEqual(paretoFlags(rows,window),[true,false]);
  const ranges=Object.fromEntries(['retention','pgm','ers','mw'].map(k=>[k,{min:0,max:10,span:10}]));
  ranges.retention={min:0,max:100,span:100};
  const s=m=>scoreScreeningMetrics(m,common,window,ranges);
  assert.ok(s(a).score>s(b).score);assert.equal(s(a).values.mw,6);
  assert.equal(chargeScoreValue(a,pgm),2.5);assert.equal(chargeScoreValue(a,window),6);
});

test('mode/target edits affect only ranking, while package and snapshot preserve gate settings', () => {
  const p=normalizeProject({chargeScoreMode:'window',memoryWindowTargetV:8,gateInjectionScale:.2,gateElectronBarrierOffsetEV:.8});
  const stack=reference(p), candidate=makeCandidate('onoa',stack,p), base=evaluate(stack,{...p,chargeScoreMode:'pgm'}).metrics;
  for(const key of ['fixedPgmDeltaVthV','fixedErsDeltaVthV','retention10yPct','mw0V','memoryWindowV'])assert.equal(candidate.metrics[key],base[key]);
  const imported=readPackage(createPackage(p,[candidate]));
  assert.equal(imported.project.chargeScoreMode,'window');assert.equal(imported.project.gateInjectionScale,.2);
  const reranked=rerankCandidates([candidate],{...p,chargeScoreMode:'pgm'});
  assert.equal(reranked[0].project.chargeScoreMode,'pgm');
  const snap={schema:'ctf-dtox-profile-lab/v1.0',state:{commonProject:p,geometry:p.geometry,controls:{radius:p.radiusNm,temp:p.temperatureC,vPgm:p.pgmBiasV,vErs:p.ersBiasV,tPgm:p.pgmPulseUs,tErs:p.ersPulseUs,dtoxT:4},profile:{nAtPercent:Array(41).fill(0)}}};
  const tox=importDtoxSnapshot(snap);
  assert.equal(tox[0].project.chargeScoreMode,'window');assert.equal(tox[0].project.gateInjectionScale,.2);
});
