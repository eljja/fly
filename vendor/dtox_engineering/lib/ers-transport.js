// Fast ERS transport: signed local charge with instantaneous local e/h
// recombination. q, capacities and source rates share one unit (sheet charge
// or its LOCAL voltage contribution). This is not a drift-diffusion solver.
export function bipolarChargeStep(q, electronCapacity, holeCapacity, electronSource, holeSource, electronEscape, duration) {
  const ce = Math.max(0, electronCapacity), ch = Math.max(0, holeCapacity);
  const ge = Math.max(0, electronSource), gh = Math.max(0, holeSource);
  const drive = ge - gh;
  let value = Math.max(-ch, Math.min(ce, q)), remaining = Math.max(0, duration);
  // Each frozen-rate interval can cross zero at most once. Recombination
  // removes equal numbers of electrons and holes, rather than creating holes
  // when an electron merely escapes.
  for (let branch = 0; branch < 2 && remaining > 0; branch++) {
    const positive = value > 0 || (value === 0 && drive >= 0);
    const rate = positive ? (ce > 0 ? ge / ce : 0) + Math.max(0, electronEscape) : (ch > 0 ? gh / ch : 0);
    const equilibrium = rate > 0 ? drive / rate : 0;
    const next = rate > 0 ? value + (equilibrium - value) * -Math.expm1(-rate * remaining) : value + drive * remaining;
    if (value * next < 0) {
      const crossing = rate > 0 ? Math.log1p(-value / equilibrium) / rate : -value / drive;
      remaining = Math.max(0, remaining - crossing);
      value = 0;
    } else {
      value = next;
      break;
    }
  }
  return Math.max(-ch, Math.min(ce, value));
}

export function sourceCaptureWeights(bins, carrier, source) {
  const electron = carrier === 'electron';
  const extent = bins.at(-1)?.zNm + (bins.at(-1)?.dzNm || 0) / 2 || 1;
  const weights = bins.map(bin => {
    const distance = source === 'gate' ? 1 - bin.zNm / extent : bin.zNm / extent;
    const density = electron ? bin.electronDensityE18 : bin.holeDensityE18;
    const depth = electron ? bin.electronDepthEV : bin.holeDepthEV;
    const capacity = electron ? bin.electronCapacityCm2 : bin.holeCapacityCm2;
    return capacity * Math.sqrt(Math.max(0, density)) * -Math.expm1(-Math.max(0, depth) / .5)
      * Math.exp(-.42 * distance) / (1 + bin.energySigmaEV);
  });
  const total = weights.reduce((sum, value) => sum + value, 0);
  return weights.map(value => total > 0 ? value / total : 0);
}

// Gate -> Trap WKB through the actual HK/SiO BOX profile. The potential uses
// the same cylindrical/planar electrical lengths as the common capacitance.
// FN supply prefactor + integrated barrier (do NOT add a second FN exponent).
// Barrier = local Si-referenced CBO + effective (gate work function - chi_Si).
export function gateElectronSupply(material, project, voltage) {
  if (voltage <= 0 || project.gateInjectionScale === 0) return { currentAcm2: 0, action: 0, barrierEV: 0 };
  const rows = material.rows;
  const total = rows.reduce((sum, bin) => sum + bin.electricalNm, 0);
  const outer = rows.at(-1);
  const phi = Math.max(.05, outer.cboEV + project.gateElectronBarrierOffsetEV);
  const fieldVcm = voltage * outer.electricalNm / total / (outer.dzNm * 1e-7);
  let potential = 0, action = 0;
  for (let i = rows.length - 1; i >= 0; i--) {
    const bin = rows[i];
    if (bin.kind !== 'sioBox' && bin.kind !== 'aloBox') break;
    const next = potential + voltage * bin.electricalNm / total;
    const barrier = Math.max(.05, bin.cboEV + project.gateElectronBarrierOffsetEV);
    const a = barrier - potential, b = barrier - next;
    const integral = Math.abs(a - b) < 1e-12 ? Math.sqrt(Math.max(0, a))
      : 2 * (Math.max(0, a) ** 1.5 - Math.max(0, b) ** 1.5) / (3 * (a - b));
    action += 10.246 * bin.dzNm * Math.sqrt(project.gateElectronMassRelative) * integral;
    potential = next;
  }
  const areaRatio = project.geometry === 'cylinder' ? (project.radiusNm + outer.zNm + outer.dzNm / 2) / project.radiusNm : 1;
  const currentAcm2 = project.gateInjectionScale * areaRatio * 1.54e-6 * fieldVcm ** 2 / (project.gateElectronMassRelative * phi) * Math.exp(-action);
  return { currentAcm2, action, barrierEV: phi };
}
