import { bipolarChargeStep, sourceCaptureWeights, gateElectronSupply } from './ers-transport.js';

export const MODEL_VERSION = "onoa-workbench/2.3.0";
export const PACKAGE_SCHEMA = "onoa-candidate-package/v1.0";
export const RANDOM_LAYER_SEED_BATCH = 10000;
export const PROFILE_SCREENING_PHYSICS_ENGINE = "ctf-shared-local-bin-transient-wkb/v6";

// Supported compact-model input domain, also used by the top-level UI.
export const PROJECT_INPUT_LIMITS = Object.freeze({
  radiusNm: [10, 500], temperatureC: [-40, 250],
  pgmPulseUs: [0.001, 1e7], ersPulseUs: [0.001, 1e7],
});

const EPS0 = 8.8541878128e-14;
const Q = 1.602176634e-19;
const YEAR_S = 365.25 * 24 * 3600;

export const LAYER_META = {
  dtox: { label: "TOX", short: "T", color: "#2dd4bf" },
  trap: { label: "Trap", short: "T", color: "#f59e0b" },
  sioBox: { label: "SiO₂ BOX", short: "O", color: "#60a5fa" },
  aloBox: { label: "Al₂O₃ BOX", short: "A", color: "#a78bfa" },
  onoa: { label: "ONOA", short: "Σ", color: "#f472b6" },
};

export const PROFILE_LAYER_CONFIGS = Object.freeze({
  trap: {
    primary: "SiN", secondary: "O", secondaryEndpoint: "SiO₂", compositionMaxPercent: 66.7,
    forcedBoundarySecondaryPercent: 66.7,
    compositionBasis: "oxygen_at_percent_in_silicon_nitride", profileKey: "profileSecondaryPercent", defaultSecondaryPct: 0,
    thicknessRangeNm: [4, 10],
    anchors: {
      primary: { k: 6, cboEV: 2.05, vboEV: 1.83, electronDensityE18: 30, electronDepthEV: 0.8, holeDensityE18: 15, holeDepthEV: 0.7, energySigmaEV: 0.16, defectDensityE18: 0.2 },
      secondary: { k: 3.9, cboEV: 3.15, vboEV: 4.53, electronDensityE18: 0.05, electronDepthEV: 0.25, holeDensityE18: 0.02, holeDepthEV: 0.25, energySigmaEV: 0.06, defectDensityE18: 0.01 },
    },
  },
  sioBox: {
    primary: "SiO₂", secondary: "SiN", profileKey: "profileSecondaryPercent", defaultSecondaryPct: 0,
    thicknessRangeNm: [4, 10],
    anchors: {
      primary: { k: 3.9, cboEV: 3.15, vboEV: 4.53, defectDensityE18: 0.04 },
      secondary: { k: 6, cboEV: 2.05, vboEV: 1.83, defectDensityE18: 0.32 },
    },
  },
  aloBox: {
    primary: "Al₂O₃", secondary: "HfO₂", profileKey: "profileSecondaryPercent", defaultSecondaryPct: 0,
    thicknessRangeNm: [3, 9],
    anchors: {
      primary: { k: 9, bandgapEV: 7.52, cboEV: 2.8, vboEV: 3.6, electronDensityE18: 0.12, electronDepthEV: 1.05, holeDensityE18: 0.08, holeDepthEV: 1.1, energySigmaEV: 0.14, defectDensityE18: 0.12 },
      secondary: { k: 20, bandgapEV: 5.62, cboEV: 1.5, vboEV: 3.0, electronDensityE18: 0.38, electronDepthEV: 0.65, holeDensityE18: 0.22, holeDepthEV: 0.75, energySigmaEV: 0.22, defectDensityE18: 0.38 },
    },
  },
});

export const DEFAULT_TOX_ANCHORS = [
  [0,8.8,3.15,4.53,3.9,16,1.2],[9.090909,7.85,2.95,3.78,4.7,18.2,1.05],
  [20,6.85,2.65,3.08,5.6,19.2,.9],[33.333333,5.85,2.35,2.38,6.5,19.5,.82],[50,5,2.05,1.83,7.2,19,1],
].map(([nAtPercent,egEV,cboEV,vboEV,dielectricConstant,log10TrapDensityCm3,trapLevelBelowCbEV])=>({nAtPercent,egEV,cboEV,vboEV,dielectricConstant,log10TrapDensityCm3,trapLevelBelowCbEV}));
export function normalizeToxAnchors(rows) {
  const keys=['nAtPercent','egEV','cboEV','vboEV','dielectricConstant','log10TrapDensityCm3','trapLevelBelowCbEV'];
  if(!Array.isArray(rows)||rows.length<2||rows.length>51||rows.some(r=>!Number.isFinite(+r.nAtPercent)))return clone(DEFAULT_TOX_ANCHORS);
  const ranges=[[0,50],[.1,15],[.05,10],[.05,10],[1,50],[10,23],[.01,5]];
  const result=rows.map(r=>Object.fromEntries(keys.map((k,i)=>[k,clamp(r[k]!==null&&r[k]!==undefined&&Number.isFinite(+r[k])?+r[k]:dtoxAnchorValue({bandTrapAnchors:DEFAULT_TOX_ANCHORS},+r.nAtPercent,k,DEFAULT_TOX_ANCHORS[0][k]),...ranges[i])]))).sort((a,b)=>a.nAtPercent-b.nAtPercent);
  return result.some((r,i)=>i&&r.nAtPercent<=result[i-1].nAtPercent)?clone(DEFAULT_TOX_ANCHORS):result;
}

export const defaultProject = Object.freeze({
  name: "ONOA development project",
  geometry: "planar",
  radiusNm: 55,
  temperatureC: 85,
  pgmBiasV: 21,
  ersBiasV: -20,
  pgmPulseUs: 10,
  ersPulseUs: 100,
  isppStartV: 0,
  isppMaxV: 30,
  ispeStartV: 0,
  ispeMaxV: -30,
  isPulseStepV: 0.1,
  retentionStretchBeta: 0.4,
  pgmTargetVthV: 4,
  ersTargetVthV: -2,
  breakdownStrengthFactor: 1.2,
  breakdownSiO2MVcm: 10.5,
  breakdownSiONMVcm: 8.1,
  breakdownSiNMVcm: 13,
  breakdownAl2O3MVcm: 10,
  breakdownHfO2MVcm: 6.5,
  ctfDtoxThicknessNm: 4,
  ctfDtoxK: 3.9,
  dtoxTrapThicknessNm: 6.5,
  dtoxTrapK: 6,
  dtoxElectronTrapDensityE18: 30,
  dtoxElectronTrapLevelEV: 0.8,
  dtoxHoleTrapDensityE18: 15,
  dtoxHoleTrapLevelEV: 0.7,
  dtoxSioBoxThicknessNm: 6.5,
  dtoxSioBoxK: 3.9,
  dtoxAloBoxThicknessNm: 5,
  dtoxAloBoxK: 10,
  toxBandTrapAnchors: DEFAULT_TOX_ANCHORS,
  trapProfileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.trap.anchors),
  sioBoxProfileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.sioBox.anchors),
  aloBoxProfileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.aloBox.anchors),
  retentionTargetPct: 85,
  mwTargetV: 5,
  chargeScoreMode: "pgm",
  memoryWindowTargetV: 6,
  gateElectronBarrierOffsetEV: 0.65,
  gateElectronMassRelative: 0.5,
  gateInjectionScale: 1,
  voltageCeilingV: 30,
  screeningDepth: "deep",
  screeningDiversityRmsPercent: 2,
  screeningCoarseSeedCount: 40,
  screeningLocalRounds: 2,
  screeningShoulderSpanPercent: 30,
  screeningPolishStepPercent: 0.25,
  screeningTrialsPerSeed: 2000,
  screeningJitterPercent: 0.2,
  screeningJointPoints: 6,
  screeningBeamWidth: 8,
  weights: { pgm: 1, ers: 1, retention: 1, mw: 1 },
});

export const defaultStack = Object.freeze({
  dtox: {
    thicknessNm: 4,
    avgNAtPercent: 0,
    profileNAtPercent: Array(41).fill(0),
    k: 3.9,
    cboEV: 3.15,
    vboEV: 4.53,
    capturePct: 8,
    bandTrapAnchors: DEFAULT_TOX_ANCHORS,
    forcedChannelSiONm: 0,
    forcedTrapSiONm: 0,
  },
  trap: {
    thicknessNm: 6.5,
    k: 6,
    electronDensityE18: 30,
    electronDepthEV: 0.8,
    holeDensityE18: 15,
    holeDepthEV: 0.7,
    captureCrossSectionCm2: 1e-15,
    energySigmaEV: 0.16,
    profileSecondaryPercent: Array(66).fill(0),
    profileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.trap.anchors),
    compositionBasis: PROFILE_LAYER_CONFIGS.trap.compositionBasis,
    forcedLeftPrimaryNm: 0,
    forcedRightPrimaryNm: 0,
  },
  sioBox: {
    thicknessNm: 6.5,
    k: 3.9,
    cboEV: 3.15,
    vboEV: 4.53,
    defectDensityE18: 0.04,
    profileSecondaryPercent: Array(66).fill(0),
    profileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.sioBox.anchors),
    forcedLeftPrimaryNm: 0,
    forcedRightPrimaryNm: 0,
  },
  aloBox: {
    thicknessNm: 5,
    k: 9,
    bandgapEV: 7.52,
    cboEV: 2.8,
    vboEV: 3.6,
    electronDensityE18: 0.12,
    electronDepthEV: 1.05,
    holeDensityE18: 0.08,
    holeDepthEV: 1.1,
    energySigmaEV: 0.14,
    defectDensityE18: 0.12,
    profileSecondaryPercent: Array(51).fill(0),
    profileAnchors: cloneAnchors(PROFILE_LAYER_CONFIGS.aloBox.anchors),
    forcedLeftPrimaryNm: 0,
    forcedRightPrimaryNm: 0,
  },
});

const clone = value => JSON.parse(JSON.stringify(value));
function cloneAnchors(value) { return JSON.parse(JSON.stringify(value)); }
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const finite = (value, fallback) => Number.isFinite(+value) ? +value : fallback;
const sigmoid = value => 1 / (1 + Math.exp(-value));
const round = (value, digits = 6) => +value.toFixed(digits);
const selectionLayerKeys = ["dtox", "trap", "sioBox", "aloBox"];

// Band offsets are authoritative in old packages. Preserve a conflicting old
// gap as provenance, not as a second, incompatible transport energy definition.
export function consistentBandAnchor(input) {
  const anchor = { ...input };
  const gap = round(1.12 + anchor.cboEV + anchor.vboEV, 8);
  if (Number.isFinite(anchor.bandgapEV) && Math.abs(anchor.bandgapEV - gap) > 1e-7)
    anchor.legacyReportedBandgapEV ??= anchor.bandgapEV;
  anchor.bandgapEV = gap;
  return anchor;
}

export function editBandAnchor(input, key, value) {
  const anchor = { ...input, [key]: value };
  if (key === "bandgapEV") anchor.vboEV = clamp(value - 1.12 - anchor.cboEV, 0.1, 7);
  return consistentBandAnchor(anchor);
}

export function sanitizeSelection(selection = {}, candidates = []) {
  const candidateById = new Map((Array.isArray(candidates) ? candidates : []).map(candidate => [candidate?.id, candidate]));
  return Object.fromEntries(selectionLayerKeys.map(key => {
    const id = typeof selection?.[key] === "string" ? selection[key] : "";
    if (!id) return [key, ""];
    const candidate = candidateById.get(id);
    return [key, candidate?.kind === key && candidate?.stack?.[key] ? id : ""];
  }));
}

export function newReferenceStack() {
  return clone(defaultStack);
}

export function projectReferenceStack(projectInput = {}) {
  const project = normalizeProject(projectInput);
  const stack = newReferenceStack();
  const trapAnchors = project.trapProfileAnchors || PROFILE_LAYER_CONFIGS.trap.anchors;
  const sioBoxAnchors = project.sioBoxProfileAnchors || PROFILE_LAYER_CONFIGS.sioBox.anchors;
  const aloBoxAnchors = project.aloBoxProfileAnchors || PROFILE_LAYER_CONFIGS.aloBox.anchors;
  stack.dtox = {
    ...stack.dtox,
    thicknessNm: project.ctfDtoxThicknessNm,
    k: project.ctfDtoxK,
    kOverride: project.ctfDtoxK,
    avgNAtPercent: 0,
    profileNAtPercent: Array(Math.max(2, Math.round(project.ctfDtoxThicknessNm * 10) + 1)).fill(0),
    boundarySource: "reference-layer",
    bandTrapAnchors: clone(project.toxBandTrapAnchors),
  };
  stack.trap = {
    ...stack.trap,
    thicknessNm: project.dtoxTrapThicknessNm,
    k: project.dtoxTrapK,
    electronDensityE18: project.dtoxElectronTrapDensityE18,
    electronDepthEV: project.dtoxElectronTrapLevelEV,
    holeDensityE18: project.dtoxHoleTrapDensityE18,
    holeDepthEV: project.dtoxHoleTrapLevelEV,
    profileSecondaryPercent: Array(Math.max(2, Math.round(project.dtoxTrapThicknessNm * 10) + 1)).fill(0),
    profileAnchors: {
      ...cloneAnchors(trapAnchors),
      primary: {
        ...cloneAnchors(trapAnchors.primary),
        k: project.dtoxTrapK,
        electronDensityE18: project.dtoxElectronTrapDensityE18,
        electronDepthEV: project.dtoxElectronTrapLevelEV,
        holeDensityE18: project.dtoxHoleTrapDensityE18,
        holeDepthEV: project.dtoxHoleTrapLevelEV,
      },
    },
  };
  stack.sioBox = {
    ...stack.sioBox,
    thicknessNm: project.dtoxSioBoxThicknessNm,
    profileSecondaryPercent: Array(Math.max(2, Math.round(project.dtoxSioBoxThicknessNm * 10) + 1)).fill(0),
    profileAnchors: {
      ...cloneAnchors(sioBoxAnchors),
      primary: { ...cloneAnchors(sioBoxAnchors.primary), k: project.dtoxSioBoxK },
    },
  };
  stack.aloBox = {
    ...stack.aloBox,
    thicknessNm: project.dtoxAloBoxThicknessNm,
    profileSecondaryPercent: Array(Math.max(2, Math.round(project.dtoxAloBoxThicknessNm * 10) + 1)).fill(0),
    profileAnchors: {
      ...cloneAnchors(aloBoxAnchors),
      primary: { ...cloneAnchors(aloBoxAnchors.primary), k: project.dtoxAloBoxK },
    },
  };
  return stack;
}

// One-time local-cache upgrade of the old untouched 12–30 V defaults only.
// Imported packages and explicitly customized ranges use normalizeProject directly.
export function restoreCachedProject(project = {}, sweepRangeVersion = 0) {
  const legacyRange = !sweepRangeVersion && Number(project.isppStartV) === 12
    && Number(project.ispeStartV) === -12 && Number(project.isppMaxV) === 30
    && Number(project.ispeMaxV) === -30 && Number(project.isPulseStepV) === 0.1;
  return normalizeProject(legacyRange ? { ...project, isppStartV: 0, ispeStartV: 0 } : project);
}

