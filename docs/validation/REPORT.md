# VoltEngine Validation Report

- **VoltEngine:** `0.1.0` (git `98c4a34`)
- **pandapower:** `3.5.6`
- **Generated (UTC):** `2026-12-14T04:03:35+00:00`
- **Summary:** 21 PASS, 0 FAIL, 0 NO REFERENCE (21 total)

## Summary

| case | study | reference source | n compared | worst delta | tolerance | status |
|---|---|---|---:|---|---|---|
| `savnw_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on savnw.sav (23 buses, slack bus-3011) | 46 | |dV| 2.70e-06 pu, |dA| 4.80e-05 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `savnw_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on savnw.sav (cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2); VoltEngine uses cos_phi=1.0 for all generators (matching PSS/E without .iec machine data) | 23 | |rel| 0.000% (bus-211) | |rel dIk''|<=2.0% | **PASS** |
| `ieee14_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case14 | 28 | |dV| 2.02e-06 pu, |dA| 3.42e-03 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `ieee14_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on RAW from case14 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E | 14 | |rel| 0.299% (bus-3) | |rel dIk''|<=2.0% | **PASS** |
| `ieee30_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case30 | 60 | |dV| 7.82e-06 pu, |dA| 1.02e-03 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `ieee30_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on RAW from case30 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E | 30 | |rel| 0.468% (bus-22) | |rel dIk''|<=2.0% | **PASS** |
| `ieee39_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case39 | 78 | |dV| 5.25e-04 pu, |dA| 8.94e-03 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `ieee39_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on RAW from case39 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E | 39 | |rel| 0.575% (bus-15) | |rel dIk''|<=2.0% | **PASS** |
| `factory_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on RAW exported from examples/factory_substation.volt.json (cfactor=0, tpunty=0 keeping rated 11/0.415 kV winding ratio, loadop=2); PV (pv-1) out of service in both tools; VoltEngine uses lv_tol_percent=6 (LV c_max=1.05) | 3 | |rel| 0.000% (bus-11kv) | |rel dIk''|<=2.0% | **PASS** |
| `savnw_sc_2ph` | `short_circuit_iec` | PSS/E IECS fltll on matching savnw case; VoltEngine RAW fixture, cos_phi=1.0; Z2=Z1. | 23 | |rel| 0.000% (bus-3001) | |rel dIk''|<=2.0% | **PASS** |
| `ieee14_sc_2ph` | `short_circuit_iec` | PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 14 | |rel| 0.299% (bus-3) | |rel dIk''|<=2.0% | **PASS** |
| `ieee30_sc_2ph` | `short_circuit_iec` | PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 30 | |rel| 0.468% (bus-22) | |rel dIk''|<=2.0% | **PASS** |
| `ieee39_sc_2ph` | `short_circuit_iec` | PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 39 | |rel| 0.575% (bus-15) | |rel dIk''|<=2.0% | **PASS** |
| `factory_sc_2ph` | `short_circuit_iec` | PSS/E IECS fltll; factory example, PV out of service in both tools, transformer tpunty=0. | 3 | |rel| 0.000% (bus-04kv) | |rel dIk''|<=2.0% | **PASS** |
| `factory_sc_1ph` | `short_circuit_iec` | PSS/E IECS fltlg with factory data, PV out of service in both tools; transformer tpunty=0. | 3 | |rel| 0.000% (bus-04kv) | |rel dIk''|<=2.0% | **PASS** |
| `ieee14_sc_1ph` | `short_circuit_iec` | PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 14 | |rel| 0.294% (bus-3); 8 bus(es) with no zero-seq path: max |d| 6.2 A (floor 10 A) | |rel dIk''|<=2.0% | **PASS** |
| `ieee30_sc_1ph` | `short_circuit_iec` | PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 30 | |rel| 0.202% (bus-21) | |rel dIk''|<=2.0% | **PASS** |
| `ieee39_sc_1ph` | `short_circuit_iec` | PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E. | 39 | |rel| 0.536% (bus-15); 7 bus(es) with no zero-seq path: max |d| 0.0 A (floor 10 A) | |rel dIk''|<=2.0% | **PASS** |
| `factory_sc_hand` | `hand_check` | IEC 60909-0 hand calculations (250/150 MVA @ 11 kV; Z2=Z1; Z0=Z1) | 6 | max rel 0.149% | abs <= 1e-3..1e-2 kA / rel <= 0.5% | **PASS** |
| `ieee1584_2018_annex_d2` | `arc_flash` | IEEE Std 1584-2018 Annex D.2 worked example (480 V, 45 kA, VCB) | 8 | max rel 0.078% | rel <= 0.2% (I/CF), <= 1.0% (E/AFB) | **PASS** |
| `ieee_roundtrip_consistency` | `consistency` | pandapower 3.5.6 native networks (ieee9, ieee14, ieee30, ieee33bw, ieee39) | 17 | max |d| 0.00e+00 | |dV|<=1e-05, |dA|<=0.0001, |dL%|<=0.0001 | **PASS** |

## Known convention differences vs PSS/E defaults

Informational live runs comparing VoltEngine with its own defaults against PSS/E defaults (`INFO` only, never counted as `FAIL`).

| case | convention difference | worst rel delta | where | status | IEC 60909 assessment |
|---|---|---:|---|---|---|
| `savnw_sc_3ph` | Rated cos_phi=0.85 assumed when RAW lacks it (VoltEngine default) vs cos_phi=1.0 (PSS/E without .iec) | 9.444% | `bus-102` | **INFO** | IEC 60909-0 requires each generator's rated cos(phi_rG) in K_G (typically ~0.85, so VoltEngine's 0.85 default is physically representative when RAW omits it, though exact compliance needs nameplate cos(phi_rG) via a PSS/E .iec file rather than implicit cos(phi_rG)=1.0). |
| `ieee14_sc_3ph` | LV (<1 kV) c_max=1.10 (VoltEngine lv_tol_percent=10) vs c_max=1.05 (PSS/E cfactor=0) on 0.208 kV buses | 4.858% | `bus-9` | **INFO** | IEC 60909-0 Table 1 specifies c_max=1.10 for +10% LV systems (IEC 60038 230/400 V grids, VoltEngine's default) and c_max=1.05 for +6% LV systems (PSS/E's fixed <1 kV default). |
| `factory_sc_3ph` | Factory defaults: PV in service, 11/0.415 kV ratio, c_max=1.10 (VoltEngine) vs loadop=2, tpunty=1, c_max=1.05 (PSS/E defaults) | 5.842% | `bus-04kv` | **INFO** | For a 400 V IEC 60038 grid, VoltEngine is IEC 60909-correct on all three points: keeping the rated 11/0.415 kV ratio with K_T (tpunty=0), including PV fault contribution (IEC 60909-0:2016 treats full-converter units as current sources) (not dropped by loadop=2), and applying c_max=1.10. |

## Per-case detail

### `savnw_lf` — PSS/E savnw 23-bus AC load flow (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on savnw.sav (23 buses, slack bus-3011)
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=sav, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-101` | `vm_pu` | 1.02 | 1.02 | 1.907e-08 | 0.000% | 0.001 abs | PASS |
| `bus-101` | `va_degree` | 16.546219 | 16.54626 | 4.012e-05 | 0.000% | 0.05 abs | PASS |
| `bus-102` | `vm_pu` | 1.02 | 1.02 | 1.907e-08 | 0.000% | 0.001 abs | PASS |
| `bus-102` | `va_degree` | 16.546219 | 16.54626 | 4.012e-05 | 0.000% | 0.05 abs | PASS |
| `bus-151` | `vm_pu` | 1.011884 | 1.011883 | 6.774e-07 | 0.000% | 0.001 abs | PASS |
| `bus-151` | `va_degree` | 10.888279 | 10.888316 | 3.724e-05 | 0.000% | 0.05 abs | PASS |
| `bus-152` | `vm_pu` | 1.016987 | 1.016986 | 1.614e-06 | 0.000% | 0.001 abs | PASS |
| `bus-152` | `va_degree` | -1.116538 | -1.116529 | 8.805e-06 | 0.001% | 0.05 abs | PASS |
| `bus-153` | `vm_pu` | 0.993468 | 0.993466 | 1.736e-06 | 0.000% | 0.001 abs | PASS |
| `bus-153` | `va_degree` | -3.235722 | -3.235721 | 1.200e-06 | 0.000% | 0.05 abs | PASS |
| `bus-154` | `vm_pu` | 0.939185 | 0.939183 | 2.333e-06 | 0.000% | 0.001 abs | PASS |
| `bus-154` | `va_degree` | -9.882328 | -9.882353 | 2.510e-05 | 0.000% | 0.05 abs | PASS |
| `bus-201` | `vm_pu` | 1.040001 | 1.04 | 1.447e-06 | 0.000% | 0.001 abs | PASS |
| `bus-201` | `va_degree` | 6.159391 | 6.159422 | 3.156e-05 | 0.001% | 0.05 abs | PASS |
| `bus-202` | `vm_pu` | 1.008787 | 1.008785 | 1.842e-06 | 0.000% | 0.001 abs | PASS |
| `bus-202` | `va_degree` | -1.317981 | -1.317973 | 8.763e-06 | 0.001% | 0.05 abs | PASS |
| `bus-203` | `vm_pu` | 0.966647 | 0.966645 | 2.213e-06 | 0.000% | 0.001 abs | PASS |
| `bus-203` | `va_degree` | -6.91668 | -6.916693 | 1.262e-05 | 0.000% | 0.05 abs | PASS |
| `bus-204` | `vm_pu` | 0.978894 | 0.978892 | 2.218e-06 | 0.000% | 0.001 abs | PASS |
| `bus-204` | `va_degree` | -3.732513 | -3.732511 | 1.628e-06 | 0.000% | 0.05 abs | PASS |
| `bus-205` | `vm_pu` | 0.949255 | 0.949253 | 2.417e-06 | 0.000% | 0.001 abs | PASS |
| `bus-205` | `va_degree` | -9.176846 | -9.176868 | 2.225e-05 | 0.000% | 0.05 abs | PASS |
| `bus-206` | `vm_pu` | 1.02384 | 1.023837 | 2.699e-06 | 0.000% | 0.001 abs | PASS |
| `bus-206` | `va_degree` | -2.969907 | -2.969895 | 1.149e-05 | 0.000% | 0.05 abs | PASS |
| `bus-211` | `vm_pu` | 1.04034 | 1.040339 | 1.102e-06 | 0.000% | 0.001 abs | PASS |
| `bus-211` | `va_degree` | 12.92052 | 12.920568 | 4.804e-05 | 0.000% | 0.05 abs | PASS |
| `bus-3001` | `vm_pu` | 1.029837 | 1.029836 | 4.922e-07 | 0.000% | 0.001 abs | PASS |
| `bus-3001` | `va_degree` | -1.372662 | -1.372663 | 1.486e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3002` | `vm_pu` | 1.027962 | 1.027961 | 5.389e-07 | 0.000% | 0.001 abs | PASS |
| `bus-3002` | `va_degree` | -1.825228 | -1.82523 | 1.726e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3003` | `vm_pu` | 1.023397 | 1.023397 | 6.112e-07 | 0.000% | 0.001 abs | PASS |
| `bus-3003` | `va_degree` | -2.253437 | -2.25344 | 2.980e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3004` | `vm_pu` | 1.016549 | 1.016548 | 1.402e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3004` | `va_degree` | -3.429266 | -3.429268 | 1.863e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3005` | `vm_pu` | 0.994949 | 0.994947 | 1.338e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3005` | `va_degree` | -5.179095 | -5.179103 | 7.434e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3006` | `vm_pu` | 0.994426 | 0.994425 | 1.628e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3006` | `va_degree` | -3.791931 | -3.791932 | 1.313e-06 | 0.000% | 0.05 abs | PASS |
| `bus-3007` | `vm_pu` | 0.963906 | 0.963904 | 1.608e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3007` | `va_degree` | -8.535718 | -8.535737 | 1.918e-05 | 0.000% | 0.05 abs | PASS |
| `bus-3008` | `vm_pu` | 0.958838 | 0.958837 | 1.664e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3008` | `va_degree` | -9.046233 | -9.046255 | 2.219e-05 | 0.000% | 0.05 abs | PASS |
| `bus-3011` | `vm_pu` | 1.04 | 1.04 | 5.197e-08 | 0.000% | 0.001 abs | PASS |
| `bus-3011` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `bus-3018` | `vm_pu` | 1.02198 | 1.02198 | 7.371e-08 | 0.000% | 0.001 abs | PASS |
| `bus-3018` | `va_degree` | -4.079869 | -4.079883 | 1.338e-05 | 0.000% | 0.05 abs | PASS |

