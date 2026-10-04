# NONPHYSICAL / SYNTHETIC PIPELINE TEST

| Method | Arms | HV mean | HV SD | Targets mean | Mean seconds | Budget per arm |
|---|---:|---:|---:|---:|---:|---:|
| coarse_refine | 4 | 0.489750 | 0.016748 | 0.00 | 0.14 | 12 |
| flywire | 4 | 0.401391 | 0.017903 | 0.00 | 0.45 | 12 |
| mlp | 4 | 0.406452 | 0.023748 | 0.00 | 0.27 | 12 |
| rewired | 4 | 0.401391 | 0.017903 | 0.00 | 0.44 | 12 |
| sobol | 4 | 0.521075 | 0.029732 | 0.00 | 0.03 | 12 |

Paired differences use identical search seed and graph seed:

- flywire minus coarse_refine: mean HV difference -0.088359; wins 0/4.
- flywire minus mlp: mean HV difference -0.005061; wins 0/4.
- flywire minus rewired: mean HV difference 0.000000; wins 0/4.
- flywire minus sobol: mean HV difference -0.119685; wins 0/4.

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
The graph and oracle are explicitly synthetic. Numerical wins only test the experiment pipeline.
A real comparison requires the official graph, a documented/calibrated physical oracle, larger budgets, and multiple seeds.

## Interpretation execution

- Tested paths: 251; above the specified ablation threshold: 35. Others are not reported as important.
- Oracle-variable phase comparisons: 96; sign disagreement cases: 62. These are synthetic fixture comparisons and include reused calls; they are not independent physical measurements.
- Unique new interpretation oracle calls: 14; budget separate from search.
- No position-dependent physical fields/barriers/trap occupancy were provided; they remain unavailable.
- Seven scientific invariant/resume tests passed. CUDA, Windows, real feather parsing, and Optuna execution were not available for verification.

![Variable attribution](smoke/variable_performance_map.png)

![Ablated paths](smoke/network_path_map.png)

![Mechanism availability](smoke/physical_mechanism_map.png)
