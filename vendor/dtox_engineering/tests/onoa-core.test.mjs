import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import {
  PACKAGE_SCHEMA,
  PROFILE_LAYER_CONFIGS,
  PROFILE_SCREENING_PHYSICS_ENGINE,
  RANDOM_LAYER_SEED_BATCH,
  addRandomLayerSeeds,
  assembleStack,
  composeBeam,
  createPackage,
  evaluateBreakdown,
  evaluateStack,
  evaluateStackHighFidelity,
  incrementalPulseSweep,
  fineTuneStack,
  importDtoxSnapshot,
  newReferenceStack,
  normalizeProject,
  profileScreenSpaceSize,
  profileLayerDetails,
  projectReferenceStack,
  readPackage,
  refineLayerProfiles,
  sanitizeSelection,
  screenLayer,
  screenLayerProgressive,
} from "../lib/onoa-core.js";

test("shared electrostatics evaluates planar and cylinder stacks with finite KPIs", () => {
  const stack = newReferenceStack();
  const planar = evaluateStack(stack, normalizeProject({ geometry: "planar" }));
  const cylinder = evaluateStack(stack, normalizeProject({ geometry: "cylinder", radiusNm: 42 }));
  for (const result of [planar, cylinder]) {
    assert.ok(Number.isFinite(result.metrics.pgmRequiredV));
    assert.ok(Number.isFinite(result.metrics.ersRequiredV));
    assert.ok(result.metrics.retention10yPct > 0);
    assert.ok(result.metrics.mw0V >= 0);
    assert.ok(Object.values(result.metrics.voltageShares).every(Number.isFinite));
  }
  assert.notDeepEqual(planar.metrics.voltageShares, cylinder.metrics.voltageShares);
});

test("Project owns TOX pulse sweep and boundary-stack defaults", () => {
  const project = normalizeProject({
    isppStartV: 13, isppMaxV: 29, ispeStartV: -11, ispeMaxV: -28, isPulseStepV: 0.2,
    retentionStretchBeta: 0.45, pgmTargetVthV: 4.5, ersTargetVthV: -2.5,
    breakdownStrengthFactor: 1.2, breakdownSiO2MVcm: 11, breakdownSiONMVcm: 8.5,
    breakdownSiNMVcm: 13.5, breakdownAl2O3MVcm: 10.5, breakdownHfO2MVcm: 7,
    ctfDtoxThicknessNm: 4.8, ctfDtoxK: 4.15,
    dtoxTrapThicknessNm: 7.2, dtoxTrapK: 6.4,
    dtoxElectronTrapDensityE18: 34, dtoxElectronTrapLevelEV: 0.9,
    dtoxHoleTrapDensityE18: 17, dtoxHoleTrapLevelEV: 0.75,
    dtoxSioBoxThicknessNm: 7, dtoxSioBoxK: 4.1, dtoxAloBoxThicknessNm: 5.5, dtoxAloBoxK: 10.5,
  });
  assert.equal(project.isPulseStepV, 0.2);
  assert.equal(project.retentionStretchBeta, 0.45);
  assert.equal(project.pgmTargetVthV, 4.5);
  assert.equal(project.ersTargetVthV, -2.5);
  assert.equal(project.breakdownStrengthFactor, 1.2);
  assert.equal(project.breakdownSiONMVcm, 8.5);
  assert.equal(project.breakdownAl2O3MVcm, 10.5);
  assert.equal(project.ctfDtoxThicknessNm, 4.8);
  assert.equal(project.ctfDtoxK, 4.15);
  assert.equal(project.dtoxTrapThicknessNm, 7.2);
  assert.equal(project.dtoxElectronTrapDensityE18, 34);
  assert.equal(project.dtoxSioBoxThicknessNm, 7);
  assert.equal(project.dtoxAloBoxK, 10.5);
});

test("Project common screening and pulse-slope settings drive every profile Lab", () => {
  const project = normalizeProject({
    screeningDepth: "deep",
    screeningCoarseSeedCount: 52,
    screeningTrialsPerSeed: 600,
    screeningBeamWidth: 10,
    isPulseStepV: 0.5,
  });
  assert.equal(project.screeningCoarseSeedCount, 52);
  assert.equal(project.screeningTrialsPerSeed, 600);
  const sweep = incrementalPulseSweep(newReferenceStack(), project);
  assert.equal(sweep.physicsEngine, PROFILE_SCREENING_PHYSICS_ENGINE);
  assert.ok(sweep.program.length > 10);
  assert.ok(sweep.erase.length > 10);
  assert.ok(sweep.maxIsppSlope.slopeVPerV > 0);
  assert.ok(sweep.maxIspeSlope.slopeVPerV > 0);
});

test("Trap uses a 0 to 66.7 at-percent oxygen axis from SiN to SiO2", () => {
  const reference = newReferenceStack();
  assert.equal(PROFILE_LAYER_CONFIGS.trap.primary, "SiN");
  assert.equal(PROFILE_LAYER_CONFIGS.trap.secondaryEndpoint, "SiO₂");
  assert.equal(PROFILE_LAYER_CONFIGS.trap.compositionMaxPercent, 66.7);
  assert.ok(reference.trap.profileSecondaryPercent.every(value => value === 0));
  const pureSin = evaluateStack(reference, normalizeProject());
  const pureSio2Stack = newReferenceStack();
  pureSio2Stack.trap.profileSecondaryPercent.fill(66.7);
  const pureSio2 = evaluateStack(pureSio2Stack, normalizeProject());
  assert.ok(pureSin.stack.trap.k > pureSio2.stack.trap.k);
  assert.ok(pureSin.stack.trap.electronDensityE18 > pureSio2.stack.trap.electronDensityE18);
  assert.ok(Math.abs(pureSio2.stack.trap.averageSecondaryPercent - 66.7) < 1e-9);
});

test("Project Trap material anchors drive both Trap endpoints", () => {
  const project = normalizeProject({
    dtoxTrapK: 7.1,
    dtoxElectronTrapDensityE18: 41,
    dtoxElectronTrapLevelEV: 0.92,
    dtoxHoleTrapDensityE18: 22,
    dtoxHoleTrapLevelEV: 0.78,
    trapProfileAnchors: {
      primary: { cboEV: 2.35, vboEV: 1.95, energySigmaEV: 0.19 },
      secondary: { k: 4.15, cboEV: 3.4, vboEV: 4.7, electronDensityE18: 0.8, electronDepthEV: 1.2, holeDensityE18: 0.4, holeDepthEV: 1.1, energySigmaEV: 0.08 },
    },
  });
  const stack = projectReferenceStack(project);
  assert.equal(stack.trap.profileAnchors.primary.k, 7.1);
  assert.equal(stack.trap.profileAnchors.primary.cboEV, 2.35);
  assert.equal(stack.trap.profileAnchors.primary.energySigmaEV, 0.19);
  assert.equal(stack.trap.profileAnchors.secondary.k, 4.15);
  assert.equal(stack.trap.profileAnchors.secondary.cboEV, 3.4);
  stack.trap.profileSecondaryPercent.fill(66.7);
  const evaluated = evaluateStack(stack, project);
  assert.ok(Math.abs(evaluated.stack.trap.k - 4.15) < 1e-9);
  assert.ok(Math.abs(evaluated.stack.trap.cboEV - 3.4) < 1e-9);
});