### `savnw_sc_3ph` — PSS/E savnw 23-bus IEC 60909 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E Xplore 36.7.1 IECS on savnw.sav (cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2); VoltEngine uses cos_phi=1.0 for all generators (matching PSS/E without .iec machine data)
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=sav, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-101` | `ikss_ka` | 168.706743 | 168.70674 | 2.818e-06 | 0.000% | 2% rel | PASS |
| `bus-102` | `ikss_ka` | 168.706743 | 168.70674 | 2.818e-06 | 0.000% | 2% rel | PASS |
| `bus-151` | `ikss_ka` | 9.150962 | 9.150962 | 3.473e-07 | 0.000% | 2% rel | PASS |
| `bus-152` | `ikss_ka` | 7.404784 | 7.404784 | 4.356e-07 | 0.000% | 2% rel | PASS |
| `bus-153` | `ikss_ka` | 14.578445 | 14.578446 | 5.747e-07 | 0.000% | 2% rel | PASS |
| `bus-154` | `ikss_ka` | 15.922018 | 15.922018 | 5.347e-07 | 0.000% | 2% rel | PASS |
| `bus-201` | `ikss_ka` | 7.974465 | 7.974465 | 6.658e-07 | 0.000% | 2% rel | PASS |
| `bus-202` | `ikss_ka` | 6.722399 | 6.722399 | 3.188e-07 | 0.000% | 2% rel | PASS |
| `bus-203` | `ikss_ka` | 12.436968 | 12.436968 | 2.052e-09 | 0.000% | 2% rel | PASS |
| `bus-204` | `ikss_ka` | 5.455933 | 5.455933 | 2.267e-07 | 0.000% | 2% rel | PASS |
| `bus-205` | `ikss_ka` | 16.735895 | 16.735895 | 3.583e-07 | 0.000% | 2% rel | PASS |
| `bus-206` | `ikss_ka` | 213.692153 | 213.692147 | 6.488e-06 | 0.000% | 2% rel | PASS |
| `bus-211` | `ikss_ka` | 153.532125 | 153.532138 | 1.332e-05 | 0.000% | 2% rel | PASS |
| `bus-3001` | `ikss_ka` | 10.796149 | 10.796149 | 5.141e-07 | 0.000% | 2% rel | PASS |
| `bus-3002` | `ikss_ka` | 3.765886 | 3.765887 | 6.362e-08 | 0.000% | 2% rel | PASS |
| `bus-3003` | `ikss_ka` | 9.950777 | 9.950778 | 6.915e-07 | 0.000% | 2% rel | PASS |
| `bus-3004` | `ikss_ka` | 4.942614 | 4.942614 | 2.014e-08 | 0.000% | 2% rel | PASS |
| `bus-3005` | `ikss_ka` | 12.022481 | 12.022481 | 2.489e-07 | 0.000% | 2% rel | PASS |
| `bus-3006` | `ikss_ka` | 10.817305 | 10.817305 | 7.172e-08 | 0.000% | 2% rel | PASS |
| `bus-3007` | `ikss_ka` | 8.372218 | 8.372218 | 3.770e-08 | 0.000% | 2% rel | PASS |
| `bus-3008` | `ikss_ka` | 10.584189 | 10.584188 | 2.455e-07 | 0.000% | 2% rel | PASS |
| `bus-3011` | `ikss_ka` | 191.407855 | 191.407864 | 8.551e-06 | 0.000% | 2% rel | PASS |
| `bus-3018` | `ikss_ka` | 56.455038 | 56.455041 | 2.914e-06 | 0.000% | 2% rel | PASS |

### `ieee14_lf` — IEEE 14-bus AC load flow (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case14
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `vm_pu` | 1.06 | 1.06 | 6.782e-08 | 0.000% | 0.001 abs | PASS |
| `bus-0` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `bus-1` | `vm_pu` | 1.045 | 1.045 | 2.261e-08 | 0.000% | 0.001 abs | PASS |
| `bus-1` | `va_degree` | -4.982589 | -4.980846 | 0.001743 | 0.035% | 0.05 abs | PASS |
| `bus-10` | `vm_pu` | 1.056907 | 1.056907 | 8.218e-07 | 0.000% | 0.001 abs | PASS |
| `bus-10` | `va_degree` | -14.790622 | -14.788044 | 0.002578 | 0.017% | 0.05 abs | PASS |
| `bus-11` | `vm_pu` | 1.055189 | 1.055189 | 2.004e-07 | 0.000% | 0.001 abs | PASS |
| `bus-11` | `va_degree` | -15.075585 | -15.073078 | 0.002506 | 0.017% | 0.05 abs | PASS |
| `bus-12` | `vm_pu` | 1.050382 | 1.050382 | 3.509e-07 | 0.000% | 0.001 abs | PASS |
| `bus-12` | `va_degree` | -15.156276 | -15.153757 | 0.00252 | 0.017% | 0.05 abs | PASS |
| `bus-13` | `vm_pu` | 1.03553 | 1.035531 | 1.106e-06 | 0.000% | 0.001 abs | PASS |
| `bus-13` | `va_degree` | -16.033645 | -16.031012 | 0.002632 | 0.016% | 0.05 abs | PASS |
| `bus-2` | `vm_pu` | 1.01 | 1.01 | 4.521e-08 | 0.000% | 0.001 abs | PASS |
| `bus-2` | `va_degree` | -12.7251 | -12.721684 | 0.003416 | 0.027% | 0.05 abs | PASS |
| `bus-3` | `vm_pu` | 1.017671 | 1.017673 | 1.989e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3` | `va_degree` | -10.312901 | -10.31022 | 0.002681 | 0.026% | 0.05 abs | PASS |
| `bus-4` | `vm_pu` | 1.019514 | 1.019516 | 2.018e-06 | 0.000% | 0.001 abs | PASS |
| `bus-4` | `va_degree` | -8.773854 | -8.771646 | 0.002208 | 0.025% | 0.05 abs | PASS |
| `bus-5` | `vm_pu` | 1.07 | 1.07 | 8.799e-08 | 0.000% | 0.001 abs | PASS |
| `bus-5` | `va_degree` | -14.220946 | -14.218459 | 0.002487 | 0.017% | 0.05 abs | PASS |
| `bus-6` | `vm_pu` | 1.06152 | 1.061521 | 1.180e-06 | 0.000% | 0.001 abs | PASS |
| `bus-6` | `va_degree` | -13.359627 | -13.356934 | 0.002694 | 0.020% | 0.05 abs | PASS |
| `bus-7` | `vm_pu` | 1.09 | 1.09 | 6.358e-09 | 0.000% | 0.001 abs | PASS |
| `bus-7` | `va_degree` | -13.359627 | -13.356934 | 0.002693 | 0.020% | 0.05 abs | PASS |
| `bus-8` | `vm_pu` | 1.055932 | 1.055933 | 1.528e-06 | 0.000% | 0.001 abs | PASS |
| `bus-8` | `va_degree` | -14.938521 | -14.935841 | 0.00268 | 0.018% | 0.05 abs | PASS |
| `bus-9` | `vm_pu` | 1.050985 | 1.050986 | 1.295e-06 | 0.000% | 0.001 abs | PASS |
| `bus-9` | `va_degree` | -15.097288 | -15.094634 | 0.002654 | 0.018% | 0.05 abs | PASS |

