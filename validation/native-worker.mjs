// Read-only validation bridge: imports the unchanged original engine.
// Accepts the exact stack/project returned by the existing adapter's validate op.
import readline from 'node:readline';
import { evaluateStackHighFidelity, MODEL_VERSION,
  PROFILE_SCREENING_PHYSICS_ENGINE } from '../vendor/dtox_engineering/lib/onoa-core.js';
for await (const line of readline.createInterface({input:process.stdin})) {
  try {
    const r=JSON.parse(line);
    if (![12,24,48].includes(r.steps)) throw Error('Validation steps must be 12,24,48');
    const native=evaluateStackHighFidelity(r.stack,r.project,{programSteps:r.steps});
    if (native.metrics.programTransientSteps!==r.steps || native.metrics.eraseTransientSteps!==r.steps)
      throw Error('Actual native step count differs');
    // Native physicsFidelity text is hardcoded to 12 steps. Preserve it, but
    // use the actual numeric native counters as the authoritative fidelity.
    process.stdout.write(JSON.stringify({ok:true,result:{native,
      metrics:{pgm:native.metrics.fixedPgmDeltaVthV,ers:-native.metrics.fixedErsDeltaVthV,
        retention_e:native.metrics.retention10yPct,retention_h:null,
        memory_window:native.metrics.memoryWindowV},
      fidelity:{program_steps:r.steps,ers_steps:r.steps,model_version:MODEL_VERSION,
        physics_version:PROFILE_SCREENING_PHYSICS_ENGINE,independent_validation:false}}})+'\n');
  } catch(e) {process.stdout.write(JSON.stringify({ok:false,error:String(e.stack||e)})+'\n');}
}