test("Project SiO2 BOX anchors drive both endpoints and local EBD", () => {
  const project = normalizeProject({
    dtoxSioBoxK: 4.05,
    breakdownSiO2MVcm: 11,
    breakdownSiNMVcm: 14,
    breakdownStrengthFactor: 1.2,
    sioBoxProfileAnchors: {
      primary: { cboEV: 3.3, vboEV: 4.65, defectDensityE18: 0.03 },
      secondary: { k: 6.4, cboEV: 2.15, vboEV: 1.9, defectDensityE18: 0.4 },
    },
  });
  const stack = projectReferenceStack(project);
  assert.equal(stack.sioBox.profileAnchors.primary.k, 4.05);
  assert.equal(stack.sioBox.profileAnchors.primary.cboEV, 3.3);
  assert.equal(stack.sioBox.profileAnchors.secondary.k, 6.4);
  stack.sioBox.profileSecondaryPercent.fill(100);
  const evaluated = evaluateStack(stack, project);
  assert.ok(Math.abs(evaluated.stack.sioBox.k - 6.4) < 1e-9);
  assert.ok(Math.abs(evaluated.stack.sioBox.cboEV - 2.15) < 1e-9);
  const details = profileLayerDetails(stack, project, "sioBox");
  assert.equal(details.bins[0].appliedEbdMVcm, 16.8);
  assert.ok(details.bins.every(bin => Number.isFinite(bin.defectDensityE18) && Number.isFinite(bin.barrierRisk)));
});

test("HK BOX composition tunes bandgap, band offsets, traps, leakage, and retention", () => {
  const project = normalizeProject({
    dtoxAloBoxK: 9.4,
    aloBoxProfileAnchors: {
      primary: { bandgapEV: 6.6, cboEV: 2.9, vboEV: 3.7, electronDensityE18: 0.1, electronDepthEV: 1.1, holeDensityE18: 0.07, holeDepthEV: 1.15, energySigmaEV: 0.13, defectDensityE18: 0.1 },
      secondary: { k: 21, bandgapEV: 5.4, cboEV: 1.4, vboEV: 2.9, electronDensityE18: 0.42, electronDepthEV: 0.6, holeDensityE18: 0.25, holeDepthEV: 0.7, energySigmaEV: 0.24, defectDensityE18: 0.42 },
    },
  });
  const alStack = projectReferenceStack(project);
  const hfStack = projectReferenceStack(project);
  hfStack.aloBox.profileSecondaryPercent.fill(100);
  const al = evaluateStack(alStack, project);
  const hf = evaluateStack(hfStack, project);
  assert.ok(Math.abs(al.stack.aloBox.k - 9.4) < 1e-9);
  assert.ok(Math.abs(al.stack.aloBox.bandgapEV - (1.12 + 2.9 + 3.7)) < 1e-9);
  assert.equal(al.stack.aloBox.profileAnchors.primary.legacyReportedBandgapEV, 6.6);
  assert.ok(Math.abs(hf.stack.aloBox.k - 21) < 1e-9);
  assert.ok(Math.abs(hf.stack.aloBox.bandgapEV - (1.12 + 1.4 + 2.9)) < 1e-9);
  assert.ok(Math.abs(hf.stack.aloBox.cboEV - 1.4) < 1e-9);
  assert.ok(Math.abs(hf.stack.aloBox.electronDensityE18 - 0.42) < 1e-9);
  assert.ok(Math.abs(hf.stack.aloBox.holeDepthEV - 0.7) < 1e-9);
  assert.ok(hf.metrics.leakageAcm2 > al.metrics.leakageAcm2);
  assert.ok(hf.metrics.retention10yPct < al.metrics.retention10yPct);
  const details = profileLayerDetails(hfStack, project, "aloBox");
  assert.ok(details.bins.every(bin => [bin.bandgapEV, bin.cboEV, bin.vboEV, bin.electronDensityE18, bin.holeDensityE18, bin.defectDensityE18].every(Number.isFinite)));
});

test("legacy SiN-percent Trap candidates migrate without changing endpoint physics", () => {
  const legacy = newReferenceStack();
  delete legacy.trap.compositionBasis;
  legacy.trap.profileSecondaryPercent.fill(100);
  legacy.trap.profileAnchors = {
    primary: structuredClone(PROFILE_LAYER_CONFIGS.trap.anchors.secondary),
    secondary: structuredClone(PROFILE_LAYER_CONFIGS.trap.anchors.primary),
  };
  const migrated = evaluateStack(legacy, normalizeProject()).stack.trap;
  assert.ok(migrated.profileSecondaryPercent.every(value => value === 0));
  assert.equal(migrated.compositionBasis, PROFILE_LAYER_CONFIGS.trap.compositionBasis);
  assert.ok(Math.abs(migrated.k - PROFILE_LAYER_CONFIGS.trap.anchors.primary.k) < 1e-9);
  assert.ok(Math.abs(migrated.electronDensityE18 - PROFILE_LAYER_CONFIGS.trap.anchors.primary.electronDensityE18) < 1e-9);
});

test("Trap TOX boundary uses the Reference layer and accepts a selected TOX result", () => {
  const project = normalizeProject({ ctfDtoxThicknessNm: 5.2, ctfDtoxK: 4.2 });
  const fallback = projectReferenceStack(project);
  assert.equal(fallback.dtox.boundarySource, "reference-layer");
  assert.equal(fallback.dtox.thicknessNm, 5.2);
  assert.equal(fallback.dtox.k, 4.2);
  assert.ok(fallback.dtox.profileNAtPercent.every(value => value === 0));
  const dtox = newReferenceStack().dtox;
  dtox.thicknessNm = 3.7;
  dtox.profileNAtPercent = Array(38).fill(8.5);
  const selected = assembleStack({ dtox: { stack: { dtox } } }, project);
  assert.equal(selected.dtox.thicknessNm, 3.7);
  assert.equal(selected.dtox.avgNAtPercent, 8.5);
  assert.equal(selected.dtox.boundarySource, undefined);
});

test("Trap depth details expose linked 1-Angstrom local physics", () => {
  const project = normalizeProject();
  const stack = newReferenceStack();
  stack.trap.profileSecondaryPercent = stack.trap.profileSecondaryPercent.map((_, index, values) => 66.7 * index / (values.length - 1));
  const details = profileLayerDetails(stack, project, "trap");
  assert.equal(details.bins.length, stack.trap.profileSecondaryPercent.length);
  assert.equal(details.bins[0].depthA, 0);
  assert.equal(details.bins.at(-1).oxygenAtPercent, 66.7);
  assert.ok(details.bins.every(bin => Number.isFinite(bin.qwiV) && Number.isFinite(bin.pgmFieldMVcm)));
  assert.ok(details.emaxMVcm >= details.pgmFieldAverageMVcm);
});