### `ieee14_sc_3ph` — IEEE 14-bus IEC 60909 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E Xplore 36.7.1 IECS on RAW from case14 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 4.370828 | 4.361963 | 0.008865 | 0.203% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 3.003028 | 2.994885 | 0.008143 | 0.272% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 910.835794 | 909.122597 | 1.713197 | 0.188% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 795.471052 | 794.178915 | 1.292137 | 0.163% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 981.355509 | 979.381292 | 1.974217 | 0.202% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 765.547463 | 764.329466 | 1.217997 | 0.159% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.826989 | 1.822047 | 0.004942 | 0.271% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 2.335515 | 2.328549 | 0.006966 | 0.299% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 2.432212 | 2.425155 | 0.007057 | 0.291% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1408.569526 | 1404.539666 | 4.02986 | 0.287% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 21.505108 | 21.441889 | 0.063218 | 0.295% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 23.375615 | 23.308323 | 0.067292 | 0.289% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1386.098856 | 1382.07706 | 4.021796 | 0.291% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1057.069703 | 1054.735282 | 2.334421 | 0.221% | 2% rel | PASS |

### `ieee30_lf` — IEEE 30-bus AC load flow (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case30
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `vm_pu` | 1 | 1 | 0 | 0.000% | 0.001 abs | PASS |
| `bus-0` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `bus-1` | `vm_pu` | 1 | 1 | 1.110e-16 | 0.000% | 0.001 abs | PASS |
| `bus-1` | `va_degree` | -0.415491 | -0.415298 | 1.923e-04 | 0.046% | 0.05 abs | PASS |
| `bus-10` | `vm_pu` | 0.980506 | 0.98051 | 4.227e-06 | 0.000% | 0.001 abs | PASS |
| `bus-10` | `va_degree` | -2.996933 | -2.996162 | 7.712e-04 | 0.026% | 0.05 abs | PASS |
| `bus-11` | `vm_pu` | 0.985468 | 0.985472 | 3.620e-06 | 0.000% | 0.001 abs | PASS |
| `bus-11` | `va_degree` | -1.536912 | -1.536301 | 6.105e-04 | 0.040% | 0.05 abs | PASS |
| `bus-12` | `vm_pu` | 1 | 1 | 0 | 0.000% | 0.001 abs | PASS |
| `bus-12` | `va_degree` | 1.476163 | 1.476698 | 5.352e-04 | 0.036% | 0.05 abs | PASS |
| `bus-13` | `vm_pu` | 0.976677 | 0.976681 | 4.006e-06 | 0.000% | 0.001 abs | PASS |
| `bus-13` | `va_degree` | -2.308035 | -2.307291 | 7.448e-04 | 0.032% | 0.05 abs | PASS |
| `bus-14` | `vm_pu` | 0.980229 | 0.980233 | 3.718e-06 | 0.000% | 0.001 abs | PASS |
| `bus-14` | `va_degree` | -2.311835 | -2.311034 | 8.018e-04 | 0.035% | 0.05 abs | PASS |
| `bus-15` | `vm_pu` | 0.977396 | 0.9774 | 4.044e-06 | 0.000% | 0.001 abs | PASS |
| `bus-15` | `va_degree` | -2.644486 | -2.643725 | 7.614e-04 | 0.029% | 0.05 abs | PASS |
| `bus-16` | `vm_pu` | 0.976865 | 0.976868 | 3.057e-06 | 0.000% | 0.001 abs | PASS |
| `bus-16` | `va_degree` | -3.392339 | -3.391464 | 8.752e-04 | 0.026% | 0.05 abs | PASS |
| `bus-17` | `vm_pu` | 0.96844 | 0.968445 | 4.947e-06 | 0.001% | 0.001 abs | PASS |
| `bus-17` | `va_degree` | -3.478388 | -3.477447 | 9.408e-04 | 0.027% | 0.05 abs | PASS |
| `bus-18` | `vm_pu` | 0.965287 | 0.965292 | 4.867e-06 | 0.001% | 0.001 abs | PASS |
| `bus-18` | `va_degree` | -3.958205 | -3.957183 | 0.001021 | 0.026% | 0.05 abs | PASS |
| `bus-19` | `vm_pu` | 0.969166 | 0.969171 | 4.453e-06 | 0.000% | 0.001 abs | PASS |
| `bus-19` | `va_degree` | -3.871024 | -3.870042 | 9.828e-04 | 0.025% | 0.05 abs | PASS |
| `bus-2` | `vm_pu` | 0.983138 | 0.983143 | 4.705e-06 | 0.000% | 0.001 abs | PASS |
| `bus-2` | `va_degree` | -1.522074 | -1.521831 | 2.428e-04 | 0.016% | 0.05 abs | PASS |
| `bus-20` | `vm_pu` | 0.993383 | 0.993384 | 4.923e-07 | 0.000% | 0.001 abs | PASS |
| `bus-20` | `va_degree` | -3.488393 | -3.487446 | 9.472e-04 | 0.027% | 0.05 abs | PASS |
| `bus-21` | `vm_pu` | 1 | 1 | 0 | 0.000% | 0.001 abs | PASS |
| `bus-21` | `va_degree` | -3.392729 | -3.391765 | 9.640e-04 | 0.028% | 0.05 abs | PASS |
| `bus-22` | `vm_pu` | 1 | 1 | 0 | 0.000% | 0.001 abs | PASS |
| `bus-22` | `va_degree` | -1.589228 | -1.588272 | 9.560e-04 | 0.060% | 0.05 abs | PASS |
| `bus-23` | `vm_pu` | 0.988566 | 0.988567 | 2.366e-07 | 0.000% | 0.001 abs | PASS |
| `bus-23` | `va_degree` | -2.631461 | -2.630517 | 9.447e-04 | 0.036% | 0.05 abs | PASS |
| `bus-24` | `vm_pu` | 0.990215 | 0.990215 | 4.364e-07 | 0.000% | 0.001 abs | PASS |
| `bus-24` | `va_degree` | -1.689989 | -1.68911 | 8.791e-04 | 0.052% | 0.05 abs | PASS |
| `bus-25` | `vm_pu` | 0.972194 | 0.972195 | 9.457e-07 | 0.000% | 0.001 abs | PASS |
| `bus-25` | `va_degree` | -2.139346 | -2.138443 | 9.028e-04 | 0.042% | 0.05 abs | PASS |
| `bus-26` | `vm_pu` | 1 | 1 | 1.110e-16 | 0.000% | 0.001 abs | PASS |
| `bus-26` | `va_degree` | -0.828439 | -0.827596 | 8.437e-04 | 0.102% | 0.05 abs | PASS |
| `bus-27` | `vm_pu` | 0.974715 | 0.974721 | 6.260e-06 | 0.001% | 0.001 abs | PASS |
| `bus-27` | `va_degree` | -2.265929 | -2.26538 | 5.487e-04 | 0.024% | 0.05 abs | PASS |
| `bus-28` | `vm_pu` | 0.979597 | 0.979599 | 2.407e-06 | 0.000% | 0.001 abs | PASS |
| `bus-28` | `va_degree` | -2.128498 | -2.127631 | 8.667e-04 | 0.041% | 0.05 abs | PASS |
| `bus-29` | `vm_pu` | 0.967883 | 0.967886 | 3.586e-06 | 0.000% | 0.001 abs | PASS |
| `bus-29` | `va_degree` | -3.041524 | -3.040532 | 9.912e-04 | 0.033% | 0.05 abs | PASS |
| `bus-3` | `vm_pu` | 0.980093 | 0.980098 | 5.249e-06 | 0.001% | 0.001 abs | PASS |
| `bus-3` | `va_degree` | -1.794728 | -1.794392 | 3.358e-04 | 0.019% | 0.05 abs | PASS |
| `bus-4` | `vm_pu` | 0.982406 | 0.982411 | 4.488e-06 | 0.000% | 0.001 abs | PASS |
| `bus-4` | `va_degree` | -1.863823 | -1.863505 | 3.174e-04 | 0.017% | 0.05 abs | PASS |
| `bus-5` | `vm_pu` | 0.973184 | 0.97319 | 6.286e-06 | 0.001% | 0.001 abs | PASS |
| `bus-5` | `va_degree` | -2.266957 | -2.266488 | 4.686e-04 | 0.021% | 0.05 abs | PASS |
| `bus-6` | `vm_pu` | 0.967355 | 0.967362 | 6.568e-06 | 0.001% | 0.001 abs | PASS |
| `bus-6` | `va_degree` | -2.651837 | -2.651323 | 5.142e-04 | 0.019% | 0.05 abs | PASS |
| `bus-7` | `vm_pu` | 0.960624 | 0.960632 | 7.825e-06 | 0.001% | 0.001 abs | PASS |
| `bus-7` | `va_degree` | -2.725769 | -2.725158 | 6.110e-04 | 0.022% | 0.05 abs | PASS |
| `bus-8` | `vm_pu` | 0.980506 | 0.98051 | 4.227e-06 | 0.000% | 0.001 abs | PASS |
| `bus-8` | `va_degree` | -2.996933 | -2.996162 | 7.712e-04 | 0.026% | 0.05 abs | PASS |
| `bus-9` | `vm_pu` | 0.984404 | 0.984407 | 2.352e-06 | 0.000% | 0.001 abs | PASS |
| `bus-9` | `va_degree` | -3.374936 | -3.374056 | 8.795e-04 | 0.026% | 0.05 abs | PASS |

