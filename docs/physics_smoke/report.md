# External oracle experiment

| Method | Arms | HV mean | HV SD | Targets mean | Mean seconds | Budget per arm |
|---|---:|---:|---:|---:|---:|---:|
| coarse_refine | 6 | 1.822410 | 1.224434 | 2.00 | 5.05 | 24 |
| flywire | 6 | 2.287218 | 1.830295 | 3.67 | 10.67 | 24 |
| mlp | 6 | 1.783978 | 0.888369 | 0.33 | 6.53 | 24 |
| rewired | 6 | 2.514607 | 2.199288 | 4.00 | 10.55 | 24 |
| sobol | 6 | 0.936998 | 0.366821 | 0.00 | 3.67 | 24 |
| tpe | 6 | 1.813787 | 0.339797 | 0.67 | 3.63 | 24 |

Paired differences use identical search seed and graph seed:

- flywire minus coarse_refine: mean HV difference 0.464808; wins 5/6.
- flywire minus mlp: mean HV difference 0.503240; wins 2/6.
- flywire minus rewired: mean HV difference -0.227389; wins 1/6.
- flywire minus sobol: mean HV difference 1.350220; wins 4/6.
- flywire minus tpe: mean HV difference 0.473431; wins 2/6.

Hypervolume uses available metrics with schema-fixed references and scales; unavailable metrics remain null and are excluded.
Memory window can correlate with PGM/ERS; this is not an independent objective count.
The best candidate is selected by mean scaled utility; its individual oracle values are in comparison.csv and each summary.json.
Common initial evaluations are physically computed once per seed and charged identically to every arm.
Model validation is prequential: prediction stored before each new oracle evaluation. Final-model training residuals are not validation scores.
coarse_refine is a new generic control, not a reproduction of a missing legacy optimizer.
Graph seeds also repeat graph-independent controls; these repetitions must not be counted as independent biological evidence.
Uncertainty is ensemble spread and is not guaranteed to be calibrated.
No independent TCAD or experimental measurement verification has been performed.

Small experiments are exploratory; positive hypervolume differences alone do not establish improvement.
Verify oracle calibration, graph provenance, uncertainty, and seed stability before making a claim.