export function normalizeProject(project = {}) {
  const p = { ...clone(defaultProject), ...project };
  p.weights = { ...defaultProject.weights, ...(project.weights || {}) };
  p.trapProfileAnchors = {
    primary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.trap.anchors.primary), ...(project.trapProfileAnchors?.primary || {}) },
    secondary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.trap.anchors.secondary), ...(project.trapProfileAnchors?.secondary || {}) },
  };
  p.sioBoxProfileAnchors = {
    primary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.sioBox.anchors.primary), ...(project.sioBoxProfileAnchors?.primary || {}) },
    secondary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.sioBox.anchors.secondary), ...(project.sioBoxProfileAnchors?.secondary || {}) },
  };
  p.aloBoxProfileAnchors = {
    primary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.aloBox.anchors.primary), ...(project.aloBoxProfileAnchors?.primary || {}) },
    secondary: { ...cloneAnchors(PROFILE_LAYER_CONFIGS.aloBox.anchors.secondary), ...(project.aloBoxProfileAnchors?.secondary || {}) },
  };
  p.geometry = p.geometry === "cylinder" ? "cylinder" : "planar";
  p.radiusNm = clamp(finite(p.radiusNm, 55), ...PROJECT_INPUT_LIMITS.radiusNm);
  p.temperatureC = clamp(finite(p.temperatureC, 85), ...PROJECT_INPUT_LIMITS.temperatureC);
  p.pgmBiasV = clamp(Math.abs(finite(p.pgmBiasV, 21)), 0, 40);
  p.ersBiasV = -clamp(Math.abs(finite(p.ersBiasV, -20)), 0, 40);
  p.pgmPulseUs = clamp(finite(p.pgmPulseUs, 10), ...PROJECT_INPUT_LIMITS.pgmPulseUs);
  p.ersPulseUs = clamp(finite(p.ersPulseUs, 100), ...PROJECT_INPUT_LIMITS.ersPulseUs);
  p.isppStartV = clamp(finite(p.isppStartV, 0), 0, 30);
  p.isppMaxV = clamp(finite(p.isppMaxV, 30), p.isppStartV, 30);
  p.ispeStartV = clamp(finite(p.ispeStartV, 0), -30, 0);
  p.ispeMaxV = clamp(finite(p.ispeMaxV, -30), -30, p.ispeStartV);
  p.isPulseStepV = clamp(finite(p.isPulseStepV, 0.1), 0.1, 5);
  p.retentionStretchBeta = clamp(finite(p.retentionStretchBeta, 0.4), 0.05, 1);
  p.pgmTargetVthV = clamp(finite(p.pgmTargetVthV, 4), 0.1, 15);
  p.ersTargetVthV = -clamp(Math.abs(finite(p.ersTargetVthV, -2)), 0.1, 15);
  delete p.ersTargetPct;
  p.breakdownStrengthFactor = clamp(finite(p.breakdownStrengthFactor, 1.2), 0.5, 2);
  p.breakdownSiO2MVcm = clamp(finite(p.breakdownSiO2MVcm, 10.5), 1, 30);
  p.breakdownSiONMVcm = clamp(finite(p.breakdownSiONMVcm, 8.1), 1, 30);
  p.breakdownSiNMVcm = clamp(finite(p.breakdownSiNMVcm, 13), 1, 30);
  p.breakdownAl2O3MVcm = clamp(finite(p.breakdownAl2O3MVcm, 10), 1, 30);
  p.breakdownHfO2MVcm = clamp(finite(p.breakdownHfO2MVcm, 6.5), 1, 30);
  p.ctfDtoxThicknessNm = clamp(finite(p.ctfDtoxThicknessNm, 4), 0.1, 15);
  p.ctfDtoxK = clamp(finite(p.ctfDtoxK, 3.9), 1, 20);
  p.dtoxTrapThicknessNm = clamp(finite(p.dtoxTrapThicknessNm, 6.5), 0.1, 30);
  p.dtoxTrapK = clamp(finite(p.dtoxTrapK, 6), 1, 50);
  p.dtoxElectronTrapDensityE18 = clamp(finite(p.dtoxElectronTrapDensityE18, 30), 0, 1000);
  p.dtoxElectronTrapLevelEV = clamp(finite(p.dtoxElectronTrapLevelEV, 0.8), 0.01, 3);
  p.dtoxHoleTrapDensityE18 = clamp(finite(p.dtoxHoleTrapDensityE18, 15), 0, 1000);
  p.dtoxHoleTrapLevelEV = clamp(finite(p.dtoxHoleTrapLevelEV, 0.7), 0.01, 3);
  p.dtoxSioBoxThicknessNm = clamp(finite(p.dtoxSioBoxThicknessNm, 6.5), 0.1, 30);
  p.dtoxSioBoxK = clamp(finite(p.dtoxSioBoxK, 3.9), 1, 50);
  p.dtoxAloBoxThicknessNm = clamp(finite(p.dtoxAloBoxThicknessNm, 5), 0.1, 30);
  p.dtoxAloBoxK = clamp(finite(p.dtoxAloBoxK, 10), 1, 80);
  for (const side of ["primary", "secondary"]) {
    const anchor = p.trapProfileAnchors[side];
    anchor.k = clamp(finite(anchor.k, PROFILE_LAYER_CONFIGS.trap.anchors[side].k), 1, 50);
    anchor.cboEV = clamp(finite(anchor.cboEV, PROFILE_LAYER_CONFIGS.trap.anchors[side].cboEV), 0.1, 6);
    anchor.vboEV = clamp(finite(anchor.vboEV, PROFILE_LAYER_CONFIGS.trap.anchors[side].vboEV), 0.1, 7);
    anchor.electronDensityE18 = clamp(finite(anchor.electronDensityE18, PROFILE_LAYER_CONFIGS.trap.anchors[side].electronDensityE18), 0, 1000);
    anchor.electronDepthEV = clamp(finite(anchor.electronDepthEV, PROFILE_LAYER_CONFIGS.trap.anchors[side].electronDepthEV), 0.01, 3);
    anchor.holeDensityE18 = clamp(finite(anchor.holeDensityE18, PROFILE_LAYER_CONFIGS.trap.anchors[side].holeDensityE18), 0, 1000);
    anchor.holeDepthEV = clamp(finite(anchor.holeDepthEV, PROFILE_LAYER_CONFIGS.trap.anchors[side].holeDepthEV), 0.01, 3);
    anchor.energySigmaEV = clamp(finite(anchor.energySigmaEV, PROFILE_LAYER_CONFIGS.trap.anchors[side].energySigmaEV), 0.01, 1);
  }
  for (const side of ["primary", "secondary"]) {
    const anchor = p.sioBoxProfileAnchors[side];
    anchor.k = clamp(finite(anchor.k, PROFILE_LAYER_CONFIGS.sioBox.anchors[side].k), 1, 50);
    anchor.cboEV = clamp(finite(anchor.cboEV, PROFILE_LAYER_CONFIGS.sioBox.anchors[side].cboEV), 0.1, 6);
    anchor.vboEV = clamp(finite(anchor.vboEV, PROFILE_LAYER_CONFIGS.sioBox.anchors[side].vboEV), 0.1, 7);
    anchor.defectDensityE18 = clamp(finite(anchor.defectDensityE18, PROFILE_LAYER_CONFIGS.sioBox.anchors[side].defectDensityE18), 0, 1000);
  }
  for (const side of ["primary", "secondary"]) {
    const anchor = p.aloBoxProfileAnchors[side];
    const defaults = PROFILE_LAYER_CONFIGS.aloBox.anchors[side];
    anchor.k = clamp(finite(anchor.k, defaults.k), 1, 80);
    anchor.bandgapEV = clamp(finite(anchor.bandgapEV, defaults.bandgapEV), 1, 12);
    anchor.cboEV = clamp(finite(anchor.cboEV, defaults.cboEV), 0.1, 6);
    anchor.vboEV = clamp(finite(anchor.vboEV, defaults.vboEV), 0.1, 7);
    anchor.electronDensityE18 = clamp(finite(anchor.electronDensityE18, defaults.electronDensityE18), 0, 1000);
    anchor.electronDepthEV = clamp(finite(anchor.electronDepthEV, defaults.electronDepthEV), 0.01, 3);
    anchor.holeDensityE18 = clamp(finite(anchor.holeDensityE18, defaults.holeDensityE18), 0, 1000);
    anchor.holeDepthEV = clamp(finite(anchor.holeDepthEV, defaults.holeDepthEV), 0.01, 3);
    anchor.energySigmaEV = clamp(finite(anchor.energySigmaEV, defaults.energySigmaEV), 0.01, 1);
    anchor.defectDensityE18 = clamp(finite(anchor.defectDensityE18, defaults.defectDensityE18), 0, 1000);
    p.aloBoxProfileAnchors[side] = consistentBandAnchor(anchor);
  }
  Object.assign(p.trapProfileAnchors.primary, {
    k: p.dtoxTrapK,
    electronDensityE18: p.dtoxElectronTrapDensityE18,
    electronDepthEV: p.dtoxElectronTrapLevelEV,
    holeDensityE18: p.dtoxHoleTrapDensityE18,
    holeDepthEV: p.dtoxHoleTrapLevelEV,
  });
  p.sioBoxProfileAnchors.primary.k = p.dtoxSioBoxK;
  p.aloBoxProfileAnchors.primary.k = p.dtoxAloBoxK;
  p.toxBandTrapAnchors = normalizeToxAnchors(p.toxBandTrapAnchors);
  p.retentionTargetPct = clamp(finite(p.retentionTargetPct, 85), 1, 100);
  p.mwTargetV = clamp(finite(p.mwTargetV, 5), 0.1, 20);
  p.chargeScoreMode = p.chargeScoreMode === "window" ? "window" : "pgm";
  p.memoryWindowTargetV = clamp(finite(p.memoryWindowTargetV, 6), 0.1, 40);
  p.gateElectronBarrierOffsetEV = clamp(finite(p.gateElectronBarrierOffsetEV, 0.65), -1, 3);
  p.gateElectronMassRelative = clamp(finite(p.gateElectronMassRelative, 0.5), 0.1, 1.5);
  p.gateInjectionScale = clamp(finite(p.gateInjectionScale, 1), 0, 10);
  p.voltageCeilingV = clamp(finite(p.voltageCeilingV, 30), 15, 60);
  p.screeningDepth = ["quick", "standard", "deep"].includes(p.screeningDepth) ? p.screeningDepth : "deep";
  p.screeningDiversityRmsPercent = clamp(finite(p.screeningDiversityRmsPercent, 2), 0.5, 8);
  p.screeningCoarseSeedCount = Math.round(clamp(finite(p.screeningCoarseSeedCount, 40), 20, 80));
  p.screeningLocalRounds = Math.round(clamp(finite(p.screeningLocalRounds, 2), 1, 5));
  p.screeningShoulderSpanPercent = clamp(finite(p.screeningShoulderSpanPercent, 30), 5, 60);
  p.screeningPolishStepPercent = clamp(finite(p.screeningPolishStepPercent, 0.25), 0.05, 1);
  p.screeningTrialsPerSeed = Math.round(clamp(finite(p.screeningTrialsPerSeed, 2000), 100, 20000));
  p.screeningJitterPercent = clamp(finite(p.screeningJitterPercent, 0.2), 0.02, 2);
  p.screeningJointPoints = Math.round(clamp(finite(p.screeningJointPoints, 6), 2, 12));
  p.screeningBeamWidth = Math.round(clamp(finite(p.screeningBeamWidth, 8), 2, 30));
  for (const key of Object.keys(defaultProject.weights)) p.weights[key] = clamp(finite(p.weights[key], 1), 0, 10);
  return p;
}

function dtoxAnchorValue(layer, n, key, fallback) {
  const anchors = Array.isArray(layer.bandTrapAnchors) ? layer.bandTrapAnchors.filter(a => Number.isFinite(+a.nAtPercent) && Number.isFinite(+a[key])).sort((a,b) => a.nAtPercent - b.nAtPercent) : [];
  if (!anchors.length) return fallback;
  if (n <= anchors[0].nAtPercent) return +anchors[0][key];
  for (let i=1; i<anchors.length; i++) if (n <= anchors[i].nAtPercent) {
    const a=anchors[i-1], b=anchors[i], f=(n-a.nAtPercent)/Math.max(1e-9,b.nAtPercent-a.nAtPercent);
    return +a[key]*(1-f) + +b[key]*f;
  }
  return +anchors.at(-1)[key];
}

function normalizeStack(stack = {}) {
  const out = newReferenceStack();
  for (const key of ["dtox", "trap", "sioBox", "aloBox"]) {
    Object.assign(out[key], stack[key] || {});
    if (key === "trap" && stack.trap && !Object.prototype.hasOwnProperty.call(stack.trap, "compositionBasis")) delete out.trap.compositionBasis;
  }
  out.dtox.bandTrapAnchors = normalizeToxAnchors(out.dtox.bandTrapAnchors);
  const profile = Array.isArray(out.dtox.profileNAtPercent) && out.dtox.profileNAtPercent.length
    ? out.dtox.profileNAtPercent.map(v => clamp(finite(v, 0), 0, 50))
    : null;
  if (profile) {
    out.dtox.profileNAtPercent = profile;
    out.dtox.avgNAtPercent = profile.reduce((sum, value) => sum + value, 0) / profile.length;
    const ks = profile.map(n => clamp(dtoxAnchorValue(out.dtox, n, "dielectricConstant", 3.9 + .088*n), 1, 50));
    out.dtox.k = Number.isFinite(+out.dtox.kOverride) ? +out.dtox.kOverride : ks.length / ks.reduce((sum,k)=>sum+1/k,0);
    out.dtox._profilePhysics = { kValues: Number.isFinite(+out.dtox.kOverride) ? ks.map(()=>+out.dtox.kOverride) : ks };
    out.dtox.cboEV = profile.reduce((sum,n)=>sum+dtoxAnchorValue(out.dtox,n,"cboEV",clamp(3.15-.0225*n,2.05,3.15)),0)/profile.length;
    out.dtox.vboEV = profile.reduce((sum,n)=>sum+dtoxAnchorValue(out.dtox,n,"vboEV",clamp(4.53-.0808*n,1.83,4.53)),0)/profile.length;
  }
  for (const kind of ["trap", "sioBox", "aloBox"]) normalizeProfileLayer(out[kind], kind);
  return out;
}

function interpolate(primary, secondary, fraction, key, fallback) {
  return finite(primary?.[key], fallback) + (finite(secondary?.[key], fallback) - finite(primary?.[key], fallback)) * fraction;
}

function normalizeProfileLayer(layer, kind) {
  const config = PROFILE_LAYER_CONFIGS[kind];
  const raw = Array.isArray(layer[config.profileKey]) && layer[config.profileKey].length
    ? layer[config.profileKey]
    : null;
  if (!raw) return layer;
  const compositionMax = finite(config.compositionMaxPercent, 100);
  const legacyTrapBasis = kind === "trap" && layer.compositionBasis !== config.compositionBasis;
  const migrated = legacyTrapBasis
    ? raw.map(value => (1 - clamp(finite(value, 100), 0, 100) / 100) * compositionMax)
    : raw;
  const profile = maskProfile(
    migrated.map(value => finite(value, config.defaultSecondaryPct)),
    finite(layer.thicknessNm, 1),
    finite(layer.forcedLeftPrimaryNm, 0),
    finite(layer.forcedRightPrimaryNm, 0),
    compositionMax,
    finite(config.forcedBoundarySecondaryPercent, 0),
  );
  const storedAnchors = legacyTrapBasis
    ? { primary: layer.profileAnchors?.secondary, secondary: layer.profileAnchors?.primary }
    : layer.profileAnchors;
  const anchors = {
    primary: { ...clone(config.anchors.primary), ...(storedAnchors?.primary || {}) },
    secondary: { ...clone(config.anchors.secondary), ...(storedAnchors?.secondary || {}) },
  };
  if (kind === "aloBox") for (const side of ["primary", "secondary"])
    anchors[side] = consistentBandAnchor(anchors[side]);
  const local = profile.map(value => {
    const f = value / compositionMax;
    return {
      k: interpolate(anchors.primary, anchors.secondary, f, "k", 3.9),
      bandgapEV: interpolate(anchors.primary, anchors.secondary, f, "bandgapEV", 5.5),
      cboEV: interpolate(anchors.primary, anchors.secondary, f, "cboEV", 3.15),
      vboEV: interpolate(anchors.primary, anchors.secondary, f, "vboEV", 4.53),
      defectDensityE18: interpolate(anchors.primary, anchors.secondary, f, "defectDensityE18", 0.05),
      electronDensityE18: interpolate(anchors.primary, anchors.secondary, f, "electronDensityE18", layer.electronDensityE18 || 0),
      electronDepthEV: interpolate(anchors.primary, anchors.secondary, f, "electronDepthEV", layer.electronDepthEV || 0.5),
      holeDensityE18: interpolate(anchors.primary, anchors.secondary, f, "holeDensityE18", layer.holeDensityE18 || 0),
      holeDepthEV: interpolate(anchors.primary, anchors.secondary, f, "holeDepthEV", layer.holeDepthEV || 0.5),
      energySigmaEV: interpolate(anchors.primary, anchors.secondary, f, "energySigmaEV", layer.energySigmaEV || 0.1),
    };
  });
  const mean = key => local.reduce((sum, value) => sum + value[key], 0) / local.length;
  const densityWeightedMean = (densityKey, valueKey, fallback) => {
    const total = local.reduce((sum, value) => sum + Math.max(0, finite(value[densityKey], 0)), 0);
    if (total <= 1e-12) return fallback;
    return local.reduce((sum, value) => sum + Math.max(0, finite(value[densityKey], 0)) * finite(value[valueKey], fallback), 0) / total;
  };
  const densityCoupling = densityKey => {
    const total = local.reduce((sum, value) => sum + Math.max(0, finite(value[densityKey], 0)), 0);
    if (total <= 1e-12) return 0.72;
    return local.reduce((sum, value, index) => {
      const depth = index / Math.max(1, local.length - 1);
      return sum + Math.max(0, finite(value[densityKey], 0)) * clamp(0.92 - 0.4 * depth, 0.48, 0.94);
    }, 0) / total;
  };
  const densityCentroid = densityKey => {
    const total = local.reduce((sum, value) => sum + Math.max(0, finite(value[densityKey], 0)), 0);
    if (total <= 1e-12) return 0.5;
    return local.reduce((sum, value, index) => {
      const depth = index / Math.max(1, local.length - 1);
      return sum + Math.max(0, finite(value[densityKey], 0)) * depth;
    }, 0) / total;
  };
  const totalSecondary = profile.reduce((sum, value) => sum + value, 0);
  const centroid = totalSecondary > 1e-9
    ? profile.reduce((sum, value, index) => sum + value * index / Math.max(1, profile.length - 1), 0) / totalSecondary
    : 0.5;
  layer[config.profileKey] = profile;
  if (config.compositionBasis) layer.compositionBasis = config.compositionBasis;
  layer.profileAnchors = anchors;
  layer.averageSecondaryPercent = meanProfile(profile);
  layer.compositionCentroid = centroid;
  layer.leftSecondaryPercent = profile[0];
  layer.rightSecondaryPercent = profile.at(-1);
  layer.profileSpreadPercent = Math.sqrt(profile.reduce((sum, value) => sum + Math.pow(value - layer.averageSecondaryPercent, 2), 0) / profile.length);
  layer.k = profile.length / local.reduce((sum, value) => sum + 1 / Math.max(1, value.k), 0);
  layer.bandgapEV = mean("bandgapEV");
  layer.cboEV = mean("cboEV");
  layer.vboEV = mean("vboEV");
  layer.defectDensityE18 = mean("defectDensityE18");
  if (kind === "trap" || kind === "aloBox") {
    layer.electronDensityE18 = mean("electronDensityE18");
    layer.electronDepthEV = mean("electronDepthEV");
    layer.holeDensityE18 = mean("holeDensityE18");
    layer.holeDepthEV = mean("holeDepthEV");
    layer.energySigmaEV = mean("energySigmaEV") + layer.profileSpreadPercent / 100 * 0.08;
  }
  Object.defineProperty(layer, "_profilePhysics", {
    configurable: true,
    enumerable: false,
    value: {
      kValues: local.map(value => Math.max(1, value.k)),
      cboSqrtMean: mean("cboEV") > 0 ? local.reduce((sum, value) => sum + Math.sqrt(Math.max(0.05, value.cboEV)), 0) / local.length : Math.sqrt(Math.max(0.05, layer.cboEV)),
      vboSqrtMean: mean("vboEV") > 0 ? local.reduce((sum, value) => sum + Math.sqrt(Math.max(0.05, value.vboEV)), 0) / local.length : Math.sqrt(Math.max(0.05, layer.vboEV)),
      electronBindingEV: densityWeightedMean("electronDensityE18", "electronDepthEV", layer.electronDepthEV || 0.5),
      holeBindingEV: densityWeightedMean("holeDensityE18", "holeDepthEV", layer.holeDepthEV || 0.5),
      electronCoupling: densityCoupling("electronDensityE18"),
      holeCoupling: densityCoupling("holeDensityE18"),
      electronCentroid: densityCentroid("electronDensityE18"),
      holeCentroid: densityCentroid("holeDensityE18"),
      defectInterfaceWeightedE18: local.reduce((sum, value, index) => {
        const depth = index / Math.max(1, local.length - 1);
        const interfaceWeight = 1 + 0.45 * Math.max(0, 1 - 4 * Math.min(depth, 1 - depth));
        return sum + Math.max(0, value.defectDensityE18) * interfaceWeight;
      }, 0) / local.length,
    },
  });
  return layer;
}

function meanProfile(profile) {
  return profile.reduce((sum, value) => sum + value, 0) / Math.max(1, profile.length);
}

export function electricalState(stack, project, gateV) {
  const layers = [stack.dtox, stack.trap, stack.sioBox, stack.aloBox];
  const keys = ["dtox", "trap", "sioBox", "aloBox"];
  let radius = project.radiusNm;
  const lengths = layers.map(layer => {
    const thickness = Math.max(0.05, finite(layer.thicknessNm, 1));
    const kValues = layer._profilePhysics?.kValues?.length ? layer._profilePhysics.kValues : [Math.max(1, finite(layer.k, 3.9))];
    if (project.geometry === "cylinder") {
      const step = thickness / kValues.length;
      let value = 0;
      for (const k of kValues) {
        value += Math.log((radius + step) / radius) / Math.max(1, k);
        radius += step;
      }
      return value;
    }
    return thickness * kValues.reduce((sum, k) => sum + 1 / Math.max(1, k), 0) / kValues.length;
  });
  const total = lengths.reduce((sum, value) => sum + value, 0);
  const fields = {};
  const shares = {};
  keys.forEach((key, index) => {
    shares[key] = lengths[index] / total;
    fields[key] = Math.abs(gateV) * shares[key] / Math.max(0.05, layers[index].thicknessNm) * 10;
  });
  const planarEquivalentNm = layers.reduce((sum, layer) => sum + layer.thicknessNm / layer.k, 0);
  return {
    fields,
    shares,
    capacitanceFcm2: EPS0 / ((project.geometry === "cylinder" ? project.radiusNm * total : planarEquivalentNm) * 1e-7),
    equivalentSiO2Nm: planarEquivalentNm * 3.9,
    effectiveEotNm: (project.geometry === "cylinder" ? project.radiusNm * total : planarEquivalentNm) * 3.9,
    project,
  };
}

function dtoxNominalBreakdownField(stack, project) {
  const profile = stack.dtox.profileNAtPercent?.length ? stack.dtox.profileNAtPercent : [stack.dtox.avgNAtPercent || 0];
  return Math.min(...profile.map(value => {
    const nAt = clamp(finite(value, 0), 0, 50);
    const nitrideFraction = 3 * nAt / (100 + nAt);
    if (nitrideFraction <= 0.5) {
      const mix = nitrideFraction / 0.5;
      return project.breakdownSiO2MVcm * (1 - mix) + project.breakdownSiONMVcm * mix;
    }
    const mix = (nitrideFraction - 0.5) / 0.5;
    return project.breakdownSiONMVcm * (1 - mix) + project.breakdownSiNMVcm * mix;
  }));
}

function breakdownLimits(stack, project) {
  const localMinimum = (layer, kind, primary, secondary) => {
    const max = finite(PROFILE_LAYER_CONFIGS[kind].compositionMaxPercent, 100);
    const profile = layer.profileSecondaryPercent?.length ? layer.profileSecondaryPercent : [layer.averageSecondaryPercent || 0];
    return Math.min(...profile.map(value => {
      const mix = clamp(finite(value, 0) / max, 0, 1);
      return primary * (1 - mix) + secondary * mix;
    }));
  };
  const factor = project.breakdownStrengthFactor;
  return {
    dtox: dtoxNominalBreakdownField(stack, project) * factor,
    trap: localMinimum(stack.trap, "trap", project.breakdownSiNMVcm, project.breakdownSiO2MVcm) * factor,
    sioBox: localMinimum(stack.sioBox, "sioBox", project.breakdownSiO2MVcm, project.breakdownSiNMVcm) * factor,
    aloBox: localMinimum(stack.aloBox, "aloBox", project.breakdownAl2O3MVcm, project.breakdownHfO2MVcm) * factor,
  };
}