### `ieee30_sc_3ph` — IEEE 30-bus IEC 60909 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E Xplore 36.7.1 IECS on RAW from case30 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 4.390401 | 4.379908 | 0.010494 | 0.240% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 3.003052 | 2.993609 | 0.009444 | 0.315% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 0.889914 | 0.88795 | 0.001964 | 0.221% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 1.39186 | 1.385582 | 0.006278 | 0.453% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 0.998351 | 0.994043 | 0.004308 | 0.433% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 0.993101 | 0.98976 | 0.003342 | 0.338% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 1.236736 | 1.231325 | 0.005411 | 0.439% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 1.144898 | 1.140805 | 0.004092 | 0.359% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 1.276136 | 1.271178 | 0.004958 | 0.390% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 0.996896 | 0.993581 | 0.003314 | 0.334% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 1.004858 | 1.0016 | 0.003258 | 0.325% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 1.048351 | 1.044864 | 0.003487 | 0.334% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 2.36044 | 2.353091 | 0.007349 | 0.312% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 1.327947 | 1.322012 | 0.005935 | 0.449% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 1.324157 | 1.318076 | 0.006082 | 0.461% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 1.027524 | 1.022742 | 0.004782 | 0.468% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 1.137556 | 1.132663 | 0.004893 | 0.432% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 0.901775 | 0.898561 | 0.003214 | 0.358% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 0.487683 | 0.486754 | 9.298e-04 | 0.191% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 0.960296 | 0.956365 | 0.003931 | 0.411% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 1.895807 | 1.88912 | 0.006687 | 0.354% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.574041 | 0.572631 | 0.00141 | 0.246% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 0.533749 | 0.532531 | 0.001218 | 0.229% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 2.434027 | 2.424991 | 0.009036 | 0.373% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.76731 | 1.763141 | 0.004169 | 0.236% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 2.334999 | 2.325917 | 0.009081 | 0.390% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.89219 | 1.886704 | 0.005485 | 0.291% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.985715 | 1.979017 | 0.006697 | 0.338% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1.471443 | 1.466046 | 0.005397 | 0.368% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1.474147 | 1.467584 | 0.006563 | 0.447% | 2% rel | PASS |