test("ERS target uses a signed delta-Vth objective", () => {
  const stack = newReferenceStack();
  const oneVolt = evaluateStack(stack, normalizeProject({ ersTargetVthV: -1 }));
  const twoVolt = evaluateStack(stack, normalizeProject({ ersTargetVthV: -2 }));
  assert.ok(Number.isFinite(oneVolt.metrics.fixedErsDeltaVthV));
  assert.ok(oneVolt.metrics.fixedErsDeltaVthV <= 0);
  assert.ok(twoVolt.metrics.ersRequiredV >= oneVolt.metrics.ersRequiredV);
});

test("material limits remain scored technology targets and apply the editable 20-percent strength factor", () => {
  const stack = newReferenceStack();
  const safe = evaluateStack(stack, normalizeProject());
  const failed = evaluateStack(stack, normalizeProject({ pgmBiasV: 30 }));
  assert.equal(safe.metrics.operable, true);
  assert.equal(failed.metrics.operable, false);
  assert.equal(failed.metrics.breakdown, true);
  assert.ok(failed.metrics.score > 0);
  assert.equal(failed.metrics.currentMaterialReady, false);
  assert.equal(failed.metrics.materialTargetRequired, true);
  assert.ok(failed.metrics.materialDevelopmentTargets.some(target => !target.currentReady && target.improvementPct > 0));
  assert.ok(failed.metrics.breakdownLayers.includes("dtox") || failed.metrics.breakdownLayers.includes("sioBox"));
  assert.equal(failed.metrics.breakdownStrengthFactor, 1.2);
  const direct = evaluateBreakdown(stack, normalizeProject({ breakdownStrengthFactor: 2 }), 21, "TEST");
  assert.equal(direct.failed, false);
  assert.equal(direct.operation, "TEST");
});

test("each layer screener keeps forty diverse, ranked candidates and Pareto labels", () => {
  const project = normalizeProject();
  for (const kind of ["trap", "sioBox", "aloBox"]) {
    const deepProfiles = profileScreenSpaceSize(kind, project, {}, "deep");
    assert.ok(deepProfiles >= 34000 && deepProfiles < 35000, `${kind} should match the TOX-scale 34k search space`);
    const screened = screenLayer(kind, project, {}, "quick");
    assert.equal(screened.results.length, 40);
    assert.ok(screened.evaluatedCount >= 50);
    assert.ok(screened.uniqueCandidateCount >= 40);
    assert.deepEqual(screened.results.map(candidate => candidate.rank), Array.from({ length: 40 }, (_, index) => index + 1));
    assert.ok(screened.results.some(candidate => candidate.pareto));
    assert.ok(screened.results.every(candidate => candidate.kind === kind));
    assert.ok(screened.results.every(candidate => candidate.stack[kind].profileSecondaryPercent.length === Math.round(candidate.stack[kind].thicknessNm * 10) + 1));
    assert.ok(new Set(screened.results.map(candidate => candidate.stack[kind].profileFamily)).size >= 5);
    assert.ok(screened.results.every(candidate => candidate.selectionReason));
    assert.ok(screened.results.every(candidate => candidate.screeningMethod === "tox-equivalent-performance-rms-morphology-selection"));
    assert.ok(screened.results.every(candidate => candidate.metrics.physicsEngine === PROFILE_SCREENING_PHYSICS_ENGINE));
    assert.ok(screened.results.every(candidate => candidate.metrics.programTransientSteps === 12 && candidate.metrics.eraseTransientSteps === 12));
    assert.ok(screened.results.every(candidate => candidate.metrics.targetSearchIterations === 8 && candidate.metrics.localTransientBinCount > 0));
    assert.ok(screened.results.every(candidate => candidate.metrics.chargeFieldTrace.program.length === 12 && candidate.metrics.chargeFieldTrace.erase.length === 12));
    assert.ok(screened.results.every(candidate => Number.isFinite(candidate.metrics.chargeFieldTrace.program[0].boxWkbAction) && Number.isFinite(candidate.metrics.chargeFieldTrace.erase[0].boxWkbAction)));
    assert.ok(screened.results.every(candidate => Number.isFinite(candidate.metrics.modelScore)));
    assert.ok(screened.results.every(candidate => ["retention", "pgm", "ers", "mw"].every(key => Number.isFinite(candidate.metrics.scoreComponents[key]))));
    assert.ok(screened.results.slice(1).some(candidate => candidate.selectionRmsNovelty > 0 && candidate.selectionReason.includes("형태 novelty")));
    if (kind === "trap") assert.ok(screened.results.every(candidate => Math.max(...candidate.stack.trap.profileSecondaryPercent) <= 66.7));
  }
});

test("all profile Labs use a ten-thousand random-seed batch", async () => {
  assert.equal(RANDOM_LAYER_SEED_BATCH, 10000);
  const project = normalizeProject();
  for (const [kindIndex, kind] of ["trap", "sioBox", "aloBox"].entries()) {
    let state = 0xC7F100 + kindIndex * 7919;
    const random = () => ((state = (state * 1664525 + 1013904223) >>> 0) / 4294967296);
    const output = await addRandomLayerSeeds(kind, [], project, {}, { seedCount: 40, chunkSize: 1024 }, undefined, () => {}, random);
    assert.equal(output.cancelled, false);
    assert.equal(output.evaluatedCount, RANDOM_LAYER_SEED_BATCH);
    assert.equal(output.results.length, 40);
    assert.ok(output.results.every(candidate => candidate.metrics.physicsEngine === PROFILE_SCREENING_PHYSICS_ENGINE));
    assert.ok(output.results.every(candidate => candidate.stack[kind].profileFamily.startsWith("random-")));
    assert.ok(new Set(output.results.map(candidate => candidate.stack[kind].profileSecondaryPercent.join(","))).size >= 35);
  }
});

test("all three profile Labs publish smooth monotonic coarse progress and live ranks", async () => {
  const project = normalizeProject();
  for (const kind of ["trap", "sioBox", "aloBox"]) {
    const updates = [];
    const output = await screenLayerProgressive(kind, project, {}, "quick", { seedCount: 40, chunkSize: 14, previewEvery: 56 }, progress => updates.push(progress));
    assert.equal(output.cancelled, false);
    assert.ok(updates.length >= 4, `${kind} should yield multiple visible counter updates`);
    assert.ok(updates.every((update, index) => index === 0 || update.evaluatedCount >= updates[index - 1].evaluatedCount));
    assert.equal(updates.at(-1).evaluatedCount, output.evaluatedCount);
    assert.equal(updates.at(-1).percent, 100);
    assert.ok(updates.some(update => update.percent > 0 && update.percent < 100));
    assert.ok(updates.some(update => update.results.length > 0), `${kind} should expose a live ranked preview`);
  }
});