function binBreakdownLimit(bin,stack,project) {
  const f=bin.endpointFraction;
  const nominal=bin.kind==='dtox'?dtoxNominalBreakdownField({...stack,dtox:{...stack.dtox,profileNAtPercent:[bin.compositionPercent]}},project):
    bin.kind==='trap'?project.breakdownSiNMVcm*(1-f)+project.breakdownSiO2MVcm*f:
    bin.kind==='sioBox'?project.breakdownSiO2MVcm*(1-f)+project.breakdownSiNMVcm*f:
    project.breakdownAl2O3MVcm*(1-f)+project.breakdownHfO2MVcm*f;
  return nominal*project.breakdownStrengthFactor;
}
function breakdownAtState(stack, project, state, gateV, operation) {
  const bins=transientLayerBins(stack,project).rows,total=bins.reduce((s,b)=>s+b.electricalNm,0);
  const materials={dtox:'SiO₂ / SiON / SiN',trap:'SiN → SiO₂ · O 0–66.7 at.%',sioBox:'SiO₂ ↔ SiN',aloBox:'Al₂O₃ ↔ HfO₂'};
  const rows=['dtox','trap','sioBox','aloBox'].map(key=>{
    const local=bins.filter(b=>b.kind===key).map(b=>{const fieldMVcm=Math.abs(gateV)*b.electricalNm/total/b.dzNm*10,limitMVcm=binBreakdownLimit(b,stack,project);return {fieldMVcm,limitMVcm,utilizationPct:fieldMVcm/limitMVcm*100,depthA:b.index};});
    const worst=local.reduce((a,b)=>b.utilizationPct>a.utilizationPct?b:a);
    return {key,layer:LAYER_META[key].label,material:materials[key],...worst,failed:worst.utilizationPct>=100};
  });
  return {operation,gateV,failed:rows.some(r=>r.failed),failedLayers:rows.filter(r=>r.failed).map(r=>r.key),rows};
}
function breakdownVoltage(stack,project) {
  return Math.min(...breakdownAtState(stack,project,null,1,'CHECK').rows.map(b=>b.limitMVcm/Math.max(1e-12,b.fieldMVcm)));
}

export function evaluateBreakdown(stackInput = {}, projectInput = {}, gateV = 0, operation = "CHECK") {
  const project = normalizeProject(projectInput);
  const stack = normalizeStack(stackInput);
  return breakdownAtState(stack, project, electricalState(stack, project, gateV), gateV, operation);
}

function dtoxBarrier(stack, carrier = "electron") {
  const profile = stack.dtox.profileNAtPercent || [];
  if (!profile.length) return carrier === "electron" ? stack.dtox.cboEV : Math.max(0.7, stack.dtox.vboEV - 0.65);
  let actionMean = 0;
  for (const n of profile) {
    const phi = carrier === "electron"
      ? Math.max(0.05, dtoxAnchorValue(stack.dtox, n, "cboEV", clamp(3.15 - 0.0225 * n, 2.05, 3.15)))
      : Math.max(0.7, dtoxAnchorValue(stack.dtox, n, "vboEV", clamp(4.53 - 0.0808 * n, 1.83, 4.53)) - 0.65);
    actionMean += Math.pow(phi, 1.5);
  }
  return Math.pow(actionMean / profile.length, 2 / 3);
}

export function wkbAction(stack, project, voltage, carrier) {
  const state=electricalState(stack,project,voltage),layer=stack.dtox;
  const profile=layer.profileNAtPercent?.length?layer.profileNAtPercent:[layer.avgNAtPercent||0];
  const mass=carrier==='electron'?.5:.6,dz=layer.thicknessNm/profile.length;
  const ks=profile.map(n=>layer.kOverride??dtoxAnchorValue(layer,n,'dielectricConstant',3.9+.088*n));
  let r=project.radiusNm;
  const lengths=ks.map(k=>{const v=project.geometry==='cylinder'?Math.log((r+dz)/r)/k:dz/k;r+=dz;return v;});
  const total=lengths.reduce((s,v)=>s+v,0),drop=Math.abs(voltage)*state.shares.dtox;
  let potential=0,action=0;
  profile.forEach((n,i)=>{
    const barrier=carrier==='electron'?dtoxAnchorValue(layer,n,'cboEV',clamp(3.15-.0225*n,2.05,3.15)):Math.max(.05,dtoxAnchorValue(layer,n,'vboEV',clamp(4.53-.0808*n,1.83,4.53))-.65);
    const next=potential+drop*lengths[i]/total,a=barrier-potential,b=barrier-next;
    const integral=Math.abs(a-b)<1e-12?Math.sqrt(Math.max(0,a)):2*(Math.max(0,a)**1.5-Math.max(0,b)**1.5)/(3*(a-b));
    action+=10.246*dz*Math.sqrt(mass)*integral;potential=next;
  });
  return action;
}
function referenceAction(voltage, carrier) {
  const p = normalizeProject({ geometry: "planar", radiusNm: 55 });
  return wkbAction(newReferenceStack(), p, voltage, carrier);
}

const REF_E_ACTION = referenceAction(21, "electron");
const REF_H_ACTION = referenceAction(20, "hole");

function capacities(stack,state) {
  const rows=transientLayerBins(stack,state.project).rows;
  return {electronSheetCm2:rows.reduce((s,b)=>s+b.electronCapacityCm2,0),holeSheetCm2:rows.reduce((s,b)=>s+b.holeCapacityCm2,0),
    electronV:rows.reduce((s,b)=>s+Q/state.capacitanceFcm2*b.electronCapacityCm2*b.electronCoupling,0),
    holeV:rows.reduce((s,b)=>s+Q/state.capacitanceFcm2*b.holeCapacityCm2*b.holeCoupling,0)};
}

function programAt(stack, project, voltage) {
  const state = electricalState(stack, project, voltage);
  const cap = capacities(stack, state);
  const action = wkbAction(stack, project, voltage, "electron");
  const cross = Math.sqrt(clamp(stack.trap.captureCrossSectionCm2 / 1e-15, 0.05, 20));
  const trapInjection = clamp(0.78 + 0.5 * finite(stack.trap._profilePhysics?.electronCoupling, 0.72), 0.8, 1.25);
  const capture = clamp(stack.dtox.capturePct / 8, 0.05, 4) * cross * trapInjection / (1 + 1.1 * stack.trap.energySigmaEV);
  const sioOrder = clamp(1 + 0.22 * (stack.sioBox.rightSecondaryPercent - stack.sioBox.leftSecondaryPercent) / 100, 0.72, 1.28);
  const aloOrder = clamp(1 + 0.18 * (stack.aloBox.rightSecondaryPercent - stack.aloBox.leftSecondaryPercent) / 100, 0.76, 1.24);
  const sioBarrier = finite(stack.sioBox._profilePhysics?.cboSqrtMean, Math.sqrt(stack.sioBox.cboEV));
  const aloBarrier = finite(stack.aloBox._profilePhysics?.cboSqrtMean, Math.sqrt(stack.aloBox.cboEV));
  const back = Math.exp(-0.08 * stack.sioBox.thicknessNm * sioBarrier * sioOrder
    - 0.04 * stack.aloBox.thicknessNm * aloBarrier * aloOrder);
  const dose = (voltage <= 0 ? 0 : 0.47) * project.pgmPulseUs / 10 * capture
    * Math.exp(clamp((REF_E_ACTION - action) * 0.72, -24, 24)) / (1 + 5 * back);
  return { responseV: cap.electronV * (1 - Math.exp(-dose)), action, dose, state, cap };
}

function eraseAt(stack, project, voltage) {
  const state = electricalState(stack, project, voltage);
  const cap = capacities(stack, state);
  const action = wkbAction(stack, project, voltage, "hole");
  const holeCapture = clamp(stack.trap.holeDensityE18 / 15, 0.05, 4)
    * clamp(stack.trap.holeDepthEV / 0.7, 0.25, 2);
  const dose = (voltage <= 0 ? 0 : 2.3) * project.ersPulseUs / 100 * holeCapture
    * Math.exp(clamp((REF_H_ACTION - action) * 0.74, -24, 24));
  return { fraction: 1 - Math.exp(-dose), action, dose, state, cap };
}

function eraseDeltaVthAt(stack, project, voltage) {
  const erase = eraseAt(stack, project, voltage);
  const availableV = Math.min(erase.cap.holeV, project.pgmTargetVthV * 0.65);
  return { ...erase, responseV: availableV * erase.fraction };
}

// Retained screening candidates keep their stack objects alive. A WeakMap
// therefore also kept thousands of full 1 Å material grids alive unnecessarily.
// Only in-flight/recent evaluations need these grids; eviction never changes results.
const materialCache = new Map();
function transientLayerBins(stack, project=defaultProject) {
  const cacheKey=project.geometry+':'+project.radiusNm;
  if(materialCache.get(stack)?.key===cacheKey)return materialCache.get(stack).value;
  const rows=[],order=['dtox','trap','sioBox','aloBox'];let z=0;
  for(const kind of order){
    const layer=stack[kind],tox=kind==='dtox',config=PROFILE_LAYER_CONFIGS[kind];
    const profile=tox?layer.profileNAtPercent:layer[config.profileKey];
    const values=profile?.length?profile:[0],dzNm=layer.thicknessNm/values.length;
    values.forEach((composition,index)=>{
      const center=(index+.5)/values.length,fraction=composition/(kind==='trap'?66.7:tox?50:100);
      const anchors=layer.profileAnchors||config?.anchors;
      const mix=(key,fallback)=>interpolate(anchors?.primary,anchors?.secondary,fraction,key,fallback);
      const a=(key,fallback)=>dtoxAnchorValue(layer,composition,key,fallback);
      const k=tox?(layer.kOverride??a('dielectricConstant',3.9)):mix('k',layer.k);
      const defectDensityE18=tox?0:mix('defectDensityE18',layer.defectDensityE18||0);
      const electronDensityE18=tox?10**a('log10TrapDensityCm3',16)/1e18:kind==='sioBox'?defectDensityE18*.18:mix('electronDensityE18',layer.electronDensityE18||0);
      const holeDensityE18=tox?electronDensityE18*.5:kind==='sioBox'?defectDensityE18*.12:mix('holeDensityE18',layer.holeDensityE18||0);
      const r0=project.radiusNm+z,r1=r0+dzNm;
      const volumeNm=project.geometry==='cylinder'?(r1*r1-r0*r0)/(2*project.radiusNm):dzNm;
      const electricalNm=project.geometry==='cylinder'?project.radiusNm*Math.log(r1/r0)/k:dzNm/k;
      rows.push({kind,index,compositionPercent:composition,depthNm:center*layer.thicknessNm,zNm:z+dzNm/2,dzNm,equivalentDzNm:volumeNm,electricalNm,center,endpointFraction:fraction,k,
        cboEV:tox?a('cboEV',3.15):mix('cboEV',layer.cboEV),vboEV:tox?a('vboEV',4.53):mix('vboEV',layer.vboEV),
        bandgapEV:tox?a('egEV',8.8):kind==='aloBox'?mix('bandgapEV',layer.bandgapEV):1.12+mix('cboEV',layer.cboEV)+mix('vboEV',layer.vboEV),
        electronDensityE18,holeDensityE18,electronDepthEV:tox?a('trapLevelBelowCbEV',1.2):mix('electronDepthEV',layer.electronDepthEV||.5),
        // The TOX anchor defines one level below CB. Its distance ABOVE VB is
        // Eg - (Ec - Et), not a second copy of the electron binding energy.
        holeDepthEV:tox?Math.max(0,a('egEV',8.8)-a('trapLevelBelowCbEV',1.2)):mix('holeDepthEV',layer.holeDepthEV||.5),
        energySigmaEV:tox?.1:mix('energySigmaEV',layer.energySigmaEV||.1),defectDensityE18,
        electronCapacityCm2:Math.max(0,electronDensityE18)*1e18*volumeNm*1e-7,holeCapacityCm2:Math.max(0,holeDensityE18)*1e18*volumeNm*1e-7});
      z+=dzNm;
    });
  }
  const total=rows.reduce((s,b)=>s+b.electricalNm,0);let before=0;
  for(const row of rows){row.electronCoupling=row.holeCoupling=(total-before-row.electricalNm/2)/total;before+=row.electricalNm;}
  const box=rows.filter(row=>['sioBox','aloBox'].includes(row.kind));
  const value={rows,boxElectronAction:box.reduce((s,b)=>s+b.dzNm*10*Math.sqrt(.5*b.cboEV),0),boxHoleAction:box.reduce((s,b)=>s+b.dzNm*10*Math.sqrt(.6*b.vboEV),0),
    boxDefectRisk:box.reduce((s,b)=>s+b.defectDensityE18*b.dzNm*(1+1/b.k),0),boxElectronTrapDrive:box.reduce((s,b)=>s+b.electronDensityE18*b.dzNm/(1+b.energySigmaEV),0),
    boxHoleTrapDrive:box.reduce((s,b)=>s+b.holeDensityE18*b.dzNm*b.holeDepthEV/(1+b.energySigmaEV),0)};
  materialCache.set(stack,{key:cacheKey,value});
  if(materialCache.size>4)materialCache.delete(materialCache.keys().next().value);
  return value;
}

function transientBoxWkbAction(material, stack, state, carrier) {
  const rows = material.rows.filter(row => ["sioBox","aloBox"].includes(row.kind));
  const totalNm = rows.reduce((sum, row) => sum + row.dzNm, 0) || 1;
  const mass = carrier === "electron" ? 0.5 : 0.6;
  let traversedNm = 0;
  return rows.reduce((action, row) => {
    const position = clamp((traversedNm + row.dzNm / 2) / totalNm, 0, 1);
    traversedNm += row.dzNm;
    const localField = Math.max(0.01, state.fields[row.kind] * stack[row.kind].k / Math.max(1, row.k));
    const direction = carrier === "electron" ? position : 1 - position;
    const barrier = carrier === "electron" ? row.cboEV : row.vboEV;
    const fieldLoweredBarrier = Math.max(0.03, barrier - 0.045 * localField * direction);
    return action + row.dzNm * 10 * Math.sqrt(mass * fieldLoweredBarrier);
  }, 0);
}

function storedTrapChargeCentroid(stack, programmed) {
  const bins = programmed?.chargeBins;
  const occupied = programmed?.occupied;
  if (Array.isArray(bins) && Array.isArray(occupied) && bins.length === occupied.length) {
    let weightedDepth = 0;
    let totalCharge = 0;
    bins.forEach((bin, index) => {
      if (bin.kind !== "trap") return;
      // occupied[] is stored as its local Delta-Vth contribution. Divide by
      // electrostatic coupling to recover a charge-proportional weight.
      const chargeWeight = Math.max(0, finite(occupied[index], 0)) / Math.max(0.05, finite(bin.electronCoupling, 0.72));
      weightedDepth += chargeWeight * clamp(finite(bin.center, 0.5), 0, 1);
      totalCharge += chargeWeight;
    });
    if (totalCharge > 1e-12) return clamp(weightedDepth / totalCharge, 0, 1);
  }
  return clamp(finite(stack.trap._profilePhysics?.electronCentroid, 0.5), 0, 1);
}

function logSumExpPair(a, b) {
  const maximum = Math.max(a, b);
  return maximum + Math.log(Math.exp(a - maximum) + Math.exp(b - maximum));
}

function distributeTransientCharge(bins, desiredV, capacitanceFcm2, current, carrier, source = "channel") {
  const capacityKey = carrier === "electron" ? "electronCapacityCm2" : "holeCapacityCm2";
  const couplingKey = carrier === "electron" ? "electronCoupling" : "holeCoupling";
  const densityKey = carrier === "electron" ? "electronDensityE18" : "holeDensityE18";
  const barrierKey = carrier === "electron" ? "cboEV" : "vboEV";
  const weights = bins.map((bin, index) => {
    const capacityV = Q * bin[capacityKey] / Math.max(1e-20, capacitanceFcm2) * bin[couplingKey];
    const occupiedV = current[index] || 0;
    const openV = Math.max(0, capacityV - occupiedV);
    const position = index / Math.max(1, bins.length - 1);
    const interfaceBias = Math.exp(-0.42 * (source === "gate" ? 1 - position : position));
    const depth = carrier === "electron" ? bin.electronDepthEV : bin.holeDepthEV;
    const stabilization = -Math.expm1(-Math.max(0, depth) / 0.5);
    const capture = Math.sqrt(Math.max(1e-12, bin[densityKey])) * Math.exp(-0.16 * bin[barrierKey]) * stabilization / (1 + bin.energySigmaEV);
    return { capacityV, openV, value: openV * capture * interfaceBias };
  });
  let remaining = Math.max(0, desiredV - current.reduce((sum, value) => sum + value, 0));
  for (let pass = 0; pass < 2 && remaining > 1e-12; pass++) {
    const totalWeight = weights.reduce((sum, weight, index) => sum + (weight.capacityV > (current[index] || 0) ? weight.value : 0), 0) || 1;
    for (let index = 0; index < bins.length; index++) {
      const openV = Math.max(0, weights[index].capacityV - (current[index] || 0));
      if (!openV) continue;
      const portion = Math.min(openV, remaining * weights[index].value / totalWeight);
      current[index] = (current[index] || 0) + portion;
    }
    const stored = current.reduce((sum, value) => sum + value, 0);
    remaining = Math.max(0, desiredV - stored);
  }
  return current;
}

// Empirical compact escape rates, in inverse microseconds. The legacy strengths
// are anchored at 10 us PGM / 100 us ERS, not at an arbitrary number of steps.
export function escapeFraction(ratePerUs, durationUs) {
  return -Math.expm1(-Math.max(0, ratePerUs) * Math.max(0, durationUs));
}

// Exact bounded solution of dQ/dt = capture * (capacity - Q) - escape * Q
// for frozen rates. Capture and escape compete DURING the same interval.
export function captureEscapeStep(current, capacity, captureRate, escapeRate, durationUs) {
  const a = Math.max(0, captureRate), b = Math.max(0, escapeRate), rate = a + b;
  if (rate === 0 || durationUs <= 0) return current;
  const equilibrium = capacity * a / rate;
  return clamp(current + (equilibrium - current) * escapeFraction(rate, durationUs), 0, capacity);
}

function occupiedBindingFactor(bins, occupied) {
  let total = 0, weighted = 0;
  bins.forEach((bin, i) => {
    const weight = Math.max(0, occupied[i] || 0) / Math.max(1e-12, bin.electronCoupling);
    total += weight;
    weighted += weight * Math.exp(clamp(-1.8 * (bin.electronDepthEV - 0.8), -8, 2));
  });
  return total > 0 ? weighted / total : 1;
}

