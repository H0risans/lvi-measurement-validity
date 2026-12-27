# Supplementary Table S1: Campaign Run Inventory (v4.6)

| Campaign | Sequences | Conditions | Sample Size | Exposure ($\rho$) | Manuscript Refs |
| --- | --- | --- | --- | --- | --- |
| Cadence thinning & timing controls | HILTI22 exp14, exp18 | Unperturbed control; thinning 10/20/30%; freeze 3 s; lag 0.30 s | 3-5 repeats/cond | 1.00 (controls/freeze/lag); 0.71-0.95 (thinning) | Table 2, Fig. 4 |
| Class B1-B2: Global gain & regional saturation | HILTI22 exp14 | Gain 0.25x-4.00x; regional saturation 5-40% | Dose ladder | 1.00 | Table 3 |
| Class B3-B4: Historical replay & motion blur | HILTI22 exp14, exp18 | Replay 0.3-6.0 s; angular motion blur 0.1-1.0 deg | Dose ladder + repeats | 1.00 | Table 3 |
| Class B5-B8: Blur, large shift, snow, sharpening | HILTI22 exp14 | Gaussian sigma=5-15; 10/20 px shift; lens snow; sharpening | Dose ladder | 1.00 | Table 3 |
| Class B9: Bilinear resampling control | HILTI22 exp14 | 2 s zoom ramp; 15 s constant zoom (0.8-2.5%) | 3+ runs | 1.00 | Table 3, Fig. 5 |
| Class B10: 0.5 Hz illumination-gradient control | HILTI22 exp14 | 0.5 Hz spatial illumination gradient (10/20/35% amp) | 5+ runs | 1.00 | Table 3, Fig. 5 |
| Class C1: 0.5 Hz horizontal translation (primary) | HILTI22 exp14 | 2 px (primary anchor n=9), 4 px, 6 px | 9 anchor + ladder | 1.00 | Table 3, Figs. 5-8 |
| Class C2: 0.5 Hz depth-dependent parallax | HILTI22 exp14 | 3 px, 6 px, 10 px | Ladder + confirm | 1.00 | Table 3, Figs. 5-6 |
| Class C3: 0.5 Hz row-dependent linear shear | HILTI22 exp14 | 3 px, 6 px, 10 px | Ladder + confirm | 1.00 | Table 3, Figs. 5-6 |
| Class C4: 0.5 Hz radial zoom | HILTI22 exp14, exp18 | 0.8%, 1.5%, 2.5% (exp14 & exp18) | Ladder + cross-site | 1.00 | Table 3, Figs. 5-6 |
| Two-day interleaved replication (6 vs 8; Day 2 4 vs 4) | HILTI22 exp14 | Clean interleaved controls (n=8) vs 2 px 0.5 Hz translation (n=6) | 14 runs (2 days) | 1.00 | Figs. 7-8, Table S3 |
| Weak-LiDAR covariance relaxation (2.5x, 5x, 10x, 20x) | HILTI22 exp14 | dept_err / beam_err scaled 2.5x, 5x, 10x (4 vs 4 each) + 20x (1 vs 1 pilot) | 26 runs | 1.00 | Fig. 9b, Table S3 |
| Weak-LiDAR point-cloud thinning (25%, 12.5%) | HILTI22 exp14 | point_filter_num = 4 (25% pts) and 8 (12.5% pts) at nominal noise (4 vs 4 each) | 16 runs | 1.00 | Fig. 9b, Table S3 |
| Natural visual outage & output hold | HILTI22 exp15 (CP1-CP9), exp14 | Strict (~1,406.5 pts), relaxed (960 pts), low (67 pts), no-hold; 40/40 synthetic outages on exp14 | 2 repeats/cfg + 40 synth | 11% active / 89% outage (exp15) | Table 4, Fig. 10 |