test("SiO2 BOX SiN profiles include WL escape and TAT retention loss in screening rank", () => {
  const project = normalizeProject();
  const pure = newReferenceStack();
  const nitrideRich = newReferenceStack();
  nitrideRich.sioBox.profileSecondaryPercent = nitrideRich.sioBox.profileSecondaryPercent.map(() => 100);
  const pureMetrics = evaluateStackHighFidelity(pure, project).metrics;
  const nitrideMetrics = evaluateStackHighFidelity(nitrideRich, project).metrics;
  assert.ok(nitrideMetrics.wlRetentionEscapeRateRatio > pureMetrics.wlRetentionEscapeRateRatio * 5);
  assert.ok(nitrideMetrics.retention10yPct < pureMetrics.retention10yPct - 40);
  const screened = screenLayer("sioBox", project, {}, "quick");
  assert.equal(screened.results[0].stack.sioBox.averageSecondaryPercent, 0);
  assert.ok(screened.results.some(candidate => candidate.metrics.wlRetentionScorePenalty > 0));
});

test("HK BOX HfO2 profiles pay Al2O3-referenced WL escape and TAT retention cost", () => {
  const project = normalizeProject();
  const alumina = newReferenceStack();
  const hafnia = newReferenceStack();
  hafnia.aloBox.profileSecondaryPercent = hafnia.aloBox.profileSecondaryPercent.map(() => 100);
  const aluminaMetrics = evaluateStackHighFidelity(alumina, project).metrics;
  const hafniaMetrics = evaluateStackHighFidelity(hafnia, project).metrics;
  assert.equal(aluminaMetrics.wlGateWeightedHfO2Fraction, 0);
  assert.equal(hafniaMetrics.wlGateWeightedHfO2Fraction, 1);
  assert.ok(hafniaMetrics.wlRetentionEscapeRateRatio > aluminaMetrics.wlRetentionEscapeRateRatio * 5);
  assert.ok(hafniaMetrics.retention10yPct < aluminaMetrics.retention10yPct - 30);
  const screened = screenLayer("aloBox", project, {}, "quick");
  assert.equal(screened.results[0].stack.aloBox.averageSecondaryPercent, 0);
  assert.ok(screened.results.some(candidate => candidate.metrics.wlRetentionScorePenalty > 0));
});

test("Trap retention follows stored-charge centroid rather than oxygen-composition centroid", () => {
  const project = normalizeProject();
  const channelSideNitride = newReferenceStack();
  const wlSideNitride = newReferenceStack();
  channelSideNitride.trap.profileSecondaryPercent = Array.from({ length: 100 }, (_, index) => index < 50 ? 0 : 66.7);
  wlSideNitride.trap.profileSecondaryPercent = [...channelSideNitride.trap.profileSecondaryPercent].reverse();
  const channelMetrics = evaluateStackHighFidelity(channelSideNitride, project).metrics;
  const wlMetrics = evaluateStackHighFidelity(wlSideNitride, project).metrics;
  assert.ok(Math.abs(channelMetrics.trapOAtPercent - wlMetrics.trapOAtPercent) < 1e-9);
  assert.ok(channelMetrics.trapCompositionCentroid > 0.7, "oxygen centroid should sit toward the WL side");
  assert.ok(channelMetrics.trapStoredChargeCentroid < 0.3, "stored charge should follow the SiN-rich channel side");
  assert.ok(wlMetrics.trapStoredChargeCentroid > 0.7, "mirrored SiN-rich region should move stored charge toward the WL side");
  // With the default thick oxide/HK barrier, the short TOX/channel escape path
  // dominates. Do not bake in the old assumption that the WL side is always worse.
  assert.ok(channelMetrics.trapChannelEscapeWkbAction < channelMetrics.trapGateEscapeWkbAction);
  assert.ok(channelMetrics.retention10yPct < wlMetrics.retention10yPct);
  assert.ok(channelMetrics.trapCentroidEscapeRateRatio > wlMetrics.trapCentroidEscapeRateRatio);
});

test("profile order changes full-stack physics even when average composition is equal", () => {
  const project = normalizeProject({ pgmBiasV: 10, ersBiasV: -10, breakdownStrengthFactor: 2, breakdownSiO2MVcm: 30, breakdownSiONMVcm: 30, breakdownSiNMVcm: 30, breakdownAl2O3MVcm: 30, breakdownHfO2MVcm: 30 });
  for (const kind of ["trap", "sioBox", "aloBox"]) {
    const forward = newReferenceStack();
    const reverse = newReferenceStack();
    const count = forward[kind].profileSecondaryPercent.length;
    const maxComposition = PROFILE_LAYER_CONFIGS[kind].compositionMaxPercent || 100;
    forward[kind].profileSecondaryPercent = Array.from({ length: count }, (_, index) => index / (count - 1) * Math.min(80, maxComposition));
    reverse[kind].profileSecondaryPercent = [...forward[kind].profileSecondaryPercent].reverse();
    const a = evaluateStackHighFidelity(forward, project);
    const b = evaluateStackHighFidelity(reverse, project);
    assert.ok(Math.abs(a.stack[kind].averageSecondaryPercent - b.stack[kind].averageSecondaryPercent) < 1e-9);
    assert.notEqual(a.metrics.score, b.metrics.score);
  }
});

test("local profile refinement preserves composition limits and material-specific forced boundaries", () => {
  const project = normalizeProject();
  for (const kind of ["trap", "sioBox", "aloBox"]) {
    const options = { maxSecondaryPercent: 35, forcedLeftPrimaryNm: 0.5, forcedRightPrimaryNm: 0.4, rounds: 1, segments: 5, stepPercent: 7 };
    const seeds = screenLayer(kind, project, {}, "quick", options).results.slice(0, 3);
    const output = refineLayerProfiles(kind, seeds, project, options);
    assert.equal(output.results.length, 3);
    assert.ok(output.evaluatedCount > 0);
    output.results.forEach(candidate => {
      const layer = candidate.stack[kind];
      const parent = seeds.find(seed => seed.id === candidate.parentIds[0]);
      const forcedValue = kind === "trap" ? PROFILE_LAYER_CONFIGS.trap.compositionMaxPercent : 0;
      assert.ok(layer.profileSecondaryPercent.slice(0, 5).every(value => value === forcedValue));
      assert.ok(layer.profileSecondaryPercent.slice(-4).every(value => value === forcedValue));
      assert.ok(Math.max(...layer.profileSecondaryPercent.slice(5, -4)) <= 35);
      assert.ok(parent);
      assert.ok(candidate.metrics.score >= parent.metrics.score - 1e-7);
    });
  }
});

test("imported layer candidates become boundary conditions for another lab", () => {
  const project = normalizeProject();
  const trap = screenLayer("trap", project, {}, "quick").results[0];
  const imported = { trap };
  const sio = screenLayer("sioBox", project, imported, "quick").results[0];
  assert.deepEqual(sio.stack.trap, trap.stack.trap);
  assert.notDeepEqual(sio.stack.sioBox, newReferenceStack().sioBox);
});

