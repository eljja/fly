# OFFICIAL FLYWIRE GRAPH / NONPHYSICAL ORACLE TEST

| Method | Arms | HV mean | HV SD | Targets mean | Mean seconds | Budget per arm |
|---|---:|---:|---:|---:|---:|---:|
| coarse_refine | 6 | 0.597508 | 0.104783 | 4.00 | 0.73 | 24 |
| flywire | 6 | 0.483438 | 0.076960 | 0.00 | 4.43 | 24 |
| mlp | 6 | 0.477866 | 0.074150 | 0.00 | 1.85 | 24 |
| rewired | 6 | 0.482838 | 0.078500 | 0.00 | 4.28 | 24 |
| sobol | 6 | 0.533071 | 0.023829 | 0.00 | 0.12 | 24 |
| tpe | 6 | 0.629698 | 0.033853 | 1.00 | 0.23 | 24 |

Paired differences use identical search seed and graph seed:

- flywire minus coarse_refine: mean HV difference -0.114070; wins 0/6.
- flywire minus mlp: mean HV difference 0.005571; wins 4/6.
- flywire minus rewired: mean HV difference 0.000600; wins 2/6.
- flywire minus sobol: mean HV difference -0.049634; wins 0/6.
- flywire minus tpe: mean HV difference -0.146260; wins 0/6.

Hypervolume uses all five separately reported metrics with schema-fixed references and scales.
Memory window can correlate with PGM/ERS; this is not an independent objective count.
The best candidate is selected by mean scaled utility; its individual oracle values are in comparison.csv and each summary.json.
Common initial evaluations are physically computed once per seed and charged identically to every arm.
Model validation is prequential: prediction stored before each new oracle evaluation. Final-model training residuals are not validation scores.
coarse_refine is a new generic control, not a reproduction of a missing legacy optimizer.
Graph seeds also repeat graph-independent controls; these repetitions must not be counted as independent biological evidence.
Uncertainty is ensemble spread and is not guaranteed to be calibrated.
No independent TCAD or experimental measurement verification has been performed.

**No claim about FlyWire or physical flash performance is permitted from this run.**
The graph uses the official connections file; provenance and checksums are saved separately.
The oracle is nonphysical. Numerical wins only test candidate selection on that fixture.
A real comparison requires the official graph, a documented/calibrated physical oracle, larger budgets, and multiple seeds.
