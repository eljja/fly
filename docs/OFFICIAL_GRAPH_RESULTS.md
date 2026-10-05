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

## Official data and executed interpretation

- FlyWire Consortium, DOI 10.5281/zenodo.10676866, version 783, CC BY 4.0.
- File: proofread_connections_783.feather, 852,022,274 bytes, 16,847,997 rows. The full synapses file was not downloaded.
- Official MD5 f48f972d262323a102aed49af1396b8a verified. SHA-256 24f960ae3e7d4f8cd30db3b62e99fb5179cc3d1e76d8c155bfb441e9737d3faf.
- Two weakly connected induced subgraphs: 256 nodes / 5,821 directed edges (seed 11), and 256 nodes / 4,280 edges (seed 29). Selected IDs and preprocessing are in official_graph_smoke/graphs.
- Three search/training seeds and two graph seeds, six methods, 24 charged evaluations each; 36 arms, 864 charged search evaluations, 600 actual external-oracle calls. Every search call succeeded.
- Interpretation: 384 paths tested; 37 exceeded the ablation threshold. Unchanged predictions are not labelled important.
- New interpretation calls: 20, separate from the search budget. 144 phase comparisons include reused evaluations; 62 show prediction/oracle sign disagreement. These are nonphysical fixture counterexamples.
- Input IG stability was compared on the same probe across models/seeds/subgraphs. Mean top-3 variable Jaccard: FlyWire 0.485, rewired 0.417, MLP 0.733. This does not establish physical mechanism stability.
- All available model activations, tested edges/nodes/paths, variable changes, and interaction terms are retained. Position fields/barriers/voltage partition/trap occupancy/current components remain unavailable from the nonphysical fixture.
- Ten tests passed, including actual feather parsing, PyTorch CPU/NumPy learning equivalence, and TPE restart after an interrupted replay write. A completed official run was resumed with zero new search calls.
- CUDA hardware and Windows execution were not available for direct validation.

The graph prior showed no useful advantage here: its tiny average margin over degree-preserving rewiring was not consistent (2 wins out of 6), and TPE/coarse-refine/Sobol were better on this fixture. No flash improvement or physical mechanism has been demonstrated.

![Variable attribution](official_graph_smoke/variable_performance_map.png)

![Ablated FlyWire paths](official_graph_smoke/network_path_map.png)

![Missing physical mechanism evidence](official_graph_smoke/physical_mechanism_map.png)