function simulateProgramTransient(stack, project, voltage, options = {}) {
  const steps = Math.round(clamp(finite(options.steps, 12), 4, 48));
  const material = options.material || transientLayerBins(stack, project);
  const chargeBins = material.rows.filter(row => row.electronCapacityCm2 > 0);
  const occupied = Array(chargeBins.length).fill(0);
  let storedV = Math.max(0, finite(options.initialElectronV, 0));
  if (storedV > 0) distributeTransientCharge(chargeBins, storedV, electricalState(stack, project, voltage).capacitanceFcm2, occupied, "electron");
  let idealV = storedV;
  let noBackV = storedV;
  let last = programAt(stack, { ...project, pgmPulseUs: project.pgmPulseUs / steps }, voltage);
  const durationUs = project.pgmPulseUs / steps;
  const pulseProject = { ...project, pgmPulseUs: durationUs };
  const captureAssist = clamp(1 + 0.035 * Math.sqrt(Math.max(0, material.boxElectronTrapDrive)), 1, 1.55);
  const trace = [];
  for (let index = 0; index < steps; index++) {
    const bindingFactor = occupiedBindingFactor(chargeBins, occupied);
    const capacity = last.cap.electronV;
    const ratesAt = charge => {
      const screeningV = options.screen === false ? 0 : charge * clamp(0.22 + 0.18 * charge / Math.max(0.1, capacity), 0.18, 0.46);
      const effectiveVoltage = Math.max(0, voltage - screeningV);
      const response = programAt(stack, pulseProject, effectiveVoltage);
      const field = Math.max(0.05, response.state.fields.sioBox + response.state.fields.aloBox);
      const boxAction = transientBoxWkbAction(material, stack, response.state, "electron");
      const escape = options.back === false ? 0 : Math.exp(clamp(-0.018 * boxAction + 0.23 * material.boxDefectRisk + 0.018 * field, -30, 4)) * bindingFactor / 10;
      return { response, effectiveVoltage, boxAction, capture: response.dose / durationUs * captureAssist, escape };
    };
    let rates = ratesAt(storedV);
    last = rates.response;
    const open = clamp(1 - storedV / Math.max(1e-9, last.cap.electronV), 0, 1);
    const injectedV = last.responseV * open * captureAssist;
    idealV = Math.min(last.cap.electronV, idealV + last.responseV * clamp(1 - idealV / Math.max(1e-9, last.cap.electronV), 0, 1));
    noBackV = Math.min(last.cap.electronV, noBackV + injectedV);
    let desired = captureEscapeStep(storedV, capacity, rates.capture, rates.escape, durationUs);
    let feedbackIterations = 0;
    // Large frozen-rate steps can alternate across the charge-screened steady
    // state. Only stiff intervals use an implicit endpoint solve. Its bracket
    // is physical [0, capacity], not a post-hoc slope or charge-loss clamp.
    if (options.screen !== false && Math.abs(desired - storedV) > 1e-8 * Math.max(1, capacity)
      && ((rates.capture + rates.escape) * durationUs > 0.1 || Math.abs(desired - storedV) > 0.05 * capacity)) {
      const residual = charge => {
        const candidateRates = ratesAt(charge);
        return { value: charge - captureEscapeStep(storedV, capacity, candidateRates.capture, candidateRates.escape, durationUs), rates: candidateRates };
      };
      let low = 0, high = capacity, fLow = -capacity, fHigh = capacity;
      const left = residual(low), right = residual(high);
      fLow = left.value; fHigh = right.value;
      let previousSide = 0;
      for (; feedbackIterations < 24; feedbackIterations++) {
        // Illinois regula falsi, with a bounded bracket as a safeguard.
        const charge = clamp((low * fHigh - high * fLow) / Math.max(1e-30, fHigh - fLow), low, high);
        const probe = residual(charge);
        desired = charge; rates = probe.rates;
        if (Math.abs(probe.value) < 1e-8 * Math.max(1, capacity)) break;
        if (probe.value < 0) { low = charge; fLow = probe.value; if (previousSide === -1) fHigh *= 0.5; previousSide = -1; }
        else { high = charge; fHigh = probe.value; if (previousSide === 1) fLow *= 0.5; previousSide = 1; }
      }
      last = rates.response;
    }
    occupied.fill(0);
    distributeTransientCharge(chargeBins, desired, last.state.capacitanceFcm2, occupied, "electron");
    storedV = occupied.reduce((sum, value) => sum + value, 0);
    trace.push({ step: index + 1, effectiveVoltageV: round(rates.effectiveVoltage, 5), storedV: round(storedV, 6), boxWkbAction: round(rates.boxAction, 6), backLoss: round(escapeFraction(rates.escape, durationUs), 8), feedbackIterations });
  }
  return { responseV: storedV, electronV: storedV, idealV, noBackV, screeningPenaltyV: Math.max(0, idealV - noBackV), backPenaltyV: Math.max(0, noBackV - storedV), action: last.action, dose: last.dose, state: electricalState(stack, project, voltage), cap: last.cap, occupied, chargeBins, trace, steps, material };
}

function simulateEraseTransient(stack, project, voltage, programmed, options = {}) {
  const steps = Math.round(clamp(finite(options.steps, 12), 4, 48));
  const material = options.material || programmed?.material || transientLayerBins(stack, project);
  const bins = material.rows, state = electricalState(stack, project, -voltage);
  const conversion = bins.map(bin => Q / state.capacitanceFcm2 * bin.electronCoupling);
  const ce = bins.map((bin, i) => bin.electronCapacityCm2 * conversion[i]);
  const ch = bins.map((bin, i) => bin.holeCapacityCm2 * conversion[i]);
  const holeWeights = sourceCaptureWeights(bins, "hole", "channel");
  const gateWeights = sourceCaptureWeights(bins, "electron", "gate");
  const initial = new Map((programmed?.chargeBins || []).map((bin, i) => [bin, programmed.occupied[i]]));
  let signed = options.signedOccupied?.length === bins.length ? options.signedOccupied.slice() : bins.map(bin => initial.get(bin) || 0);
  const durationUs = project.ersPulseUs / steps, pulseProject = { ...project, ersPulseUs: durationUs };
  let last = eraseAt(stack, pulseProject, voltage), electronV = 0, holeV = 0;
  const holeAssist = clamp(1 + .04 * Math.sqrt(Math.max(0, material.boxHoleTrapDrive)), 1, 1.6);
  const fieldActivation = -Math.expm1(-Math.pow(Math.max(0, voltage) / 5, 2));
  const eCeiling = ce.reduce((s, x) => s + x, 0), hCeiling = ch.reduce((s, x) => s + x, 0);
  let finalGate = { currentAcm2: 0, action: 0, barrierEV: 0 }, finalHoleRate = 0;
  const trace = [];
  for (let index = 0; index < steps; index++) {
    const current = signed.reduce((s, x) => s + x, 0);
    const binding = occupiedBindingFactor(bins, signed);
    const advance = estimate => {
      const effectiveVoltage = Math.max(0, voltage) + Math.max(0, estimate) * .24 * fieldActivation;
      const response = eraseAt(stack, pulseProject, effectiveVoltage);
      const gate = gateElectronSupply(material, project, effectiveVoltage);
      const holeRate = response.dose / durationUs * holeAssist;
      const holeSupply = response.cap.holeSheetCm2 * holeRate;
      const gateSupply = gate.currentAcm2 / Q * 1e-6;
      const field = Math.max(.05, response.state.fields.sioBox + response.state.fields.aloBox);
      const action = transientBoxWkbAction(material, stack, response.state, "electron");
      const escape = Math.min(.3, Math.exp(clamp(-.016 * action + .2 * material.boxDefectRisk + .016 * field, -30, 3))) * binding * fieldActivation / 100;
      const next = signed.map((q, i) => bipolarChargeStep(q, ce[i], ch[i], gateSupply * gateWeights[i] * conversion[i], holeSupply * holeWeights[i] * conversion[i], escape, durationUs));
      return { next, net: next.reduce((s, x) => s + x, 0), response, gate, holeRate, effectiveVoltage, action, escape };
    };
    let result = advance(current), iterations = 0;
    // Implicit endpoint-field solve only for large charge changes; each
    // local charge update is analytic even for a seconds-long pulse.
    if (Math.abs(result.net - current) > .03 * Math.max(.1, eCeiling + hCeiling)) {
      let low = -hCeiling, high = eCeiling;
      for (; iterations < 18; iterations++) {
        const estimate = (low + high) / 2;
        result = advance(estimate);
        if (Math.abs(result.net - estimate) < 1e-5) break;
        if (result.net > estimate) low = estimate; else high = estimate;
      }
    }
    signed = result.next; last = result.response; finalGate = result.gate; finalHoleRate = result.holeRate;
    electronV = signed.reduce((s, x) => s + Math.max(0, x), 0);
    holeV = signed.reduce((s, x) => s + Math.max(0, -x), 0);
    trace.push({ step: index + 1, effectiveVoltageV: round(result.effectiveVoltage, 5), electronV: round(electronV, 6), holeV: round(holeV, 6), boxWkbAction: round(result.action, 6), emissionBoost: round(escapeFraction(result.escape, durationUs), 8), gateElectronCurrentAcm2: finalGate.currentAcm2, feedbackIterations: iterations });
  }
  const sheet = sign => signed.map((q, i) => Math.max(0, sign * q) / Math.max(1e-30, conversion[i]));
  const centroid = charges => { const total = charges.reduce((s, q) => s + q, 0); return total > 1e-6 ? charges.reduce((s, q, i) => s + q * bins[i].zNm, 0) / total : null; };
  const electrons = sheet(1), holes = sheet(-1);
  const diagnostics = { gateElectronCurrentAcm2: finalGate.currentAcm2, gateWkbAction: finalGate.action, gateBarrierEV: finalGate.barrierEV,
    channelHoleSupplyCm2PerUs: last.cap.holeSheetCm2 * finalHoleRate,
    electronSheetCm2: electrons.reduce((s, q) => s + q, 0), holeSheetCm2: holes.reduce((s, q) => s + q, 0),
    electronCentroidNm: centroid(electrons), holeCentroidNm: centroid(holes), centroidOrigin: "channel / TOX interface",
    gateElectronSource: "gate", holeSource: "channel" };
  return { responseV: Math.max(0, (programmed?.responseV || 0) - electronV + holeV), deltaVthV: electronV - holeV, electronV, holeV, signedOccupied: signed, chargeBins: bins, diagnostics, action: last.action, dose: last.dose, state, cap: last.cap, trace, steps, material };
}

function solveTransientVoltage(fn, target, ceiling) {
  const step = 1.5;
  let previousVoltage = 0;
  let previous = fn(0.05);
  for (let voltage = step; voltage < ceiling + step; voltage += step) {
    const gateV = Math.min(ceiling, voltage);
    const probe = fn(gateV);
    if (probe.responseV >= target) {
      let low = previousVoltage;
      let high = gateV;
      let final = probe;
      for (let index = 0; index < 8; index++) {
        const mid = (low + high) / 2;
        const tested = fn(mid);
        if (tested.responseV >= target) { high = mid; final = tested; }
        else low = mid;
      }
      return { voltageV: high, reached: true, result: final, iterations: 8 };
    }
    previousVoltage = gateV;
    previous = probe;
    if (gateV === ceiling) break;
  }
  return { voltageV: ceiling, reached: false, result: previous, iterations: 8 };
}

function solveVoltage(fn, target, ceiling) {
  let low = 1;
  let high = ceiling;
  if (fn(high) < target) return { voltageV: ceiling, reached: false };
  for (let index = 0; index < 36; index++) {
    const mid = (low + high) / 2;
    if (fn(mid) >= target) high = mid;
    else low = mid;
  }
  return { voltageV: high, reached: true };
}

function wlRetentionPathMetrics(stack, project, mw0, material = transientLayerBins(stack, project), programmed) {
  const rows = material.rows.filter(row => ["sioBox","aloBox"].includes(row.kind));
  const state = electricalState(stack, project, clamp(Math.max(0.05, mw0 * 0.55), 0.05, 8));
  const gateEscapeAction = transientBoxWkbAction(material, stack, state, "electron");
  const totalBoxNm = rows.reduce((sum, row) => sum + row.dzNm, 0) || 1;
  let traversedNm = 0;
  let referenceAction = 0;
  let tatDrive = 0;
  let referenceTatDrive = 0;
  let gateWeightedSiNFraction = 0;
  let gateWeightedHfO2Fraction = 0;
  let sioWeight = 0;
  let aloWeight = 0;
  for (const row of rows) {
    const position = clamp((traversedNm + row.dzNm / 2) / totalBoxNm, 0, 1);
    traversedNm += row.dzNm;
    const gateWeight = 0.65 + 0.7 * position;
    const isSioBox = row.kind === "sioBox";
    const referenceAnchor = stack[row.kind]?.profileAnchors?.primary || PROFILE_LAYER_CONFIGS[row.kind]?.anchors?.primary;
    const referenceK = finite(referenceAnchor?.k, row.k);
    const referenceCbo = finite(referenceAnchor?.cboEV, row.cboEV);
    const referenceDefect = finite(referenceAnchor?.defectDensityE18, row.defectDensityE18);
    const referenceField = Math.max(0.01, state.fields[row.kind] * stack[row.kind].k / Math.max(1, referenceK));
    referenceAction += row.dzNm * 10 * Math.sqrt(0.5 * Math.max(0.03, referenceCbo - 0.045 * referenceField * position));
    tatDrive += row.defectDensityE18 * row.dzNm * gateWeight * Math.exp(-0.9 * row.cboEV);
    referenceTatDrive += referenceDefect * row.dzNm * gateWeight * Math.exp(-0.9 * referenceCbo);
    if (isSioBox) {
      const weight = row.dzNm * gateWeight;
      gateWeightedSiNFraction += row.endpointFraction * weight;
      sioWeight += weight;
    } else if (row.kind === "aloBox") {
      const weight = row.dzNm * gateWeight;
      gateWeightedHfO2Fraction += row.endpointFraction * weight;
      aloWeight += weight;
    }
  }
  gateWeightedSiNFraction /= Math.max(1e-12, sioWeight);
  gateWeightedHfO2Fraction /= Math.max(1e-12, aloWeight);
  const actionDeficit = Math.max(0, referenceAction - gateEscapeAction);
  const tatExcess = Math.max(0, tatDrive - referenceTatDrive);
  const storedChargeCentroid = storedTrapChargeCentroid(stack, programmed);
  const trapBindingEV = finite(stack.trap._profilePhysics?.electronBindingEV, stack.trap.electronDepthEV);
  const trapTraversalAction = stack.trap.thicknessNm * 10 * Math.sqrt(0.5 * Math.max(0.05, trapBindingEV));
  const channelEscapeAction = wkbAction(stack, project, clamp(Math.max(0.05, mw0 * 0.55), 0.05, 8), "electron")
    + storedChargeCentroid * trapTraversalAction;
  const gateChargeEscapeAction = gateEscapeAction + (1 - storedChargeCentroid) * trapTraversalAction;
  const centeredChannelAction = channelEscapeAction + (0.5 - storedChargeCentroid) * trapTraversalAction;
  const centeredGateAction = gateEscapeAction + 0.5 * trapTraversalAction;
  const escapeActionScale = 0.055;
  const locationLogEscapeRateRatio = Math.max(0,
    logSumExpPair(-escapeActionScale * channelEscapeAction, -escapeActionScale * gateChargeEscapeAction)
    - logSumExpPair(-escapeActionScale * centeredChannelAction, -escapeActionScale * centeredGateAction));
  const logEscapeRateRatio = clamp(0.09 * actionDeficit + 2.2 * tatExcess
    + 0.08 * gateWeightedSiNFraction * mw0 + 0.055 * gateWeightedHfO2Fraction * mw0
    + locationLogEscapeRateRatio, 0, 12);
  const escapeRateRatio = Math.exp(logEscapeRateRatio);
  return {
    gateEscapeAction,
    referenceAction,
    actionDeficit,
    tatDrive,
    tatExcess,
    gateWeightedSiNFraction,
    gateWeightedHfO2Fraction,
    storedChargeCentroid,
    channelEscapeAction,
    gateChargeEscapeAction,
    locationLogEscapeRateRatio,
    escapeRateRatio,
    retentionIndexPenalty: 0.55 * logEscapeRateRatio,
    lossSeverityPct: clamp(100 * (1 - Math.exp(-0.32 * logEscapeRateRatio)), 0, 98),
  };
}

function retentionMetrics(stack, project, mw0, material, programmed) {
  const temperatureK = project.temperatureC + 273.15;
  const thermal = Math.exp((temperatureK - 358.15) / 95);
  const boxBarrier = 0.16 * stack.sioBox.thicknessNm * finite(stack.sioBox._profilePhysics?.cboSqrtMean, Math.sqrt(Math.max(0.2, stack.sioBox.cboEV)))
    + 0.09 * stack.aloBox.thicknessNm * finite(stack.aloBox._profilePhysics?.cboSqrtMean, Math.sqrt(Math.max(0.2, stack.aloBox.cboEV)));
  let bindingWeight=0,bindingSum=0;
  programmed?.chargeBins?.forEach((bin,i)=>{const weight=(programmed.occupied[i]||0)/Math.max(1e-12,bin.electronCoupling);bindingWeight+=weight;bindingSum+=weight*bin.electronDepthEV;});
  const effectiveBinding=bindingWeight>0?bindingSum/bindingWeight:finite(stack.trap._profilePhysics?.electronBindingEV,stack.trap.electronDepthEV);
  const trapBinding = 1.8 * effectiveBinding - 1.15 * stack.trap.energySigmaEV;
  const hkTrapPenalty = 0.15 * stack.aloBox.electronDensityE18 + 0.1 * stack.aloBox.holeDensityE18 + 0.8 * stack.aloBox.energySigmaEV;
  const defectPenalty = 0.75 * finite(stack.sioBox._profilePhysics?.defectInterfaceWeightedE18, stack.sioBox.defectDensityE18)
    + 0.55 * finite(stack.aloBox._profilePhysics?.defectInterfaceWeightedE18, stack.aloBox.defectDensityE18) + hkTrapPenalty;
  const dtoxPenalty = 0.075 * stack.dtox.avgNAtPercent;
  const interfacePenalty = 0.0025 * finite(stack.sioBox.leftSecondaryPercent, 0) + 0.0015 * finite(stack.aloBox.leftSecondaryPercent, 0);
  const wlPath = wlRetentionPathMetrics(stack, project, mw0, material, programmed);
  const index = trapBinding + boxBarrier - defectPenalty - dtoxPenalty - interfacePenalty - wlPath.retentionIndexPenalty;
  const fastLoss = clamp(1.5 + 9 * stack.trap.energySigmaEV + 2.5 * defectPenalty, 0, 35);
  // Temperature scales loss hazard, never retained charge itself. Separate
  // nonnegative early and additional long-term hazards enforce time ordering
  // without forcing the 10 s point up to a cold-clamped 10-year value.
  // The existing 95 C thermal scale remains empirical, NOT a calibrated PF law.
  const earlyHazard = -Math.log1p(-fastLoss / 100) * thermal;
  const slowLogit = -(index - 2.44) * 1.5;
  const slowHazard = (Math.max(0, slowLogit) + Math.log1p(Math.exp(-Math.abs(slowLogit)))) * thermal;
  const retention10s = 100 * Math.exp(-earlyHazard);
  const retention10y = 100 * Math.exp(-earlyHazard - slowHazard);
  return {
    index,
    retention10sPct: retention10s,
    retention10yPct: retention10y,
    mw10sV: mw0 * retention10s / 100,
    mw10yV: mw0 * retention10y / 100,
    effectiveLifetimeS: YEAR_S * 10 * Math.exp(clamp(index - 3.2, -12, 12)) / thermal,
    earlyHazard, slowHazard, thermalAcceleration: thermal,
    wlPath,
  };
}

function targetUtility(value, target, span, higherIsBetter) {
  const signed = higherIsBetter ? value - target : target - value;
  return clamp(0.5 + signed / (2 * span), 0, 1);
}

export function chargeScoreValue(metrics, project = {}) {
  const mode = project.chargeScoreMode || metrics.chargeScoreMode || "pgm";
  return mode === "window" ? finite(metrics.memoryWindowV, finite(metrics.fixedPgmDeltaVthV, metrics.mw0V) - finite(metrics.fixedErsDeltaVthV, 0)) : finite(metrics.mw0V, 0);
}

export function scoreMetrics(metrics, projectInput = {}) {
  const project = normalizeProject(projectInput);
  const components = {
    pgm: metrics.pgmTargetReached ? targetUtility(metrics.pgmRequiredV, Math.min(project.voltageCeilingV, 21), 9, false) : 0,
    ers: metrics.ersTargetReached ? targetUtility(metrics.ersRequiredV, Math.min(project.voltageCeilingV, 20), 9, false) : 0,
    retention: targetUtility(metrics.retention10yPct, project.retentionTargetPct, 20, true),
    mw: targetUtility(chargeScoreValue(metrics, project), project.chargeScoreMode === "window" ? project.memoryWindowTargetV : project.mwTargetV, 5, true),
  };
  const weights = project.weights;
  const totalWeight = Object.values(weights).reduce((sum, value) => sum + Math.max(0, value), 0) || 1;
  const score = 100 * Object.entries(components).reduce((sum, [key, value]) => sum + value * weights[key], 0) / totalWeight;
  return { score: round(score, 4), components };
}