test("hierarchical beam composition avoids a full Cartesian product", () => {
  const project = normalizeProject();
  const library = [];
  for (const kind of ["trap", "sioBox", "aloBox"]) library.push(...screenLayer(kind, project, {}, "quick").results.slice(0, 4));
  const composed = composeBeam(library, project, { beamWidth: 12, perLayer: 4 });
  assert.equal(composed.results.length, 12);
  assert.ok(composed.evaluatedCount < 4 ** 4 + 100);
  assert.ok(composed.results.every(candidate => candidate.kind === "onoa"));
  assert.ok(composed.results[0].metrics.score >= composed.results.at(-1).metrics.score);
  assert.ok(composed.results.every(candidate => candidate.parentIds.length === 3));
  assert.ok(composed.results.every(candidate => candidate.parentIds.every(id => !id.startsWith("reference-"))));
});

test("beam preselection compares each layer candidate on the same Project reference boundaries", () => {
  const project = normalizeProject();
  const firstStack = newReferenceStack();
  const secondStack = newReferenceStack();
  firstStack.dtox.thicknessNm = 8;
  firstStack.dtox.profileNAtPercent = Array(81).fill(15);
  firstStack.sioBox.thicknessNm = 14;
  firstStack.aloBox.thicknessNm = 12;
  assert.ok(evaluateStack(firstStack, project).metrics.score < evaluateStack(secondStack, project).metrics.score);
  const composed = composeBeam([
    { id: "first-trap", kind: "trap", stack: firstStack },
    { id: "second-trap", kind: "trap", stack: secondStack },
  ], project, { beamWidth: 5, perLayer: 1 });
  assert.deepEqual(composed.results[0].parentIds, ["first-trap"]);
});

test("ONOA fine tuning preserves warm-start provenance and never lowers score", () => {
  const project = normalizeProject();
  const stack = newReferenceStack();
  const before = evaluateStack(stack, project);
  const tuned = fineTuneStack(stack, project, { rounds: 2, unlocked: ["trap", "sioBox"], parentIds: ["trap-a", "sio-a"] });
  assert.ok(tuned.metrics.score >= before.metrics.score);
  assert.deepEqual(tuned.parentIds, ["trap-a", "sio-a"]);
  assert.equal(tuned.trace.method, "alternating-block-coordinate-trust-region");
  assert.ok(tuned.trace.evaluations > 1);
});

test("ONOA fine tuning preserves a nonuniform TOX profile and its forced SiO2 boundaries", () => {
  const project = normalizeProject();
  const stack = newReferenceStack();
  stack.dtox.profileNAtPercent = Array.from({ length: 41 }, (_, index) => index / 4);
  stack.dtox.forcedChannelSiONm = 0.3;
  stack.dtox.forcedTrapSiONm = 0.2;
  const before = evaluateStack(stack, project);
  const tuned = fineTuneStack(stack, project, { rounds: 3, unlocked: ["dtox"] });
  const profile = tuned.stack.dtox.profileNAtPercent;
  const leftBins = Math.round(stack.dtox.forcedChannelSiONm / tuned.stack.dtox.thicknessNm * profile.length);
  const rightBins = Math.round(stack.dtox.forcedTrapSiONm / tuned.stack.dtox.thicknessNm * profile.length);
  assert.ok(tuned.metrics.score >= before.metrics.score);
  assert.equal(profile.length, Math.max(11, Math.round(tuned.stack.dtox.thicknessNm * 10) + 1));
  assert.ok(new Set(profile.map(value => value.toFixed(5))).size > 2);
  assert.ok(profile.slice(0, leftBins).every(value => value === 0));
  assert.ok(profile.slice(-rightBins).every(value => value === 0));
});

test("workspace selection accepts only existing candidates of the matching layer", () => {
  const trap = { id: "shared-id", kind: "trap", stack: { trap: newReferenceStack().trap } };
  const selected = sanitizeSelection({ dtox: "shared-id", trap: "shared-id", sioBox: "missing", aloBox: 42 }, [trap]);
  assert.deepEqual(selected, { dtox: "", trap: "shared-id", sioBox: "", aloBox: "" });
});

test("TOX v1 snapshot and ONOA package round-trip retain full profile data", () => {
  const snapshot = {
    schema: "ctf-dtox-profile-lab/v1.0",
    state: {
      geometry: "cylinder",
      controls: { dtoxT: 4, radius: 55, temp: 85, vPgm: 21, vErs: -20, tPgm: 10, tErs: 100, dtoxCapture: 8 },
      profile: { nAtPercent: Array.from({ length: 41 }, (_, index) => index / 10) },
    },
    computed: { current: {} },
    screening: { fineResults: [] },
  };
  const imported = importDtoxSnapshot(snapshot, normalizeProject());
  assert.equal(imported.length, 1);
  assert.equal(imported[0].stack.dtox.profileNAtPercent.length, 41);
  const data = createPackage(normalizeProject(), imported, { selected: { dtox: imported[0].id } });
  assert.equal(data.schema, PACKAGE_SCHEMA);
  const restored = readPackage(data, normalizeProject());
  assert.deepEqual(restored.candidates[0].stack.dtox.profileNAtPercent, imported[0].stack.dtox.profileNAtPercent);
  assert.equal(restored.workspace.selected.dtox, imported[0].id);
});

