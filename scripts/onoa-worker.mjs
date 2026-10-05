// JSON-lines adapter only. The vendored engine remains byte-for-byte unchanged.
import readline from 'node:readline';
import { defaultProject, normalizeProject, projectReferenceStack, evaluateStackHighFidelity,
  profileLayerDetails, MODEL_VERSION, PROFILE_SCREENING_PHYSICS_ENGINE,
  PROJECT_INPUT_LIMITS } from '../vendor/dtox_engineering/lib/onoa-core.js';
const fixed = normalizeProject({...defaultProject, geometry: 'cylinder'});
const available = (values, unit, description, extra={}) => ({available:true, values, unit, description, ...extra});
const missing = reason => ({available:false, reason});
function inputs(c, profile) {
  const requested = {...fixed, radiusNm:c.radius_nm, ctfDtoxThicknessNm:c.dtox_nm,
    dtoxTrapThicknessNm:c.trap_nm, dtoxElectronTrapDensityE18:c.trap_e18,
    dtoxSioBoxThicknessNm:c.sio_box_nm, dtoxAloBoxThicknessNm:c.alo_box_nm};
  const project = normalizeProject(requested);
  for (const key of ['radiusNm','ctfDtoxThicknessNm','dtoxTrapThicknessNm','dtoxElectronTrapDensityE18','dtoxSioBoxThicknessNm','dtoxAloBoxThicknessNm'])
    if (project[key] !== requested[key]) throw Error(`Engine normalization changed ${key}`);
  const stack = projectReferenceStack(project);
  stack.dtox.profileNAtPercent = profile.N;
  stack.dtox.boundarySource = 'flyflash-compact-profile';
  // Same input choice as the original importDtoxSnapshot(): use N-dependent k.
  delete stack.dtox.kOverride;
  return {stack,project};
}
function evaluate(c, profile) {
  const {stack,project} = inputs(c,profile);
  const raw = evaluateStackHighFidelity(stack,project);
  if (raw.stack.dtox.profileNAtPercent.length !== profile.N.length ||
      raw.stack.dtox.profileNAtPercent.some((x,i)=>Math.abs(x-profile.N[i])>1e-10))
    throw Error('Engine changed DTOX profile; candidate rejected rather than silently clipped');
  // The identical stack/project cache key prevents four hidden transport runs.
  const bins = ['dtox','trap','sioBox','aloBox'].flatMap(kind=>profileLayerDetails(stack,project,kind).bins);
  const position = bins.map(b=>b.zNm);
  const axes = {position,position_unit:'nm',layers:bins.map(b=>b.kind)};
  const physical = raw.physics;
  const intermediates = {};
  for (const phase of ['pgm','ers']) {
    const state = phase==='pgm'?physical.program.state:physical.erase.state;
    intermediates[phase] = {
      position_field:available(bins.map(b=>b[phase+'FieldMVcm']),'MV/cm',
        'Native profileLayerDetails nominal applied-pulse local fields; not transient space-charge field',axes),
      position_barrier:available(bins.flatMap(b=>[b.cboEV,b.vboEV]),'eV',
        'Native untilted CBO/VBO material offsets; not a reconstructed tilted WKB barrier', {...axes,components:['CBO','VBO']}),
      voltage_partition:available(['dtox','trap','sioBox','aloBox'].map(k=>state.shares[k]),'fraction',
        'Native electricalState layer voltage shares',{axes:['dtox','trap','sioBox','aloBox']}),
      trap_occupancy:phase==='pgm'?available(bins.map(b=>b.occupancyPct),'%',
        'Native PGM electron occupancy from profileLayerDetails',axes):missing('ERS exposes signed occupied V contributions and sheets, not separate electron/hole per-bin occupancy fractions'),
      charge_centroid:phase==='pgm'?available([physical.retention.wlPath.storedChargeCentroid],'fraction',
        'Native stored electron centroid normalized within trap; not absolute stack position'):
        available(['electron','hole'].filter(k=>Number.isFinite(physical.erase.diagnostics[k+'CentroidNm'])).map(k=>physical.erase.diagnostics[k+'CentroidNm']),'nm',
          'Native ERS centroids; absent carrier centroid omitted and marked unavailable', {axes:['electron','hole'].filter(k=>Number.isFinite(physical.erase.diagnostics[k+'CentroidNm'])),
            missing_components:['electron','hole'].filter(k=>!Number.isFinite(physical.erase.diagnostics[k+'CentroidNm'])),origin:physical.erase.diagnostics.centroidOrigin}),
      FN:missing('No complete FN/DT/PF/TAT current decomposition exported'),
      DT:missing('No distinct direct-tunneling current exported'),
      PF:missing('Retention thermal envelope is not an exported Poole-Frenkel current'),
      TAT:missing('tatDrive is a proxy, not an absolute TAT current')
    };
  }
  intermediates.ers.gate_electron_supply = available([physical.erase.diagnostics.gateElectronCurrentAcm2],
    'A/cm^2','Native gateElectronSupply FN-shaped WKB supply, not total FN contribution');
  intermediates.retention_e = Object.fromEntries(['position_field','position_barrier','voltage_partition','trap_occupancy','charge_centroid','FN','DT','PF','TAT'].map(k=>[k,missing('No time-resolved retention '+k+' exported')]));
  intermediates.retention_e.TAT_proxy = available([physical.retention.wlPath.tatDrive],'dimensionless',
    'Native retention defect-assisted proxy; never interpreted as absolute current');
  intermediates.retention_e.escape_actions = available([physical.retention.wlPath.channelEscapeAction,physical.retention.wlPath.gateChargeEscapeAction],
    'dimensionless','Native channel and gate WKB escape actions',{axes:['channel','gate']});
  intermediates.retention_h = {availability:missing('Independent hole retention is not implemented by this engine')};
  return {metrics:{pgm:raw.metrics.fixedPgmDeltaVthV,ers:-raw.metrics.fixedErsDeltaVthV,
      retention_e:raw.metrics.retention10yPct,retention_h:null,memory_window:raw.metrics.memoryWindowV},
    violations:raw.metrics.materialDevelopmentTargets.filter(x=>x.key && !x.currentReady).map(x=>({
      name:'material_EBD:'+x.key,hard:false,magnitude:Math.max(0,x.utilizationPct-100),unit:'%',
      detail:'Original development requirement; original score does not hard-filter EBD',operation:x.operation})),
    intermediates, native:{...raw,profile_bins:bins},
    fidelity:{engine:PROFILE_SCREENING_PHYSICS_ENGINE,program_steps:12,ers_steps:12,
      independent_hole_retention:false,complete_current_decomposition:false}};
}
for await (const line of readline.createInterface({input:process.stdin})) {
  try {
    const req=JSON.parse(line);
    const result=req.op==='describe'?{project:fixed,model_version:MODEL_VERSION,
      physics_version:PROFILE_SCREENING_PHYSICS_ENGINE,input_limits:PROJECT_INPUT_LIMITS}:
      req.op==='validate'?inputs(req.candidate,req.profile):evaluate(req.candidate,req.profile);
    process.stdout.write(JSON.stringify({ok:true,result})+'\n');
  } catch (e) {process.stdout.write(JSON.stringify({ok:false,error:String(e.stack||e)})+'\n');}
}
