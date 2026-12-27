# Supplementary Table S2: 16-Monitor Detectability Audit (Sequence 14 & Cross-Site Transfer to Sequence 18)

| ID | Tier | Monitor | Aligned AUROC (6v8) | Aligned AUROC (9v8) | Recall / Miss | Online RunMax-AUROC | Clean FPR / Transfer | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M01 | Single-frame | Normalized photometric residual z_photo | 0.396 | Inverted (<0.5) | >95% | N/A (1-frame) | N/A | Near chance (bilinear gradient smoothing -8.4%) |
| M02 | Single-frame | LiDAR point-to-plane residual median | 0.505 | Near chance | >95% | N/A (1-frame) | N/A | Near chance |
| M03 | Single-frame | Visual rotation step |dtheta_vis| | 0.536 | Near chance | >95% | N/A (1-frame) | N/A | Near chance |
| M04 | Lag-1 frame | Lag-1 rotation step change |ddtheta_vis| | 0.541 | Near chance | >95% | N/A (1-frame) | N/A | Near chance |
| M05 | Single-frame | Visual position step |dp_vis| | 0.559 | Near chance | >95% | N/A (1-frame) | N/A | Near chance |
| M06 | Lag-1 frame | Lag-1 position step change |ddp_vis| | 0.568 | Near chance | >95% | N/A (1-frame) | N/A | Near chance |
| M07 | Single-frame | Visual-prior Mahalanobis d^2 (gate=700) | 0.588 | Near chance | >95% | N/A (1-frame) | N/A | Peak d^2=109.1 << 700 |
| M08 | 15 s time-domain | 15 s median |ddp_vis| | 0.979 | 0.986 | 0/9 online recall | 0.333 (6v8: 0.333) | 50.5% online; 100% seq18 | Collapses under unaligned corridor motion |
| M09 | 15 s time-domain | 15 s p95 |dtheta_vis| | 1.000 | 1.000 | 0/9 online recall | 0.500 (6v8: 0.396) | 62.0% online; 100% seq18 | Collapses under unaligned corridor motion |
| M10 | 15 s time-domain | 15 s p95 Mahalanobis d^2 | 1.000 | 1.000 | 0/9 online recall | 0.361 (6v8: 0.292) | 79.1% online; 100% seq18 | Collapses under unaligned corridor motion |
| M11 | 15 s time-domain | 15 s median |dp_vis| (amplitude) | 0.979 | 0.986 | 0/9 online recall | <0.500 | 100% seq18 raw transfer | Non-stationary corridor amplitude drift |
| M12 | 15 s time-domain | 15 s median |dtheta_vis| (amplitude) | 0.979 | 0.986 | 0/9 online recall | <0.500 | 100% seq18 raw transfer | Non-stationary corridor amplitude drift |
| M13 | 15 s spectral | 15 s |dp_vis| 1.0 Hz harmonic amplitude | 0.875 | 0.917 | Aligned only | Amplitude-dependent | Site-dependent scale | GT-free 3.6x median separation on aligned window |
| M14 | 15 s spectral | 15 s |dp_vis| blind-band peak amplitude | 0.729 | 0.764 | Aligned only | Amplitude-dependent | Site-dependent scale | Scale-dependent under motion transients |
| M15 | 15 s spectral | 15 s |dtheta_vis| blind-band peak (mdeg) | 0.917 | 0.931 | Partial | 0.694 (6v8: 0.646) | 58.7% online | Unnormalized amplitude still leaks online |
| M16 | 15 s spectral (scale-free) | 15 s |dtheta_vis| spectral whiteness (peak/median, q95) | 0.917 | 0.889 | 7/9 active recall | 0.847 (6v8: 0.875) | 5.4% LORO seq14; 7.0% LORO seq18 (per-site q95) | Sole online survivor under nominal dense LiDAR (post-hoc selected; erodes under softer LiDAR priors) |
