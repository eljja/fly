import { normalizeProject, rerankCandidates, stackFingerprint } from './onoa-core.js';

const clone = value => JSON.parse(JSON.stringify(value));
const layerKeys = ['dtox', 'trap', 'sioBox', 'aloBox'];

// Editor inputs only: derived averages and cached physics must not mark a draft dirty.
export function editorLayerSignature(layer) {
  return JSON.stringify(['thicknessNm', 'profileSecondaryPercent', 'profileAnchors',
    'forcedLeftPrimaryNm', 'forcedRightPrimaryNm', 'compositionBasis', 'captureCrossSectionCm2']
    .map(key => [key, layer?.[key] ?? null]));
}

// Applying a result only changes the editor profile. It does not change the
// completed search's physics/boundary/material context or erase its history.
export function screeningContextKey(kind, project, baseStack, editorLayer, screen) {
  const { name, ...inputs } = normalizeProject(project);
  return JSON.stringify({ inputs, screen,
    boundaries: layerKeys.filter(key => key !== kind).map(key => [key, baseStack[key]]),
    anchors: editorLayer.profileAnchors, captureCrossSectionCm2: editorLayer.captureCrossSectionCm2,
  });
}

export function rebaseScreeningCandidates(rows, kind, project, baseStack, editorLayer) {
  return rerankCandidates(rows.map(row => ({ ...row, modelVersion: null,
    stack: { ...clone(baseStack), [kind]: { ...clone(row.stack[kind]),
      profileAnchors: clone(editorLayer.profileAnchors),
      ...(editorLayer.captureCrossSectionCm2 !== undefined ? { captureCrossSectionCm2: editorLayer.captureCrossSectionCm2 } : {}),
    } },
  })), project);
}

export function targetVoltageText(requiredV, reached, digits = 2) {
  if (!Number.isFinite(requiredV)) return '—';
  return reached === false ? `미달 (≤${requiredV.toFixed(digits)} V)` : `${requiredV.toFixed(digits)} V`;
}

export function eotComparisonText(metrics) {
  const nm = value => Number.isFinite(value) ? value.toFixed(2) : '—';
  return `Planar EOT ${nm(metrics.equivalentSiO2Nm)} nm · Effective EOT ${nm(metrics.effectiveEotNm)} nm`;
}

export function eraseDiagnosticsText(d) {
  if (!d) return '—';
  const depth = value => Number.isFinite(value) ? value.toFixed(2) + ' nm' : '—';
  return `Gate e⁻ supply ${d.gateElectronCurrentAcm2.toExponential(2)} A/cm² · ERS centroid e⁻ ${depth(d.electronCentroidNm)}, h⁺ ${depth(d.holeCentroidNm)} (channel 기준)`;
}

export function targetSavingText(metrics, reference, mode) {
  if (metrics?.[`${mode}TargetReached`] !== true || reference?.[`${mode}TargetReached`] !== true) return '— (목표 미달)';
  const value = reference[`${mode}RequiredV`] - metrics[`${mode}RequiredV`];
  return `${value >= 0 ? '+' : ''}${value.toFixed(2)} V`;
}

// Library Pareto sets are compared within one candidate kind under the current
// project, never inherited from an unrelated import or an earlier search pool.
export function evaluateLibrary(candidates, project) {
  return [...layerKeys, 'onoa'].flatMap(kind => rerankCandidates(candidates.filter(row => row.kind === kind)
    .map(row => ({ ...row, modelVersion: null, screeningMethod: undefined })), project));
}

export function uniqueImportedCandidates(current, imported) {
  const fingerprints = new Set(current.filter(row => row.kind === 'dtox').map(row => stackFingerprint(row.stack)));
  const additions = imported.filter(row => {
    const key = stackFingerprint(row.stack);
    if (fingerprints.has(key)) return false;
    fingerprints.add(key); return true;
  });
  const best = imported[0];
  const existingBest = best && current.find(row => row.kind === 'dtox' && stackFingerprint(row.stack) === stackFingerprint(best.stack));
  return { candidates: [...current, ...additions], bestId: existingBest?.id || best?.id || '' };
}