### `ieee39_lf` — IEEE 39-bus AC load flow (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on RAW exported from pandapower case39
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `vm_pu` | 1.039384 | 1.03943 | 4.648e-05 | 0.004% | 0.001 abs | PASS |
| `bus-0` | `va_degree` | -13.536602 | -13.535438 | 0.001164 | 0.009% | 0.05 abs | PASS |
| `bus-1` | `vm_pu` | 1.048494 | 1.048614 | 1.201e-04 | 0.011% | 0.001 abs | PASS |
| `bus-1` | `va_degree` | -9.785267 | -9.784795 | 4.716e-04 | 0.005% | 0.05 abs | PASS |
| `bus-10` | `vm_pu` | 1.013386 | 1.013409 | 2.338e-05 | 0.002% | 0.001 abs | PASS |
| `bus-10` | `va_degree` | -8.936966 | -8.936579 | 3.878e-04 | 0.004% | 0.05 abs | PASS |
| `bus-11` | `vm_pu` | 1.000815 | 1.00084 | 2.513e-05 | 0.003% | 0.001 abs | PASS |
| `bus-11` | `va_degree` | -8.998824 | -8.998446 | 3.773e-04 | 0.004% | 0.05 abs | PASS |
| `bus-12` | `vm_pu` | 1.014923 | 1.014949 | 2.587e-05 | 0.003% | 0.001 abs | PASS |
| `bus-12` | `va_degree` | -8.929927 | -8.929567 | 3.599e-04 | 0.004% | 0.05 abs | PASS |
| `bus-13` | `vm_pu` | 1.012319 | 1.012353 | 3.402e-05 | 0.003% | 0.001 abs | PASS |
| `bus-13` | `va_degree` | -10.715295 | -10.714892 | 4.031e-04 | 0.004% | 0.05 abs | PASS |
| `bus-14` | `vm_pu` | 1.016185 | 1.016222 | 3.636e-05 | 0.004% | 0.001 abs | PASS |
| `bus-14` | `va_degree` | -11.345399 | -11.345147 | 2.521e-04 | 0.002% | 0.05 abs | PASS |
| `bus-15` | `vm_pu` | 1.03252 | 1.032557 | 3.678e-05 | 0.004% | 0.001 abs | PASS |
| `bus-15` | `va_degree` | -10.033348 | -10.033273 | 7.532e-05 | 0.001% | 0.05 abs | PASS |
| `bus-16` | `vm_pu` | 1.034237 | 1.034296 | 5.932e-05 | 0.006% | 0.001 abs | PASS |
| `bus-16` | `va_degree` | -11.116436 | -11.116435 | 8.643e-07 | 0.000% | 0.05 abs | PASS |
| `bus-17` | `vm_pu` | 1.031573 | 1.03164 | 6.749e-05 | 0.007% | 0.001 abs | PASS |
| `bus-17` | `va_degree` | -11.986168 | -11.985883 | 2.847e-04 | 0.002% | 0.05 abs | PASS |
| `bus-18` | `vm_pu` | 1.050107 | 1.05012 | 1.345e-05 | 0.001% | 0.001 abs | PASS |
| `bus-18` | `va_degree` | -5.410073 | -5.410114 | 4.099e-05 | 0.001% | 0.05 abs | PASS |
| `bus-19` | `vm_pu` | 0.991011 | 0.991018 | 7.293e-06 | 0.001% | 0.001 abs | PASS |
| `bus-19` | `va_degree` | -6.821178 | -6.821175 | 3.656e-06 | 0.000% | 0.05 abs | PASS |
| `bus-2` | `vm_pu` | 1.030708 | 1.030788 | 8.011e-05 | 0.008% | 0.001 abs | PASS |
| `bus-2` | `va_degree` | -12.276384 | -12.275764 | 6.195e-04 | 0.005% | 0.05 abs | PASS |
| `bus-20` | `vm_pu` | 1.032319 | 1.032345 | 2.574e-05 | 0.002% | 0.001 abs | PASS |
| `bus-20` | `va_degree` | -7.628746 | -7.628777 | 3.139e-05 | 0.000% | 0.05 abs | PASS |
| `bus-21` | `vm_pu` | 1.050143 | 1.050157 | 1.383e-05 | 0.001% | 0.001 abs | PASS |
| `bus-21` | `va_degree` | -3.18312 | -3.183282 | 1.624e-04 | 0.005% | 0.05 abs | PASS |
| `bus-22` | `vm_pu` | 1.045145 | 1.045159 | 1.431e-05 | 0.001% | 0.001 abs | PASS |
| `bus-22` | `va_degree` | -3.381276 | -3.381434 | 1.581e-04 | 0.005% | 0.05 abs | PASS |
| `bus-23` | `vm_pu` | 1.038001 | 1.038035 | 3.353e-05 | 0.003% | 0.001 abs | PASS |
| `bus-23` | `va_degree` | -9.913759 | -9.913681 | 7.704e-05 | 0.001% | 0.05 abs | PASS |
| `bus-24` | `vm_pu` | 1.057683 | 1.057896 | 2.133e-04 | 0.020% | 0.001 abs | PASS |
| `bus-24` | `va_degree` | -8.369235 | -8.372868 | 0.003632 | 0.043% | 0.05 abs | PASS |
| `bus-25` | `vm_pu` | 1.052561 | 1.052668 | 1.062e-04 | 0.010% | 0.001 abs | PASS |
| `bus-25` | `va_degree` | -9.43877 | -9.440411 | 0.001641 | 0.017% | 0.05 abs | PASS |
| `bus-26` | `vm_pu` | 1.038345 | 1.038431 | 8.574e-05 | 0.008% | 0.001 abs | PASS |
| `bus-26` | `va_degree` | -11.362152 | -11.362826 | 6.738e-04 | 0.006% | 0.05 abs | PASS |
| `bus-27` | `vm_pu` | 1.050374 | 1.050428 | 5.483e-05 | 0.005% | 0.001 abs | PASS |
| `bus-27` | `va_degree` | -5.928359 | -5.930313 | 0.001953 | 0.033% | 0.05 abs | PASS |
| `bus-28` | `vm_pu` | 1.050115 | 1.050152 | 3.760e-05 | 0.004% | 0.001 abs | PASS |
| `bus-28` | `va_degree` | -3.169874 | -3.171992 | 0.002118 | 0.067% | 0.05 abs | PASS |
| `bus-29` | `vm_pu` | 1.0499 | 1.0499 | 1.323e-07 | 0.000% | 0.001 abs | PASS |
| `bus-29` | `va_degree` | -7.370475 | -7.37028 | 1.950e-04 | 0.003% | 0.05 abs | PASS |
| `bus-3` | `vm_pu` | 1.00446 | 1.004502 | 4.248e-05 | 0.004% | 0.001 abs | PASS |
| `bus-3` | `va_degree` | -12.626734 | -12.626136 | 5.987e-04 | 0.005% | 0.05 abs | PASS |
| `bus-30` | `vm_pu` | 0.982 | 0.982 | 2.477e-08 | 0.000% | 0.001 abs | PASS |
| `bus-30` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `bus-31` | `vm_pu` | 0.9841 | 0.9841 | 1.203e-08 | 0.000% | 0.001 abs | PASS |
| `bus-31` | `va_degree` | -0.188437 | -0.188265 | 1.722e-04 | 0.091% | 0.05 abs | PASS |
| `bus-32` | `vm_pu` | 0.9972 | 0.9972 | 9.907e-09 | 0.000% | 0.001 abs | PASS |
| `bus-32` | `va_degree` | -0.193174 | -0.193247 | 7.243e-05 | 0.037% | 0.05 abs | PASS |
| `bus-33` | `vm_pu` | 1.0123 | 1.0123 | 7.077e-10 | 0.000% | 0.001 abs | PASS |
| `bus-33` | `va_degree` | -1.631119 | -1.631133 | 1.351e-05 | 0.001% | 0.05 abs | PASS |
| `bus-34` | `vm_pu` | 1.0494 | 1.0494 | 2.123e-09 | 0.000% | 0.001 abs | PASS |
| `bus-34` | `va_degree` | 1.776507 | 1.776279 | 2.277e-04 | 0.013% | 0.05 abs | PASS |
| `bus-35` | `vm_pu` | 1.0636 | 1.0636 | 4.034e-08 | 0.000% | 0.001 abs | PASS |
| `bus-35` | `va_degree` | 4.468437 | 4.468187 | 2.506e-04 | 0.006% | 0.05 abs | PASS |
| `bus-36` | `vm_pu` | 1.0275 | 1.028025 | 5.255e-04 | 0.051% | 0.001 abs | PASS |
| `bus-36` | `va_degree` | -1.582899 | -1.591838 | 0.008939 | 0.562% | 0.05 abs | PASS |
| `bus-37` | `vm_pu` | 1.0265 | 1.0265 | 3.892e-08 | 0.000% | 0.001 abs | PASS |
| `bus-37` | `va_degree` | 3.892818 | 3.890551 | 0.002266 | 0.058% | 0.05 abs | PASS |
| `bus-38` | `vm_pu` | 1.03 | 1.03 | 7.077e-08 | 0.000% | 0.001 abs | PASS |
| `bus-38` | `va_degree` | -14.535256 | -14.5341 | 0.001157 | 0.008% | 0.05 abs | PASS |
| `bus-4` | `vm_pu` | 1.006006 | 1.006033 | 2.694e-05 | 0.003% | 0.001 abs | PASS |
| `bus-4` | `va_degree` | -11.192339 | -11.191824 | 5.147e-04 | 0.005% | 0.05 abs | PASS |
| `bus-5` | `vm_pu` | 1.008226 | 1.00825 | 2.443e-05 | 0.002% | 0.001 abs | PASS |
| `bus-5` | `va_degree` | -10.40833 | -10.40786 | 4.699e-04 | 0.005% | 0.05 abs | PASS |
| `bus-6` | `vm_pu` | 0.998397 | 0.998422 | 2.429e-05 | 0.002% | 0.001 abs | PASS |
| `bus-6` | `va_degree` | -12.755626 | -12.755004 | 6.212e-04 | 0.005% | 0.05 abs | PASS |
| `bus-7` | `vm_pu` | 0.997872 | 0.997896 | 2.409e-05 | 0.002% | 0.001 abs | PASS |
| `bus-7` | `va_degree` | -13.335844 | -13.335175 | 6.685e-04 | 0.005% | 0.05 abs | PASS |
| `bus-8` | `vm_pu` | 1.038332 | 1.038342 | 9.878e-06 | 0.001% | 0.001 abs | PASS |
| `bus-8` | `va_degree` | -14.178442 | -14.177463 | 9.786e-04 | 0.007% | 0.05 abs | PASS |
| `bus-9` | `vm_pu` | 1.017843 | 1.017866 | 2.239e-05 | 0.002% | 0.001 abs | PASS |
| `bus-9` | `va_degree` | -8.170875 | -8.170526 | 3.492e-04 | 0.004% | 0.05 abs | PASS |

