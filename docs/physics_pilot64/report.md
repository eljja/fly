# External oracle experiment

| Method | Arms | HV mean | HV SD | Ready HV | Targets mean | Ready targets | Mean seconds | Budget per arm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| coarse_refine | 6 | 2.538316 | 1.358380 | 1.514423 | 0.33 | 0.00 | 12.21 | 64 |
| flywire | 6 | 1.998043 | 0.772929 | 1.009832 | 14.83 | 14.50 | 43.00 | 64 |
| mlp | 6 | 4.090058 | 1.703115 | 0.879576 | 14.33 | 1.00 | 22.33 | 64 |
| rewired | 6 | 1.714885 | 0.883029 | 1.033788 | 15.00 | 14.67 | 44.37 | 64 |
| sobol | 6 | 1.550753 | 0.296788 | 0.740418 | 0.67 | 0.00 | 10.48 | 64 |
| tpe | 6 | 4.036021 | 1.404413 | 2.658243 | 6.33 | 0.33 | 10.33 | 64 |

Paired differences use identical search seed and graph seed:

- flywire minus coarse_refine: mean HV difference -0.540273; wins 1/6.
- flywire minus mlp: mean HV difference -2.092015; wins 1/6.
- flywire minus rewired: mean HV difference 0.283159; wins 5/6.
- flywire minus sobol: mean HV difference 0.447290; wins 3/6.
- flywire minus tpe: mean HV difference -2.037977; wins 0/6.

Hypervolume uses available metrics with schema-fixed references and scales; unavailable metrics remain null and are excluded.
Ready HV and ready targets additionally require no soft material-development constraint violations.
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