function buildStackMetrics(stack, project, fixedProgram, fixedErase, pgm, ers, retention) {
  const hardBreakdownVoltageV = breakdownVoltage(stack, project);
  const pgmBreakdown = breakdownAtState(stack, project, fixedProgram.state, project.pgmBiasV, "PGM");
  const ersBreakdown = breakdownAtState(stack, project, fixedErase.state, project.ersBiasV, "ERS");
  const operable = !pgmBreakdown.failed && !ersBreakdown.failed;
  const materialDevelopmentTargets = Object.keys(LAYER_META).map(key => {
    const pgmRow = pgmBreakdown.rows.find(row => row.key === key);
    const ersRow = ersBreakdown.rows.find(row => row.key === key);
    const worst = (ersRow?.utilizationPct || 0) > (pgmRow?.utilizationPct || 0) ? { ...ersRow, operation: "ERS" } : { ...pgmRow, operation: "PGM" };
    const nominalCurrentMVcm = worst.limitMVcm / project.breakdownStrengthFactor;
    const nominalRequiredMVcm = worst.fieldMVcm / project.breakdownStrengthFactor;
    return {
      ...worst,
      currentReady: worst.utilizationPct <= 100,
      nominalCurrentMVcm: round(nominalCurrentMVcm, 4),
      nominalRequiredMVcm: round(nominalRequiredMVcm, 4),
      improvementPct: round(Math.max(0, nominalRequiredMVcm / Math.max(0.001, nominalCurrentMVcm) - 1) * 100, 4),
    };
  });
  const eraseWindowV = fixedErase.responseV;
  const mw0V = Math.max(0, fixedProgram.responseV + eraseWindowV);
  const leakageLog = -13.2
    - 0.62 * stack.sioBox.thicknessNm * Math.sqrt(stack.sioBox.cboEV)
    - 0.34 * stack.aloBox.thicknessNm * Math.sqrt(stack.aloBox.cboEV)
    + 1.8 * stack.sioBox.defectDensityE18 + 1.25 * stack.aloBox.defectDensityE18
    + 0.35 * stack.aloBox.electronDensityE18 + 0.2 * stack.aloBox.holeDensityE18;
  const metrics = {
    pgmRequiredV: round(pgm.voltageV, 4),
    pgmTargetReached: pgm.reached,
    ersRequiredV: round(ers.voltageV, 4),
    ersTargetReached: ers.reached,
    operable,
    breakdown: !operable,
    breakdownLayers: [...new Set([...pgmBreakdown.failedLayers, ...ersBreakdown.failedLayers])],
    breakdownVoltageV: round(hardBreakdownVoltageV, 4),
    breakdownStrengthFactor: project.breakdownStrengthFactor,
    currentMaterialReady: operable,
    materialTargetRequired: !operable,
    materialDevelopmentTargets,
    pgmTargetMaterialGap: pgm.reached && pgm.voltageV >= hardBreakdownVoltageV,
    ersTargetMaterialGap: ers.reached && ers.voltageV >= hardBreakdownVoltageV,
    breakdownChecks: { pgm: pgmBreakdown, ers: ersBreakdown },
    fixedPgmDeltaVthV: round(fixedProgram.responseV, 4),
    fixedErsDeltaVthV: -round(fixedErase.responseV, 4),
    retention10sPct: round(retention.retention10sPct, 4),
    retention10yPct: round(retention.retention10yPct, 4),
    mw0V: round(mw0V, 4),
    mw10sV: round(retention.mw10sV, 4),
    mw10yV: round(retention.mw10yV, 4),
    capacitanceFcm2: fixedProgram.state.capacitanceFcm2,
    equivalentSiO2Nm: round(fixedProgram.state.equivalentSiO2Nm, 4),
    effectiveEotNm: round(fixedProgram.state.effectiveEotNm, 4),
    pgmWkbAction: round(fixedProgram.action, 5),
    ersWkbAction: round(fixedErase.action, 5),
    leakageAcm2: Math.pow(10, clamp(leakageLog, -30, -2)),
    retentionIndex: round(retention.index, 5),
    wlRetentionEscapeRateRatio: round(retention.wlPath.escapeRateRatio, 6),
    wlRetentionLossSeverityPct: round(retention.wlPath.lossSeverityPct, 4),
    wlGateEscapeWkbAction: round(retention.wlPath.gateEscapeAction, 5),
    wlGateWeightedSiNFraction: round(retention.wlPath.gateWeightedSiNFraction, 6),
    wlGateWeightedHfO2Fraction: round(retention.wlPath.gateWeightedHfO2Fraction, 6),
    trapStoredChargeCentroid: round(retention.wlPath.storedChargeCentroid, 6),
    trapChannelEscapeWkbAction: round(retention.wlPath.channelEscapeAction, 5),
    trapGateEscapeWkbAction: round(retention.wlPath.gateChargeEscapeAction, 5),
    trapCentroidEscapeRateRatio: round(Math.exp(retention.wlPath.locationLogEscapeRateRatio), 6),
    fieldsPgmMVcm: Object.fromEntries(Object.entries(fixedProgram.state.fields).map(([key, value]) => [key, round(value, 4)])),
    fieldsErsMVcm: Object.fromEntries(Object.entries(fixedErase.state.fields).map(([key, value]) => [key, round(value, 4)])),
    voltageShares: Object.fromEntries(Object.entries(fixedProgram.state.shares).map(([key, value]) => [key, round(value, 6)])),
    dtoxAverageNAtPercent: round(stack.dtox.avgNAtPercent, 5),
    electronSheetCapacityCm2: fixedProgram.cap.electronSheetCm2,
    holeSheetCapacityCm2: fixedProgram.cap.holeSheetCm2,
    trapSecondaryPercent: round(finite(stack.trap.averageSecondaryPercent, 0), 5),
    trapOAtPercent: round(finite(stack.trap.averageSecondaryPercent, 0), 5),
    trapCompositionCentroid: round(finite(stack.trap.compositionCentroid, 0.5), 5),
    sioBoxSecondaryPercent: round(finite(stack.sioBox.averageSecondaryPercent, 0), 5),
    sioBoxCompositionCentroid: round(finite(stack.sioBox.compositionCentroid, 0.5), 5),
    aloBoxSecondaryPercent: round(finite(stack.aloBox.averageSecondaryPercent, 0), 5),
    aloBoxCompositionCentroid: round(finite(stack.aloBox.compositionCentroid, 0.5), 5),
  };
  const scored = scoreMetrics(metrics, project);
  return { ...metrics, score: scored.score, scoreComponents: scored.components };
}

const physicsCache = new Map();
// Public callers never use a reduced-fidelity evaluator.
export function evaluateStack(stackInput = {}, projectInput = {}) { return evaluateStackHighFidelity(stackInput, projectInput); }
export function evaluateStackHighFidelity(stackInput = {}, projectInput = {}, options = {}) {
  const cacheKey = JSON.stringify([stackInput, projectInput, Math.round(clamp(finite(options.programSteps,12),4,48))]);
  if (physicsCache.has(cacheKey)) return physicsCache.get(cacheKey);
  const project = normalizeProject(projectInput);
  const stack = normalizeStack(stackInput);
  const steps = Math.round(clamp(finite(options.programSteps, 12), 4, 48));
  const material = transientLayerBins(stack, project);
  const fixedProgram = simulateProgramTransient(stack, project, project.pgmBiasV, { steps, material });
  const fixedErase = simulateEraseTransient(stack, project, Math.abs(project.ersBiasV), fixedProgram, { steps, material });
  const pgm = solveTransientVoltage(voltage => simulateProgramTransient(stack, project, voltage, { steps, material }), project.pgmTargetVthV, project.voltageCeilingV);
  const ers = solveTransientVoltage(voltage => { const r=simulateEraseTransient(stack, project, voltage, fixedProgram, { steps, material }); return {...r,responseV:-r.deltaVthV}; }, Math.abs(project.ersTargetVthV), project.voltageCeilingV);
  const pgmBreakdown = breakdownAtState(stack, project, fixedProgram.state, project.pgmBiasV, "PGM");
  const ersBreakdown = breakdownAtState(stack, project, fixedErase.state, project.ersBiasV, "ERS");
  const operable = !pgmBreakdown.failed && !ersBreakdown.failed;
  const mw0V = Math.max(0, fixedProgram.responseV);
  const retention = retentionMetrics(stack, project, mw0V, material, fixedProgram);
  const detailedMetrics = {
    ...buildStackMetrics(stack,project,fixedProgram,fixedErase,pgm,ers,retention),
    pgmRequiredV: round(pgm.voltageV, 4),
    pgmTargetReached: pgm.reached,
    ersRequiredV: round(ers.voltageV, 4),
    ersTargetReached: ers.reached,
    operable,
    breakdown: !operable,
    breakdownLayers: [...new Set([...pgmBreakdown.failedLayers, ...ersBreakdown.failedLayers])],
    currentMaterialReady: operable,
    materialTargetRequired: !operable,
    breakdownChecks: { pgm: pgmBreakdown, ers: ersBreakdown },
    fixedPgmDeltaVthV: round(fixedProgram.responseV, 4),
    fixedErsDeltaVthV: round(fixedErase.deltaVthV, 4),
    memoryWindowV: round(fixedProgram.responseV-fixedErase.deltaVthV,4),
    chargeScoreMode: project.chargeScoreMode,
    eraseDiagnostics: fixedErase.diagnostics,
    retention10sPct: round(retention.retention10sPct, 4),
    retention10yPct: round(retention.retention10yPct, 4),
    mw0V: round(mw0V, 4),
    mw10sV: round(retention.mw10sV, 4),
    mw10yV: round(retention.mw10yV, 4),
    retentionIndex: round(retention.index, 5),
    wlRetentionEscapeRateRatio: round(retention.wlPath.escapeRateRatio, 6),
    wlRetentionLossSeverityPct: round(retention.wlPath.lossSeverityPct, 4),
    wlGateEscapeWkbAction: round(retention.wlPath.gateEscapeAction, 5),
    wlGateWeightedSiNFraction: round(retention.wlPath.gateWeightedSiNFraction, 6),
    wlGateWeightedHfO2Fraction: round(retention.wlPath.gateWeightedHfO2Fraction, 6),
    trapStoredChargeCentroid: round(retention.wlPath.storedChargeCentroid, 6),
    trapChannelEscapeWkbAction: round(retention.wlPath.channelEscapeAction, 5),
    trapGateEscapeWkbAction: round(retention.wlPath.gateChargeEscapeAction, 5),
    trapCentroidEscapeRateRatio: round(Math.exp(retention.wlPath.locationLogEscapeRateRatio), 6),
    pgmWkbAction: round(fixedProgram.action, 5),
    ersWkbAction: round(fixedErase.action, 5),
    physicsEngine: PROFILE_SCREENING_PHYSICS_ENGINE,
    physicsFidelity: "1 Å local-bin · 12-step PGM/ERS · charge-field feedback · 8-iteration target solve",
    programTransientSteps: steps,
    eraseTransientSteps: steps,
    targetSearchIterations: 8,
    localTransientBinCount: material.rows.length,
    chargeFieldTrace: { program: fixedProgram.trace, erase: fixedErase.trace },
    saturation: {
      capacityCeilingV: round(fixedProgram.cap.electronV, 5),
      fillPercent: round(fixedProgram.responseV / Math.max(1e-9, fixedProgram.cap.electronV) * 100, 4),
      screeningPenaltyV: round(fixedProgram.screeningPenaltyV, 5),
      backTunnelingPenaltyV: round(fixedProgram.backPenaltyV, 5),
    },
  };
  const scored = scoreMetrics(detailedMetrics, project);
  const result = {stack,project,metrics:{...detailedMetrics,score:scored.score,scoreComponents:scored.components},physics:{program:fixedProgram,erase:fixedErase,retention,material}};
  physicsCache.set(cacheKey,result);if(physicsCache.size>4)physicsCache.delete(physicsCache.keys().next().value);
  return result;
}

function maximumIncrementalSlope(points = []) {
  let best = { slopeVPerV: 0, fromV: null, toV: null };
  for (let index = 1; index < points.length; index++) {
    const dx = Math.abs(points[index].gateV) - Math.abs(points[index - 1].gateV);
    if (dx <= 0) continue;
    const slope = Math.abs((points[index].deltaVthV - points[index - 1].deltaVthV) / dx);
    if (slope > best.slopeVPerV) best = { slopeVPerV: slope, fromV: Math.abs(points[index - 1].gateV), toV: Math.abs(points[index].gateV) };
  }
  return { slopeVPerV: round(best.slopeVPerV, 5), fromV: best.fromV, toV: best.toV };
}

// Stateful pulse sweep shared by all four Labs. Every voltage point
// resolves a 12-step local-bin transient with charge-field feedback and BOX escape.
export function incrementalPulseSweep(stackInput = {}, projectInput = {}) {
  const project = normalizeProject(projectInput);
  const stack = normalizeStack(stackInput);
  const material = transientLayerBins(stack, project);
  const step = project.isPulseStepV;
  const program = [], capacityOnly = [], screeningOnly = [], erase = [];
  let actualV = 0, capacityVth = 0, screenedV = 0;
  const values = (start, end) => {
    const low = Math.min(Math.abs(start), Math.abs(end));
    const high = Math.max(Math.abs(start), Math.abs(end));
    const count = Math.min(500, Math.floor((high - low) / step + 1e-8) + 1);
    const points = Array.from({ length: count }, (_, index) => round(low + index * step, 6));
    // Include the requested ceiling even when the final interval is shorter.
    if (high - points.at(-1) > 1e-7) points.push(high);
    return points;
  };
  let lastProgram = null;
  for (const voltage of values(project.isppStartV, project.isppMaxV)) {
    // The 0 V point is the unpulsed initial state, not a finite-field pulse.
    if (voltage === 0) {
      program.push({ gateV: 0, deltaVthV: 0 });
      capacityOnly.push({ gateV: 0, deltaVthV: 0 });
      screeningOnly.push({ gateV: 0, deltaVthV: 0 });
      continue;
    }
    const pulse = simulateProgramTransient(stack, project, voltage, { steps: 12, material, initialElectronV: actualV });
    actualV = pulse.responseV;
    capacityVth = simulateProgramTransient(stack, project, voltage, {steps:12,material,initialElectronV:capacityVth,screen:false,back:false}).responseV;
    screenedV = simulateProgramTransient(stack, project, voltage, {steps:12,material,initialElectronV:screenedV,back:false}).responseV;
    lastProgram = pulse;
    program.push({ gateV: voltage, deltaVthV: round(actualV, 5) });
    capacityOnly.push({ gateV: voltage, deltaVthV: round(capacityVth, 5) });
    screeningOnly.push({ gateV: voltage, deltaVthV: round(screenedV, 5) });
  }
  let electronV = actualV, holeV = 0, signedOccupied;
  let eraseDiagnostics = null;
  for (const magnitude of values(project.ispeStartV, project.ispeMaxV)) {
    if (magnitude === 0) {
      erase.push({ gateV: 0, deltaVthV: round(electronV - holeV, 5) });
      continue;
    }
    const pulse = simulateEraseTransient(stack, project, magnitude, lastProgram || { responseV: actualV, material }, { steps: 12, material, signedOccupied });
    signedOccupied = pulse.signedOccupied;
    eraseDiagnostics = pulse.diagnostics;
    electronV = pulse.electronV;
    holeV = pulse.holeV;
    erase.push({ gateV: -magnitude, deltaVthV: round(electronV - holeV, 5) });
  }
  const hit = (points, target, direction) => points.find(point => direction > 0 ? point.deltaVthV >= target : point.deltaVthV <= target) || null;
  const capacityCeilingV = lastProgram?.cap?.electronV || 0;
  const screeningPenaltyV = Math.max(0, capacityVth - screenedV);
  const backPenaltyV = Math.max(0, screenedV - actualV);
  const fillPercent = capacityCeilingV ? actualV / capacityCeilingV * 100 : 0;
  const dominant = fillPercent >= 92 ? "trap capacity" : backPenaltyV > screeningPenaltyV && backPenaltyV > 0.02 ? "BOX back-tunneling" : screeningPenaltyV > 0.02 ? "space-charge screening" : "injection-limited";
  return {
    physicsEngine: PROFILE_SCREENING_PHYSICS_ENGINE,
    stepV: step,
    program,
    capacityOnly,
    screeningOnly,
    erase,
    maxIsppSlope: maximumIncrementalSlope(program),
    maxIspeSlope: maximumIncrementalSlope(erase),
    eraseDiagnostics,
    targets: {
      program: hit(program, project.pgmTargetVthV, 1),
      erase: hit(erase, project.ersTargetVthV, -1),
    },
    saturation: {
      dominant,
      capacityCeilingV: round(capacityCeilingV, 5),
      fillPercent: round(fillPercent, 4),
      headroomV: round(Math.max(0, capacityCeilingV - actualV), 5),
      screeningPenaltyV: round(screeningPenaltyV, 5),
      backTunnelingPenaltyV: round(backPenaltyV, 5),
    },
    final: { electronV: round(electronV, 5), holeV: round(holeV, 5), deltaVthV: round(electronV - holeV, 5) },
  };
}

// Chart interpolation, not a new lifetime fit. The cumulative hazard is
// constrained to the same 10 s and 10-year KPI endpoints and remains monotone.
export function retentionAtTime(metrics, seconds, beta = 0.4) {
  const t = Math.max(0, finite(seconds, 0));
  const initial = Math.max(0, finite(metrics.mw0V, 0));
  if (t === 0) return initial;
  const b = clamp(finite(beta, 0.4), 0.05, 1);
  const early = clamp(finite(metrics.retention10sPct, 100) / 100, 1e-15, 1);
  const late = clamp(finite(metrics.retention10yPct, 100) / 100, 1e-15, early);
  const h10 = -Math.log(early), hy = -Math.log(late);
  const hazard = t <= 10 ? h10 * Math.pow(t / 10, b)
    : h10 + (hy - h10) * (Math.pow(t, b) - Math.pow(10, b)) / (Math.pow(315576000, b) - Math.pow(10, b));
  return initial * Math.exp(-hazard);
}

export function profileLayerDetails(stackInput={},projectInput={},kind='trap') {
  if(!['dtox','trap','sioBox','aloBox'].includes(kind))throw Error('Unsupported layer: '+kind);
  const {stack,project,physics}=evaluateStackHighFidelity(stackInput,projectInput),pgm=physics.program,ers=physics.erase;
  const electricalTotal=physics.material.rows.reduce((s,b)=>s+b.electricalNm,0);
  const layer=stack[kind],compositionMaxPercent=kind==='dtox'?50:kind==='trap'?66.7:100;
  const bins=physics.material.rows.filter(b=>b.kind===kind).map(b=>{
    const index=pgm.chargeBins.indexOf(b),qwiV=index<0?0:pgm.occupied[index];
    const capturedSheetCm2=qwiV*pgm.state.capacitanceFcm2/(Q*b.electronCoupling);
    const radial=project.geometry==='cylinder'?(project.radiusNm+b.zNm-b.depthNm+layer.thicknessNm/2)/(project.radiusNm+b.zNm):1;
    const pgmFieldMVcm=Math.abs(project.pgmBiasV)*b.electricalNm/electricalTotal/b.dzNm*10,ersFieldMVcm=Math.abs(project.ersBiasV)*b.electricalNm/electricalTotal/b.dzNm*10;
    const f=b.endpointFraction,nominalEbdMVcm=kind==='dtox'?dtoxNominalBreakdownField({...stack,dtox:{...layer,profileNAtPercent:[b.compositionPercent]}},project):kind==='trap'?project.breakdownSiNMVcm*(1-f)+project.breakdownSiO2MVcm*f:kind==='sioBox'?project.breakdownSiO2MVcm*(1-f)+project.breakdownSiNMVcm*f:project.breakdownAl2O3MVcm*(1-f)+project.breakdownHfO2MVcm*f;
    const appliedEbdMVcm=nominalEbdMVcm*project.breakdownStrengthFactor,worstFieldMVcm=Math.max(pgmFieldMVcm,ersFieldMVcm);
    return {...b,depthA:b.index,oxygenAtPercent:kind==='trap'?b.compositionPercent:null,centerFraction:b.center,couplingWeight:b.electronCoupling,availableSheetCm2:b.electronCapacityCm2,capturedSheetCm2,qwiV,occupancyPct:100*capturedSheetCm2/Math.max(1,b.electronCapacityCm2),pgmFieldMVcm,ersFieldMVcm,worstFieldMVcm,nominalEbdMVcm,appliedEbdMVcm,utilizationPct:100*worstFieldMVcm/appliedEbdMVcm,barrierRisk:b.defectDensityE18*(1+worstFieldMVcm)*Math.exp(-b.cboEV)};
  });
  const worst=bins.reduce((a,b)=>!a||b.worstFieldMVcm>a.worstFieldMVcm?b:a,null),worstUtilization=bins.reduce((a,b)=>!a||b.utilizationPct>a.utilizationPct?b:a,null);
  return {kind,bins,compositionMaxPercent,pgmFieldAverageMVcm:pgm.state.fields[kind],ersFieldAverageMVcm:ers.state.fields[kind],emaxMVcm:worst?.worstFieldMVcm||0,emaxDepthA:worst?.depthA||0,worstUtilization,capturedSheetCm2:bins.reduce((s,b)=>s+b.capturedSheetCm2,0),boundarySource:stack.dtox.boundarySource||'selected-dtox-candidate'};
}