### `ieee39_sc_3ph` — IEEE 39-bus IEC 60909 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E Xplore 36.7.1 IECS on RAW from case39 with typical SC data (gens xdss_pu=0.2, cos_phi=0.85, X/R=20; ext_grid 1000 MVA, rx=0.1; cfactor=0, tpunty=1); VoltEngine uses lv_tol_percent=6 (LV c_max=1.05 for Un < 1 kV) matching PSS/E
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 1.119725 | 1.114287 | 0.005438 | 0.488% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 1.225271 | 1.218506 | 0.006765 | 0.555% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 1.417723 | 1.410374 | 0.007349 | 0.521% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 1.225662 | 1.220066 | 0.005596 | 0.459% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 1.377505 | 1.370309 | 0.007196 | 0.525% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 1.363203 | 1.355881 | 0.007322 | 0.540% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 1.256401 | 1.24947 | 0.00693 | 0.555% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 1.243953 | 1.236843 | 0.00711 | 0.575% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 1.244275 | 1.237249 | 0.007026 | 0.568% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 1.243195 | 1.236311 | 0.006884 | 0.557% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 1.102749 | 1.096794 | 0.005954 | 0.543% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 1.021948 | 1.016713 | 0.005234 | 0.515% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.28237 | 1.275264 | 0.007106 | 0.557% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 1.158323 | 1.152 | 0.006323 | 0.549% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 1.113562 | 1.107558 | 0.006003 | 0.542% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 1.102718 | 1.096814 | 0.005903 | 0.538% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 1.200271 | 1.193599 | 0.006671 | 0.559% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 1.18208 | 1.175652 | 0.006428 | 0.547% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 1.138659 | 1.132582 | 0.006077 | 0.537% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 1.166221 | 1.159944 | 0.006278 | 0.541% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 0.96479 | 0.960237 | 0.004554 | 0.474% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.956326 | 0.951788 | 0.004538 | 0.477% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 1.101343 | 1.095714 | 0.005629 | 0.514% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 1.385962 | 1.378518 | 0.007444 | 0.540% | 2% rel | PASS |
| `bus-30` | `ikss_ka` | 1.754993 | 1.747353 | 0.00764 | 0.437% | 2% rel | PASS |
| `bus-31` | `ikss_ka` | 1.221031 | 1.215262 | 0.005769 | 0.475% | 2% rel | PASS |
| `bus-32` | `ikss_ka` | 1.019947 | 1.01473 | 0.005217 | 0.514% | 2% rel | PASS |
| `bus-33` | `ikss_ka` | 0.934605 | 0.930088 | 0.004518 | 0.486% | 2% rel | PASS |
| `bus-34` | `ikss_ka` | 1.028953 | 1.023703 | 0.00525 | 0.513% | 2% rel | PASS |
| `bus-35` | `ikss_ka` | 0.950813 | 0.946205 | 0.004608 | 0.487% | 2% rel | PASS |
| `bus-36` | `ikss_ka` | 1.04081 | 1.035635 | 0.005175 | 0.500% | 2% rel | PASS |
| `bus-37` | `ikss_ka` | 0.889886 | 0.885841 | 0.004045 | 0.457% | 2% rel | PASS |
| `bus-38` | `ikss_ka` | 1.128182 | 1.122777 | 0.005406 | 0.481% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.46793 | 1.460261 | 0.007669 | 0.525% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1.493076 | 1.485296 | 0.00778 | 0.524% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.424873 | 1.417653 | 0.00722 | 0.509% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.418682 | 1.411458 | 0.007224 | 0.512% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1.188056 | 1.182455 | 0.005601 | 0.474% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1.392241 | 1.384996 | 0.007245 | 0.523% | 2% rel | PASS |

### `factory_sc_3ph` — Factory substation IEC 60909 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E Xplore 36.7.1 IECS on RAW exported from examples/factory_substation.volt.json (cfactor=0, tpunty=0 keeping rated 11/0.415 kV winding ratio, loadop=2); PV (pv-1) out of service in both tools; VoltEngine uses lv_tol_percent=6 (LV c_max=1.05)
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 0, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `ikss_ka` | 26.65249 | 26.652493 | 3.456e-06 | 0.000% | 2% rel | PASS |
| `bus-11kv` | `ikss_ka` | 13.121597 | 13.1216 | 2.954e-06 | 0.000% | 2% rel | PASS |
| `bus-mcc` | `ikss_ka` | 18.454243 | 18.454244 | 1.673e-06 | 0.000% | 2% rel | PASS |

### `savnw_sc_2ph` — PSS/E savnw 23-bus IEC 60909 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltll on matching savnw case; VoltEngine RAW fixture, cos_phi=1.0; Z2=Z1.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 1}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-101` | `ikss_ka` | 146.104325 | 146.104327 | 2.193e-06 | 0.000% | 2% rel | PASS |
| `bus-102` | `ikss_ka` | 146.104325 | 146.104327 | 2.193e-06 | 0.000% | 2% rel | PASS |
| `bus-151` | `ikss_ka` | 7.924965 | 7.924965 | 2.339e-07 | 0.000% | 2% rel | PASS |
| `bus-152` | `ikss_ka` | 6.412731 | 6.412731 | 3.515e-08 | 0.000% | 2% rel | PASS |
| `bus-153` | `ikss_ka` | 12.625304 | 12.625304 | 1.270e-08 | 0.000% | 2% rel | PASS |
| `bus-154` | `ikss_ka` | 13.788872 | 13.788872 | 2.572e-07 | 0.000% | 2% rel | PASS |
| `bus-201` | `ikss_ka` | 6.906089 | 6.906089 | 1.185e-07 | 0.000% | 2% rel | PASS |
| `bus-202` | `ikss_ka` | 5.821768 | 5.821768 | 1.184e-07 | 0.000% | 2% rel | PASS |
| `bus-203` | `ikss_ka` | 10.770731 | 10.77073 | 3.055e-07 | 0.000% | 2% rel | PASS |
| `bus-204` | `ikss_ka` | 4.724977 | 4.724977 | 3.496e-08 | 0.000% | 2% rel | PASS |
| `bus-205` | `ikss_ka` | 14.49371 | 14.49371 | 8.632e-08 | 0.000% | 2% rel | PASS |
| `bus-206` | `ikss_ka` | 185.062833 | 185.062826 | 7.169e-06 | 0.000% | 2% rel | PASS |
| `bus-211` | `ikss_ka` | 132.96272 | 132.962724 | 3.799e-06 | 0.000% | 2% rel | PASS |
| `bus-3001` | `ikss_ka` | 9.349739 | 9.349738 | 8.172e-07 | 0.000% | 2% rel | PASS |
| `bus-3002` | `ikss_ka` | 3.261353 | 3.261353 | 1.189e-07 | 0.000% | 2% rel | PASS |
| `bus-3003` | `ikss_ka` | 8.617626 | 8.617625 | 5.131e-07 | 0.000% | 2% rel | PASS |
| `bus-3004` | `ikss_ka` | 4.280429 | 4.280429 | 2.707e-08 | 0.000% | 2% rel | PASS |
| `bus-3005` | `ikss_ka` | 10.411774 | 10.411773 | 5.527e-07 | 0.000% | 2% rel | PASS |
| `bus-3006` | `ikss_ka` | 9.368061 | 9.368061 | 1.359e-07 | 0.000% | 2% rel | PASS |
| `bus-3007` | `ikss_ka` | 7.250553 | 7.250553 | 2.461e-07 | 0.000% | 2% rel | PASS |
| `bus-3008` | `ikss_ka` | 9.166176 | 9.166176 | 6.139e-07 | 0.000% | 2% rel | PASS |
| `bus-3011` | `ikss_ka` | 165.764065 | 165.764055 | 1.033e-05 | 0.000% | 2% rel | PASS |
| `bus-3018` | `ikss_ka` | 48.891497 | 48.891498 | 5.584e-07 | 0.000% | 2% rel | PASS |

### `ieee14_sc_2ph` — IEEE 14-bus IEC 60909 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 1}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 3.785248 | 3.77757 | 0.007678 | 0.203% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 2.600698 | 2.593646 | 0.007052 | 0.272% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 788.806936 | 787.323194 | 1.483742 | 0.188% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 688.898139 | 687.77908 | 1.11906 | 0.163% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 849.878801 | 848.169034 | 1.709766 | 0.202% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 662.983551 | 661.928647 | 1.054904 | 0.159% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.582219 | 1.577939 | 0.00428 | 0.271% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 2.022616 | 2.016583 | 0.006033 | 0.299% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 2.106358 | 2.100245 | 0.006112 | 0.291% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1219.856993 | 1216.366795 | 3.490198 | 0.287% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 18.62397 | 18.569219 | 0.054751 | 0.295% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 20.243876 | 20.185598 | 0.058279 | 0.289% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1200.396822 | 1196.913681 | 3.483141 | 0.291% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 915.449216 | 913.427431 | 2.021785 | 0.221% | 2% rel | PASS |

