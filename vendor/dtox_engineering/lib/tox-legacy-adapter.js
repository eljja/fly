// UI view-model only. All physical results come from onoa-core.js.
import {normalizeProject,normalizeToxAnchors,projectReferenceStack,evaluateStackHighFidelity,incrementalPulseSweep,retentionAtTime,profileLayerDetails,electricalState,evaluateBreakdown,MODEL_VERSION} from './onoa-core.js';
const Q=1.602176634e-19;
export function installToxAdapter(api) {
  const input=(profile,options={})=>{
    const c=api.controls(),s=api.state(),project=normalizeProject({...s.project,
      geometry:s.geo,radiusNm:c.radius,temperatureC:c.temp,pgmBiasV:c.vPgm,pgmPulseUs:c.tPgm,ersBiasV:options.vErs??c.vErs,ersPulseUs:c.tErs,
      pgmTargetVthV:api.pgmTarget(),ersTargetVthV:c.ersTarget,voltageCeilingV:c.voltageCeiling,isppStartV:c.isppStart,isppMaxV:c.isppMax,ispeStartV:c.ispeStart,ispeMaxV:c.ispeMax,isPulseStepV:c.isStep,
      retentionStretchBeta:c.beta,dtoxTrapThicknessNm:c.ctlT,dtoxTrapK:c.ctlK,dtoxElectronTrapDensityE18:c.ctlNt,dtoxElectronTrapLevelEV:c.ctlEt,dtoxHoleTrapDensityE18:c.ctlHt,dtoxHoleTrapLevelEV:c.ctlHtLevel,
      dtoxSioBoxThicknessNm:c.boxT,dtoxSioBoxK:c.boxK,dtoxAloBoxThicknessNm:c.aloT,dtoxAloBoxK:c.aloK,
      breakdownStrengthFactor:c.bdStrengthFactor,breakdownSiO2MVcm:c.bdSiO2,breakdownSiONMVcm:c.bdSiON,breakdownSiNMVcm:c.bdSiN,breakdownAl2O3MVcm:c.bdAl2O3,breakdownHfO2MVcm:c.bdHfO2});
    const stack=projectReferenceStack(project);
    for(const kind of ['trap','sioBox','aloBox'])if(s.boundaryStack?.[kind])stack[kind]=s.boundaryStack[kind];
    stack.dtox={...stack.dtox,thicknessNm:c.dtoxT,profileNAtPercent:profile,kOverride:undefined,capturePct:c.dtoxCapture??8,
      forcedChannelSiONm:c.forceChSiO,forcedTrapSiONm:c.forceTrapSiO,
      bandTrapAnchors:normalizeToxAnchors(s.a.map(a=>({nAtPercent:a.nAt,egEV:a.eg,cboEV:options.pgmCboOverride??options.rateCbo??a.cbo,vboEV:options.ersVboOverride??a.vbo,dielectricConstant:a.k,log10TrapDensityCm3:a.logNt,trapLevelBelowCbEV:a.et})))};
    return {c,stack,project};
  };
  const esFrom=(run,voltage)=>{
    const {stack,project,physics}=run,state=electricalState(stack,project,voltage);
    const rows=physics.material.rows,all=rows.reduce((v,b)=>v+b.electricalNm,0);
    let potential=0;
    const q=rows.filter(b=>b.kind==='dtox').map(b=>{
      const dv=Math.abs(voltage)*b.electricalNm/all,v0=potential;potential+=dv;
      return {...b,z0:b.zNm-b.dzNm/2,z1:b.zNm+b.dzNm/2,z:b.zNm,dz:b.dzNm,nAt:b.compositionPercent,f:3*b.compositionPercent/(100+b.compositionPercent),
        cbo:b.cboEV,vbo:b.vboEV,eg:b.bandgapEV,logNt:Math.log10(Math.max(1,b.electronDensityE18*1e18)),et:b.electronDepthEV,
        eLocal:dv/b.dzNm*10,v0,v1:potential,dv,el:b.electricalNm};
    });
    const rs=[project.radiusNm];
    for(const kind of ['dtox','trap','sioBox','aloBox'])rs.push(rs.at(-1)+stack[kind].thicknessNm);
    return {q,cap:state.capacitanceFcm2,total:all,dm:state.shares.dtox*all,cm:state.shares.trap*all,bm:state.shares.sioBox*all,am:state.shares.aloBox*all,
      w:rows.filter(b=>b.kind==='trap').reduce((s,b)=>s+b.electronCoupling*b.dzNm,0)/stack.trap.thicknessNm,vd:Math.abs(voltage)*state.shares.dtox,e:state.fields.dtox,gateV:Math.abs(voltage),rs};
  };
  // Retention uses the SAME full-stack empirical envelope. It does not invent
  // separate electrode-resolved lifetimes or a changing local centroid.
  const dtoxAt=(bins,seconds,beta)=>{
    const metrics=bins.metrics,ratio=metrics.mw0V?retentionAtTime(metrics,seconds,beta)/metrics.mw0V:0;
    const rows=bins.map(b=>({remain:b.captured*ratio,channel:null,gate:null,z:b.z}));
    const sheet=rows.reduce((s,b)=>s+b.remain,0);
    return {rows,sheet,v:bins.reduce((s,b)=>s+b.captured*b.vPerElectron*ratio,0),centroid:sheet?rows.reduce((s,b)=>s+b.remain*b.z,0)/sheet:0,chV:null,gateV:null};
  };
  const calc=(profile=api.state().p,options={})=>{
    const {c,stack,project}=input(profile,options),run=evaluateStackHighFidelity(stack,project,{programSteps:options.programSteps||12});
    const m=run.metrics,pg=run.physics.program,er=run.physics.erase,x=esFrom(run,c.vPgm),xe=esFrom(run,c.vErs),xr=esFrom(run,0),details=profileLayerDetails(stack,project,'dtox');
    const bins=details.bins.map((b,i)=>({...x.q[i],available:b.availableSheetCm2,captured:b.capturedSheetCm2,w:b.couplingWeight,vPerElectron:Q/x.cap*b.couplingWeight,fast:null,gCh:null,gGate:null,gFastCh:null,gFastGate:null,chargeFieldMVcm:b.pgmFieldMVcm}));
    Object.defineProperty(bins,'metrics',{value:m});
    const sum=f=>bins.reduce((s,b)=>s+f(b),0),weighted=k=>sum(b=>b[k]*b.dz)/c.dtoxT;
    const trappedSheet=sum(b=>b.captured),sheet=sum(b=>b.available),dv=sum(b=>b.captured*b.vPerElectron);
    const r={c,x,xe,xr,q:x.q,bins,_common:run,_details:details,pgm:m.fixedPgmDeltaVthV,ers:-m.fixedErsDeltaVthV,ersDeltaVth:m.fixedErsDeltaVthV,retP:m.retention10yPct,retV:m.mw10yV,
      eg:weighted('eg'),cbo:weighted('cbo'),vbo:weighted('vbo'),ak:c.dtoxT/sum(b=>b.dz/b.k),ln:weighted('logNt'),dis:sum(b=>4*b.f*(1-b.f)*b.dz)/c.dtoxT,
      capS:m.electronSheetCapacityCm2,holeCapS:m.holeSheetCapacityCm2,inj:pg.chargeBins.reduce((s,b,i)=>s+pg.occupied[i]*x.cap/(Q*b.electronCoupling),0),
      ctlV:pg.chargeBins.reduce((s,b,i)=>s+(b.kind==='trap'?pg.occupied[i]:0),0),dv,sheet,trappedSheet,occAvg:sheet?trappedSheet/sheet*100:0,avgW:trappedSheet?sum(b=>b.captured*b.w)/trappedSheet:0,wP:m.fixedPgmDeltaVthV?dv/m.fixedPgmDeltaVthV*100:0,minCbo:Math.min(...bins.map(b=>b.cbo)),
      breakdown:m.breakdown,bdPgm:m.breakdownChecks.pgm,bdErs:m.breakdownChecks.ers,
      prog:{n:null,gross:null,escaped:null,jIn0:null,jInEnd:null,jBackEnd:null,screenV:null,wkbAction0:m.pgmWkbAction,injectField0:x.q[0].eLocal,boxAction:pg.trace.at(-1)?.boxWkbAction,boxRate:null},
      holeTun:{action:m.ersWkbAction,eInject:xe.q[0].eLocal},je:null,er:null,ctlErsV:null,dtoxErsV:null,tau:null,tauCh:null,ctlGateShare:null,eSelf:null,eRet:null,
      chargeRefinement:{enabled:true,iterations:pg.steps,method:'shared compact transient',converged:null,maxDelta:null}};
    r.d0=dtoxAt(bins,0,c.beta);r.d10=dtoxAt(bins,10,c.beta);r.d10y=dtoxAt(bins,315576000,c.beta);r.fastV=Math.max(0,dv-r.d10.v);
    r.de={sheet:null,v:er.deltaVthV};return r;
  };
  const target=(profile,r,value,isPgm,options={})=>{
    let run=r?._common;
    if(!run||value!==run.project[isPgm?'pgmTargetVthV':'ersTargetVthV']||Number.isFinite(options.cboOverride)||Number.isFinite(options.vboOverride)){
      const src=input(profile,isPgm?{pgmCboOverride:options.cboOverride}:{ersVboOverride:options.vboOverride});
      src.project[isPgm?'pgmTargetVthV':'ersTargetVthV']=value;run=evaluateStackHighFidelity(src.stack,src.project);
    }
    const m=run.metrics,v=isPgm?m.pgmRequiredV:m.ersRequiredV,bd=evaluateBreakdown(run.stack,run.project,isPgm?v:-v,isPgm?'PGM target':'ERS target');
    return {v,ok:isPgm?m.pgmTargetReached:m.ersTargetReached,breakdown:bd.failed,bd};
  };
  const sweep=(r,profile)=>{
    const {stack,project}=input(profile),sw=incrementalPulseSweep(stack,project);
    const point=p=>{const bd=evaluateBreakdown(stack,project,p.gateV,p.gateV<0?'ISPE':'ISPP');return {gate:p.gateV,vth:p.deltaVthV,materialTargetRequired:bd.failed,bd};};
    const pg=sw.program.map((p,i)=>({...point(p),idealVth:sw.capacityOnly[i].deltaVthV,noBackVth:sw.screeningOnly[i].deltaVthV})),er=sw.erase.map(point);
    const hit=(rows,target,up)=>rows.find(p=>up?p.vth>=target:p.vth<=target)||null;
    const first=rows=>{const p=rows.find(p=>p.materialTargetRequired);return p?{...p.bd,gateV:p.gate}:null;};
    return {step:sw.stepV,pg,er,breakdown:{pgm:first(pg),ers:first(er)},pgmEnd:pg.at(-1)?.vth||0,eEnd:sw.eraseDiagnostics?.electronSheetCm2??0,hEnd:sw.eraseDiagnostics?.holeSheetCm2??0,eraseDiagnostics:sw.eraseDiagnostics,
      saturation:{...sw.saturation,capacityV:sw.saturation.capacityCeilingV,screenPenaltyV:sw.saturation.screeningPenaltyV,backPenaltyV:sw.saturation.backTunnelingPenaltyV,screenV:null,jIn:null,jBack:null,boxAction:null,balanceRatio:null},
      targets:{p4:hit(pg,4,true),p5:hit(pg,5,true),e1:hit(er,-1,false),e2:hit(er,-2,false)},final:sw.final};
  };
  return {calc,es:(profile,v)=>{const src=input(profile);return esFrom(evaluateStackHighFidelity(src.stack,src.project),v);},dtoxAt,incrementalSweep:sweep,
    requiredPgmProfile:(p,r,t,o)=>target(p,r,t,true,o),requiredErsProfile:(p,r,t,o)=>target(p,r,t,false,o),
    rt:(r,t)=>retentionAtTime(r._common.metrics,t,r.c.beta),input,modelVersion:MODEL_VERSION};
}