function candidateId(kind) {
  return `${kind}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

export function makeCandidate(kind, stack, project, options = {}) {
  const evaluated = options.physicsEngine === "tox-equivalent"
    ? evaluateStackHighFidelity(stack, project)
    : evaluateStack(stack, project);
  return {
    id: options.id || candidateId(kind),
    schema: PACKAGE_SCHEMA,
    modelVersion: MODEL_VERSION,
    kind,
    name: options.name || `${LAYER_META[kind]?.label || kind} candidate`,
    source: options.source || "onoa-workbench",
    createdAt: options.createdAt || new Date().toISOString(),
    parentIds: options.parentIds || [],
    rank: options.rank ?? null,
    pareto: !!options.pareto,
    stack: evaluated.stack,
    project: evaluated.project,
    metrics: evaluated.metrics,
    trace: options.trace || null,
    selectionReason: options.selectionReason || null,
    selectionDistance: options.selectionDistance ?? null,
    notes: options.notes || "",
  };
}

export function paretoFlags(candidates, project = candidates[0]?.project || {}) {
  return candidates.map((candidate, index) => !candidates.some((other, otherIndex) => {
    if (index === otherIndex) return false;
    const a = candidate.metrics;
    const b = other.metrics;
    const voltage = (m, mode) => m[`${mode}TargetReached`] === false ? Infinity : m[`${mode}RequiredV`];
    const noWorse = voltage(b, "pgm") <= voltage(a, "pgm") && voltage(b, "ers") <= voltage(a, "ers")
      && b.retention10yPct >= a.retention10yPct && chargeScoreValue(b, project) >= chargeScoreValue(a, project);
    const strictly = voltage(b, "pgm") < voltage(a, "pgm") || voltage(b, "ers") < voltage(a, "ers")
      || b.retention10yPct > a.retention10yPct || chargeScoreValue(b, project) > chargeScoreValue(a, project);
    return noWorse && strictly;
  }));
}

export function rerankCandidates(candidates = [], projectInput = {}) {
  const project = normalizeProject(projectInput);
  const projectSignature = JSON.stringify(project);
  let screeningNeedsRescore = false;
  let evaluated = candidates.map(candidate => {
    if (candidate.modelVersion === MODEL_VERSION && candidate.metrics?.physicsEngine === PROFILE_SCREENING_PHYSICS_ENGINE
      && candidate.project && JSON.stringify(candidate.project) === projectSignature) return { ...candidate, project };
    screeningNeedsRescore = screeningNeedsRescore || !!candidate.screeningMethod;
    const result = candidate.metrics?.physicsEngine === PROFILE_SCREENING_PHYSICS_ENGINE
      ? evaluateStackHighFidelity(candidate.stack, project)
      : evaluateStack(candidate.stack, project);
    return { ...candidate, modelVersion: MODEL_VERSION, stack: result.stack, project: result.project, metrics: result.metrics };
  });
  const screeningKind = evaluated.find(candidate => candidate.screeningMethod)?.kind;
  if (screeningNeedsRescore && screeningKind && PROFILE_LAYER_CONFIGS[screeningKind]) {
    const first = evaluated.find(candidate => candidate.kind === screeningKind);
    const baselineStack = clone(first.stack);
    const layer = baselineStack[screeningKind];
    const maxSecondary = finite(PROFILE_LAYER_CONFIGS[screeningKind].compositionMaxPercent, 100);
    const points = Math.max(11, Math.round(layer.thicknessNm * 10) + 1);
    layer.profileSecondaryPercent = maskProfile(Array(points).fill(0), layer.thicknessNm, layer.forcedLeftPrimaryNm || 0, layer.forcedRightPrimaryNm || 0,
      maxSecondary, finite(PROFILE_LAYER_CONFIGS[screeningKind].forcedBoundarySecondaryPercent, 0));
    const baselineMetrics = first.metrics?.physicsEngine === PROFILE_SCREENING_PHYSICS_ENGINE
      ? evaluateStackHighFidelity(baselineStack, project).metrics
      : evaluateStack(baselineStack, project).metrics;
    const tracker = layerScreenRangeTracker();
    evaluated.forEach(candidate => tracker.add(layerScreenSignals(candidate, baselineMetrics)));
    const ranges = tracker.snapshot();
    const plan = { project, baselineMetrics };
    evaluated = evaluated.map(candidate => layerScreenScore(candidate, plan, ranges));
  }
  evaluated.sort((a, b) => b.metrics.score - a.metrics.score);
  const flags = paretoFlags(evaluated);
  return evaluated.map((candidate, index) => ({ ...candidate, rank: index + 1, pareto: flags[index] }));
}

function baseWithImports(imported = {}, projectInput = {}) {
  const stack = projectReferenceStack(projectInput);
  for (const key of ["dtox", "trap", "sioBox", "aloBox"]) {
    const candidate = imported[key];
    if (candidate?.stack?.[key]) stack[key] = clone(candidate.stack[key]);
  }
  return normalizeStack(stack);
}

function profileFromControlValues(values, points) {
  return Array.from({ length: points }, (_, index) => {
    const position = index / Math.max(1, points - 1) * (values.length - 1);
    const left = Math.floor(position);
    const right = Math.min(values.length - 1, left + 1);
    const fraction = position - left;
    return values[left] * (1 - fraction) + values[right] * fraction;
  });
}

function gaussianPeakProfile(positions, amplitude, width, background, points, maxSecondary) {
  return Array.from({ length: points }, (_, index) => {
    const x = index / Math.max(1, points - 1);
    const value = positions.reduce((sum, position) => sum + amplitude * Math.exp(-0.5 * Math.pow((x - position) / width, 2)), background);
    return clamp(value, 0, maxSecondary);
  });
}

function expandedProfileTemplates(mode, maxSecondary) {
  const out = [];
  const seen = new Set();
  const render = (template, points = 41) => template.kind === "control"
    ? profileFromControlValues(template.values, points)
    : gaussianPeakProfile(template.positions, template.amplitude, template.width, template.background, points, maxSecondary);
  const add = template => {
    const key = render(template).map(value => value.toFixed(2)).join(",");
    if (seen.has(key)) return;
    seen.add(key);
    out.push(template);
  };
  const levels = step => Array.from({ length: Math.round(maxSecondary / step) + 1 }, (_, index) => Math.min(maxSecondary, index * step));
  const tuples = (values, count, callback, current = []) => {
    if (current.length === count) { callback(current); return; }
    for (const value of values) tuples(values, count, callback, [...current, value]);
  };
  const combinations = (values, count, callback, start = 0, current = []) => {
    if (current.length === count) { callback(current); return; }
    for (let index = start; index <= values.length - (count - current.length); index++) combinations(values, count, callback, index + 1, [...current, values[index]]);
  };
  const addControl = (nodes, step) => tuples(levels(step), nodes, values => add({
    kind: "control", values, family: `Legacy P${nodes} control`, controls: values.map(value => round(value, 2)).join("→"),
    feature: { kind: "control", zone: "full", peakCount: 0, width: 0, legacy: true },
  }));
  addControl(2, maxSecondary / 10);
  addControl(3, maxSecondary / 5);
  if (mode !== "quick") { addControl(3, maxSecondary / 10); addControl(4, maxSecondary / 5); }
  if (mode === "deep") addControl(5, maxSecondary / 4);
  const widthName = width => width < 0.03 ? "very steep" : width < 0.06 ? "steep" : width < 0.12 ? "medium" : "broad";
  const zoneName = { channel: "Channel-side", internal: "Internal", full: "Full-layer", outer: "Outer-side" };
  const addPeakSet = (grid, maxPeaks, amplitudes, widths, backgrounds, zone, extra = {}) => {
    for (let peakCount = 1; peakCount <= maxPeaks; peakCount++) combinations(grid, peakCount, positions => {
      for (const amplitude of amplitudes) for (const width of widths) for (const background of backgrounds) add({
        kind: "peak", positions, amplitude, width, background,
        family: `${extra.prefix || zoneName[zone] || zone} ${peakCount}-peak · ${widthName(width)}`,
        controls: `x=${positions.map(value => round(value, 3)).join("/")} · A=${round(amplitude, 2)} · σ=${round(width, 3)} · bg=${round(background, 2)}`,
        feature: { kind: "peak", zone, peakCount, width, positions, ...extra },
      });
    });
  };
  const addConnectedBroad = () => {
    const widths = [0.1, 0.16, 0.24];
    const patterns = {
      1: [[0.3], [0.5], [0.7]],
      2: [[0.25, 0.5], [0.38, 0.62], [0.5, 0.75]],
      3: [[0.18, 0.4, 0.62], [0.28, 0.5, 0.72], [0.38, 0.6, 0.82]],
    };
    const amplitudes = mode === "deep" ? [maxSecondary * 0.45, maxSecondary * 0.7, maxSecondary] : mode === "standard" ? [maxSecondary * 0.6, maxSecondary] : [maxSecondary];
    const backgrounds = mode === "quick" ? [0] : [0, maxSecondary * 0.1];
    for (const peakCount of [1, 2, 3]) for (let widthIndex = 0; widthIndex < widths.length; widthIndex++) {
      const width = widths[widthIndex];
      for (const positions of patterns[peakCount]) for (const amplitude of amplitudes) for (const background of backgrounds) add({
        kind: "peak", positions, amplitude, width, background,
        family: `Connected broad ${peakCount}-peak · L${widthIndex + 1}`,
        controls: `x=${positions.join("/")} · σ=${width} · A=${round(amplitude, 2)} · bg=${round(background, 2)}`,
        feature: { kind: "connected-broad", zone: "full", peakCount, width, broadLevel: widthIndex + 1, positions },
      });
    }
  };
  if (mode === "quick") {
    addPeakSet([0.25, 0.5, 0.75], 2, [maxSecondary], [0.04, 0.14], [0], "internal", { legacy: true, prefix: "Legacy internal" });
    addPeakSet([0.72, 0.88, 0.96], 2, [maxSecondary], [0.04, 0.14], [0], "outer", { legacy: true, prefix: "Legacy outer-side" });
  } else if (mode === "standard") {
    addPeakSet([0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88], 3, [maxSecondary * 0.5, maxSecondary], [0.035, 0.08, 0.16], [0, maxSecondary * 0.2], "internal", { legacy: true, prefix: "Legacy internal" });
    addPeakSet([0.58, 0.7, 0.8, 0.9, 0.97], 2, [maxSecondary * 0.5, maxSecondary], [0.035, 0.08, 0.16], [0, maxSecondary * 0.2], "outer", { legacy: true, prefix: "Legacy outer-side" });
  } else {
    addPeakSet([0.1, 0.22, 0.34, 0.46, 0.58, 0.7, 0.82, 0.94], 4, [maxSecondary * 0.5, maxSecondary * 0.75, maxSecondary], [0.035, 0.08, 0.16], [0, maxSecondary * 0.2], "internal", { legacy: true, prefix: "Legacy internal" });
    addPeakSet([0.55, 0.65, 0.75, 0.85, 0.94, 0.98], 3, [maxSecondary * 0.5, maxSecondary * 0.75, maxSecondary], [0.035, 0.08, 0.16], [0, maxSecondary * 0.2], "outer", { legacy: true, prefix: "Legacy outer-side" });
  }
  if (mode === "quick") {
    addPeakSet([0.02, 0.1, 0.2, 0.32], 3, [maxSecondary], [0.03, 0.09], [0], "channel");
    addPeakSet([0.05, 0.23, 0.41, 0.59, 0.77, 0.95], 6, [maxSecondary], [0.025, 0.09], [0], "full");
    addPeakSet([0.72, 0.88, 0.98], 2, [maxSecondary], [0.04, 0.14], [0], "outer");
  } else if (mode === "standard") {
    addPeakSet([0.02, 0.08, 0.15, 0.23, 0.31, 0.39], 3, [maxSecondary * 0.5, maxSecondary], [0.025, 0.06, 0.13], [0, maxSecondary * 0.2], "channel");
    addPeakSet([0.04, 0.17, 0.3, 0.43, 0.57, 0.7, 0.83, 0.96], 8, [maxSecondary * 0.5, maxSecondary], [0.025, 0.07, 0.15], [0, maxSecondary * 0.2], "full");
    addPeakSet([0.58, 0.7, 0.8, 0.9, 0.97], 3, [maxSecondary * 0.5, maxSecondary], [0.035, 0.08, 0.16], [0, maxSecondary * 0.2], "outer");
  } else {
    addPeakSet([0.01, 0.07, 0.14, 0.21, 0.29, 0.38], 3, [maxSecondary * 0.5, maxSecondary * 0.75, maxSecondary], [0.018, 0.035, 0.075, 0.15], [0, maxSecondary * 0.2], "channel");
    addPeakSet([0.02, 0.125, 0.23, 0.335, 0.44, 0.56, 0.665, 0.77, 0.875, 0.98], 10, [maxSecondary * 0.4, maxSecondary * 0.7, maxSecondary], [0.018, 0.04, 0.08, 0.16], [0, maxSecondary * 0.15], "full");
    addPeakSet([0.55, 0.65, 0.75, 0.85, 0.94, 0.99], 3, [maxSecondary * 0.5, maxSecondary * 0.75, maxSecondary], [0.018, 0.04, 0.08, 0.16], [0, maxSecondary * 0.2], "outer");
  }
  addConnectedBroad();
  return { templates: out, render };
}

function maskProfile(profile, thicknessNm, leftNm, rightNm, maxPercent, forcedPercent = 0) {
  const out = profile.map(value => clamp(value, 0, maxPercent));
  const leftBins = Math.round(clamp(leftNm, 0, thicknessNm) / thicknessNm * out.length);
  const rightBins = Math.round(clamp(rightNm, 0, thicknessNm) / thicknessNm * out.length);
  const boundaryValue = Math.max(0, forcedPercent);
  for (let index = 0; index < leftBins && index < out.length; index++) out[index] = boundaryValue;
  for (let index = Math.max(0, out.length - rightBins); index < out.length; index++) out[index] = boundaryValue;
  return out;
}

function layerScreenPlan(kind, projectInput = {}, imported = {}, mode = "standard", options = {}) {
  const project = normalizeProject(projectInput);
  mode = ["quick", "standard", "deep"].includes(mode) ? mode : project.screeningDepth;
  const base = baseWithImports(imported, project);
  if (!["trap", "sioBox", "aloBox"].includes(kind)) throw new Error(`Unsupported screening layer: ${kind}`);
  const config = PROFILE_LAYER_CONFIGS[kind];
  const [defaultMin, defaultMax] = config.thicknessRangeNm;
  const minT = clamp(finite(options.thicknessMinNm, defaultMin), 1, 20);
  const maxT = clamp(finite(options.thicknessMaxNm, defaultMax), minT, 20);
  const tCount = mode === "quick" ? 3 : mode === "deep" ? 11 : 7;
  const thickness = Array.from({ length: tCount }, (_, index) => round(minT + (maxT - minT) * index / Math.max(1, tCount - 1), 2));
  const compositionMax = finite(config.compositionMaxPercent, 100);
  const maxSecondary = clamp(finite(options.maxSecondaryPercent, compositionMax), 0, compositionMax);
  const forcedLeftPrimaryNm = finite(options.forcedLeftPrimaryNm, 0);
  const forcedRightPrimaryNm = finite(options.forcedRightPrimaryNm, 0);
  const forcedBoundarySecondaryPercent = finite(config.forcedBoundarySecondaryPercent, 0);
  const expanded = expandedProfileTemplates(mode, maxSecondary);
  const total = expanded.templates.length;
  function* variants() {
    for (let templateIndex = 0; templateIndex < expanded.templates.length; templateIndex++) {
      const template = expanded.templates[templateIndex];
      const t = thickness[(templateIndex * 5 + finite(template.feature?.peakCount, 0)) % thickness.length];
      const points = Math.max(11, Math.round(t * 10) + 1);
      const profile = expanded.render(template, points);
      yield {
        thicknessNm: t,
        profileSecondaryPercent: maskProfile(profile, t,
          forcedLeftPrimaryNm, forcedRightPrimaryNm, maxSecondary, forcedBoundarySecondaryPercent),
        profileFamily: template.family,
        profilePeakSecondaryPercent: Math.max(...profile),
        profileWidth: template.width || 0,
        profileShift: 0,
        profileFeature: clone(template.feature),
        profileControls: template.controls,
        forcedLeftPrimaryNm,
        forcedRightPrimaryNm,
        profileAnchors: clone(base[kind].profileAnchors || config.anchors),
      };
    }
  }
  const baselineStack = clone(base);
  const baselinePoints = Math.max(11, Math.round(baselineStack[kind].thicknessNm * 10) + 1);
  baselineStack[kind].profileSecondaryPercent = maskProfile(Array(baselinePoints).fill(0), baselineStack[kind].thicknessNm,
    forcedLeftPrimaryNm, forcedRightPrimaryNm, maxSecondary, forcedBoundarySecondaryPercent);
  const baselineMetrics = evaluateStackHighFidelity(baselineStack, project).metrics;
  return { project, mode, base, kind, config, variants, total, baselineMetrics, compositionMax, maxSecondary, minT, maxT, forcedLeftPrimaryNm, forcedRightPrimaryNm, forcedBoundarySecondaryPercent };
}

function screenCandidate(plan, params) {
  const stack = clone(plan.base);
  stack[plan.kind] = { ...stack[plan.kind], ...params };
  const unit = plan.kind === "trap" ? "at.%" : "%";
  return makeCandidate(plan.kind, stack, plan.project, {
    name: `${LAYER_META[plan.kind].label} · ${params.thicknessNm} nm · ${params.profileFamily} · ${round(meanProfile(params.profileSecondaryPercent), 1)} ${unit} ${PROFILE_LAYER_CONFIGS[plan.kind].secondary}`,
    source: `${plan.kind}-${plan.mode}-screening`,
    trace: { method: PROFILE_SCREENING_PHYSICS_ENGINE, profileFeature: clone(params.profileFeature || { kind: params.profileFamily || "profile", zone: "full", peakCount: 0, width: 0 }), controls: params.profileControls || "" },
    physicsEngine: "tox-equivalent",
  });
}

function layerScreenSignals(candidate, baselineMetrics, project = candidate.project || {}) {
  return {
    retention: finite(candidate.metrics.retention10yPct, 0),
    pgm: finite(baselineMetrics.pgmRequiredV, 0) - finite(candidate.metrics.pgmRequiredV, 0),
    ers: finite(baselineMetrics.ersRequiredV, 0) - finite(candidate.metrics.ersRequiredV, 0),
    mw: chargeScoreValue(candidate.metrics, project),
  };
}

function layerScreenRangeTracker() {
  const ranges = Object.fromEntries(["retention", "pgm", "ers", "mw"].map(key => [key, { min: Infinity, max: -Infinity }]));
  return {
    add(values) { for (const key of Object.keys(ranges)) { ranges[key].min = Math.min(ranges[key].min, values[key]); ranges[key].max = Math.max(ranges[key].max, values[key]); } },
    snapshot() { return Object.fromEntries(Object.entries(ranges).map(([key, value]) => [key, { min: Number.isFinite(value.min) ? value.min : 0, max: Number.isFinite(value.max) ? value.max : 1, span: Math.max(1e-12, value.max - value.min) }])); },
  };
}

export function scoreScreeningMetrics(metrics, baselineMetrics, project, ranges) {
  const values=layerScreenSignals({metrics},baselineMetrics,project);
  const components=Object.fromEntries(Object.keys(values).map(key=>[key,(values[key]-ranges[key].min)/Math.max(1e-12,ranges[key].span)]));
  // A voltage ceiling is a censored search result, not an achieved low voltage.
  for (const mode of ["pgm", "ers"]) if (metrics[`${mode}TargetReached`] === false) components[mode] = 0;
  const weightSum=Object.values(project.weights).reduce((s,v)=>s+Math.max(0,v),0)||1;
  const weighted=100*Object.entries(components).reduce((s,[k,v])=>s+v*Math.max(0,finite(project.weights[k],0)),0)/weightSum;
  const wlRetentionPenalty=.6*finite(metrics.wlRetentionLossSeverityPct,0)+.8*Math.max(0,project.retentionTargetPct-metrics.retention10yPct);
  return {values,components,wlRetentionPenalty,score:round(clamp(weighted-wlRetentionPenalty,0,100),4)};
}
function layerScreenScore(candidate, plan, ranges) {
  const {values,components,wlRetentionPenalty,score}=scoreScreeningMetrics(candidate.metrics,plan.baselineMetrics,plan.project,ranges);
  return {
    ...candidate,
    metrics: { ...candidate.metrics, modelScore: finite(candidate.metrics.modelScore, candidate.metrics.score), score: round(score, 4), scoreComponents: components, wlRetentionScorePenalty: round(wlRetentionPenalty, 4) },
    screeningSignals: values,
    screeningMethod: "tox-equivalent-performance-rms-morphology-selection",
    screeningNormalizationRanges: clone(ranges),
    screeningBaselineMetrics: clone(plan.baselineMetrics),
  };
}

function layerProfileRms(a, b, kind) {
  const pa = a.stack[kind].profileSecondaryPercent || [];
  const pb = b.stack[kind].profileSecondaryPercent || [];
  const points = Math.max(pa.length, pb.length, 2);
  const sample = (profile, index) => {
    const position = index / Math.max(1, points - 1) * Math.max(0, profile.length - 1);
    const left = Math.floor(position);
    const fraction = position - left;
    return finite(profile[left], 0) * (1 - fraction) + finite(profile[Math.min(profile.length - 1, left + 1)], 0) * fraction;
  };
  let sum = 0;
  for (let index = 0; index < points; index++) sum += Math.pow(sample(pa, index) - sample(pb, index), 2);
  return Math.sqrt(sum / points);
}

function layerMorphologyKey(candidate, kind) {
  const feature = candidate.stack[kind].profileFeature || candidate.trace?.profileFeature || {};
  const widthClass = feature.broadLevel ? `L${feature.broadLevel}` : feature.width < 0.03 ? "very-steep" : feature.width < 0.06 ? "steep" : feature.width < 0.12 ? "medium" : "broad";
  return `${feature.kind || "profile"}|${feature.zone || "full"}|${feature.peakCount || 0}|${widthClass}`;
}

function layerMorphologyDistance(a, b, plan) {
  const x = a.stack[plan.kind].profileFeature || a.trace?.profileFeature || {};
  const y = b.stack[plan.kind].profileFeature || b.trace?.profileFeature || {};
  let distance = 0;
  if (x.kind !== y.kind) distance += 0.24;
  if (x.zone !== y.zone) distance += 0.2;
  distance += Math.min(1, Math.abs(finite(x.peakCount, 0) - finite(y.peakCount, 0)) / 5) * 0.2;
  distance += Math.min(1, Math.abs(finite(x.width, 0) - finite(y.width, 0)) / 0.2) * 0.2;
  if (finite(x.broadLevel, 0) !== finite(y.broadLevel, 0)) distance += 0.08;
  const xp = x.positions || [];
  const yp = y.positions || [];
  if (xp.length && yp.length) {
    const count = Math.min(xp.length, yp.length);
    let positionDifference = 0;
    for (let index = 0; index < count; index++) positionDifference += Math.abs(xp[index] - yp[index]);
    distance += Math.min(0.18, positionDifference / count);
  }
  const thicknessSpan = Math.max(0.1, plan.maxT - plan.minT);
  distance += Math.min(0.14, Math.abs(a.stack[plan.kind].thicknessNm - b.stack[plan.kind].thicknessNm) / thicknessSpan * 0.14);
  return clamp(distance, 0, 1);
}

function layerPerformanceReason(candidate) {
  const labels = { retention: "10년 retention", pgm: "PGM 전압 절감", ers: "ERS ΔVth 전압 절감", mw: candidate.project?.chargeScoreMode === "window" ? "full-stack MW" : "PGM ΔVth" };
  return Object.entries(candidate.metrics.scoreComponents || {}).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([key]) => labels[key]).join(" · ") || "weighted performance";
}

function selectLayerScreenSeeds(candidates, plan, ranges, limit) {
  const scored = candidates.map(candidate => layerScreenScore(candidate, plan, ranges)).sort((a, b) => b.metrics.score - a.metrics.score);
  if (!scored.length) return [];
  const count = Math.min(limit, scored.length);
  const minScore = scored.at(-1).metrics.score;
  const maxScore = scored[0].metrics.score;
  const performance = candidate => (candidate.metrics.score - minScore) / Math.max(1e-12, maxScore - minScore);
  const first = scored[0];
  const selected = [{ ...first, selectionMerit: 1, selectionRmsNovelty: null, selectionMorphNovelty: null, selectionReason: `성능 기준점 · ${layerPerformanceReason(first)}` }];
  const used = new Set([first.id]);
  while (selected.length < count) {
    let chosen = null;
    let chosenMerit = -Infinity;
    let chosenRms = 0;
    let chosenMorphology = 0;
    for (const candidate of scored) {
      if (used.has(candidate.id)) continue;
      let nearestRms = Infinity;
      let nearestMorphology = Infinity;
      for (const current of selected) {
        nearestRms = Math.min(nearestRms, layerProfileRms(candidate, current, plan.kind));
        nearestMorphology = Math.min(nearestMorphology, layerMorphologyDistance(candidate, current, plan));
      }
      const rmsNovelty = clamp(nearestRms / Math.max(0.01, plan.project.screeningDiversityRmsPercent * 1.5), 0, 1);
      const merit = 0.68 * performance(candidate) + 0.22 * rmsNovelty + 0.1 * nearestMorphology;
      if (merit > chosenMerit) { chosen = candidate; chosenMerit = merit; chosenRms = nearestRms; chosenMorphology = nearestMorphology; }
    }
    if (!chosen) break;
    used.add(chosen.id);
    selected.push({ ...chosen, selectionMerit: round(chosenMerit, 6), selectionRmsNovelty: round(chosenRms, 5), selectionMorphNovelty: round(chosenMorphology, 5), selectionReason: `${layerPerformanceReason(chosen)} · profile RMS ${round(chosenRms, 2)}% · 형태 novelty ${round(chosenMorphology * 100, 0)}%` });
  }
  selected.sort((a, b) => b.metrics.score - a.metrics.score);
  const flags = paretoFlags(selected);
  selected.forEach((candidate, index) => { candidate.rank = index + 1; candidate.pareto = flags[index]; });
  return selected;
}

function screenPool(plan, seedCount) {
  const top = [];
  const coverage = new Map();
  const exactProfiles = new Set();
  const rangeTracker = layerScreenRangeTracker();
  const topLimit = Math.max(2500, seedCount * 64);
  const baseScore = candidate => finite(candidate.metrics.modelScore, candidate.metrics.score);
  const trim = () => { top.sort((a, b) => baseScore(b) - baseScore(a)); top.length = Math.min(top.length, topLimit); };
  const pooled = () => {
    trim();
    const seen = new Set(top.map(candidate => candidate.id));
    const rows = [...top];
    for (const bucket of coverage.values()) for (const candidate of bucket) if (!seen.has(candidate.id)) { seen.add(candidate.id); rows.push(candidate); }
    return rows;
  };
  return {
    add(candidate) {
      const layer = candidate.stack[plan.kind];
      const exactKey = `${layer.thicknessNm}|${(layer.profileSecondaryPercent || []).map(value => value.toFixed(4)).join(",")}`;
      if (exactProfiles.has(exactKey)) return;
      exactProfiles.add(exactKey);
      Object.defineProperty(candidate, "_screenSignals", { configurable: true, enumerable: false, value: layerScreenSignals(candidate, plan.baselineMetrics) });
      rangeTracker.add(candidate._screenSignals);
      top.push(candidate);
      if (top.length >= topLimit + 512) trim();
      const key = layerMorphologyKey(candidate, plan.kind);
      const bucket = coverage.get(key) || [];
      bucket.push(candidate);
      bucket.sort((a, b) => baseScore(b) - baseScore(a));
      bucket.length = Math.min(16, bucket.length);
      coverage.set(key, bucket);
    },
    preview(limit = 5) {
      return selectLayerScreenSeeds(pooled(), plan, rangeTracker.snapshot(), Math.min(limit, seedCount));
    },
    finish() {
      const ranges = rangeTracker.snapshot();
      return { results: selectLayerScreenSeeds(pooled(), plan, ranges, seedCount), ranges, uniqueCandidateCount: exactProfiles.size };
    },
  };
}

export function profileScreenSpaceSize(kind, projectInput = {}, imported = {}, mode = "deep", options = {}) {
  return layerScreenPlan(kind, projectInput, imported, mode, options).total;
}

export function screenLayer(kind, projectInput = {}, imported = {}, mode = "standard", options = {}) {
  const plan = layerScreenPlan(kind, projectInput, imported, mode, options);
  const seedCount = Math.round(clamp(finite(options.seedCount, plan.project.screeningCoarseSeedCount), 20, 80));
  const pool = screenPool(plan, seedCount);
  let evaluatedCount = 0;
  for (const params of plan.variants()) {
    pool.add(screenCandidate(plan, params));
    evaluatedCount++;
  }
  const finished = pool.finish();
  return { evaluatedCount, uniqueCandidateCount: finished.uniqueCandidateCount, normalizationRanges: finished.ranges, results: finished.results };
}

export async function screenLayerProgressive(kind, projectInput = {}, imported = {}, mode = "standard", options = {}, onProgress = progress => void progress) {
  const plan = layerScreenPlan(kind, projectInput, imported, mode, options);
  const seedCount = Math.round(clamp(finite(options.seedCount, plan.project.screeningCoarseSeedCount), 20, 80));
  const chunkSize = Math.round(clamp(finite(options.chunkSize, 12), 4, 2048));
  const previewEvery = Math.round(clamp(finite(options.previewEvery, 240), chunkSize, 4096));
  const pool = screenPool(plan, seedCount);
  let evaluatedCount = 0;
  let lastPreview = [];
  for (const params of plan.variants()) {
    if (options.cancelled?.()) return { cancelled: true, evaluatedCount, results: pool.preview(seedCount), total: plan.total };
    pool.add(screenCandidate(plan, params));
    evaluatedCount++;
    if (evaluatedCount % chunkSize === 0) {
      if (evaluatedCount % previewEvery < chunkSize) lastPreview = pool.preview(5);
      onProgress({ evaluatedCount, total: plan.total, percent: evaluatedCount / plan.total * 100, results: lastPreview });
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  }
  const finished = pool.finish();
  onProgress({ evaluatedCount, total: plan.total, percent: 100, results: finished.results });
  return { cancelled: false, evaluatedCount, uniqueCandidateCount: finished.uniqueCandidateCount, normalizationRanges: finished.ranges, results: finished.results, total: plan.total };
}

function randomLayerVariant(plan, random = Math.random) {
  const randomBetween = (low, high) => low + (high - low) * random();
  const thicknessNm = round(randomBetween(plan.minT, plan.maxT), 1);
  const points = Math.max(11, Math.round(thicknessNm * 10) + 1);
  const knotCount = 3 + Math.floor(random() * 8);
  const knots = Array.from({ length: knotCount }, () => random() * plan.maxSecondary);
  const spline = Array.from({ length: points }, (_, index) => {
    const position = index / Math.max(1, points - 1) * (knotCount - 1);
    const left = Math.floor(position);
    const right = Math.min(knotCount - 1, left + 1);
    const fraction = position - left;
    return knots[left] * (1 - fraction) + knots[right] * fraction;
  });
  const peakCount = 1 + Math.floor(random() * 7);
  const peaks = Array.from({ length: peakCount }, () => ({ center: random(), width: randomBetween(0.025, 0.22), amplitude: randomBetween(0.25, 1) * plan.maxSecondary }));
  const gaussian = Array.from({ length: points }, (_, index) => {
    const x = index / Math.max(1, points - 1);
    return Math.min(plan.maxSecondary, peaks.reduce((sum, peak) => sum + peak.amplitude * Math.exp(-Math.pow((x - peak.center) / peak.width, 2)), 0));
  });
  const topology = Math.floor(random() * 4);
  let profile = spline.map((value, index) => topology === 0 ? value : topology === 1 ? gaussian[index] : topology === 2 ? 0.55 * value + 0.45 * gaussian[index] : Math.max(value * 0.58, gaussian[index] * 0.86));
  const smoothingPasses = 1 + Math.floor(random() * 3);
  for (let pass = 0; pass < smoothingPasses; pass++) profile = profile.map((value, index, values) => index === 0 || index === values.length - 1 ? value : 0.25 * values[index - 1] + 0.5 * value + 0.25 * values[index + 1]);
  profile = maskProfile(profile, thicknessNm, plan.forcedLeftPrimaryNm, plan.forcedRightPrimaryNm, plan.maxSecondary, plan.forcedBoundarySecondaryPercent).map(value => round(value, 5));
  const family = ["random-spline", "random-multipeak", "random-hybrid", "random-envelope"][topology];
  return {
    thicknessNm,
    profileSecondaryPercent: profile,
    profileFamily: family,
    profilePeakSecondaryPercent: Math.max(...profile),
    profileRandomKnots: knotCount,
    profileRandomPeaks: peakCount,
    forcedLeftPrimaryNm: plan.forcedLeftPrimaryNm,
    forcedRightPrimaryNm: plan.forcedRightPrimaryNm,
    profileAnchors: clone(plan.base[plan.kind].profileAnchors || plan.config.anchors),
  };
}

export async function addRandomLayerSeeds(kind, existingSeeds = [], projectInput = {}, imported = {}, options = {}, count = RANDOM_LAYER_SEED_BATCH, onProgress = progress => void progress, random = Math.random) {
  const plan = layerScreenPlan(kind, projectInput, imported, "deep", options);
  const seedCount = Math.round(clamp(finite(options.seedCount, plan.project.screeningCoarseSeedCount), 20, 80));
  const requested = Math.round(clamp(finite(count, RANDOM_LAYER_SEED_BATCH), 1, RANDOM_LAYER_SEED_BATCH));
  const chunkSize = Math.round(clamp(finite(options.chunkSize, 25), 5, 1024));
  const previewEvery = Math.round(clamp(finite(options.previewEvery, 200), chunkSize, 4096));
  const pool = screenPool(plan, seedCount);
  let lastPreview = existingSeeds.slice(0, 5);
  for (const candidate of existingSeeds) pool.add(candidate);
  for (let index = 0; index < requested; index++) {
    if (options.cancelled?.()) return { cancelled: true, evaluatedCount: index, results: existingSeeds, total: requested };
    pool.add(screenCandidate(plan, randomLayerVariant(plan, random)));
    if ((index + 1) % chunkSize === 0) {
      if ((index + 1) % previewEvery < chunkSize) lastPreview = pool.preview(5);
      onProgress({ evaluatedCount: index + 1, total: requested, percent: (index + 1) / requested * 100, results: lastPreview });
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  }
  const finished = pool.finish();
  onProgress({ evaluatedCount: requested, total: requested, percent: 100, results: finished.results });
  return { cancelled: false, evaluatedCount: requested, uniqueCandidateCount: finished.uniqueCandidateCount, normalizationRanges: finished.ranges, results: finished.results, total: requested };
}

function* refineLayerSteps(kind, seeds = [], projectInput = {}, options = {}) {
  if (!PROFILE_LAYER_CONFIGS[kind]) throw new Error(`Unsupported profile refinement layer: ${kind}`);
  const project = normalizeProject(projectInput);
  const rounds = clamp(finite(options.rounds, project.screeningLocalRounds), 1, 5);
  const jointPoints = Math.round(clamp(finite(options.jointPoints, project.screeningJointPoints), 2, 12));
  const segments = clamp(Math.round(finite(options.segments, jointPoints * 2)), 3, 24);
  const shoulderSpan = clamp(finite(options.shoulderSpan, project.screeningShoulderSpanPercent), 5, 60);
  const polishStep = clamp(finite(options.polishStep, project.screeningPolishStepPercent), 0.05, 1);
  const localTrials = Math.round(clamp(finite(options.localTrials, project.screeningTrialsPerSeed), 100, 20000));
  const jitterStep = clamp(finite(options.jitterStep, project.screeningJitterPercent), 0.02, 2);
  const beamWidth = Math.round(clamp(finite(options.beamWidth, project.screeningBeamWidth), 2, 30));
  const compositionMax = finite(PROFILE_LAYER_CONFIGS[kind].compositionMaxPercent, 100);
  const maxSecondary = clamp(finite(options.maxSecondaryPercent, compositionMax), 0, compositionMax);
  const refined = [];
  let evaluations = 0;
  for (const seed of seeds.slice(0, 40)) {
    const screeningRanges = seed.screeningNormalizationRanges;
    const screeningBaselineMetrics = seed.screeningBaselineMetrics;
    const evaluateTrial = stack => {
      const evaluated = evaluateStackHighFidelity(stack, project);
      if (!screeningRanges || !screeningBaselineMetrics) return evaluated;
      const scored = layerScreenScore({ ...seed, stack: evaluated.stack, project: evaluated.project, metrics: evaluated.metrics }, { kind, project, baselineMetrics: screeningBaselineMetrics }, screeningRanges);
      return { stack: scored.stack, project: scored.project, metrics: scored.metrics, screening: scored };
    };
    let best = evaluateTrial(seed.stack);
    const history = [{ round: 0, score: best.metrics.score }];
    for (let roundIndex = 0; roundIndex < rounds; roundIndex++) {
      const step = Math.max(jitterStep, maxSecondary * shoulderSpan / 200) * Math.pow(0.55, roundIndex);
      const profile = best.stack[kind].profileSecondaryPercent;
      for (let segment = 0; segment < segments; segment++) {
        const start = Math.floor(segment * profile.length / segments);
        const end = Math.max(start + 1, Math.floor((segment + 1) * profile.length / segments));
        for (const direction of [-1, 1]) {
          const trialStack = clone(best.stack);
          const trialProfile = [...trialStack[kind].profileSecondaryPercent];
          for (let index = start; index < end; index++) trialProfile[index] += direction * step;
          trialStack[kind].profileSecondaryPercent = maskProfile(trialProfile, trialStack[kind].thicknessNm,
            finite(options.forcedLeftPrimaryNm, trialStack[kind].forcedLeftPrimaryNm || 0),
            finite(options.forcedRightPrimaryNm, trialStack[kind].forcedRightPrimaryNm || 0), maxSecondary,
            finite(PROFILE_LAYER_CONFIGS[kind].forcedBoundarySecondaryPercent, 0));
          const trial = evaluateTrial(trialStack);
          evaluations++;
          yield { phase: "refine", evaluatedCount: evaluations, seedId: seed.id };
          if (trial.metrics.score > best.metrics.score + 1e-7) best = trial;
        }
      }
      history.push({ round: roundIndex + 1, score: best.metrics.score });
    }
    let randomState = [...String(seed.id || seed.name || kind)].reduce((state, char) => (state * 33 + char.charCodeAt(0)) >>> 0, 2166136261);
    const random = () => { randomState = (1664525 * randomState + 1013904223) >>> 0; return randomState / 4294967296; };
    let beam = [best];
    for (let trialIndex = 0; trialIndex < localTrials; trialIndex++) {
      const source = beam[trialIndex % beam.length];
      const trialStack = clone(source.stack);
      const trialProfile = [...trialStack[kind].profileSecondaryPercent];
      const changedPoints = 1 + Math.floor(random() * jointPoints);
      for (let point = 0; point < changedPoints; point++) {
        const index = Math.floor(random() * trialProfile.length);
        trialProfile[index] += (random() * 2 - 1) * jitterStep;
      }
      trialStack[kind].profileSecondaryPercent = maskProfile(trialProfile, trialStack[kind].thicknessNm,
        finite(options.forcedLeftPrimaryNm, trialStack[kind].forcedLeftPrimaryNm || 0),
        finite(options.forcedRightPrimaryNm, trialStack[kind].forcedRightPrimaryNm || 0), maxSecondary,
        finite(PROFILE_LAYER_CONFIGS[kind].forcedBoundarySecondaryPercent, 0));
      const trial = evaluateTrial(trialStack);
      evaluations++;
      yield { phase: "refine", evaluatedCount: evaluations, seedId: seed.id };
      if (trial.metrics.score > beam.at(-1).metrics.score + 1e-7) {
        beam.push(trial);
        beam.sort((a, b) => b.metrics.score - a.metrics.score);
        beam = beam.slice(0, beamWidth);
        best = beam[0];
      }
    }
    const polishProfile = [...best.stack[kind].profileSecondaryPercent];
    for (let index = 0; index < polishProfile.length; index++) for (const direction of [-1, 1]) {
      const trialStack = clone(best.stack);
      const trialProfile = [...trialStack[kind].profileSecondaryPercent];
      trialProfile[index] += direction * polishStep;
      trialStack[kind].profileSecondaryPercent = maskProfile(trialProfile, trialStack[kind].thicknessNm,
        finite(options.forcedLeftPrimaryNm, trialStack[kind].forcedLeftPrimaryNm || 0),
        finite(options.forcedRightPrimaryNm, trialStack[kind].forcedRightPrimaryNm || 0), maxSecondary,
        finite(PROFILE_LAYER_CONFIGS[kind].forcedBoundarySecondaryPercent, 0));
      const trial = evaluateTrial(trialStack);
      evaluations++;
      yield { phase: "refine", evaluatedCount: evaluations, seedId: seed.id };
      if (trial.metrics.score > best.metrics.score + 1e-7) best = trial;
    }
    const refinedCandidate = makeCandidate(kind, best.stack, project, {
      name: `${LAYER_META[kind].label} fine · ${round(best.stack[kind].averageSecondaryPercent, 1)} ${kind === "trap" ? "at.%" : "%"} ${PROFILE_LAYER_CONFIGS[kind].secondary}`,
      source: `${kind}-local-profile-refinement`,
      parentIds: [seed.id],
      selectionReason: `seed #${seed.rank || "—"} local score improvement`,
      selectionDistance: seed.selectionDistance,
      trace: { method: `${PROFILE_SCREENING_PHYSICS_ENGINE}+shoulder-segment-point-cloud-beam-and-1A-polish`, rounds, segments, shoulderSpan, localTrials, jitterStep, jointPoints, beamWidth, polishStep, evaluations, history },
      physicsEngine: "tox-equivalent",
    });
    if (screeningRanges && screeningBaselineMetrics) {
      refinedCandidate.metrics = best.metrics;
      refinedCandidate.screeningMethod = seed.screeningMethod;
      refinedCandidate.screeningNormalizationRanges = clone(screeningRanges);
      refinedCandidate.screeningBaselineMetrics = clone(screeningBaselineMetrics);
      refinedCandidate.screeningSignals = clone(best.screening?.screeningSignals || layerScreenSignals(refinedCandidate, screeningBaselineMetrics));
    }
    refined.push(refinedCandidate);
  }
  return { evaluatedCount: evaluations, results: rerankCandidates(refined, project) };
}