### `ieee30_sc_2ph` — IEEE 30-bus IEC 60909 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 1}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 3.802199 | 3.79311 | 0.009089 | 0.240% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 2.60072 | 2.592541 | 0.008179 | 0.315% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 0.770688 | 0.768987 | 0.001701 | 0.221% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 1.205386 | 1.199949 | 0.005437 | 0.453% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 0.864597 | 0.860867 | 0.003731 | 0.433% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 0.860051 | 0.857157 | 0.002894 | 0.338% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 1.071045 | 1.066358 | 0.004686 | 0.439% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 0.991511 | 0.987966 | 0.003544 | 0.359% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 1.105167 | 1.100872 | 0.004294 | 0.390% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 0.863337 | 0.860467 | 0.00287 | 0.334% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 0.870232 | 0.867411 | 0.002822 | 0.325% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 0.907899 | 0.904879 | 0.00302 | 0.334% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 2.044201 | 2.037837 | 0.006364 | 0.312% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 1.150036 | 1.144896 | 0.00514 | 0.449% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 1.146754 | 1.141487 | 0.005267 | 0.461% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 0.889862 | 0.88572 | 0.004141 | 0.468% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 0.985153 | 0.980915 | 0.004238 | 0.432% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 0.78096 | 0.778176 | 0.002784 | 0.358% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 0.422346 | 0.421541 | 8.052e-04 | 0.191% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 0.83164 | 0.828236 | 0.003404 | 0.411% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 1.641817 | 1.636026 | 0.005791 | 0.354% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.497134 | 0.495913 | 0.001221 | 0.246% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 0.46224 | 0.461185 | 0.001055 | 0.229% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 2.107929 | 2.100103 | 0.007826 | 0.373% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.530536 | 1.526925 | 0.003611 | 0.236% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 2.022168 | 2.014303 | 0.007865 | 0.390% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.638684 | 1.633934 | 0.004751 | 0.291% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.719679 | 1.713879 | 0.0058 | 0.338% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1.274307 | 1.269633 | 0.004674 | 0.368% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1.276649 | 1.270965 | 0.005684 | 0.447% | 2% rel | PASS |

### `ieee39_sc_2ph` — IEEE 39-bus IEC 60909 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltll; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 1}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 0.969711 | 0.965001 | 0.00471 | 0.488% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 1.061116 | 1.055257 | 0.005859 | 0.555% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 1.227784 | 1.22142 | 0.006364 | 0.521% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 1.061455 | 1.056608 | 0.004847 | 0.459% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 1.192954 | 1.186722 | 0.006232 | 0.525% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 1.180568 | 1.174227 | 0.006341 | 0.540% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 1.088075 | 1.082073 | 0.006002 | 0.555% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 1.077295 | 1.071137 | 0.006158 | 0.575% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 1.077574 | 1.071489 | 0.006085 | 0.568% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 1.076638 | 1.070676 | 0.005962 | 0.557% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 0.955008 | 0.949852 | 0.005157 | 0.543% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 0.885033 | 0.880499 | 0.004533 | 0.515% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.110565 | 1.104411 | 0.006154 | 0.557% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 1.003137 | 0.997661 | 0.005476 | 0.549% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 0.964373 | 0.959173 | 0.005199 | 0.542% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 0.954982 | 0.949869 | 0.005113 | 0.538% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 1.039465 | 1.033687 | 0.005778 | 0.559% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 1.023711 | 1.018144 | 0.005567 | 0.547% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 0.986108 | 0.980845 | 0.005263 | 0.537% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 1.009977 | 1.004541 | 0.005437 | 0.541% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 0.835533 | 0.83159 | 0.003944 | 0.474% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.828203 | 0.824272 | 0.00393 | 0.477% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 0.953791 | 0.948916 | 0.004875 | 0.514% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 1.200278 | 1.193832 | 0.006447 | 0.540% | 2% rel | PASS |
| `bus-30` | `ikss_ka` | 1.519868 | 1.513251 | 0.006617 | 0.437% | 2% rel | PASS |
| `bus-31` | `ikss_ka` | 1.057444 | 1.052448 | 0.004996 | 0.475% | 2% rel | PASS |
| `bus-32` | `ikss_ka` | 0.8833 | 0.878781 | 0.004518 | 0.514% | 2% rel | PASS |
| `bus-33` | `ikss_ka` | 0.809392 | 0.805479 | 0.003913 | 0.486% | 2% rel | PASS |
| `bus-34` | `ikss_ka` | 0.891099 | 0.886553 | 0.004547 | 0.513% | 2% rel | PASS |
| `bus-35` | `ikss_ka` | 0.823428 | 0.819438 | 0.00399 | 0.487% | 2% rel | PASS |
| `bus-36` | `ikss_ka` | 0.901368 | 0.896886 | 0.004482 | 0.500% | 2% rel | PASS |
| `bus-37` | `ikss_ka` | 0.770664 | 0.767161 | 0.003503 | 0.457% | 2% rel | PASS |
| `bus-38` | `ikss_ka` | 0.977034 | 0.972353 | 0.004682 | 0.481% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.271265 | 1.264623 | 0.006642 | 0.525% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1.293042 | 1.286304 | 0.006738 | 0.524% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.233976 | 1.227723 | 0.006253 | 0.509% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.228615 | 1.222358 | 0.006257 | 0.512% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1.028887 | 1.024036 | 0.004851 | 0.474% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1.205716 | 1.199442 | 0.006275 | 0.523% | 2% rel | PASS |

### `factory_sc_2ph` — Factory substation IEC 60909 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltll; factory example, PV out of service in both tools, transformer tpunty=0.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, iecs_options={'flt3ph': 1, 'fltlg': 0, 'cfactor': 0, 'genxop': 0, 'tpunty': 0, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 1}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `ikss_ka` | 23.081733 | 23.081736 | 3.288e-06 | 0.000% | 2% rel | PASS |
| `bus-11kv` | `ikss_ka` | 11.363636 | 11.363636 | 8.844e-08 | 0.000% | 2% rel | PASS |
| `bus-mcc` | `ikss_ka` | 15.981843 | 15.981844 | 7.323e-07 | 0.000% | 2% rel | PASS |

### `factory_sc_1ph` — Factory substation IEC 60909 1ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltlg with factory data, PV out of service in both tools; transformer tpunty=0.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, iecs_options={'flt3ph': 1, 'fltlg': 1, 'cfactor': 0, 'genxop': 0, 'tpunty': 0, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `ikss_ka` | 27.408546 | 27.408552 | 5.586e-06 | 0.000% | 2% rel | PASS |
| `bus-11kv` | `ikss_ka` | 13.121597 | 13.121597 | 2.631e-07 | 0.000% | 2% rel | PASS |
| `bus-mcc` | `ikss_ka` | 13.952008 | 13.952009 | 1.184e-06 | 0.000% | 2% rel | PASS |

### `ieee14_sc_1ph` — IEEE 14-bus IEC 60909 1ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 1, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 4.807699 | 4.80054 | 0.00716 | 0.149% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 3.203864 | 3.197663 | 0.006201 | 0.194% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-11` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-12` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-13` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-2` | `ikss_ka` | 1.682277 | 1.67947 | 0.002807 | 0.167% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 3.438967 | 3.4289 | 0.010067 | 0.294% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 3.524217 | 3.514343 | 0.009875 | 0.281% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-6` | `ikss_ka` | 31.693052 | 31.60154 | 0.091513 | 0.290% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.123e-04 | 0 | 1.123e-04 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-8` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-9` | `ikss_ka` | 0.006183 | 0 | 0.006183 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |

### `ieee30_sc_1ph` — IEEE 30-bus IEC 60909 1ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 1, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 4.325142 | 4.318341 | 0.006801 | 0.157% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 2.396275 | 2.392244 | 0.004031 | 0.169% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 0.569807 | 0.569267 | 5.395e-04 | 0.095% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 0.91918 | 0.917343 | 0.001837 | 0.200% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 0.636368 | 0.635194 | 0.001175 | 0.185% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 0.63544 | 0.634525 | 9.152e-04 | 0.144% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 0.804694 | 0.803157 | 0.001537 | 0.191% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 0.742842 | 0.741687 | 0.001154 | 0.156% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 0.836583 | 0.835155 | 0.001428 | 0.171% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 0.638615 | 0.637704 | 9.108e-04 | 0.143% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 0.644631 | 0.643733 | 8.979e-04 | 0.139% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 0.674937 | 0.673969 | 9.680e-04 | 0.144% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.743823 | 1.741132 | 0.002691 | 0.155% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 0.870972 | 0.869259 | 0.001713 | 0.197% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 0.867323 | 0.865572 | 0.001751 | 0.202% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 0.653691 | 0.652391 | 0.0013 | 0.199% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 0.732718 | 0.731356 | 0.001361 | 0.186% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 0.571296 | 0.570431 | 8.645e-04 | 0.152% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 0.300758 | 0.300522 | 2.362e-04 | 0.079% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 0.610004 | 0.608939 | 0.001065 | 0.175% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 1.319287 | 1.31711 | 0.002176 | 0.165% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.355814 | 0.355451 | 3.626e-04 | 0.102% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 0.330021 | 0.32971 | 3.117e-04 | 0.095% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 1.798921 | 1.795604 | 0.003316 | 0.185% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.226663 | 1.225318 | 0.001345 | 0.110% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1.699465 | 1.696232 | 0.003234 | 0.191% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.323402 | 1.321603 | 0.0018 | 0.136% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.397835 | 1.395605 | 0.002229 | 0.160% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 0.984917 | 0.983295 | 0.001622 | 0.165% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 0.981117 | 0.979167 | 0.001951 | 0.199% | 2% rel | PASS |