test("TOX snapshot import promotes the actual ranked best profile", () => {
  const snapshot = {
    schema: "ctf-dtox-profile-lab/v1.0",
    state: { controls: { dtoxT: 4 }, profile: { nAtPercent: Array(41).fill(0) } },
    screening: { fineResults: [
      { resultId: "rank-3", rank: 3, score: 92, profileNAtPercent: Array(41).fill(3) },
      { resultId: "rank-1", rank: 1, score: 96, profileNAtPercent: Array(41).fill(9) },
      { resultId: "rank-2", rank: 2, score: 94, profileNAtPercent: Array(41).fill(6) },
    ] },
  };
  const imported = importDtoxSnapshot(snapshot, normalizeProject());
  assert.equal(imported[0].rank, 1);
  assert.equal(imported[0].stack.dtox.avgNAtPercent, 9);
  assert.match(imported[0].name, /fine #1/);
});

test("integrated UI aligns TOX with the profile labs and exposes every coupled workspace", async () => {
  const [page, profileLab, styles, sharedStyles, layout, standaloneBuilder, bridge, html] = await Promise.all([
    readFile(new URL("../app/onoa-workbench.tsx", import.meta.url), "utf8"),
    readFile(new URL("../app/profile-layer-lab.tsx", import.meta.url), "utf8"),
    readFile(new URL("../app/globals.css", import.meta.url), "utf8"),
    readFile(new URL("../public/lab-shared.css", import.meta.url), "utf8"),
    readFile(new URL("../app/layout.tsx", import.meta.url), "utf8"),
    readFile(new URL("../scripts/build-standalone.mjs", import.meta.url), "utf8"),
    readFile(new URL("../public/dtox-workbench-bridge.js", import.meta.url), "utf8"),
    readFile(new URL("../public/ctf-dtox-simulator.html", import.meta.url), "utf8"),
  ]);
  const tabBlock = page.match(/const tabs:[\s\S]+?\n\];/)?.[0] || "";
  const orderedLabels = ["Project", "TOX Lab", "Trap Lab", "SiO₂ BOX Lab", "HK BOX Lab", "ONOA Fine Tuner", "Candidate Library", "Materials Constant", "N→Band / Trap 기준값", "JSON 붙여넣기", "Model basis"];
  for (const label of orderedLabels) assert.match(tabBlock, new RegExp(label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  for (let index = 1; index < orderedLabels.length; index++) assert.ok(tabBlock.indexOf(orderedLabels[index - 1]) < tabBlock.indexOf(orderedLabels[index]));
  assert.doesNotMatch(tabBlock, /key: "dtox", label: "TOX Lab", badge:/);
  assert.match(page, /ctf-dtox-simulator\.html/);
  assert.match(page, /function DtoxWorkspace/);
  assert.match(page, /ONOA_SET_DTOX_VIEW/);
  assert.match(page, /target\.__DTOX_SET_VIEW__\(view\)/);
  assert.match(page, /if \(!appliedDirectly\) target\?\.postMessage/);
  assert.match(page, /sanitizeSelection/);
  assert.match(page, /event\.source !== frame\?\.contentWindow/);
  assert.match(page, /setBeamResults\(\[\]\)/);
  assert.match(page, /activeTab === "dtoxJson" \? "json"/);
  assert.match(page, /hidden=\{!active\}/);
  assert.match(page, /GlobalConditions/);
  const globalBlock = page.match(/function GlobalConditions[\s\S]+?function ProjectPanel/)?.[0] || "";
  const projectBlock = page.match(/function ProjectPanel[\s\S]+?function ResultTable/)?.[0] || "";
  for (const key of ["geometry", "radiusNm", "temperatureC", "pgmBiasV", "pgmPulseUs", "pgmTargetVthV", "ersBiasV", "ersPulseUs", "ersTargetVthV"]) {
    assert.match(globalBlock, new RegExp(key));
    assert.doesNotMatch(projectBlock, new RegExp(key));
  }
  assert.doesNotMatch(projectBlock, /Device & pulse/);
  assert.match(projectBlock, /project-boundary-card/);
  assert.match(styles, /\.project-workspace \.number-field\{grid-template-columns:/);
  assert.match(page, /\(\["trap", "sioBox", "aloBox"\] as const\)\.map\(kind => <ProfileLayerLab key=\{kind\}/);
  assert.doesNotMatch(page, /includes\(tab\) && <ProfileLayerLab/);
  assert.ok([...profileLab.matchAll(/hidden=\{!active\}/g)].length >= 3, "each profile Lab must stay mounted and only toggle visibility");
  for (const key of ["isppStartV", "isppMaxV", "ispeStartV", "ispeMaxV", "isPulseStepV", "retentionStretchBeta", "pgmTargetVthV", "ersTargetVthV", "breakdownStrengthFactor", "breakdownSiO2MVcm", "breakdownSiONMVcm", "breakdownSiNMVcm", "breakdownAl2O3MVcm", "ctfDtoxThicknessNm", "ctfDtoxK", "dtoxTrapThicknessNm", "dtoxElectronTrapDensityE18", "dtoxSioBoxThicknessNm", "dtoxAloBoxThicknessNm"]) assert.match(page, new RegExp(key));
  assert.match(page, /CTF boundary stack defaults/);
  assert.match(page, /trap-boundary/);
  assert.match(page, /dtoxRequestedSelection/);
  assert.match(page, /Primary literature used for default anchors/);
  assert.match(page, /MATERIAL TARGET/);
  assert.match(page, /CURRENT-READY/);
  assert.doesNotMatch(page, /NO OPERATION/);
  assert.doesNotMatch(page, /현재 상태 → Library/);
  assert.match(page, /view === "lab" \? "dtox-lab-workspace"/);
  assert.doesNotMatch(page, /function DtoxWorkspace\(\{ onSnapshot/);
  assert.doesNotMatch(page, /TOX MODULE · LEGACY-PRESERVED/);
  assert.doesNotMatch(page, /현재 TOX v1\.0 전체 기능/);
  assert.doesNotMatch(page, /아래 Lab은 기존 계산·저장·screening 기능을 그대로 유지합니다/);
  for (const label of ["Profile editor", "ISPP \/ ISPE", "Retention", "Screening", "Material anchors", "Model basis"]) assert.match(profileLab, new RegExp(label));
  assert.match(profileLab, /evaluateStackHighFidelity\(workingStack, project\)/);
  assert.match(profileLab, /TOX-equivalent local-bin transient screening/);
  assert.match(profileLab, /12-step PGM\/ERS/);
  assert.match(profileLab, /8회 target-voltage solve/);
  assert.doesNotMatch(profileLab.match(/const tabs = \[[^\n]+/)?.[0] || "", /PGM \/ ERS/);
  const trapLayoutStart = profileLab.indexOf('if (kind === "trap") return');
  const trapLayoutEnd = profileLab.indexOf('if (kind === "sioBox") return', trapLayoutStart + 1);
  const trapLayout = profileLab.slice(trapLayoutStart, trapLayoutEnd);
  assert.ok(trapLayoutStart >= 0 && trapLayoutEnd > trapLayoutStart);
  assert.match(trapLayout, /className="lab-layout"/);
  assert.match(trapLayout, /<header className="lab-header"><div><div className="lab-eyebrow">\{copy\.eyebrow\}<\/div><h1 className="lab-title">\{copy\.title\}<\/h1><p className="lab-subtitle">/);
  assert.ok(trapLayout.indexOf('className="lab-sidebar"') < trapLayout.indexOf('className="lab-main"'));
  assert.match(trapLayout, /<ProfileLabKpiGroups kind=\{kind\} metrics=\{evaluated\.metrics\} referenceMetrics=\{primaryReference\.metrics\}/);
  for (const label of ["Trap profile controls", "Trap thickness", "Editor max O", "TOX-side forced SiO₂", "BOX-side forced SiO₂", "Full-stack boundary condition"]) assert.match(trapLayout, new RegExp(label));
  assert.ok(trapLayout.indexOf("<DepthInspector") < trapLayout.indexOf("Trap oxygen profile editor"));
  assert.ok(trapLayout.indexOf("Trap oxygen profile editor") < trapLayout.indexOf("Local band structure"));
  assert.match(trapLayout, /Trap available \/ occupied traps/);
  assert.match(trapLayout, /O profile screening/);
  assert.match(profileLab, /const trapTabs = tabs\.filter\(\(\[key\]\) => key !== "anchors" && key !== "basis"\)/);
  assert.doesNotMatch(trapLayout, /tab === "anchors"/);
  assert.doesNotMatch(trapLayout, /tab === "basis"/);
  assert.match(page, /<TrapMaterialAnchors project=\{project\} setProject=\{setProject\} \/>/);
  const sioLayoutStart = profileLab.indexOf('if (kind === "sioBox") return');
  const sioLayoutEnd = profileLab.indexOf('if (kind === "aloBox") return', sioLayoutStart + 1);
  const sioLayout = profileLab.slice(sioLayoutStart, sioLayoutEnd);
  assert.ok(sioLayoutStart >= 0 && sioLayoutEnd > sioLayoutStart);
  assert.match(sioLayout, /className="workspace profile-lab trap-dtox-lab sio-dtox-lab lab-shell"/);
  assert.match(sioLayout, /<header className="lab-header"><div><div className="lab-eyebrow">\{copy\.eyebrow\}<\/div><h1 className="lab-title">\{copy\.title\}<\/h1><p className="lab-subtitle">/);
  assert.match(sioLayout, /<ProfileLabKpiGroups kind=\{kind\} metrics=\{evaluated\.metrics\} referenceMetrics=\{primaryReference\.metrics\}/);
  for (const label of ["SiO₂ BOX profile controls", "Editor max SiN", "Trap-side forced SiO₂", "HK-side forced SiO₂", "Full-stack boundary condition"]) assert.match(sioLayout, new RegExp(label));
  assert.ok(sioLayout.indexOf("<DepthInspector") < sioLayout.indexOf("SiO₂ BOX composition profile editor"));
  assert.ok(sioLayout.indexOf("SiO₂ BOX composition profile editor") < sioLayout.indexOf("Local band structure"));
  assert.match(sioLayout, /BOX available \/ occupied traps/);
  assert.match(sioLayout, /<TrapDistributionChart/);
  assert.match(sioLayout, /SiN profile screening/);
  assert.doesNotMatch(sioLayout, /tab === "anchors"/);
  assert.doesNotMatch(sioLayout, /tab === "basis"/);
  assert.match(page, /<SioBoxMaterialAnchors project=\{project\} setProject=\{setProject\} \/>/);
  const hkLayoutStart = profileLab.indexOf('if (kind === "aloBox") return');
  const hkLayoutEnd = profileLab.indexOf('return null;', hkLayoutStart + 1);
  const hkLayout = profileLab.slice(hkLayoutStart, hkLayoutEnd);
  assert.ok(hkLayoutStart >= 0 && hkLayoutEnd > hkLayoutStart);
  assert.match(hkLayout, /className="workspace profile-lab trap-dtox-lab hk-dtox-lab lab-shell"/);
  assert.match(hkLayout, /<header className="lab-header"><div><div className="lab-eyebrow">\{copy\.eyebrow\}<\/div><h1 className="lab-title">HK BOX · Al₂O₃ \/ HfAlO \/ HfO₂<\/h1><p className="lab-subtitle">/);
  assert.match(hkLayout, /<ProfileLabKpiGroups kind=\{kind\} metrics=\{evaluated\.metrics\} referenceMetrics=\{primaryReference\.metrics\}/);
  for (const label of ["HK BOX profile controls", "Editor max HfO₂", "SiO₂-side forced Al₂O₃", "Gate-side forced Al₂O₃", "Full-stack boundary condition"]) assert.match(hkLayout, new RegExp(label));
  assert.ok(hkLayout.indexOf("<DepthInspector") < hkLayout.indexOf("HK BOX composition profile editor"));
  assert.ok(hkLayout.indexOf("HK BOX composition profile editor") < hkLayout.indexOf("Local bandgap / band structure"));
  assert.match(hkLayout, /HK BOX available \/ occupied traps/);
  assert.match(hkLayout, /<TrapDistributionChart/);
  assert.match(hkLayout, /HfO₂ profile screening/);
  assert.doesNotMatch(hkLayout, /tab === "anchors"/);
  assert.doesNotMatch(hkLayout, /tab === "basis"/);
  assert.match(page, /<HkBoxMaterialAnchors project=\{project\} setProject=\{setProject\} \/>/);
  assert.match(page, /className="model-basis-hub"/);
  assert.match(page, /TOX model basis/);
  assert.match(page, /Trap model basis/);
  assert.match(page, /SiO₂ BOX model basis/);
  assert.match(page, /HK BOX model basis/);
  assert.match(page, /<ToxModelBasis \/>/);
  assert.match(page, /<TrapModelBasis \/>/);
  assert.match(page, /<SioBoxModelBasis \/>/);
  assert.match(page, /<HkBoxModelBasis \/>/);
  const dtoxWorkspace = page.match(/function DtoxWorkspace[\s\S]+?function OnoaLab/)?.[0] || "";
  assert.equal([...dtoxWorkspace.matchAll(/<iframe id="dtox-frame"/g)].length, 1, "TOX must retain one mounted iframe while Model basis switches instantly");
  assert.match(dtoxWorkspace, /<iframe id="dtox-frame" hidden=\{view === "basis"\}/);
  assert.doesNotMatch(dtoxWorkspace, /basisLayer === "dtox" \? <iframe/);
  assert.match(profileLab, /function ModelBasisPanel/);
  assert.match(profileLab, /className="tox-model-basis"/);
  assert.match(profileLab, /POINTS · 1 Å/);
  assert.match(profileLab, /Trap Layer · SiN \/ SiON \/ SiO₂/);
  assert.match(profileLab, /66\.7 at\.% O/);
  assert.match(profileLab, /Depth Inspector/);
  assert.match(profileLab, /Trap available \/ occupied traps/);
  assert.match(profileLab, /TOX Reference layer · pure SiO₂/);
  assert.doesNotMatch(profileLab, /Project pure SiO₂ fallback/);
  assert.match(profileLab, /300/);
  assert.match(profileLab, /screeningInputSignature/);
  assert.match(profileLab, /screeningGeneration/);
  assert.match(profileLab, /selection reason/i);
  assert.match(profileLab, /local refinement/i);
  assert.match(profileLab, /Maximum ISPP slope/);
  assert.match(profileLab, /Maximum ISPE slope/);
  assert.match(profileLab, /ScreeningProfileChart/);
  assert.match(profileLab, /TOX-equivalent local-bin transient screening:/);
  assert.match(profileLab, /pl-screen-progress/);
  assert.match(profileLab, /완료 결과 재평가·재순위/);
  assert.match(profileLab, /onClick=\{stopScreening\}/);
  assert.match(profileLab, /visibleScreenResults = screeningBusy && screenPreview\.length \? screenPreview : results/);
  assert.match(profileLab, /Performance 68% \+ full-profile RMS 22% \+ morphology 10%/);
  assert.match(profileLab, /expanded peak families → diversity seeds → complex refinement/);
  assert.match(profileLab, /Selection reason/);
  assert.match(profileLab, /Technology target/);
  assert.match(profileLab, /Seed\/current RMS/);
  assert.match(projectBlock, /Common profile screening/);
  for (const key of ["screeningDepth", "screeningDiversityRmsPercent", "screeningCoarseSeedCount", "screeningLocalRounds", "screeningShoulderSpanPercent", "screeningPolishStepPercent", "screeningTrialsPerSeed", "screeningJitterPercent", "screeningJointPoints", "screeningBeamWidth"]) assert.match(projectBlock, new RegExp(key));
  for (const chartContract of ["LabCanvas.render", "function BandChart", "function TrapDistributionChart", 'mode="band"']) assert.ok(profileLab.includes(chartContract));
  const profileEditor = profileLab.slice(profileLab.indexOf("function ProfileEditor"), profileLab.indexOf("function BandChart"));
  assert.match(profileEditor, /<canvas ref=\{canvasRef\}/);
  assert.doesNotMatch(profileEditor, /<svg/);
  for (const dtoxGraphToken of ["devicePixelRatio", "ResizeObserver", "requestAnimationFrame", "setPointerCapture", "#5e829522", "#5aa7ff20", "#04101aea", "margin = \{ l: 55, r: 16, t: 18, b: 36 \}"]) assert.match(profileEditor, new RegExp(dtoxGraphToken.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  for (const accent of ["#f59e0b", "#60a5fa", "#a78bfa"]) assert.match(profileLab, new RegExp(accent));
  assert.match(styles, /\.pl-profile-chart canvas\{display:block;width:100%;height:285px/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab \.pl-profile-chart canvas\{height:300px\}/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab \.pl-screen-progress/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab \.pl-screen-table table\{min-width:1780px\}/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab \.pl-screen-chart \.live-label/);
  assert.match(styles, /\.dtox-lab-workspace\{grid-template-rows:minmax\(0,1fr\)\}/);
  assert.match(styles, /\.content\{min-width:0;overflow:auto;container-type:inline-size\}/);
  assert.match(styles, /\.profile-lab\.trap-dtox-lab\{[^}]*width:100%;max-width:1600px;margin:0 auto;padding:22px[^}]*font-size:calc\(16px \+ 1pt\)\}/);
  assert.match(sharedStyles, /\.lab-header\s*\{[\s\S]*?margin-bottom: 17px/);
  assert.match(sharedStyles, /\.lab-eyebrow::before\s*\{[\s\S]*?width: 24px/);
  assert.match(sharedStyles, /\.lab-title\s*\{[\s\S]*?3cqw/);
  assert.match(sharedStyles, /\.lab-subtitle\s*\{[\s\S]*?margin: 0/);
  assert.match(sharedStyles, /\.lab-layout\s*\{[\s\S]*?grid-template-columns: 340px minmax\(0, 1fr\)/);
  assert.match(sharedStyles, /:root\s*\{\s*color-scheme: dark/);
  assert.match(sharedStyles, /--lab-border: #172d40/);
  assert.match(sharedStyles, /\.lab-main\s*\{[\s\S]*?border: 1px solid var\(--lab-border\)/);
  assert.doesNotMatch(sharedStyles, /border[^;]*var\(--line\)/);
  assert.match(sharedStyles, /\.lab-kpi-title\s*\{/);
  assert.doesNotMatch(sharedStyles, /\.lab-kpi-title::after/);
  assert.match(sharedStyles, /\.lab-main \.lab-tabbar\s*\{/);
  assert.match(sharedStyles, /\.lab-main \.lab-tabbar > \.lab-tab\s*\{/);
  assert.match(sharedStyles, /\.lab-kpi-note-line\s*\{/);
  assert.match(profileLab, /function TargetVoltageNote/);
  assert.match(profileLab, /target \{compactSigned\(targetVthV\)\} V: \{targetVoltageText/);
  assert.match(profileLab, /save \{targetSavingText/);
  assert.match(profileLab, /stack\[kind\]\.profileSecondaryPercent = applyMask\(/);
  assert.match(profileLab, /const forcedCompositionPercent = kind === "trap" \? compositionMax : 0/);
  assert.match(sharedStyles, /@container lab-shell \(max-width: 980px\)/);
  assert.match(layout, /import "\.\.\/public\/lab-shared\.css"/);
  assert.match(standaloneBuilder, /labSharedSource/);
  assert.match(standaloneBuilder, /lab-shared\.css/);
  assert.match(styles, /grid-template-columns:repeat\(6,minmax\(0,1fr\)\)/);
  assert.match(styles, /\.trap-performance-grid \.pl-lineplot svg\{height:600px\}/);
  assert.match(styles, /\.material-trap-anchors/);
  assert.match(styles, /\.model-basis-hub/);
  assert.match(styles, /\.profile-lab\.sio-dtox-lab \.box-defect-chart \.defect/);
  assert.match(styles, /\.profile-lab\.hk-dtox-lab \.pl-band-chart \.bandgap-line/);
  assert.match(styles, /\.profile-lab\.hk-dtox-lab \.hk-trap-chart \.electron/);
  assert.match(bridge, /ONOA_REQUEST_DTOX_SNAPSHOT/);
  assert.match(bridge, /ONOA_DTOX_SNAPSHOT/);
  assert.match(bridge, /event\.source !== window\.parent/);
  assert.match(bridge, /ONOA_APPLY_GLOBAL_CONDITIONS/);
  assert.match(bridge, /ONOA_SET_DTOX_VIEW/);
  assert.match(bridge, /__DTOX_PENDING_PROJECT__/);
  assert.match(bridge, /__DTOX_FLUSH_PROJECT_SYNC__/);
  assert.match(bridge, /__DTOX_PROJECT_SYNC__/);
  assert.match(bridge, /__DTOX_PENDING_VIEW__/);
  assert.match(bridge, /__DTOX_FLUSH_VIEW_SYNC__/);
  for (const key of ["isppStartV", "isppMaxV", "ispeStartV", "ispeMaxV", "isPulseStepV", "breakdownStrengthFactor", "breakdownSiO2MVcm", "breakdownSiONMVcm", "breakdownSiNMVcm", "breakdownAl2O3MVcm", "dtoxTrapThicknessNm", "dtoxElectronTrapDensityE18", "dtoxHoleTrapDensityE18", "dtoxSioBoxThicknessNm", "dtoxAloBoxThicknessNm"]) assert.match(html, new RegExp(`${key}`));
  assert.doesNotMatch(page, /v1\.0 JSON 가져오기/);
  assert.doesNotMatch(page, /독립 실행본 다운로드/);
  assert.match(page, /ONOA_DTOX_READY/);
  assert.match(html, /dtox-workbench-bridge\.js/);
  assert.match(html, /data-workspace-view="lab"/);
  assert.match(html, /function setDtoxWorkspaceView/);
  assert.match(html, /window\.__DTOX_SET_VIEW__/);
  assert.match(html, /TUNNEL PROFILE ENGINEERING/);
  assert.doesNotMatch(html, /DIELECTRIC-TUNNEL PROFILE ENGINEERING/);
  assert.match(html, /TOX Layer · SiO₂ \/ SiON \/ SiN/);
  assert.match(html, /두께 방향 질소 조성을 1 Å bin으로 분할하고 local k·band·trap·charge를 PGM·ERS·retention의 full-stack KPI에 연결합니다/);
  assert.doesNotMatch(html, /Compact physics workspace · v1\.0/);
  for (const id of ["depthMode", "depthUnpin", "diDepth", "diComposition", "diBand", "diField", "diTrap", "diCharge"]) assert.match(html, new RegExp(`id="${id}"`));
  assert.doesNotMatch(profileLab, /Calibration boundary/);
});