function setPath(object, path, value) {
  const parts = path.split(".");
  let target = object;
  for (let index = 0; index < parts.length - 1; index++) target = target[parts[index]];
  target[parts.at(-1)] = value;
}

function getPath(object, path) {
  return path.split(".").reduce((value, part) => value?.[part], object);
}

const FINE_VARIABLES = {
  dtox: [
    ["dtox.thicknessNm", 0.2, 1.5, 8], ["dtox.avgNAtPercent", 0.35, 0, 15], ["dtox.capturePct", 1, 0, 100],
  ],
  trap: [
    ["trap.thicknessNm", 0.25, 3, 12], ["trap.averageSecondaryPercent", 3, 0, 66.7], ["trap.compositionCentroid", 0.04, 0, 1],
  ],
  sioBox: [
    ["sioBox.thicknessNm", 0.2, 2, 14], ["sioBox.averageSecondaryPercent", 4, 0, 100], ["sioBox.compositionCentroid", 0.04, 0, 1],
  ],
  aloBox: [
    ["aloBox.thicknessNm", 0.2, 2, 12], ["aloBox.averageSecondaryPercent", 4, 0, 100], ["aloBox.compositionCentroid", 0.04, 0, 1],
  ],
};

function resampleProfile(profile, count) {
  if (!Array.isArray(profile) || !profile.length) return Array(count).fill(0);
  if (profile.length === count) return [...profile];
  if (profile.length === 1) return Array(count).fill(profile[0]);
  return Array.from({ length: count }, (_, index) => {
    const position = index * (profile.length - 1) / Math.max(1, count - 1);
    const left = Math.floor(position);
    const fraction = position - left;
    return profile[left] * (1 - fraction) + profile[Math.min(profile.length - 1, left + 1)] * fraction;
  });
}