### `ieee39_sc_1ph` — IEEE 39-bus IEC 60909 1ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** PSS/E IECS fltlg; typical SC data: gen xdss=.2, cos_phi=.85, X/R=20; ext 1000 MVA rx=.1; line r0=3r1, x0=3x1, c0=c1; transformer vk0=vk, vkr0=vkr, YNd11; ext x0/x1=1, r0/x0=.1. VoltEngine lv_tol_percent=6 (LV c_max=1.05) matching PSS/E.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, iecs_options={'flt3ph': 1, 'fltlg': 1, 'cfactor': 0, 'genxop': 0, 'tpunty': 1, 'lnchrg': 1, 'shntop': 1, 'loadop': 2, 'brktim': 0.1, 'fltll': 0}, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `ikss_ka` | 1.263573 | 1.25895 | 0.004623 | 0.367% | 2% rel | PASS |
| `bus-1` | `ikss_ka` | 1.769836 | 1.760424 | 0.009412 | 0.535% | 2% rel | PASS |
| `bus-10` | `ikss_ka` | 1.991383 | 1.981714 | 0.009669 | 0.488% | 2% rel | PASS |
| `bus-11` | `ikss_ka` | 1.723164 | 1.715788 | 0.007376 | 0.430% | 2% rel | PASS |
| `bus-12` | `ikss_ka` | 1.915598 | 1.906318 | 0.00928 | 0.487% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 1.854937 | 1.845894 | 0.009043 | 0.490% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 1.679153 | 1.670895 | 0.008258 | 0.494% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 1.740345 | 1.731063 | 0.009281 | 0.536% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 1.694318 | 1.685628 | 0.008689 | 0.516% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 1.65901 | 1.650832 | 0.008178 | 0.495% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 1.623322 | 1.614719 | 0.008603 | 0.533% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 1.463232 | 1.456077 | 0.007155 | 0.491% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.749578 | 1.740755 | 0.008823 | 0.507% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 1.580751 | 1.572896 | 0.007854 | 0.499% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 1.611954 | 1.603567 | 0.008388 | 0.523% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 1.502605 | 1.495294 | 0.007311 | 0.489% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 1.622758 | 1.614624 | 0.008134 | 0.504% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 1.697602 | 1.688761 | 0.008841 | 0.524% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 1.512647 | 1.505493 | 0.007154 | 0.475% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 1.514687 | 1.507622 | 0.007065 | 0.469% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 1.285613 | 1.280219 | 0.005393 | 0.421% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 1.385421 | 1.379071 | 0.006351 | 0.461% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-3` | `ikss_ka` | 1.884856 | 1.875673 | 0.009182 | 0.490% | 2% rel | PASS |
| `bus-30` | `ikss_ka` | 1.726954 | 1.722015 | 0.00494 | 0.287% | 2% rel | PASS |
| `bus-31` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-32` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-33` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-34` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-35` | `ikss_ka` | 1.099218 | 1.095109 | 0.004109 | 0.375% | 2% rel | PASS |
| `bus-36` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-37` | `ikss_ka` | 3.905e-06 | 0 | 3.905e-06 | - | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-38` | `ikss_ka` | 1.209284 | 1.205137 | 0.004147 | 0.344% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 2.054433 | 2.044415 | 0.010018 | 0.490% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 2.125807 | 2.115291 | 0.010516 | 0.497% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.912159 | 1.903487 | 0.008673 | 0.456% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.895436 | 1.886834 | 0.008601 | 0.456% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 1.309193 | 1.304653 | 0.00454 | 0.348% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 1.992839 | 1.982941 | 0.009898 | 0.499% | 2% rel | PASS |

### `factory_sc_hand` — Factory IEC 60909 analytical hand checks (PASS)

- **Study:** `hand_check`
- **Reference:** IEC 60909-0 hand calculations (250/150 MVA @ 11 kV; Z2=Z1; Z0=Z1)

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `hand-11kv (3ph max)` | `ikss_ka` | 13.121597 | 13.121597 | 1.776e-15 | 0.000% | 0.001 abs | PASS |
| `factory bus-11kv (3ph min)` | `ikss_ka` | 7.872958 | 7.872958 | 1.776e-15 | 0.000% | 0.01 abs | PASS |
| `factory bus-11kv (2ph max)` | `ikss_ka` | 11.373438 | 11.372125 | 0.001313 | 0.012% | 0.01 abs | PASS |
| `factory bus-04kv (2ph max)` | `ikss_ka` | 23.428705 | 23.393898 | 0.034808 | 0.149% | 0.5% rel | PASS |
| `factory bus-mcc (2ph max)` | `ikss_ka` | 16.44683 | 16.422395 | 0.024435 | 0.149% | 0.5% rel | PASS |
| `factory bus-11kv (1ph max)` | `ikss_ka` | 13.131399 | 13.131399 | 0 | 0.000% | 0.01 abs | PASS |

### `ieee1584_2018_annex_d2` — IEEE 1584-2018 Annex D.2 arc flash (PASS)

- **Study:** `arc_flash`
- **Reference:** IEEE Std 1584-2018 Annex D.2 worked example (480 V, 45 kA, VCB)

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `Annex D.2` | `intermediate_arcing_current_600v_ka` | 32.442732 | 32.449 | 0.006268 | 0.019% | 0.2% rel | PASS |
| `Annex D.2` | `arcing_current_ka` | 28.787 | 28.793 | 0.006 | 0.021% | 0.2% rel | PASS |
| `Annex D.2` | `reduced_arcing_current_ka` | 25.239 | 25.244 | 0.005 | 0.020% | 0.2% rel | PASS |
| `Annex D.2` | `enclosure_correction_factor` | 1.0847 | 1.085 | 3.000e-04 | 0.028% | 0.2% rel | PASS |
| `Annex D.2` | `incident_energy_average_cal_cm2` | 2.767 | 2.768881 | 0.001881 | 0.068% | 1% rel | PASS |
| `Annex D.2` | `incident_energy_reduced_cal_cm2` | 12.695 | 12.704589 | 0.009589 | 0.075% | 1% rel | PASS |
| `Annex D.2` | `arc_flash_boundary_average_mm` | 1028.2 | 1029 | 0.8 | 0.078% | 1% rel | PASS |
| `Annex D.2` | `arc_flash_boundary_reduced_mm` | 2667.6 | 2669 | 1.4 | 0.052% | 1% rel | PASS |

### `ieee_roundtrip_consistency` — IEEE 9/14/30/33bw/39 pandapower round-trip (PASS)

- **Study:** `consistency`
- **Reference:** pandapower 3.5.6 native networks (ieee9, ieee14, ieee30, ieee33bw, ieee39)

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `ieee9` | `max_dvm_pu` | 0 | 0 | 0 | 0.000% | 1e-05 abs | PASS |
| `ieee9` | `max_dva_degree` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee9` | `max_line_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee14` | `max_dvm_pu` | 0 | 0 | 0 | 0.000% | 1e-05 abs | PASS |
| `ieee14` | `max_dva_degree` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee14` | `max_line_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee14` | `max_trafo_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee30` | `max_dvm_pu` | 0 | 0 | 0 | 0.000% | 1e-05 abs | PASS |
| `ieee30` | `max_dva_degree` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee30` | `max_line_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee33bw` | `max_dvm_pu` | 0 | 0 | 0 | 0.000% | 1e-05 abs | PASS |
| `ieee33bw` | `max_dva_degree` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee33bw` | `max_line_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee39` | `max_dvm_pu` | 0 | 0 | 0 | 0.000% | 1e-05 abs | PASS |
| `ieee39` | `max_dva_degree` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee39` | `max_line_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
| `ieee39` | `max_trafo_dloading_pct` | 0 | 0 | 0 | 0.000% | 0.0001 abs | PASS |