// Thickness changes preserve forced interfaces in absolute nm, not scaled indices.
// Keep trial inputs masked as well as the normalized physics output.
export function resizeLayerProfile(layer, kind, thicknessNm) {
  const config = PROFILE_LAYER_CONFIGS[kind];
  const tox = kind === "dtox";
  if (!tox && !config) throw new Error("Unsupported profile layer: " + kind);
  const profileKey = tox ? "profileNAtPercent" : config.profileKey;
  const count = Math.max(11, Math.round(thicknessNm * 10) + 1);
  const profile = maskProfile(resampleProfile(layer[profileKey], count), thicknessNm,
    (tox ? layer.forcedChannelSiONm : layer.forcedLeftPrimaryNm) || 0,
    (tox ? layer.forcedTrapSiONm : layer.forcedRightPrimaryNm) || 0,
    tox ? 50 : finite(config.compositionMaxPercent, 100),
    tox ? 0 : finite(config.forcedBoundarySecondaryPercent, 0));
  return { ...layer, thicknessNm, [profileKey]: profile,
    ...(tox ? { avgNAtPercent: meanProfile(profile) } : {}) };
}

function applyProfileFineVariable(trialStack, layer, path, delta) {
  const profileKey = PROFILE_LAYER_CONFIGS[layer]?.profileKey;
  if (!profileKey) return false;
  const compositionMax = finite(PROFILE_LAYER_CONFIGS[layer]?.compositionMaxPercent, 100);
  let profile = [...trialStack[layer][profileKey]];
  if (path.endsWith("averageSecondaryPercent")) profile = profile.map(value => clamp(value + delta, 0, compositionMax));
  else if (path.endsWith("compositionCentroid")) {
    const tilt = delta * 220;
    profile = profile.map((value, index) => clamp(value + tilt * (index / Math.max(1, profile.length - 1) - 0.5), 0, compositionMax));
  } else return false;
  trialStack[layer][profileKey] = maskProfile(profile, trialStack[layer].thicknessNm,
    trialStack[layer].forcedLeftPrimaryNm || 0, trialStack[layer].forcedRightPrimaryNm || 0, compositionMax,
    finite(PROFILE_LAYER_CONFIGS[layer].forcedBoundarySecondaryPercent, 0));
  return true;
}

function applyDtoxFineVariable(trialStack, path, delta) {
  if (path !== "dtox.avgNAtPercent") return false;
  const dtox = trialStack.dtox;
  const profile = (Array.isArray(dtox.profileNAtPercent) && dtox.profileNAtPercent.length
    ? dtox.profileNAtPercent
    : [dtox.avgNAtPercent || 0]).map(value => value + delta);
  dtox.profileNAtPercent = maskProfile(profile, dtox.thicknessNm,
    dtox.forcedChannelSiONm || 0, dtox.forcedTrapSiONm || 0, 50);
  dtox.avgNAtPercent = meanProfile(dtox.profileNAtPercent);
  return true;
}

function* fineTuneSteps(seedStack, projectInput = {}, options = {}) {
  const project = normalizeProject(projectInput);
  let stack = normalizeStack(seedStack);
  const start = evaluateStackHighFidelity(stack, project);
  let best = start;
  const rounds = clamp(finite(options.rounds, 3), 1, 8);
  const unlocked = options.unlocked || ["dtox", "trap", "sioBox", "aloBox"];
  const history = [{ round: 0, layer: "baseline", score: best.metrics.score, metrics: best.metrics }];
  let evaluations = 1;
  for (let roundIndex = 0; roundIndex < rounds; roundIndex++) {
    const shrink = Math.pow(0.55, roundIndex);
    for (const layer of ["dtox", "trap", "sioBox", "aloBox"]) {
      if (!unlocked.includes(layer)) continue;
      let accepted = 0;
      for (const [path, baseStep, low, high] of FINE_VARIABLES[layer]) {
        const current = finite(getPath(stack, path), low);
        let localBest = best;
        let localStack = stack;
        for (const direction of [-1, 1]) {
          const trialStack = clone(stack);
          const delta = direction * baseStep * shrink;
          const adjustedProfile = layer === "dtox"
            ? applyDtoxFineVariable(trialStack, path, clamp(current + delta, low, high) - current)
            : applyProfileFineVariable(trialStack, layer, path, delta);
          if (!adjustedProfile) setPath(trialStack, path, clamp(current + delta, low, high));
          if (path.endsWith(".thicknessNm")) {
            trialStack[layer] = resizeLayerProfile(trialStack[layer], layer, trialStack[layer].thicknessNm);
          }
          const trial = evaluateStackHighFidelity(trialStack, project);
          evaluations++;
          yield { phase: "fine", evaluatedCount: evaluations, round: roundIndex + 1, layer };
          if (trial.metrics.score > localBest.metrics.score + 1e-7) { localBest = trial; localStack = trial.stack; }
        }
        if (localBest !== best) { best = localBest; stack = localStack; accepted++; }
      }
      history.push({ round: roundIndex + 1, layer, accepted, score: best.metrics.score, metrics: best.metrics });
    }
  }
  const improvement = best.metrics.score - start.metrics.score;
  return makeCandidate("onoa", best.stack, project, {
    name: `ONOA fine tuned · +${round(improvement, 2)} pt`,
    source: "block-coordinate-fine-tuning",
    parentIds: options.parentIds || [],
    trace: { method: "alternating-block-coordinate-trust-region", rounds, evaluations, improvement: round(improvement, 5), history },
    physicsEngine: "tox-equivalent",
  });
}

export function assembleStack(selection = {}, projectInput = {}) {
  const stack = projectReferenceStack(projectInput);
  for (const key of ["dtox", "trap", "sioBox", "aloBox"]) {
    if (selection[key]?.stack?.[key]) stack[key] = clone(selection[key].stack[key]);
  }
  return normalizeStack(stack);
}

// Exact normalized physical inputs, not moment summaries: equal average N does
// not make different TOX thicknesses, profile ordering or anchors equivalent.
export function stackFingerprint(input) {
  const stack = normalizeStack(input);
  const inputs = ["thicknessNm", "profileNAtPercent", "profileSecondaryPercent", "bandTrapAnchors", "profileAnchors",
    "k", "kOverride", "cboEV", "vboEV", "bandgapEV", "capturePct", "captureCrossSectionCm2",
    "electronDensityE18", "electronDepthEV", "holeDensityE18", "holeDepthEV", "energySigmaEV", "defectDensityE18",
    "forcedChannelSiONm", "forcedTrapSiONm", "forcedLeftPrimaryNm", "forcedRightPrimaryNm", "compositionBasis"];
  const physicalStack = Object.fromEntries(selectionLayerKeys.map(kind => [kind,
    Object.fromEntries(inputs.filter(key => stack[kind][key] !== undefined).map(key => [key, stack[kind][key]]))]));
  const canonical = value => Array.isArray(value) ? value.map(canonical)
    : value && typeof value === "object" ? Object.fromEntries(Object.keys(value).sort()
      .filter(key => !["_profilePhysics", "boundarySource", "profileFeature", "legacyReportedBandgapEV"].includes(key))
      .map(key => [key, canonical(value[key])])) : value;
  return JSON.stringify(canonical(physicalStack));
}

function* composeBeamSteps(candidateList = [], projectInput = {}, options = {}) {
  const project = normalizeProject(projectInput);
  const beamWidth = clamp(finite(options.beamWidth, 50), 5, 200);
  const perLayer = clamp(finite(options.perLayer, 16), 1, 40);
  let evaluations = 0;
  const reference = projectReferenceStack(project);
  let beam = [{ stack: reference, parentIds: [], metrics: evaluateStackHighFidelity(reference, project).metrics }];
  for (const layer of ["dtox", "trap", "sioBox", "aloBox"]) {
    const isolated = [];
    const layerFingerprints = new Set();
    for (const candidate of candidateList.filter(row => row.kind === layer && row.stack?.[layer])) {
      const isolatedStack = clone(reference);
      isolatedStack[layer] = clone(candidate.stack[layer]);
      // Deduplicate physical inputs BEFORE perLayer truncation so repeated
      // Library saves cannot consume every slot and hide a distinct profile.
      const fingerprint = stackFingerprint(isolatedStack);
      if (layerFingerprints.has(fingerprint)) continue;
      layerFingerprints.add(fingerprint);
      isolated.push({ ...candidate, metrics: evaluateStackHighFidelity(isolatedStack, project).metrics });
      yield { phase: "library", layer, evaluatedCount: ++evaluations };
    }
    const optionsForLayer = isolated.sort((a, b) => b.metrics.score - a.metrics.score).slice(0, perLayer);
    const choices = optionsForLayer.length ? optionsForLayer : [{ id: null, stack: projectReferenceStack(project) }];
    const expanded = [];
    for (const seed of beam) for (const choice of choices) {
      const stack = clone(seed.stack);
      stack[layer] = clone(choice.stack[layer]);
      const evaluated = evaluateStackHighFidelity(stack, project);
      evaluations++;
      expanded.push({ stack: evaluated.stack, metrics: evaluated.metrics, parentIds: choice.id ? [...seed.parentIds, choice.id] : seed.parentIds });
      yield { phase: "beam", layer, evaluatedCount: evaluations };
    }
    expanded.sort((a, b) => b.metrics.score - a.metrics.score);
    const retained = [];
    const fingerprints = new Set();
    for (const candidate of expanded) {
      const fingerprint = stackFingerprint(candidate.stack);
      if (fingerprints.has(fingerprint)) continue;
      fingerprints.add(fingerprint);
      retained.push(candidate);
      if (retained.length >= beamWidth) break;
    }
    beam = retained;
  }
  const results = beam.slice(0, 20).map((candidate, index) => makeCandidate("onoa", candidate.stack, project, {
    name: `Beam-composed stack #${index + 1}`,
    source: "hierarchical-layer-beam-composition",
    parentIds: candidate.parentIds,
    rank: index + 1,
    trace: { method: "sequential-layer-beam-search", evaluations, beamWidth, perLayer },
    physicsEngine: "tox-equivalent",
  }));
  return { evaluatedCount: evaluations, results: rerankCandidates(results, project) };
}

function exhaustSteps(iterator) {
  let step;
  do { step = iterator.next(); } while (!step.done);
  return step.value;
}

async function progressiveSteps(iterator, options, onProgress) {
  let lastYield = Date.now(), count = 0;
  while (true) {
    if (options.cancelled?.()) { iterator.return?.(); return { cancelled: true }; }
    const step = iterator.next();
    if (step.done) return step.value;
    if (++count % 4 === 0 || Date.now() - lastYield >= 24) {
      onProgress?.(step.value);
      await new Promise(resolve => setTimeout(resolve, 0));
      lastYield = Date.now();
    }
  }
}

export function fineTuneStack(stack, project = {}, options = {}) {
  return exhaustSteps(fineTuneSteps(stack, project, options));
}
export function fineTuneStackProgressive(stack, project = {}, options = {}, onProgress) {
  return progressiveSteps(fineTuneSteps(stack, project, options), options, onProgress);
}
export function composeBeam(candidates = [], project = {}, options = {}) {
  return exhaustSteps(composeBeamSteps(candidates, project, options));
}
export function composeBeamProgressive(candidates = [], project = {}, options = {}, onProgress) {
  return progressiveSteps(composeBeamSteps(candidates, project, options), options, onProgress);
}
export function refineLayerProfiles(kind, seeds = [], project = {}, options = {}) {
  return exhaustSteps(refineLayerSteps(kind, seeds, project, options));
}
export function refineLayerProfilesProgressive(kind, seeds = [], project = {}, options = {}, onProgress) {
  return progressiveSteps(refineLayerSteps(kind, seeds, project, options), options, onProgress);
}

export function importDtoxSnapshot(snapshot, projectInput = {}) {
  if (snapshot?.schema !== "ctf-dtox-profile-lab/v1.0") throw new Error("TOX v1.0 snapshot이 아닙니다.");
  const project = normalizeProject({
    ...snapshot.state?.commonProject,
    ...projectInput,
    geometry: snapshot.state?.geometry,
    radiusNm: snapshot.state?.controls?.radius,
    temperatureC: snapshot.state?.controls?.temp,
    pgmBiasV: snapshot.state?.controls?.vPgm,
    ersBiasV: snapshot.state?.controls?.vErs,
    pgmPulseUs: snapshot.state?.controls?.tPgm,
    ersPulseUs: snapshot.state?.controls?.tErs,
  });
  const controls = snapshot.state?.controls || {};
  const profiles = [];
  const fine = snapshot.screening?.fineResults || [];
  const coarse = snapshot.screening?.coarseSeeds || [];
  const source = fine.length ? fine : coarse.length ? coarse : [{
    resultId: "current-profile",
    profileNAtPercent: snapshot.state?.profile?.nAtPercent,
    metrics: snapshot.computed?.current,
  }];
  const rankedSource = [...source].sort((a, b) => finite(a.rank, Number.MAX_SAFE_INTEGER) - finite(b.rank, Number.MAX_SAFE_INTEGER)
    || finite(b.score, -Infinity) - finite(a.score, -Infinity));
  rankedSource.slice(0, 40).forEach((item, index) => {
    const profile = Array.isArray(item.profileNAtPercent) ? item.profileNAtPercent
      : Array.isArray(item.p) ? item.p : snapshot.state?.profile?.nAtPercent;
    if (!Array.isArray(profile) || !profile.length) return;
    const stack = projectReferenceStack(project);
    for (const key of ["trap", "sioBox", "aloBox"]) if (snapshot.state?.boundaryStack?.[key]) stack[key] = clone(snapshot.state.boundaryStack[key]);
    stack.dtox = {
      ...stack.dtox,
      thicknessNm: finite(controls.dtoxT, 4),
      profileNAtPercent: profile.map(v => clamp(finite(v, 0), 0, 50)),
      forcedChannelSiONm: finite(item.forcedChannelSiONm, controls.forceChSiO || 0),
      forcedTrapSiONm: finite(item.forcedTrapSiONm, controls.forceTrapSiO || 0),
      capturePct: finite(controls.dtoxCapture, 8),
      bandTrapAnchors: clone(snapshot.state?.bandTrapAnchors || []),
      boundarySource: "selected-dtox-candidate",
    };
    delete stack.dtox.kOverride;
    profiles.push(makeCandidate("dtox", stack, project, {
      id: `dtox-import-${item.resultId || index}-${Date.now().toString(36)}`,
      name: `TOX ${fine.length ? "fine" : coarse.length ? "coarse" : "current"} #${index + 1}`,
      source: "ctf-dtox-profile-lab/v1.0",
      rank: item.rank || index + 1,
      notes: `Imported from TOX v1.0; original score ${finite(item.score, 0).toFixed(4)}`,
    }));
  });
  // Preserve the TOX screening order for the explicit "TOX best" action. Its
  // pool-normalized score is not the Project's absolute score. Pareto still
  // uses the recalculated physical metrics, not a top-N badge shortcut.
  const flags = paretoFlags(profiles);
  return profiles.map((profile, index) => ({ ...profile, pareto: flags[index] }));
}

export function createPackage(project, candidates, state = {}) {
  return {
    schema: PACKAGE_SCHEMA,
    appVersion: MODEL_VERSION,
    savedAt: new Date().toISOString(),
    project: normalizeProject(project),
    candidates: candidates.map(candidate => ({ ...candidate, schema: PACKAGE_SCHEMA })),
    workspace: state,
    notes: [
      "Raw stack inputs and physical KPIs are authoritative; score can be recalculated under new targets and weights.",
      "Layer candidates are warm starts. ONOA recomputes the complete coupled stack before fine tuning.",
    ],
  };
}

export function readPackage(data, project) {
  if (data?.schema === "ctf-dtox-profile-lab/v1.0") {
    const restoredProject = normalizeProject({ ...data.state?.commonProject, ...project });
    return { project: restoredProject, candidates: importDtoxSnapshot(data, restoredProject), workspace: {} };
  }
  if (data?.schema !== PACKAGE_SCHEMA || !Array.isArray(data.candidates)) throw new Error("지원되는 ONOA/TOX 데이터 형식이 아닙니다.");
  const restoredProject = normalizeProject(data.project || project);
  const candidates = data.candidates.map(candidate => makeCandidate(candidate.kind, candidate.stack, restoredProject, {
    ...candidate,
    id: candidate.id || candidateId(candidate.kind),
    name: candidate.name,
    source: candidate.source || "imported-package",
  }));
  return { project: restoredProject, candidates, workspace: data.workspace || {} };
}
