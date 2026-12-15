# VoltEngine Validation Report

- **VoltEngine:** `0.2.0` (git `0028482`)
- **pandapower:** `3.5.6`
- **Generated (UTC):** `2026-12-15T21:00:06+00:00`
- **Summary:** 43 PASS, 0 FAIL, 0 NO REFERENCE (43 total)

## Summary

| case | study | reference source | n compared | worst delta | tolerance | status |
|---|---|---|---:|---|---|---|
| `savnw_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on savnw.sav (23 buses, slack bus-3011) | 46 | |dV| 2.70e-06 pu, |dA| 4.80e-05 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `ieee14_psse_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on RAW v36 exported by VoltEngine from pandapower ieee14 (tools/psse_oracle/psse_run.py --raw-in --flows); second PSS/E LF network after savnw | 28 | |dV| 2.02e-06 pu, |dA| 3.42e-03 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
| `savnw_sc_3ph` | `short_circuit_iec` | PSS/E Xplore 36.7.1 IECS on savnw.sav (cfactor=0, genxop=0, tpunty=1, lnchrg=1, shntop=1, loadop=2); VoltEngine uses cos_phi=1.0 for all generators (matching PSS/E without .iec machine data) | 23 | |rel| 0.000% (bus-211) | |rel dIk''|<=2.0% | **PASS** |
| `trafo3w_lf` | `load_flow` | PSS/E Xplore 36.7.1 FNSL on RAW exported by VoltEngine (CZ=2 pair impedances, CW=2 winding kV, ANG3=-150); started from the exported shift-consistent angles because a flat start does not converge across the 150 deg winding | 8 | |dV| 5.83e-06 pu, |dA| 3.09e-04 deg | |dV|<=0.001 pu, |dA|<=0.05 deg | **PASS** |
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
| `savnw_ansi_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on savnw.sav; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 92 | max I |rel| 0.040% (bus-205); d(X/R) 0.0044 (bus-202); dMF 0.0009 (bus-202) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee14_ansi_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on case14 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 56 | max I |rel| 0.022% (bus-2); d(X/R) 0.0045 (bus-12); dMF 0.0000 (bus-0) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee30_ansi_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on case30 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 120 | max I |rel| 0.105% (bus-25); d(X/R) 0.0047 (bus-6); dMF 0.0001 (bus-10) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee39_ansi_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on case39 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 156 | max I |rel| 0.070% (bus-38); d(X/R) 0.0050 (bus-35); dMF 0.0007 (bus-0) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `factory_ansi_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 12 | max I |rel| 0.032% (bus-04kv); d(X/R) 0.0039 (bus-mcc); dMF 0.0008 (bus-04kv) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ansi_mf_sweep` | `ansi_mf_sweep` | PSS/E Xplore 36.7.1 ANSI (ansi_3) 532-point sweep over X/R 2..120, CPT 1.5..8 cyc @ 60 Hz, remote_dc_only/local_ac_dc, total/symmetrical basis, plus 600 random off-grid points (3ph and SLG factors) that the interpolation grid was not built from | 1732 | max |dMF| 0.000876 (local_ac_dc/total/cpt=1.7/xr=118.54) | |dMF| <= 0.003 | **PASS** |
| `ieee80_annex_b1` | `hand_check` | IEEE Std 80-2000/2013 Annex B Example 1 published results (Cs, touch/step limits, Rg, GPR, n, Km, Kii, Kh, Ki, Em, Ks); Es against the example's own factors (published 548.9 V does not reconcile: 400*0.406*2.272*1908/1155 = 609.6 V) | 13 | max rel 0.386% | published rounding: rel <= 0.5% (V, ohm), abs on factors | **PASS** |
| `ansi_motor_hand` | `hand_check` | IEEE C37.010 hand calculation: 13.8 kV, 60 Hz, 500 MVA X/R=15 utility + 1500 hp (>1000: 1.0/1.5) + 300 hp (50-1000: 1.2/3.0) + 30 hp (<50: 1.67/neglected) motors | 7 | max rel 0.000000% | rel <= 1e-6 / MF abs <= 1e-9 | **PASS** |
| `factory_ansi_1ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on factory RAW+SEQ (50 Hz, PV out of service); VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 12 | max I |rel| 0.003% (bus-11kv); d(X/R) 0.0048 (bus-04kv); dMF 0.0000 (bus-04kv) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee14_ansi_1ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case14 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 48 | max I |rel| 0.154% (bus-4); d(X/R) 0.0049 (bus-1); dMF 0.0014 (bus-4); 8 zero-seq island bus(es) max |d| 1.0 A | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee30_ansi_1ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case30 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 120 | max I |rel| 0.112% (bus-29); d(X/R) 0.0050 (bus-29); dMF 0.0006 (bus-8) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ieee39_ansi_1ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case39 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False. | 149 | max I |rel| 0.072% (bus-20); d(X/R) 0.0049 (bus-14); dMF 0.0008 (bus-19); 7 zero-seq island bus(es) max |d| 0.0 A | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `tr60909_4_sc_3ph` | `short_circuit_iec` | IEC TR 60909-4 (2000 ed. clause 6 / 2021 ed. clause 9) Table 1 published Ik'' at busbars 1-8 (380/110/30/10 kV network with power-station units, three-winding transformers and asynchronous motors) | 8 | |rel| 0.000% (bus-4) | |rel dIk''|<=0.5% | **PASS** |
| `tr60909_4_sc_1ph` | `short_circuit_iec` | IEC TR 60909-4 Table 3 published Ik'' (line-to-earth) at busbars 2-5; earthing points: T4 MV star, T1 HV star via 22 ohm reactor R1, Q2 feeder | 4 | |rel| 0.000% (bus-3) | |rel dIk''|<=0.5% | **PASS** |
| `tr60909_4_sc_2ph` | `short_circuit_iec` | TR 60909-4 publishes no 2ph results; reference values computed with DIgSILENT PowerFactory IEC 60909 (as recorded in pandapower's test_iec60909_4) on the identical network | 8 | |rel| 0.001% (bus-8) | |rel dIk''|<=0.5% | **PASS** |
| `ansi_3w_3ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ exported from the same grid; 3W star-point model check at all three windings (115/13.8/4.16 kV) | 12 | max I |rel| 0.029% (bus-mv); d(X/R) 0.0045 (bus-mv); dMF 0.0004 (bus-mv) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `ansi_motors_momentary` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ with CIMIND induction machine (1500 hp, LRC 6) and synchronous motor (X''d 0.2). PSS/E interrupting symm uses the 1.0xX'' (first-cycle) motor network, so this case compares VoltEngine momentary symm/XR and the multiplying factor; VoltEngine's interrupting network applies the C37.010 bracket multipliers (1.5x here), a documented convention difference of 1.7-2.8% on this grid. | 9 | max I |rel| 0.004% (bus-synmt); d(X/R) 0.0037 (bus-indmt); dMF 0.0044 (bus-synmt) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 [momentary comparison] | **PASS** |
| `ansi_30cycle_delayed` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3, OPTIONS(1)=transient) at CPT 30 cycles on RAW+SEQ exported from the same grid with generator X'd written into SEQ ZXPPDV (PSS/E builds its symmetrical network from ZXPPDV regardless of OPTIONS(1)). PSS/E has no separate 30-cycle network; X'd in place of X''d is its equivalent of VoltEngine's delayed network (generators at X'd, motors omitted). | 6 | max I |rel| 0.003% (bus-mv); d(X/R) 0.0046 (bus-lv) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 [delayed comparison] | **PASS** |
| `factory_ansi_2ph` | `short_circuit_ansi` | PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); ansi_3 has no line-to-line output columns (its report is fixed 3ph / LG / LLG), so the reference scales PSS/E's 3ph symm/asym/MVA by sqrt(3)/2 with X/R and factor unchanged — exact for Z2=Z1. VoltEngine aligned as in factory_ansi_3ph (decrement_mode=local, basis=total, contact_parting_s=0.05, E=1.0 pu, impedance_method=e_over_z, include_motors=False) with fault=2ph (Z2=Z1, 3ph MF curves). | 12 | max I |rel| 0.032% (bus-04kv); d(X/R) 0.0039 (bus-mcc); dMF 0.0008 (bus-04kv) | symm/asym<=0.5%, xr<=max(0.02,0.5%), mf<=0.003 | **PASS** |
| `rbts_bus2_reliability` | `reliability` | Allan, Billinton, Sjarief, Goel & So, 'A reliability test system for educational purposes — basic distribution system data and results', IEEE Trans. Power Systems 6(2), 1991 (RBTS Bus 2, configuration C3: lateral fuses, main disconnectors, alternate supply, load-point transformers repaired). System SAIFI 0.248, SAIDI 3.61 h, ENS 38.4 MWh/yr and per-feeder indices as published; load-point failure rates from Allan's FMEA component sums (LP1 0.240/yr, LP8/LP9 0.140/yr published; LP1 U = 3.58 h/yr published) | 36 | max rel dev 2.99% (system ens_mwh) | saifi<=3%, saidi<=4%, ens<=6%, lambda<=3%, lp1 U<=5% | **PASS** |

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

### `ieee14_psse_lf` — IEEE 14-bus AC load flow vs PSS/E (RAW round-trip) (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on RAW v36 exported by VoltEngine from pandapower ieee14 (tools/psse_oracle/psse_run.py --raw-in --flows); second PSS/E LF network after savnw
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, date=2026-12-15

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `vm_pu` | 1.06 | 1.06 | 6.782e-08 | 0.000% | 0.001 abs | PASS |
| `bus-0` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `bus-1` | `vm_pu` | 1.045 | 1.045 | 2.261e-08 | 0.000% | 0.001 abs | PASS |
| `bus-1` | `va_degree` | -4.982589 | -4.980846 | 0.001743 | 0.035% | 0.05 abs | PASS |
| `bus-10` | `vm_pu` | 1.056907 | 1.056907 | 8.000e-07 | 0.000% | 0.001 abs | PASS |
| `bus-10` | `va_degree` | -14.790622 | -14.788044 | 0.002578 | 0.017% | 0.05 abs | PASS |
| `bus-11` | `vm_pu` | 1.055189 | 1.055189 | 1.786e-07 | 0.000% | 0.001 abs | PASS |
| `bus-11` | `va_degree` | -15.075585 | -15.073078 | 0.002506 | 0.017% | 0.05 abs | PASS |
| `bus-12` | `vm_pu` | 1.050382 | 1.050382 | 3.292e-07 | 0.000% | 0.001 abs | PASS |
| `bus-12` | `va_degree` | -15.156276 | -15.153757 | 0.00252 | 0.017% | 0.05 abs | PASS |
| `bus-13` | `vm_pu` | 1.03553 | 1.035531 | 1.084e-06 | 0.000% | 0.001 abs | PASS |
| `bus-13` | `va_degree` | -16.033645 | -16.031012 | 0.002632 | 0.016% | 0.05 abs | PASS |
| `bus-2` | `vm_pu` | 1.01 | 1.01 | 4.521e-08 | 0.000% | 0.001 abs | PASS |
| `bus-2` | `va_degree` | -12.7251 | -12.721684 | 0.003416 | 0.027% | 0.05 abs | PASS |
| `bus-3` | `vm_pu` | 1.017671 | 1.017673 | 1.989e-06 | 0.000% | 0.001 abs | PASS |
| `bus-3` | `va_degree` | -10.312901 | -10.31022 | 0.002681 | 0.026% | 0.05 abs | PASS |
| `bus-4` | `vm_pu` | 1.019514 | 1.019516 | 2.018e-06 | 0.000% | 0.001 abs | PASS |
| `bus-4` | `va_degree` | -8.773854 | -8.771646 | 0.002208 | 0.025% | 0.05 abs | PASS |
| `bus-5` | `vm_pu` | 1.07 | 1.07 | 6.591e-08 | 0.000% | 0.001 abs | PASS |
| `bus-5` | `va_degree` | -14.220946 | -14.218459 | 0.002487 | 0.017% | 0.05 abs | PASS |
| `bus-6` | `vm_pu` | 1.06152 | 1.061521 | 1.180e-06 | 0.000% | 0.001 abs | PASS |
| `bus-6` | `va_degree` | -13.359627 | -13.356934 | 0.002694 | 0.020% | 0.05 abs | PASS |
| `bus-7` | `vm_pu` | 1.09 | 1.09 | 6.358e-09 | 0.000% | 0.001 abs | PASS |
| `bus-7` | `va_degree` | -13.359627 | -13.356934 | 0.002693 | 0.020% | 0.05 abs | PASS |
| `bus-8` | `vm_pu` | 1.055932 | 1.055933 | 1.506e-06 | 0.000% | 0.001 abs | PASS |
| `bus-8` | `va_degree` | -14.938521 | -14.935841 | 0.00268 | 0.018% | 0.05 abs | PASS |
| `bus-9` | `vm_pu` | 1.050985 | 1.050986 | 1.273e-06 | 0.000% | 0.001 abs | PASS |
| `bus-9` | `va_degree` | -15.097288 | -15.094634 | 0.002654 | 0.018% | 0.05 abs | PASS |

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

### `trafo3w_lf` — Three-winding transformer (150 deg LV winding) AC load flow (PASS)

- **Study:** `load_flow`
- **Reference:** PSS/E Xplore 36.7.1 FNSL on RAW exported by VoltEngine (CZ=2 pair impedances, CW=2 winding kV, ANG3=-150); started from the exported shift-consistent angles because a flat start does not converge across the 150 deg winding
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `HV` | `vm_pu` | 1.02 | 1.02 | 4.624e-09 | 0.000% | 0.001 abs | PASS |
| `HV` | `va_degree` | 0 | 0 | 0 | 0.000% | 0.05 abs | PASS |
| `LV` | `vm_pu` | 0.927495 | 0.927499 | 3.898e-06 | 0.000% | 0.001 abs | PASS |
| `LV` | `va_degree` | -159.47966 | -159.479439 | 2.202e-04 | 0.000% | 0.05 abs | PASS |
| `MV` | `vm_pu` | 0.944197 | 0.944201 | 3.500e-06 | 0.000% | 0.001 abs | PASS |
| `MV` | `va_degree` | -7.207685 | -7.207606 | 7.918e-05 | 0.001% | 0.05 abs | PASS |
| `MV2` | `vm_pu` | 0.872432 | 0.872437 | 5.830e-06 | 0.001% | 0.001 abs | PASS |
| `MV2` | `va_degree` | -12.035624 | -12.035315 | 3.093e-04 | 0.003% | 0.05 abs | PASS |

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
| `bus-12` | `ikss_ka` | 0.636368 | 0.635194 | 0.001174 | 0.185% | 2% rel | PASS |
| `bus-13` | `ikss_ka` | 0.63544 | 0.634525 | 9.151e-04 | 0.144% | 2% rel | PASS |
| `bus-14` | `ikss_ka` | 0.804694 | 0.803157 | 0.001537 | 0.191% | 2% rel | PASS |
| `bus-15` | `ikss_ka` | 0.742842 | 0.741687 | 0.001154 | 0.156% | 2% rel | PASS |
| `bus-16` | `ikss_ka` | 0.836583 | 0.835155 | 0.001428 | 0.171% | 2% rel | PASS |
| `bus-17` | `ikss_ka` | 0.638615 | 0.637704 | 9.108e-04 | 0.143% | 2% rel | PASS |
| `bus-18` | `ikss_ka` | 0.644631 | 0.643733 | 8.978e-04 | 0.139% | 2% rel | PASS |
| `bus-19` | `ikss_ka` | 0.674937 | 0.673969 | 9.679e-04 | 0.144% | 2% rel | PASS |
| `bus-2` | `ikss_ka` | 1.743823 | 1.741132 | 0.002691 | 0.155% | 2% rel | PASS |
| `bus-20` | `ikss_ka` | 0.870972 | 0.869259 | 0.001713 | 0.197% | 2% rel | PASS |
| `bus-21` | `ikss_ka` | 0.867323 | 0.865572 | 0.001751 | 0.202% | 2% rel | PASS |
| `bus-22` | `ikss_ka` | 0.653691 | 0.652391 | 0.0013 | 0.199% | 2% rel | PASS |
| `bus-23` | `ikss_ka` | 0.732718 | 0.731356 | 0.001361 | 0.186% | 2% rel | PASS |
| `bus-24` | `ikss_ka` | 0.571296 | 0.570431 | 8.644e-04 | 0.152% | 2% rel | PASS |
| `bus-25` | `ikss_ka` | 0.300758 | 0.300522 | 2.362e-04 | 0.079% | 2% rel | PASS |
| `bus-26` | `ikss_ka` | 0.610004 | 0.608939 | 0.001065 | 0.175% | 2% rel | PASS |
| `bus-27` | `ikss_ka` | 1.319287 | 1.317111 | 0.002176 | 0.165% | 2% rel | PASS |
| `bus-28` | `ikss_ka` | 0.355814 | 0.355451 | 3.626e-04 | 0.102% | 2% rel | PASS |
| `bus-29` | `ikss_ka` | 0.330021 | 0.32971 | 3.116e-04 | 0.095% | 2% rel | PASS |
| `bus-3` | `ikss_ka` | 1.798921 | 1.795604 | 0.003316 | 0.185% | 2% rel | PASS |
| `bus-4` | `ikss_ka` | 1.226663 | 1.225318 | 0.001345 | 0.110% | 2% rel | PASS |
| `bus-5` | `ikss_ka` | 1.699465 | 1.696232 | 0.003234 | 0.191% | 2% rel | PASS |
| `bus-6` | `ikss_ka` | 1.323402 | 1.321603 | 0.001799 | 0.136% | 2% rel | PASS |
| `bus-7` | `ikss_ka` | 1.397835 | 1.395605 | 0.002229 | 0.160% | 2% rel | PASS |
| `bus-8` | `ikss_ka` | 0.984917 | 0.983295 | 0.001622 | 0.165% | 2% rel | PASS |
| `bus-9` | `ikss_ka` | 0.981117 | 0.979167 | 0.00195 | 0.199% | 2% rel | PASS |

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

### `savnw_ansi_3ph` — PSS/E savnw 23-bus ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on savnw.sav; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=sav, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** 30-cycle network: generators without xdp_pu use x''d (understates the decay): ['gen-bus-101-1', 'gen-bus-102-1', 'gen-bus-206-1', 'gen-bus-211-1', 'gen-bus-3018-1']; IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-101` | `symm_ka` | 164.479266 | 164.479 | 2.657e-04 | 0.000% | 0.5% rel | PASS |
| `bus-101` | `xr` | 30.663048 | 30.66 | 0.003048 | 0.010% | 0.5% rel | PASS |
| `bus-101` | `mf` | 1.133315 | 1.133 | 3.152e-04 | 0.028% | 0.003 abs | PASS |
| `bus-101` | `asym_ka` | 186.406859 | 186.407 | 1.412e-04 | 0.000% | 0.5% rel | PASS |
| `bus-102` | `symm_ka` | 164.479266 | 164.479 | 2.657e-04 | 0.000% | 0.5% rel | PASS |
| `bus-102` | `xr` | 30.663048 | 30.66 | 0.003048 | 0.010% | 0.5% rel | PASS |
| `bus-102` | `mf` | 1.133315 | 1.133 | 3.152e-04 | 0.028% | 0.003 abs | PASS |
| `bus-102` | `asym_ka` | 186.406859 | 186.407 | 1.412e-04 | 0.000% | 0.5% rel | PASS |
| `bus-151` | `symm_ka` | 8.842001 | 8.842 | 7.198e-07 | 0.000% | 0.5% rel | PASS |
| `bus-151` | `xr` | 27.57091 | 27.57 | 9.102e-04 | 0.003% | 0.5% rel | PASS |
| `bus-151` | `mf` | 1.112567 | 1.112 | 5.673e-04 | 0.051% | 0.003 abs | PASS |
| `bus-151` | `asym_ka` | 9.837321 | 9.836 | 0.001321 | 0.013% | 0.5% rel | PASS |
| `bus-152` | `symm_ka` | 7.006201 | 7.006 | 2.007e-04 | 0.003% | 0.5% rel | PASS |
| `bus-152` | `xr` | 20.20759 | 20.21 | 0.00241 | 0.012% | 0.5% rel | PASS |
| `bus-152` | `mf` | 1.059453 | 1.059 | 4.531e-04 | 0.043% | 0.003 abs | PASS |
| `bus-152` | `asym_ka` | 7.422741 | 7.422 | 7.412e-04 | 0.010% | 0.5% rel | PASS |
| `bus-153` | `symm_ka` | 13.981339 | 13.981 | 3.390e-04 | 0.002% | 0.5% rel | PASS |
| `bus-153` | `xr` | 20.719478 | 20.72 | 5.219e-04 | 0.003% | 0.5% rel | PASS |
| `bus-153` | `mf` | 1.063036 | 1.063 | 3.635e-05 | 0.003% | 0.003 abs | PASS |
| `bus-153` | `asym_ka` | 14.862672 | 14.862 | 6.716e-04 | 0.005% | 0.5% rel | PASS |
| `bus-154` | `symm_ka` | 15.239124 | 15.239 | 1.244e-04 | 0.001% | 0.5% rel | PASS |
| `bus-154` | `xr` | 20.138507 | 20.14 | 0.001493 | 0.007% | 0.5% rel | PASS |
| `bus-154` | `mf` | 1.05897 | 1.059 | 3.045e-05 | 0.003% | 0.003 abs | PASS |
| `bus-154` | `asym_ka` | 16.137769 | 16.135 | 0.002769 | 0.017% | 0.5% rel | PASS |
| `bus-201` | `symm_ka` | 7.629672 | 7.63 | 3.282e-04 | 0.004% | 0.5% rel | PASS |
| `bus-201` | `xr` | 22.383983 | 22.38 | 0.003983 | 0.018% | 0.5% rel | PASS |
| `bus-201` | `mf` | 1.074688 | 1.075 | 3.121e-04 | 0.029% | 0.003 abs | PASS |
| `bus-201` | `asym_ka` | 8.199516 | 8.202 | 0.002484 | 0.030% | 0.5% rel | PASS |
| `bus-202` | `symm_ka` | 6.359057 | 6.359 | 5.672e-05 | 0.001% | 0.5% rel | PASS |
| `bus-202` | `xr` | 19.264357 | 19.26 | 0.004357 | 0.023% | 0.5% rel | PASS |
| `bus-202` | `mf` | 1.052851 | 1.052 | 8.505e-04 | 0.081% | 0.003 abs | PASS |
| `bus-202` | `asym_ka` | 6.695136 | 6.693 | 0.002136 | 0.032% | 0.5% rel | PASS |
| `bus-203` | `symm_ka` | 11.780051 | 11.78 | 5.116e-05 | 0.000% | 0.5% rel | PASS |
| `bus-203` | `xr` | 19.917008 | 19.92 | 0.002992 | 0.015% | 0.5% rel | PASS |
| `bus-203` | `mf` | 1.057419 | 1.057 | 4.191e-04 | 0.040% | 0.003 abs | PASS |
| `bus-203` | `asym_ka` | 12.456451 | 12.454 | 0.002451 | 0.020% | 0.5% rel | PASS |
| `bus-204` | `symm_ka` | 5.183625 | 5.184 | 3.755e-04 | 0.007% | 0.5% rel | PASS |
| `bus-204` | `xr` | 25.268505 | 25.27 | 0.001495 | 0.006% | 0.5% rel | PASS |
| `bus-204` | `mf` | 1.09588 | 1.096 | 1.205e-04 | 0.011% | 0.003 abs | PASS |
| `bus-204` | `asym_ka` | 5.680628 | 5.68 | 6.280e-04 | 0.011% | 0.5% rel | PASS |
| `bus-205` | `symm_ka` | 16.085869 | 16.086 | 1.311e-04 | 0.001% | 0.5% rel | PASS |
| `bus-205` | `xr` | 22.896278 | 22.9 | 0.003722 | 0.016% | 0.5% rel | PASS |
| `bus-205` | `mf` | 1.078274 | 1.079 | 7.261e-04 | 0.067% | 0.003 abs | PASS |
| `bus-205` | `asym_ka` | 17.344973 | 17.352 | 0.007027 | 0.040% | 0.5% rel | PASS |
| `bus-206` | `symm_ka` | 209.09994 | 209.1 | 5.982e-05 | 0.000% | 0.5% rel | PASS |
| `bus-206` | `xr` | 24.12693 | 24.13 | 0.00307 | 0.013% | 0.5% rel | PASS |
| `bus-206` | `mf` | 1.087889 | 1.088 | 1.115e-04 | 0.010% | 0.003 abs | PASS |
| `bus-206` | `asym_ka` | 227.477423 | 227.414 | 0.063423 | 0.028% | 0.5% rel | PASS |
| `bus-211` | `symm_ka` | 149.419524 | 149.42 | 4.764e-04 | 0.000% | 0.5% rel | PASS |
| `bus-211` | `xr` | 25.348789 | 25.35 | 0.001211 | 0.005% | 0.5% rel | PASS |
| `bus-211` | `mf` | 1.096442 | 1.096 | 4.415e-04 | 0.040% | 0.003 abs | PASS |
| `bus-211` | `asym_ka` | 163.82977 | 163.825 | 0.00477 | 0.003% | 0.5% rel | PASS |
| `bus-3001` | `symm_ka` | 10.363735 | 10.364 | 2.647e-04 | 0.003% | 0.5% rel | PASS |
| `bus-3001` | `xr` | 26.056825 | 26.06 | 0.003175 | 0.012% | 0.5% rel | PASS |
| `bus-3001` | `mf` | 1.101398 | 1.102 | 6.022e-04 | 0.055% | 0.003 abs | PASS |
| `bus-3001` | `asym_ka` | 11.414595 | 11.416 | 0.001405 | 0.012% | 0.5% rel | PASS |
| `bus-3002` | `symm_ka` | 3.578875 | 3.579 | 1.246e-04 | 0.003% | 0.5% rel | PASS |
| `bus-3002` | `xr` | 27.516745 | 27.52 | 0.003255 | 0.012% | 0.5% rel | PASS |
| `bus-3002` | `mf` | 1.112134 | 1.112 | 1.340e-04 | 0.012% | 0.003 abs | PASS |
| `bus-3002` | `asym_ka` | 3.980189 | 3.98 | 1.888e-04 | 0.005% | 0.5% rel | PASS |
| `bus-3003` | `symm_ka` | 9.459577 | 9.46 | 4.229e-04 | 0.004% | 0.5% rel | PASS |
| `bus-3003` | `xr` | 24.970664 | 24.97 | 6.638e-04 | 0.003% | 0.5% rel | PASS |
| `bus-3003` | `mf` | 1.093795 | 1.094 | 2.054e-04 | 0.019% | 0.003 abs | PASS |
| `bus-3003` | `asym_ka` | 10.346835 | 10.346 | 8.348e-04 | 0.008% | 0.5% rel | PASS |
| `bus-3004` | `symm_ka` | 4.661238 | 4.661 | 2.380e-04 | 0.005% | 0.5% rel | PASS |
| `bus-3004` | `xr` | 17.918752 | 17.92 | 0.001248 | 0.007% | 0.5% rel | PASS |
| `bus-3004` | `mf` | 1.042431 | 1.043 | 5.687e-04 | 0.055% | 0.003 abs | PASS |
| `bus-3004` | `asym_ka` | 4.85902 | 4.86 | 9.798e-04 | 0.020% | 0.5% rel | PASS |
| `bus-3005` | `symm_ka` | 11.375198 | 11.375 | 1.981e-04 | 0.002% | 0.5% rel | PASS |
| `bus-3005` | `xr` | 16.999732 | 17 | 2.678e-04 | 0.002% | 0.5% rel | PASS |
| `bus-3005` | `mf` | 1.035998 | 1.036 | 1.875e-06 | 0.000% | 0.003 abs | PASS |
| `bus-3005` | `asym_ka` | 11.784684 | 11.786 | 0.001316 | 0.011% | 0.5% rel | PASS |
| `bus-3006` | `symm_ka` | 10.202963 | 10.203 | 3.660e-05 | 0.000% | 0.5% rel | PASS |
| `bus-3006` | `xr` | 16.047193 | 16.05 | 0.002807 | 0.017% | 0.5% rel | PASS |
| `bus-3006` | `mf` | 1.02933 | 1.029 | 3.304e-04 | 0.032% | 0.003 abs | PASS |
| `bus-3006` | `asym_ka` | 10.50222 | 10.501 | 0.00122 | 0.012% | 0.5% rel | PASS |
| `bus-3007` | `symm_ka` | 7.818334 | 7.818 | 3.335e-04 | 0.004% | 0.5% rel | PASS |
| `bus-3007` | `xr` | 12.412219 | 12.41 | 0.002219 | 0.018% | 0.5% rel | PASS |
| `bus-3007` | `mf` | 1.002886 | 1.003 | 1.145e-04 | 0.011% | 0.003 abs | PASS |
| `bus-3007` | `asym_ka` | 7.840894 | 7.842 | 0.001106 | 0.014% | 0.5% rel | PASS |
| `bus-3008` | `symm_ka` | 9.96182 | 9.962 | 1.798e-04 | 0.002% | 0.5% rel | PASS |
| `bus-3008` | `xr` | 14.869503 | 14.87 | 4.972e-04 | 0.003% | 0.5% rel | PASS |
| `bus-3008` | `mf` | 1.020956 | 1.021 | 4.398e-05 | 0.004% | 0.003 abs | PASS |
| `bus-3008` | `asym_ka` | 10.17058 | 10.168 | 0.00258 | 0.025% | 0.5% rel | PASS |
| `bus-3011` | `symm_ka` | 186.489107 | 186.489 | 1.065e-04 | 0.000% | 0.5% rel | PASS |
| `bus-3011` | `xr` | 27.61972 | 27.62 | 2.802e-04 | 0.001% | 0.5% rel | PASS |
| `bus-3011` | `mf` | 1.112958 | 1.113 | 4.224e-05 | 0.004% | 0.003 abs | PASS |
| `bus-3011` | `asym_ka` | 207.554498 | 207.527 | 0.027498 | 0.013% | 0.5% rel | PASS |
| `bus-3018` | `symm_ka` | 52.85933 | 52.859 | 3.300e-04 | 0.001% | 0.5% rel | PASS |
| `bus-3018` | `xr` | 43.799782 | 43.8 | 2.179e-04 | 0.000% | 0.5% rel | PASS |
| `bus-3018` | `mf` | 1.198999 | 1.199 | 1.090e-06 | 0.000% | 0.003 abs | PASS |
| `bus-3018` | `asym_ka` | 63.378279 | 63.378 | 2.790e-04 | 0.000% | 0.5% rel | PASS |

### `ieee14_ansi_3ph` — IEEE 14-bus ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on case14 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** 30-cycle network: generators without xdp_pu use x''d (understates the decay): ['gen-0', 'gen-1', 'gen-2', 'gen-3']; IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `symm_ka` | 4.36594 | 4.366 | 6.031e-05 | 0.001% | 0.5% rel | PASS |
| `bus-0` | `xr` | 10.177897 | 10.18 | 0.002103 | 0.021% | 0.5% rel | PASS |
| `bus-0` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-0` | `asym_ka` | 4.36594 | 4.366 | 6.031e-05 | 0.001% | 0.5% rel | PASS |
| `bus-1` | `symm_ka` | 2.910096 | 2.91 | 9.571e-05 | 0.003% | 0.5% rel | PASS |
| `bus-1` | `xr` | 6.139453 | 6.14 | 5.474e-04 | 0.009% | 0.5% rel | PASS |
| `bus-1` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-1` | `asym_ka` | 2.910096 | 2.91 | 9.571e-05 | 0.003% | 0.5% rel | PASS |
| `bus-10` | `symm_ka` | 645.487991 | 645.488 | 8.916e-06 | 0.000% | 0.5% rel | PASS |
| `bus-10` | `xr` | 4.775545 | 4.78 | 0.004455 | 0.093% | 0.5% rel | PASS |
| `bus-10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-10` | `asym_ka` | 645.487991 | 645.488 | 8.916e-06 | 0.000% | 0.5% rel | PASS |
| `bus-11` | `symm_ka` | 556.977134 | 556.977 | 1.342e-04 | 0.000% | 0.5% rel | PASS |
| `bus-11` | `xr` | 3.845882 | 3.85 | 0.004118 | 0.107% | 0.02 abs | PASS |
| `bus-11` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11` | `asym_ka` | 556.977134 | 556.977 | 1.342e-04 | 0.000% | 0.5% rel | PASS |
| `bus-12` | `symm_ka` | 647.854552 | 647.854 | 5.517e-04 | 0.000% | 0.5% rel | PASS |
| `bus-12` | `xr` | 4.904509 | 4.9 | 0.004509 | 0.092% | 0.5% rel | PASS |
| `bus-12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-12` | `asym_ka` | 647.854552 | 647.854 | 5.517e-04 | 0.000% | 0.5% rel | PASS |
| `bus-13` | `symm_ka` | 571.057541 | 571.057 | 5.405e-04 | 0.000% | 0.5% rel | PASS |
| `bus-13` | `xr` | 3.996106 | 4 | 0.003894 | 0.097% | 0.02 abs | PASS |
| `bus-13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-13` | `asym_ka` | 571.057541 | 571.057 | 5.405e-04 | 0.000% | 0.5% rel | PASS |
| `bus-2` | `symm_ka` | 1.729372 | 1.729 | 3.718e-04 | 0.022% | 0.5% rel | PASS |
| `bus-2` | `xr` | 4.94583 | 4.95 | 0.00417 | 0.084% | 0.5% rel | PASS |
| `bus-2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-2` | `asym_ka` | 1.729372 | 1.729 | 3.718e-04 | 0.022% | 0.5% rel | PASS |
| `bus-3` | `symm_ka` | 2.221941 | 2.222 | 5.866e-05 | 0.003% | 0.5% rel | PASS |
| `bus-3` | `xr` | 5.428741 | 5.43 | 0.001259 | 0.023% | 0.5% rel | PASS |
| `bus-3` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-3` | `asym_ka` | 2.221941 | 2.222 | 5.866e-05 | 0.003% | 0.5% rel | PASS |
| `bus-4` | `symm_ka` | 2.333165 | 2.333 | 1.645e-04 | 0.007% | 0.5% rel | PASS |
| `bus-4` | `xr` | 5.700409 | 5.7 | 4.094e-04 | 0.007% | 0.5% rel | PASS |
| `bus-4` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-4` | `asym_ka` | 2.333165 | 2.333 | 1.645e-04 | 0.007% | 0.5% rel | PASS |
| `bus-5` | `symm_ka` | 771.49551 | 771.495 | 5.104e-04 | 0.000% | 0.5% rel | PASS |
| `bus-5` | `xr` | 8.60194 | 8.6 | 0.00194 | 0.023% | 0.5% rel | PASS |
| `bus-5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-5` | `asym_ka` | 771.49551 | 771.495 | 5.104e-04 | 0.000% | 0.5% rel | PASS |
| `bus-6` | `symm_ka` | 12.564879 | 12.565 | 1.205e-04 | 0.001% | 0.5% rel | PASS |
| `bus-6` | `xr` | 8.153947 | 8.15 | 0.003947 | 0.048% | 0.5% rel | PASS |
| `bus-6` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-6` | `asym_ka` | 12.564879 | 12.565 | 1.205e-04 | 0.001% | 0.5% rel | PASS |
| `bus-7` | `symm_ka` | 9.687011 | 9.687 | 1.125e-05 | 0.000% | 0.5% rel | PASS |
| `bus-7` | `xr` | 11.246849 | 11.25 | 0.003151 | 0.028% | 0.5% rel | PASS |
| `bus-7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-7` | `asym_ka` | 9.687011 | 9.687 | 1.125e-05 | 0.000% | 0.5% rel | PASS |
| `bus-8` | `symm_ka` | 816.022113 | 816.022 | 1.131e-04 | 0.000% | 0.5% rel | PASS |
| `bus-8` | `xr` | 8.247527 | 8.25 | 0.002473 | 0.030% | 0.5% rel | PASS |
| `bus-8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-8` | `asym_ka` | 816.022113 | 816.022 | 1.131e-04 | 0.000% | 0.5% rel | PASS |
| `bus-9` | `symm_ka` | 712.080508 | 712.08 | 5.078e-04 | 0.000% | 0.5% rel | PASS |
| `bus-9` | `xr` | 5.872365 | 5.87 | 0.002365 | 0.040% | 0.5% rel | PASS |
| `bus-9` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-9` | `asym_ka` | 712.080508 | 712.08 | 5.078e-04 | 0.000% | 0.5% rel | PASS |

### `ieee30_ansi_3ph` — IEEE 30-bus ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on case30 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** 30-cycle network: generators without xdp_pu use x''d (understates the decay): ['gen-0', 'gen-1', 'gen-2', 'gen-3', 'gen-4']; IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `symm_ka` | 4.380135 | 4.38 | 1.348e-04 | 0.003% | 0.5% rel | PASS |
| `bus-0` | `xr` | 10.191505 | 10.19 | 0.001505 | 0.015% | 0.5% rel | PASS |
| `bus-0` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-0` | `asym_ka` | 4.380135 | 4.38 | 1.348e-04 | 0.003% | 0.5% rel | PASS |
| `bus-1` | `symm_ka` | 2.906348 | 2.906 | 3.484e-04 | 0.012% | 0.5% rel | PASS |
| `bus-1` | `xr` | 6.036763 | 6.04 | 0.003237 | 0.054% | 0.5% rel | PASS |
| `bus-1` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-1` | `asym_ka` | 2.906348 | 2.906 | 3.484e-04 | 0.012% | 0.5% rel | PASS |
| `bus-10` | `symm_ka` | 0.824466 | 0.824 | 4.655e-04 | 0.056% | 0.5% rel | PASS |
| `bus-10` | `xr` | 12.128088 | 12.13 | 0.001912 | 0.016% | 0.5% rel | PASS |
| `bus-10` | `mf` | 1.000897 | 1.001 | 1.034e-04 | 0.010% | 0.003 abs | PASS |
| `bus-10` | `asym_ka` | 0.825205 | 0.825 | 2.048e-04 | 0.025% | 0.5% rel | PASS |
| `bus-11` | `symm_ka` | 1.318972 | 1.319 | 2.785e-05 | 0.002% | 0.5% rel | PASS |
| `bus-11` | `xr` | 8.659939 | 8.66 | 6.081e-05 | 0.001% | 0.5% rel | PASS |
| `bus-11` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11` | `asym_ka` | 1.318972 | 1.319 | 2.785e-05 | 0.002% | 0.5% rel | PASS |
| `bus-12` | `symm_ka` | 0.93285 | 0.933 | 1.503e-04 | 0.016% | 0.5% rel | PASS |
| `bus-12` | `xr` | 11.29711 | 11.3 | 0.00289 | 0.026% | 0.5% rel | PASS |
| `bus-12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-12` | `asym_ka` | 0.93285 | 0.933 | 1.503e-04 | 0.016% | 0.5% rel | PASS |
| `bus-13` | `symm_ka` | 0.945882 | 0.946 | 1.180e-04 | 0.012% | 0.5% rel | PASS |
| `bus-13` | `xr` | 3.702305 | 3.7 | 0.002305 | 0.062% | 0.02 abs | PASS |
| `bus-13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-13` | `asym_ka` | 0.945882 | 0.946 | 1.180e-04 | 0.012% | 0.5% rel | PASS |
| `bus-14` | `symm_ka` | 1.159235 | 1.159 | 2.348e-04 | 0.020% | 0.5% rel | PASS |
| `bus-14` | `xr` | 4.924407 | 4.92 | 0.004407 | 0.090% | 0.5% rel | PASS |
| `bus-14` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-14` | `asym_ka` | 1.159235 | 1.159 | 2.348e-04 | 0.020% | 0.5% rel | PASS |
| `bus-15` | `symm_ka` | 1.068201 | 1.068 | 2.009e-04 | 0.019% | 0.5% rel | PASS |
| `bus-15` | `xr` | 4.726164 | 4.73 | 0.003836 | 0.081% | 0.5% rel | PASS |
| `bus-15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-15` | `asym_ka` | 1.068201 | 1.068 | 2.009e-04 | 0.019% | 0.5% rel | PASS |
| `bus-16` | `symm_ka` | 1.197324 | 1.197 | 3.235e-04 | 0.027% | 0.5% rel | PASS |
| `bus-16` | `xr` | 5.745698 | 5.75 | 0.004302 | 0.075% | 0.5% rel | PASS |
| `bus-16` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-16` | `asym_ka` | 1.197324 | 1.197 | 3.235e-04 | 0.027% | 0.5% rel | PASS |
| `bus-17` | `symm_ka` | 0.926987 | 0.927 | 1.292e-05 | 0.001% | 0.5% rel | PASS |
| `bus-17` | `xr` | 3.837162 | 3.84 | 0.002838 | 0.074% | 0.02 abs | PASS |
| `bus-17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-17` | `asym_ka` | 0.926987 | 0.927 | 1.292e-05 | 0.001% | 0.5% rel | PASS |
| `bus-18` | `symm_ka` | 0.935196 | 0.935 | 1.959e-04 | 0.021% | 0.5% rel | PASS |
| `bus-18` | `xr` | 4.00689 | 4.01 | 0.00311 | 0.078% | 0.5% rel | PASS |
| `bus-18` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-18` | `asym_ka` | 0.935196 | 0.935 | 1.959e-04 | 0.021% | 0.5% rel | PASS |
| `bus-19` | `symm_ka` | 0.97737 | 0.977 | 3.698e-04 | 0.038% | 0.5% rel | PASS |
| `bus-19` | `xr` | 4.249069 | 4.25 | 9.310e-04 | 0.022% | 0.5% rel | PASS |
| `bus-19` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-19` | `asym_ka` | 0.97737 | 0.977 | 3.698e-04 | 0.038% | 0.5% rel | PASS |
| `bus-2` | `symm_ka` | 2.255012 | 2.255 | 1.213e-05 | 0.001% | 0.5% rel | PASS |
| `bus-2` | `xr` | 5.618244 | 5.62 | 0.001756 | 0.031% | 0.5% rel | PASS |
| `bus-2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-2` | `asym_ka` | 2.255012 | 2.255 | 1.213e-05 | 0.001% | 0.5% rel | PASS |
| `bus-20` | `symm_ka` | 1.251464 | 1.251 | 4.639e-04 | 0.037% | 0.5% rel | PASS |
| `bus-20` | `xr` | 6.0263 | 6.03 | 0.0037 | 0.061% | 0.5% rel | PASS |
| `bus-20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-20` | `asym_ka` | 1.251464 | 1.251 | 4.639e-04 | 0.037% | 0.5% rel | PASS |
| `bus-21` | `symm_ka` | 1.247386 | 1.247 | 3.858e-04 | 0.031% | 0.5% rel | PASS |
| `bus-21` | `xr` | 5.866623 | 5.87 | 0.003377 | 0.058% | 0.5% rel | PASS |
| `bus-21` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-21` | `asym_ka` | 1.247386 | 1.247 | 3.858e-04 | 0.031% | 0.5% rel | PASS |
| `bus-22` | `symm_ka` | 0.959164 | 0.959 | 1.636e-04 | 0.017% | 0.5% rel | PASS |
| `bus-22` | `xr` | 3.932033 | 3.93 | 0.002033 | 0.052% | 0.02 abs | PASS |
| `bus-22` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-22` | `asym_ka` | 0.959164 | 0.959 | 1.636e-04 | 0.017% | 0.5% rel | PASS |
| `bus-23` | `symm_ka` | 1.060068 | 1.06 | 6.754e-05 | 0.006% | 0.5% rel | PASS |
| `bus-23` | `xr` | 3.811942 | 3.81 | 0.001942 | 0.051% | 0.02 abs | PASS |
| `bus-23` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-23` | `asym_ka` | 1.060068 | 1.06 | 6.754e-05 | 0.006% | 0.5% rel | PASS |
| `bus-24` | `symm_ka` | 0.849016 | 0.849 | 1.563e-05 | 0.002% | 0.5% rel | PASS |
| `bus-24` | `xr` | 3.996358 | 4 | 0.003642 | 0.091% | 0.02 abs | PASS |
| `bus-24` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-24` | `asym_ka` | 0.849016 | 0.849 | 1.563e-05 | 0.002% | 0.5% rel | PASS |
| `bus-25` | `symm_ka` | 0.452526 | 0.453 | 4.741e-04 | 0.105% | 0.5% rel | PASS |
| `bus-25` | `xr` | 2.333368 | 2.33 | 0.003368 | 0.145% | 0.02 abs | PASS |
| `bus-25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-25` | `asym_ka` | 0.452526 | 0.453 | 4.741e-04 | 0.105% | 0.5% rel | PASS |
| `bus-26` | `symm_ka` | 0.919902 | 0.92 | 9.802e-05 | 0.011% | 0.5% rel | PASS |
| `bus-26` | `xr` | 8.319776 | 8.32 | 2.243e-04 | 0.003% | 0.5% rel | PASS |
| `bus-26` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-26` | `asym_ka` | 0.919902 | 0.92 | 9.802e-05 | 0.011% | 0.5% rel | PASS |
| `bus-27` | `symm_ka` | 1.796248 | 1.796 | 2.483e-04 | 0.014% | 0.5% rel | PASS |
| `bus-27` | `xr` | 4.902144 | 4.9 | 0.002144 | 0.044% | 0.5% rel | PASS |
| `bus-27` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-27` | `asym_ka` | 1.796248 | 1.796 | 2.483e-04 | 0.014% | 0.5% rel | PASS |
| `bus-28` | `symm_ka` | 0.540718 | 0.541 | 2.816e-04 | 0.052% | 0.5% rel | PASS |
| `bus-28` | `xr` | 3.56832 | 3.57 | 0.00168 | 0.047% | 0.02 abs | PASS |
| `bus-28` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-28` | `asym_ka` | 0.540718 | 0.541 | 2.816e-04 | 0.052% | 0.5% rel | PASS |
| `bus-29` | `symm_ka` | 0.501714 | 0.502 | 2.863e-04 | 0.057% | 0.5% rel | PASS |
| `bus-29` | `xr` | 3.344353 | 3.34 | 0.004353 | 0.130% | 0.02 abs | PASS |
| `bus-29` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-29` | `asym_ka` | 0.501714 | 0.502 | 2.863e-04 | 0.057% | 0.5% rel | PASS |
| `bus-3` | `symm_ka` | 2.330726 | 2.331 | 2.741e-04 | 0.012% | 0.5% rel | PASS |
| `bus-3` | `xr` | 5.641378 | 5.64 | 0.001378 | 0.024% | 0.5% rel | PASS |
| `bus-3` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-3` | `asym_ka` | 2.330726 | 2.331 | 2.741e-04 | 0.012% | 0.5% rel | PASS |
| `bus-4` | `symm_ka` | 1.670449 | 1.67 | 4.493e-04 | 0.027% | 0.5% rel | PASS |
| `bus-4` | `xr` | 4.647197 | 4.65 | 0.002803 | 0.060% | 0.5% rel | PASS |
| `bus-4` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-4` | `asym_ka` | 1.670449 | 1.67 | 4.493e-04 | 0.027% | 0.5% rel | PASS |
| `bus-5` | `symm_ka` | 2.231687 | 2.232 | 3.130e-04 | 0.014% | 0.5% rel | PASS |
| `bus-5` | `xr` | 5.539229 | 5.54 | 7.711e-04 | 0.014% | 0.5% rel | PASS |
| `bus-5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-5` | `asym_ka` | 2.231687 | 2.232 | 3.130e-04 | 0.014% | 0.5% rel | PASS |
| `bus-6` | `symm_ka` | 1.790592 | 1.791 | 4.084e-04 | 0.023% | 0.5% rel | PASS |
| `bus-6` | `xr` | 4.555283 | 4.56 | 0.004717 | 0.103% | 0.5% rel | PASS |
| `bus-6` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-6` | `asym_ka` | 1.790592 | 1.791 | 4.084e-04 | 0.023% | 0.5% rel | PASS |
| `bus-7` | `symm_ka` | 1.883836 | 1.884 | 1.643e-04 | 0.009% | 0.5% rel | PASS |
| `bus-7` | `xr` | 5.2165 | 5.22 | 0.0035 | 0.067% | 0.5% rel | PASS |
| `bus-7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-7` | `asym_ka` | 1.883836 | 1.884 | 1.643e-04 | 0.009% | 0.5% rel | PASS |
| `bus-8` | `symm_ka` | 1.382993 | 1.383 | 6.795e-06 | 0.000% | 0.5% rel | PASS |
| `bus-8` | `xr` | 8.213022 | 8.21 | 0.003022 | 0.037% | 0.5% rel | PASS |
| `bus-8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-8` | `asym_ka` | 1.382993 | 1.383 | 6.795e-06 | 0.000% | 0.5% rel | PASS |
| `bus-9` | `symm_ka` | 1.394698 | 1.395 | 3.020e-04 | 0.022% | 0.5% rel | PASS |
| `bus-9` | `xr` | 8.000539 | 8 | 5.394e-04 | 0.007% | 0.5% rel | PASS |
| `bus-9` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-9` | `asym_ka` | 1.394698 | 1.395 | 3.020e-04 | 0.022% | 0.5% rel | PASS |

### `ieee39_ansi_3ph` — IEEE 39-bus ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on case39 RAW+SEQ with typical SC data; VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** 30-cycle network: generators without xdp_pu use x''d (understates the decay): ['gen-0', 'gen-1', 'gen-2', 'gen-3', 'gen-4', 'gen-5', 'gen-6', 'gen-7', 'gen-8']; IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `symm_ka` | 0.950838 | 0.951 | 1.618e-04 | 0.017% | 0.5% rel | PASS |
| `bus-0` | `xr` | 12.904054 | 12.9 | 0.004054 | 0.031% | 0.5% rel | PASS |
| `bus-0` | `mf` | 1.006328 | 1.007 | 6.716e-04 | 0.067% | 0.003 abs | PASS |
| `bus-0` | `asym_ka` | 0.956855 | 0.957 | 1.445e-04 | 0.015% | 0.5% rel | PASS |
| `bus-1` | `symm_ka` | 1.033925 | 1.034 | 7.529e-05 | 0.007% | 0.5% rel | PASS |
| `bus-1` | `xr` | 12.482797 | 12.48 | 0.002797 | 0.022% | 0.5% rel | PASS |
| `bus-1` | `mf` | 1.00338 | 1.003 | 3.796e-04 | 0.038% | 0.003 abs | PASS |
| `bus-1` | `asym_ka` | 1.037419 | 1.038 | 5.811e-04 | 0.056% | 0.5% rel | PASS |
| `bus-10` | `symm_ka` | 1.18238 | 1.182 | 3.804e-04 | 0.032% | 0.5% rel | PASS |
| `bus-10` | `xr` | 12.234077 | 12.23 | 0.004077 | 0.033% | 0.5% rel | PASS |
| `bus-10` | `mf` | 1.001639 | 1.002 | 3.615e-04 | 0.036% | 0.003 abs | PASS |
| `bus-10` | `asym_ka` | 1.184318 | 1.184 | 3.178e-04 | 0.027% | 0.5% rel | PASS |
| `bus-11` | `symm_ka` | 1.011206 | 1.011 | 2.061e-04 | 0.020% | 0.5% rel | PASS |
| `bus-11` | `xr` | 13.223675 | 13.22 | 0.003675 | 0.028% | 0.5% rel | PASS |
| `bus-11` | `mf` | 1.008566 | 1.009 | 4.343e-04 | 0.043% | 0.003 abs | PASS |
| `bus-11` | `asym_ka` | 1.019868 | 1.02 | 1.322e-04 | 0.013% | 0.5% rel | PASS |
| `bus-12` | `symm_ka` | 1.151409 | 1.151 | 4.089e-04 | 0.036% | 0.5% rel | PASS |
| `bus-12` | `xr` | 12.278764 | 12.28 | 0.001236 | 0.010% | 0.5% rel | PASS |
| `bus-12` | `mf` | 1.001951 | 1.002 | 4.865e-05 | 0.005% | 0.003 abs | PASS |
| `bus-12` | `asym_ka` | 1.153656 | 1.154 | 3.443e-04 | 0.030% | 0.5% rel | PASS |
| `bus-13` | `symm_ka` | 1.140584 | 1.141 | 4.161e-04 | 0.036% | 0.5% rel | PASS |
| `bus-13` | `xr` | 12.372128 | 12.37 | 0.002128 | 0.017% | 0.5% rel | PASS |
| `bus-13` | `mf` | 1.002605 | 1.003 | 3.951e-04 | 0.039% | 0.003 abs | PASS |
| `bus-13` | `asym_ka` | 1.143555 | 1.144 | 4.450e-04 | 0.039% | 0.5% rel | PASS |
| `bus-14` | `symm_ka` | 1.057943 | 1.058 | 5.712e-05 | 0.005% | 0.5% rel | PASS |
| `bus-14` | `xr` | 12.373821 | 12.37 | 0.003821 | 0.031% | 0.5% rel | PASS |
| `bus-14` | `mf` | 1.002617 | 1.003 | 3.833e-04 | 0.038% | 0.003 abs | PASS |
| `bus-14` | `asym_ka` | 1.060711 | 1.061 | 2.888e-04 | 0.027% | 0.5% rel | PASS |
| `bus-15` | `symm_ka` | 1.048282 | 1.048 | 2.815e-04 | 0.027% | 0.5% rel | PASS |
| `bus-15` | `xr` | 12.394899 | 12.39 | 0.004899 | 0.040% | 0.5% rel | PASS |
| `bus-15` | `mf` | 1.002764 | 1.003 | 2.357e-04 | 0.024% | 0.003 abs | PASS |
| `bus-15` | `asym_ka` | 1.051179 | 1.051 | 1.793e-04 | 0.017% | 0.5% rel | PASS |
| `bus-16` | `symm_ka` | 1.048594 | 1.049 | 4.065e-04 | 0.039% | 0.5% rel | PASS |
| `bus-16` | `xr` | 12.41798 | 12.42 | 0.00202 | 0.016% | 0.5% rel | PASS |
| `bus-16` | `mf` | 1.002926 | 1.003 | 7.414e-05 | 0.007% | 0.003 abs | PASS |
| `bus-16` | `asym_ka` | 1.051662 | 1.052 | 3.384e-04 | 0.032% | 0.5% rel | PASS |
| `bus-17` | `symm_ka` | 1.047715 | 1.048 | 2.854e-04 | 0.027% | 0.5% rel | PASS |
| `bus-17` | `xr` | 12.490415 | 12.49 | 4.149e-04 | 0.003% | 0.5% rel | PASS |
| `bus-17` | `mf` | 1.003433 | 1.004 | 5.671e-04 | 0.056% | 0.003 abs | PASS |
| `bus-17` | `asym_ka` | 1.051311 | 1.051 | 3.113e-04 | 0.030% | 0.5% rel | PASS |
| `bus-18` | `symm_ka` | 0.936851 | 0.937 | 1.490e-04 | 0.016% | 0.5% rel | PASS |
| `bus-18` | `xr` | 12.397347 | 12.4 | 0.002653 | 0.021% | 0.5% rel | PASS |
| `bus-18` | `mf` | 1.002781 | 1.003 | 2.186e-04 | 0.022% | 0.003 abs | PASS |
| `bus-18` | `asym_ka` | 0.939457 | 0.94 | 5.432e-04 | 0.058% | 0.5% rel | PASS |
| `bus-19` | `symm_ka` | 0.969762 | 0.97 | 2.383e-04 | 0.025% | 0.5% rel | PASS |
| `bus-19` | `xr` | 12.777736 | 12.78 | 0.002264 | 0.018% | 0.5% rel | PASS |
| `bus-19` | `mf` | 1.005444 | 1.006 | 5.558e-04 | 0.055% | 0.003 abs | PASS |
| `bus-19` | `asym_ka` | 0.975041 | 0.975 | 4.119e-05 | 0.004% | 0.5% rel | PASS |
| `bus-2` | `symm_ka` | 1.078258 | 1.078 | 2.583e-04 | 0.024% | 0.5% rel | PASS |
| `bus-2` | `xr` | 12.583522 | 12.58 | 0.003522 | 0.028% | 0.5% rel | PASS |
| `bus-2` | `mf` | 1.004085 | 1.004 | 8.465e-05 | 0.008% | 0.003 abs | PASS |
| `bus-2` | `asym_ka` | 1.082663 | 1.083 | 3.374e-04 | 0.031% | 0.5% rel | PASS |
| `bus-20` | `symm_ka` | 0.981112 | 0.981 | 1.125e-04 | 0.011% | 0.5% rel | PASS |
| `bus-20` | `xr` | 12.616373 | 12.62 | 0.003627 | 0.029% | 0.5% rel | PASS |
| `bus-20` | `mf` | 1.004315 | 1.004 | 3.146e-04 | 0.031% | 0.003 abs | PASS |
| `bus-20` | `asym_ka` | 0.985346 | 0.985 | 3.456e-04 | 0.035% | 0.5% rel | PASS |
| `bus-21` | `symm_ka` | 0.94575 | 0.946 | 2.497e-04 | 0.026% | 0.5% rel | PASS |
| `bus-21` | `xr` | 12.742471 | 12.74 | 0.002471 | 0.019% | 0.5% rel | PASS |
| `bus-21` | `mf` | 1.005197 | 1.005 | 1.973e-04 | 0.020% | 0.003 abs | PASS |
| `bus-21` | `asym_ka` | 0.950666 | 0.951 | 3.343e-04 | 0.035% | 0.5% rel | PASS |
| `bus-22` | `symm_ka` | 0.937165 | 0.937 | 1.650e-04 | 0.018% | 0.5% rel | PASS |
| `bus-22` | `xr` | 12.756611 | 12.76 | 0.003389 | 0.027% | 0.5% rel | PASS |
| `bus-22` | `mf` | 1.005296 | 1.005 | 2.963e-04 | 0.029% | 0.003 abs | PASS |
| `bus-22` | `asym_ka` | 0.942128 | 0.942 | 1.285e-04 | 0.014% | 0.5% rel | PASS |
| `bus-23` | `symm_ka` | 1.014094 | 1.014 | 9.353e-05 | 0.009% | 0.5% rel | PASS |
| `bus-23` | `xr` | 12.545279 | 12.55 | 0.004721 | 0.038% | 0.5% rel | PASS |
| `bus-23` | `mf` | 1.003817 | 1.004 | 1.830e-04 | 0.018% | 0.003 abs | PASS |
| `bus-23` | `asym_ka` | 1.017964 | 1.018 | 3.573e-05 | 0.004% | 0.5% rel | PASS |
| `bus-24` | `symm_ka` | 1.001853 | 1.002 | 1.474e-04 | 0.015% | 0.5% rel | PASS |
| `bus-24` | `xr` | 10.770133 | 10.77 | 1.329e-04 | 0.001% | 0.5% rel | PASS |
| `bus-24` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-24` | `asym_ka` | 1.001853 | 1.002 | 1.474e-04 | 0.015% | 0.5% rel | PASS |
| `bus-25` | `symm_ka` | 0.966306 | 0.966 | 3.059e-04 | 0.032% | 0.5% rel | PASS |
| `bus-25` | `xr` | 11.865144 | 11.87 | 0.004856 | 0.041% | 0.5% rel | PASS |
| `bus-25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-25` | `asym_ka` | 0.966306 | 0.966 | 3.059e-04 | 0.032% | 0.5% rel | PASS |
| `bus-26` | `symm_ka` | 0.987704 | 0.988 | 2.958e-04 | 0.030% | 0.5% rel | PASS |
| `bus-26` | `xr` | 12.267543 | 12.27 | 0.002457 | 0.020% | 0.5% rel | PASS |
| `bus-26` | `mf` | 1.001873 | 1.002 | 1.272e-04 | 0.013% | 0.003 abs | PASS |
| `bus-26` | `asym_ka` | 0.989554 | 0.99 | 4.461e-04 | 0.045% | 0.5% rel | PASS |
| `bus-27` | `symm_ka` | 0.82718 | 0.827 | 1.800e-04 | 0.022% | 0.5% rel | PASS |
| `bus-27` | `xr` | 11.748033 | 11.75 | 0.001967 | 0.017% | 0.5% rel | PASS |
| `bus-27` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-27` | `asym_ka` | 0.82718 | 0.827 | 1.800e-04 | 0.022% | 0.5% rel | PASS |
| `bus-28` | `symm_ka` | 0.820338 | 0.82 | 3.378e-04 | 0.041% | 0.5% rel | PASS |
| `bus-28` | `xr` | 11.743776 | 11.74 | 0.003776 | 0.032% | 0.5% rel | PASS |
| `bus-28` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-28` | `asym_ka` | 0.820338 | 0.82 | 3.378e-04 | 0.041% | 0.5% rel | PASS |
| `bus-29` | `symm_ka` | 0.97383 | 0.974 | 1.695e-04 | 0.017% | 0.5% rel | PASS |
| `bus-29` | `xr` | 13.447929 | 13.45 | 0.002071 | 0.015% | 0.5% rel | PASS |
| `bus-29` | `mf` | 1.010136 | 1.01 | 1.355e-04 | 0.013% | 0.003 abs | PASS |
| `bus-29` | `asym_ka` | 0.983701 | 0.984 | 2.993e-04 | 0.030% | 0.5% rel | PASS |
| `bus-3` | `symm_ka` | 1.158142 | 1.158 | 1.418e-04 | 0.012% | 0.5% rel | PASS |
| `bus-3` | `xr` | 12.407992 | 12.41 | 0.002008 | 0.016% | 0.5% rel | PASS |
| `bus-3` | `mf` | 1.002856 | 1.003 | 1.441e-04 | 0.014% | 0.003 abs | PASS |
| `bus-3` | `asym_ka` | 1.161449 | 1.162 | 5.506e-04 | 0.047% | 0.5% rel | PASS |
| `bus-30` | `symm_ka` | 1.752905 | 1.753 | 9.548e-05 | 0.005% | 0.5% rel | PASS |
| `bus-30` | `xr` | 10.450848 | 10.45 | 8.484e-04 | 0.008% | 0.5% rel | PASS |
| `bus-30` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-30` | `asym_ka` | 1.752905 | 1.753 | 9.548e-05 | 0.005% | 0.5% rel | PASS |
| `bus-31` | `symm_ka` | 1.150899 | 1.151 | 1.013e-04 | 0.009% | 0.5% rel | PASS |
| `bus-31` | `xr` | 13.511674 | 13.51 | 0.001674 | 0.012% | 0.5% rel | PASS |
| `bus-31` | `mf` | 1.010582 | 1.011 | 4.183e-04 | 0.041% | 0.003 abs | PASS |
| `bus-31` | `asym_ka` | 1.163077 | 1.163 | 7.722e-05 | 0.007% | 0.5% rel | PASS |
| `bus-32` | `symm_ka` | 0.984398 | 0.984 | 3.982e-04 | 0.040% | 0.5% rel | PASS |
| `bus-32` | `xr` | 12.814302 | 12.81 | 0.004302 | 0.034% | 0.5% rel | PASS |
| `bus-32` | `mf` | 1.0057 | 1.006 | 2.999e-04 | 0.030% | 0.003 abs | PASS |
| `bus-32` | `asym_ka` | 0.990009 | 0.99 | 9.421e-06 | 0.001% | 0.5% rel | PASS |
| `bus-33` | `symm_ka` | 0.89397 | 0.894 | 3.036e-05 | 0.003% | 0.5% rel | PASS |
| `bus-33` | `xr` | 13.238306 | 13.24 | 0.001694 | 0.013% | 0.5% rel | PASS |
| `bus-33` | `mf` | 1.008668 | 1.009 | 3.319e-04 | 0.033% | 0.003 abs | PASS |
| `bus-33` | `asym_ka` | 0.901719 | 0.902 | 2.813e-04 | 0.031% | 0.5% rel | PASS |
| `bus-34` | `symm_ka` | 0.917193 | 0.917 | 1.931e-04 | 0.021% | 0.5% rel | PASS |
| `bus-34` | `xr` | 13.453474 | 13.45 | 0.003474 | 0.026% | 0.5% rel | PASS |
| `bus-34` | `mf` | 1.010174 | 1.01 | 1.743e-04 | 0.017% | 0.003 abs | PASS |
| `bus-34` | `asym_ka` | 0.926525 | 0.927 | 4.751e-04 | 0.051% | 0.5% rel | PASS |
| `bus-35` | `symm_ka` | 0.815493 | 0.815 | 4.932e-04 | 0.061% | 0.5% rel | PASS |
| `bus-35` | `xr` | 14.174966 | 14.17 | 0.004966 | 0.035% | 0.5% rel | PASS |
| `bus-35` | `mf` | 1.0154 | 1.016 | 6.003e-04 | 0.059% | 0.003 abs | PASS |
| `bus-35` | `asym_ka` | 0.828052 | 0.828 | 5.155e-05 | 0.006% | 0.5% rel | PASS |
| `bus-36` | `symm_ka` | 0.920715 | 0.921 | 2.850e-04 | 0.031% | 0.5% rel | PASS |
| `bus-36` | `xr` | 11.852406 | 11.85 | 0.002406 | 0.020% | 0.5% rel | PASS |
| `bus-36` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-36` | `asym_ka` | 0.920715 | 0.921 | 2.850e-04 | 0.031% | 0.5% rel | PASS |
| `bus-37` | `symm_ka` | 0.798924 | 0.799 | 7.551e-05 | 0.009% | 0.5% rel | PASS |
| `bus-37` | `xr` | 12.103721 | 12.1 | 0.003721 | 0.031% | 0.5% rel | PASS |
| `bus-37` | `mf` | 1.000726 | 1.001 | 2.739e-04 | 0.027% | 0.003 abs | PASS |
| `bus-37` | `asym_ka` | 0.799505 | 0.8 | 4.954e-04 | 0.062% | 0.5% rel | PASS |
| `bus-38` | `symm_ka` | 0.957458 | 0.957 | 4.585e-04 | 0.048% | 0.5% rel | PASS |
| `bus-38` | `xr` | 13.024136 | 13.02 | 0.004136 | 0.032% | 0.5% rel | PASS |
| `bus-38` | `mf` | 1.007169 | 1.007 | 1.690e-04 | 0.017% | 0.003 abs | PASS |
| `bus-38` | `asym_ka` | 0.964322 | 0.965 | 6.775e-04 | 0.070% | 0.5% rel | PASS |
| `bus-4` | `symm_ka` | 1.220709 | 1.221 | 2.913e-04 | 0.024% | 0.5% rel | PASS |
| `bus-4` | `xr` | 12.252612 | 12.25 | 0.002612 | 0.021% | 0.5% rel | PASS |
| `bus-4` | `mf` | 1.001768 | 1.002 | 2.317e-04 | 0.023% | 0.003 abs | PASS |
| `bus-4` | `asym_ka` | 1.222867 | 1.223 | 1.327e-04 | 0.011% | 0.5% rel | PASS |
| `bus-5` | `symm_ka` | 1.239771 | 1.24 | 2.287e-04 | 0.018% | 0.5% rel | PASS |
| `bus-5` | `xr` | 12.230797 | 12.23 | 7.974e-04 | 0.007% | 0.5% rel | PASS |
| `bus-5` | `mf` | 1.001616 | 1.002 | 3.844e-04 | 0.038% | 0.003 abs | PASS |
| `bus-5` | `asym_ka` | 1.241774 | 1.242 | 2.258e-04 | 0.018% | 0.5% rel | PASS |
| `bus-6` | `symm_ka` | 1.187889 | 1.188 | 1.113e-04 | 0.009% | 0.5% rel | PASS |
| `bus-6` | `xr` | 12.320999 | 12.32 | 9.988e-04 | 0.008% | 0.5% rel | PASS |
| `bus-6` | `mf` | 1.002247 | 1.002 | 2.470e-04 | 0.025% | 0.003 abs | PASS |
| `bus-6` | `asym_ka` | 1.190558 | 1.191 | 4.421e-04 | 0.037% | 0.5% rel | PASS |
| `bus-7` | `symm_ka` | 1.183176 | 1.183 | 1.763e-04 | 0.015% | 0.5% rel | PASS |
| `bus-7` | `xr` | 12.308537 | 12.31 | 0.001463 | 0.012% | 0.5% rel | PASS |
| `bus-7` | `mf` | 1.00216 | 1.002 | 1.598e-04 | 0.016% | 0.003 abs | PASS |
| `bus-7` | `asym_ka` | 1.185732 | 1.186 | 2.684e-04 | 0.023% | 0.5% rel | PASS |
| `bus-8` | `symm_ka` | 1.004542 | 1.005 | 4.577e-04 | 0.046% | 0.5% rel | PASS |
| `bus-8` | `xr` | 12.768776 | 12.77 | 0.001224 | 0.010% | 0.5% rel | PASS |
| `bus-8` | `mf` | 1.005381 | 1.006 | 6.186e-04 | 0.061% | 0.003 abs | PASS |
| `bus-8` | `asym_ka` | 1.009948 | 1.01 | 5.181e-05 | 0.005% | 0.5% rel | PASS |
| `bus-9` | `symm_ka` | 1.162853 | 1.163 | 1.469e-04 | 0.013% | 0.5% rel | PASS |
| `bus-9` | `xr` | 12.23118 | 12.23 | 0.00118 | 0.010% | 0.5% rel | PASS |
| `bus-9` | `mf` | 1.001618 | 1.002 | 3.817e-04 | 0.038% | 0.003 abs | PASS |
| `bus-9` | `asym_ka` | 1.164735 | 1.165 | 2.651e-04 | 0.023% | 0.5% rel | PASS |

### `factory_ansi_3ph` — Factory substation ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); VoltEngine aligned: decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** IEEE C37.010 (3ph, e_over_z, total basis, CPT=2.5 cycles @ 50 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `symm_ka` | 24.844568 | 24.845 | 4.318e-04 | 0.002% | 0.5% rel | PASS |
| `bus-04kv` | `xr` | 4.62845 | 4.63 | 0.00155 | 0.033% | 0.5% rel | PASS |
| `bus-04kv` | `mf` | 1.005771 | 1.005 | 7.707e-04 | 0.077% | 0.003 abs | PASS |
| `bus-04kv` | `asym_ka` | 24.987939 | 24.98 | 0.007939 | 0.032% | 0.5% rel | PASS |
| `bus-11kv` | `symm_ka` | 13.121597 | 13.122 | 4.030e-04 | 0.003% | 0.5% rel | PASS |
| `bus-11kv` | `xr` | 10 | 10 | 0 | 0.000% | 0.5% rel | PASS |
| `bus-11kv` | `mf` | 1.035 | 1.035 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11kv` | `asym_ka` | 13.580853 | 13.581 | 1.471e-04 | 0.001% | 0.5% rel | PASS |
| `bus-mcc` | `symm_ka` | 17.31995 | 17.32 | 5.022e-05 | 0.000% | 0.5% rel | PASS |
| `bus-mcc` | `xr` | 2.033947 | 2.03 | 0.003947 | 0.194% | 0.02 abs | PASS |
| `bus-mcc` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-mcc` | `asym_ka` | 17.31995 | 17.32 | 5.022e-05 | 0.000% | 0.5% rel | PASS |

### `ansi_mf_sweep` — ANSI C37.010 multiplying factor sweep (1,132 pts, 600 off-grid incl. SLG) (PASS)

- **Study:** `ansi_mf_sweep`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) 532-point sweep over X/R 2..120, CPT 1.5..8 cyc @ 60 Hz, remote_dc_only/local_ac_dc, total/symmetrical basis, plus 600 random off-grid points (3ph and SLG factors) that the interpolation grid was not built from
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, decrement_meanings={'remote_dc_only': 'options(3)=0, ANSI table 3 (dc decrement only)', 'local_ac_dc': 'options(3)=1, ANSI tables 1 and 2 (ac and dc decrement)'}, basis_meanings={'total': 'options(5)=0, IEEE total current basis', 'symmetrical': 'options(5)=1, IEEE symmetrical current basis'}, precision=factor 3 decimals, date=2026-12-14

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `remote_dc_only/total/cpt=1.5/xr=2` | `mf` | 1.017 | 1.017 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=5` | `mf` | 1.042 | 1.042 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=8` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=10` | `mf` | 1.126 | 1.126 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=12` | `mf` | 1.169 | 1.169 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=15` | `mf` | 1.233 | 1.233 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=17` | `mf` | 1.276 | 1.276 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=20` | `mf` | 1.34 | 1.34 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=25` | `mf` | 1.387 | 1.387 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=30` | `mf` | 1.435 | 1.435 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=35` | `mf` | 1.47 | 1.47 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=40` | `mf` | 1.505 | 1.505 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=45` | `mf` | 1.525 | 1.525 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=50` | `mf` | 1.545 | 1.545 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=60` | `mf` | 1.569 | 1.569 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=70` | `mf` | 1.594 | 1.594 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=80` | `mf` | 1.607 | 1.607 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=100` | `mf` | 1.634 | 1.634 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.5/xr=120` | `mf` | 1.646 | 1.646 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=8` | `mf` | 1.019 | 1.019 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=10` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=12` | `mf` | 1.096 | 1.096 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=15` | `mf` | 1.154 | 1.154 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=17` | `mf` | 1.192 | 1.192 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=20` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=25` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=30` | `mf` | 1.35 | 1.35 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=35` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=40` | `mf` | 1.45 | 1.45 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=45` | `mf` | 1.47 | 1.47 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=50` | `mf` | 1.49 | 1.49 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=60` | `mf` | 1.525 | 1.525 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=70` | `mf` | 1.56 | 1.56 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=80` | `mf` | 1.572 | 1.572 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=100` | `mf` | 1.597 | 1.597 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2/xr=120` | `mf` | 1.618 | 1.618 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=10` | `mf` | 1.011 | 1.011 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=12` | `mf` | 1.034 | 1.034 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=15` | `mf` | 1.069 | 1.069 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=17` | `mf` | 1.091 | 1.091 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=20` | `mf` | 1.126 | 1.126 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=25` | `mf` | 1.183 | 1.183 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=30` | `mf` | 1.24 | 1.24 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=35` | `mf` | 1.2775 | 1.278 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=40` | `mf` | 1.315 | 1.315 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=45` | `mf` | 1.3525 | 1.352 | 5.000e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=50` | `mf` | 1.39 | 1.39 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=60` | `mf` | 1.437 | 1.437 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=70` | `mf` | 1.473 | 1.473 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=80` | `mf` | 1.5 | 1.5 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=100` | `mf` | 1.533 | 1.533 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3/xr=120` | `mf` | 1.562 | 1.562 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=15` | `mf` | 1.02 | 1.02 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=17` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=20` | `mf` | 1.07 | 1.07 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=25` | `mf` | 1.12 | 1.12 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=30` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=35` | `mf` | 1.2075 | 1.207 | 5.000e-04 | 0.041% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=40` | `mf` | 1.245 | 1.245 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=45` | `mf` | 1.2825 | 1.283 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=50` | `mf` | 1.32 | 1.32 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=60` | `mf` | 1.365 | 1.365 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=70` | `mf` | 1.41 | 1.41 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=80` | `mf` | 1.44 | 1.44 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=100` | `mf` | 1.48 | 1.48 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4/xr=120` | `mf` | 1.513 | 1.513 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=15` | `mf` | 1.02 | 1.02 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=17` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=20` | `mf` | 1.07 | 1.07 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=25` | `mf` | 1.12 | 1.12 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=30` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=35` | `mf` | 1.2075 | 1.207 | 5.000e-04 | 0.041% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=40` | `mf` | 1.245 | 1.245 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=45` | `mf` | 1.2825 | 1.283 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=50` | `mf` | 1.32 | 1.32 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=60` | `mf` | 1.365 | 1.365 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=70` | `mf` | 1.41 | 1.41 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=80` | `mf` | 1.44 | 1.44 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=100` | `mf` | 1.48 | 1.48 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=5/xr=120` | `mf` | 1.513 | 1.513 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=15` | `mf` | 1.02 | 1.02 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=17` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=20` | `mf` | 1.07 | 1.07 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=25` | `mf` | 1.12 | 1.12 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=30` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=35` | `mf` | 1.2075 | 1.207 | 5.000e-04 | 0.041% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=40` | `mf` | 1.245 | 1.245 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=45` | `mf` | 1.2825 | 1.283 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=50` | `mf` | 1.32 | 1.32 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=60` | `mf` | 1.365 | 1.365 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=70` | `mf` | 1.41 | 1.41 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=80` | `mf` | 1.44 | 1.44 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=100` | `mf` | 1.48 | 1.48 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=6/xr=120` | `mf` | 1.513 | 1.513 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=15` | `mf` | 1.02 | 1.02 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=17` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=20` | `mf` | 1.07 | 1.07 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=25` | `mf` | 1.12 | 1.12 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=30` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=35` | `mf` | 1.2075 | 1.207 | 5.000e-04 | 0.041% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=40` | `mf` | 1.245 | 1.245 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=45` | `mf` | 1.2825 | 1.283 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=50` | `mf` | 1.32 | 1.32 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=60` | `mf` | 1.365 | 1.365 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=70` | `mf` | 1.41 | 1.41 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=80` | `mf` | 1.44 | 1.44 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=100` | `mf` | 1.48 | 1.48 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=8/xr=120` | `mf` | 1.513 | 1.513 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=25` | `mf` | 1.05 | 1.05 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=30` | `mf` | 1.094 | 1.094 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=35` | `mf` | 1.1165 | 1.117 | 5.000e-04 | 0.045% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=40` | `mf` | 1.139 | 1.139 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=45` | `mf` | 1.1585 | 1.158 | 5.000e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=50` | `mf` | 1.178 | 1.178 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=60` | `mf` | 1.206 | 1.206 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=70` | `mf` | 1.217 | 1.217 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=80` | `mf` | 1.228 | 1.228 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.5/xr=120` | `mf` | 1.257 | 1.257 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=17` | `mf` | 1.018 | 1.018 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=20` | `mf` | 1.045 | 1.045 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=25` | `mf` | 1.086 | 1.086 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=30` | `mf` | 1.128 | 1.128 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=35` | `mf` | 1.161 | 1.161 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=40` | `mf` | 1.194 | 1.194 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=45` | `mf` | 1.2165 | 1.217 | 5.000e-04 | 0.041% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=50` | `mf` | 1.239 | 1.239 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=60` | `mf` | 1.267 | 1.267 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=70` | `mf` | 1.283 | 1.283 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=80` | `mf` | 1.294 | 1.294 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=100` | `mf` | 1.317 | 1.317 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2/xr=120` | `mf` | 1.328 | 1.328 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=17` | `mf` | 1.022 | 1.022 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=20` | `mf` | 1.055 | 1.055 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=25` | `mf` | 1.097 | 1.097 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=30` | `mf` | 1.139 | 1.139 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=35` | `mf` | 1.1695 | 1.17 | 5.000e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=40` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=45` | `mf` | 1.228 | 1.228 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=50` | `mf` | 1.256 | 1.256 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=60` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=70` | `mf` | 1.328 | 1.328 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=80` | `mf` | 1.346 | 1.346 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=100` | `mf` | 1.383 | 1.383 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3/xr=120` | `mf` | 1.398 | 1.398 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=12` | `mf` | 1.017 | 1.017 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=15` | `mf` | 1.041 | 1.041 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=17` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=20` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=25` | `mf` | 1.122 | 1.122 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=30` | `mf` | 1.161 | 1.161 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=35` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=40` | `mf` | 1.239 | 1.239 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=45` | `mf` | 1.2695 | 1.27 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=50` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=60` | `mf` | 1.344 | 1.344 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=70` | `mf` | 1.378 | 1.378 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=80` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=100` | `mf` | 1.444 | 1.444 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4/xr=120` | `mf` | 1.474 | 1.474 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=12` | `mf` | 1.017 | 1.017 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=15` | `mf` | 1.041 | 1.041 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=17` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=20` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=25` | `mf` | 1.122 | 1.122 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=30` | `mf` | 1.161 | 1.161 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=35` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=40` | `mf` | 1.239 | 1.239 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=45` | `mf` | 1.2695 | 1.27 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=50` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=60` | `mf` | 1.344 | 1.344 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=70` | `mf` | 1.378 | 1.378 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=80` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=100` | `mf` | 1.444 | 1.444 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=5/xr=120` | `mf` | 1.474 | 1.474 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=12` | `mf` | 1.017 | 1.017 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=15` | `mf` | 1.041 | 1.041 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=17` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=20` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=25` | `mf` | 1.122 | 1.122 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=30` | `mf` | 1.161 | 1.161 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=35` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=40` | `mf` | 1.239 | 1.239 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=45` | `mf` | 1.2695 | 1.27 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=50` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=60` | `mf` | 1.344 | 1.344 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=70` | `mf` | 1.378 | 1.378 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=80` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=100` | `mf` | 1.444 | 1.444 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=6/xr=120` | `mf` | 1.474 | 1.474 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=12` | `mf` | 1.017 | 1.017 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=15` | `mf` | 1.041 | 1.041 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=17` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=20` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=25` | `mf` | 1.122 | 1.122 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=30` | `mf` | 1.161 | 1.161 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=35` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=40` | `mf` | 1.239 | 1.239 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=45` | `mf` | 1.2695 | 1.27 | 5.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=50` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=60` | `mf` | 1.344 | 1.344 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=70` | `mf` | 1.378 | 1.378 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=80` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=100` | `mf` | 1.444 | 1.444 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=8/xr=120` | `mf` | 1.474 | 1.474 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=2` | `mf` | 1.022 | 1.022 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=5` | `mf` | 1.062 | 1.062 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=8` | `mf` | 1.112 | 1.112 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=10` | `mf` | 1.145 | 1.145 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=12` | `mf` | 1.178 | 1.178 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=15` | `mf` | 1.227 | 1.227 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=17` | `mf` | 1.253 | 1.253 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=20` | `mf` | 1.29 | 1.29 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=25` | `mf` | 1.332 | 1.332 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=30` | `mf` | 1.375 | 1.375 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=35` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=40` | `mf` | 1.425 | 1.425 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=45` | `mf` | 1.44 | 1.44 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=50` | `mf` | 1.455 | 1.455 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=60` | `mf` | 1.467 | 1.467 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=70` | `mf` | 1.48 | 1.48 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=80` | `mf` | 1.486 | 1.486 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=100` | `mf` | 1.497 | 1.497 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.5/xr=120` | `mf` | 1.508 | 1.508 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=5` | `mf` | 1.015 | 1.015 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=8` | `mf` | 1.048 | 1.048 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=10` | `mf` | 1.07 | 1.07 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=12` | `mf` | 1.092 | 1.092 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=15` | `mf` | 1.125 | 1.125 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=17` | `mf` | 1.147 | 1.147 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=20` | `mf` | 1.18 | 1.18 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=25` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=30` | `mf` | 1.28 | 1.28 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=35` | `mf` | 1.31 | 1.31 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=40` | `mf` | 1.34 | 1.34 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=45` | `mf` | 1.36 | 1.36 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=50` | `mf` | 1.38 | 1.38 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=60` | `mf` | 1.4 | 1.4 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=70` | `mf` | 1.42 | 1.42 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=80` | `mf` | 1.426 | 1.426 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=100` | `mf` | 1.439 | 1.439 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2/xr=120` | `mf` | 1.451 | 1.451 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=15` | `mf` | 1.022 | 1.022 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=17` | `mf` | 1.036 | 1.036 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=20` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=25` | `mf` | 1.094 | 1.094 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=30` | `mf` | 1.13 | 1.13 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=35` | `mf` | 1.155 | 1.155 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=40` | `mf` | 1.18 | 1.18 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=45` | `mf` | 1.205 | 1.205 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=50` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=60` | `mf` | 1.28 | 1.28 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=70` | `mf` | 1.3 | 1.3 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=80` | `mf` | 1.313 | 1.313 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=100` | `mf` | 1.34 | 1.34 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3/xr=120` | `mf` | 1.356 | 1.356 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=25` | `mf` | 1.015 | 1.015 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=30` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=35` | `mf` | 1.065 | 1.065 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=40` | `mf` | 1.09 | 1.09 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=45` | `mf` | 1.115 | 1.115 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=50` | `mf` | 1.14 | 1.14 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=60` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=80` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4/xr=120` | `mf` | 1.262 | 1.262 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=25` | `mf` | 1.015 | 1.015 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=30` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=35` | `mf` | 1.065 | 1.065 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=40` | `mf` | 1.09 | 1.09 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=45` | `mf` | 1.115 | 1.115 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=50` | `mf` | 1.14 | 1.14 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=60` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=80` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=5/xr=120` | `mf` | 1.262 | 1.262 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=25` | `mf` | 1.015 | 1.015 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=30` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=35` | `mf` | 1.065 | 1.065 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=40` | `mf` | 1.09 | 1.09 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=45` | `mf` | 1.115 | 1.115 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=50` | `mf` | 1.14 | 1.14 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=60` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=80` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=6/xr=120` | `mf` | 1.262 | 1.262 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=25` | `mf` | 1.015 | 1.015 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=30` | `mf` | 1.04 | 1.04 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=35` | `mf` | 1.065 | 1.065 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=40` | `mf` | 1.09 | 1.09 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=45` | `mf` | 1.115 | 1.115 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=50` | `mf` | 1.14 | 1.14 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=60` | `mf` | 1.17 | 1.17 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=80` | `mf` | 1.23 | 1.23 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=8/xr=120` | `mf` | 1.262 | 1.262 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=25` | `mf` | 1.028 | 1.028 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=30` | `mf` | 1.056 | 1.056 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=35` | `mf` | 1.075 | 1.075 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=40` | `mf` | 1.094 | 1.094 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=45` | `mf` | 1.1025 | 1.102 | 5.000e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=50` | `mf` | 1.111 | 1.111 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=60` | `mf` | 1.127 | 1.127 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=70` | `mf` | 1.139 | 1.139 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=80` | `mf` | 1.143 | 1.143 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=100` | `mf` | 1.15 | 1.15 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.5/xr=120` | `mf` | 1.154 | 1.154 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=25` | `mf` | 1.028 | 1.028 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=30` | `mf` | 1.067 | 1.067 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=35` | `mf` | 1.0865 | 1.086 | 5.000e-04 | 0.046% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=40` | `mf` | 1.106 | 1.106 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=45` | `mf` | 1.1195 | 1.119 | 5.000e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=50` | `mf` | 1.133 | 1.133 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=60` | `mf` | 1.156 | 1.156 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=70` | `mf` | 1.167 | 1.167 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=80` | `mf` | 1.175 | 1.175 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=100` | `mf` | 1.192 | 1.192 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2/xr=120` | `mf` | 1.208 | 1.208 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=30` | `mf` | 1.033 | 1.033 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=35` | `mf` | 1.058 | 1.058 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=40` | `mf` | 1.083 | 1.083 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=45` | `mf` | 1.1025 | 1.102 | 5.000e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=50` | `mf` | 1.122 | 1.122 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=60` | `mf` | 1.156 | 1.156 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=70` | `mf` | 1.183 | 1.183 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=80` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=100` | `mf` | 1.217 | 1.217 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3/xr=120` | `mf` | 1.227 | 1.227 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=30` | `mf` | 1.033 | 1.033 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=35` | `mf` | 1.061 | 1.061 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=40` | `mf` | 1.089 | 1.089 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=45` | `mf` | 1.111 | 1.111 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=50` | `mf` | 1.133 | 1.133 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=60` | `mf` | 1.172 | 1.172 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=80` | `mf` | 1.222 | 1.222 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4/xr=120` | `mf` | 1.257 | 1.257 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=30` | `mf` | 1.033 | 1.033 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=35` | `mf` | 1.061 | 1.061 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=40` | `mf` | 1.089 | 1.089 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=45` | `mf` | 1.111 | 1.111 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=50` | `mf` | 1.133 | 1.133 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=60` | `mf` | 1.172 | 1.172 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=80` | `mf` | 1.222 | 1.222 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=5/xr=120` | `mf` | 1.257 | 1.257 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=30` | `mf` | 1.033 | 1.033 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=35` | `mf` | 1.061 | 1.061 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=40` | `mf` | 1.089 | 1.089 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=45` | `mf` | 1.111 | 1.111 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=50` | `mf` | 1.133 | 1.133 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=60` | `mf` | 1.172 | 1.172 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=80` | `mf` | 1.222 | 1.222 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=6/xr=120` | `mf` | 1.257 | 1.257 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=2` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=5` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=8` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=10` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=12` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=15` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=17` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=20` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=30` | `mf` | 1.033 | 1.033 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=35` | `mf` | 1.061 | 1.061 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=40` | `mf` | 1.089 | 1.089 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=45` | `mf` | 1.111 | 1.111 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=50` | `mf` | 1.133 | 1.133 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=60` | `mf` | 1.172 | 1.172 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=70` | `mf` | 1.2 | 1.2 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=80` | `mf` | 1.222 | 1.222 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=100` | `mf` | 1.25 | 1.25 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=8/xr=120` | `mf` | 1.257 | 1.257 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=6.13` | `mf` | 1.03091 | 1.031 | 9.000e-05 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=6.13` | `lg_mf` | 1.03091 | 1.031 | 9.000e-05 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=7.25` | `mf` | 1.04225 | 1.042 | 2.500e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=7.25` | `lg_mf` | 1.04225 | 1.042 | 2.500e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=8.66` | `mf` | 1.0712 | 1.071 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=8.66` | `lg_mf` | 1.0712 | 1.071 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=10.13` | `mf` | 1.1016 | 1.101 | 6.000e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=10.13` | `lg_mf` | 1.1016 | 1.101 | 6.000e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=10.45` | `mf` | 1.108 | 1.108 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=10.45` | `lg_mf` | 1.108 | 1.108 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=12.7` | `mf` | 1.154 | 1.154 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=12.7` | `lg_mf` | 1.154 | 1.154 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=16.79` | `mf` | 1.2378 | 1.238 | 2.000e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=16.79` | `lg_mf` | 1.2378 | 1.238 | 2.000e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=19.32` | `mf` | 1.28972 | 1.29 | 2.800e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=19.32` | `lg_mf` | 1.28972 | 1.29 | 2.800e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=20.13` | `mf` | 1.3053 | 1.305 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=20.13` | `lg_mf` | 1.3053 | 1.305 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=29.07` | `mf` | 1.3917 | 1.392 | 3.000e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=29.07` | `lg_mf` | 1.3917 | 1.392 | 3.000e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=37.27` | `mf` | 1.460795 | 1.461 | 2.050e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=37.27` | `lg_mf` | 1.460795 | 1.461 | 2.050e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=41.49` | `mf` | 1.48896 | 1.489 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=41.49` | `lg_mf` | 1.48896 | 1.489 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=46.66` | `mf` | 1.50964 | 1.51 | 3.600e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=46.66` | `lg_mf` | 1.50964 | 1.51 | 3.600e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=50.49` | `mf` | 1.52447 | 1.524 | 4.700e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=50.49` | `lg_mf` | 1.52447 | 1.524 | 4.700e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=53.93` | `mf` | 1.533825 | 1.534 | 1.750e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=53.93` | `lg_mf` | 1.533825 | 1.534 | 1.750e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=55.06` | `mf` | 1.53718 | 1.538 | 8.200e-04 | 0.053% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=55.06` | `lg_mf` | 1.53718 | 1.538 | 8.200e-04 | 0.053% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=64.17` | `mf` | 1.563676 | 1.564 | 3.240e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=64.17` | `lg_mf` | 1.563676 | 1.564 | 3.240e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=67.68` | `mf` | 1.573504 | 1.574 | 4.960e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=67.68` | `lg_mf` | 1.573504 | 1.574 | 4.960e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=72.77` | `mf` | 1.583878 | 1.584 | 1.220e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=72.77` | `lg_mf` | 1.583878 | 1.584 | 1.220e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=78.99` | `mf` | 1.591788 | 1.592 | 2.120e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=78.99` | `lg_mf` | 1.591788 | 1.592 | 2.120e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=81.89` | `mf` | 1.595646 | 1.596 | 3.540e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=81.89` | `lg_mf` | 1.595646 | 1.596 | 3.540e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=103.62` | `mf` | 1.62262 | 1.623 | 3.800e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=103.62` | `lg_mf` | 1.62262 | 1.623 | 3.800e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=107.52` | `mf` | 1.62652 | 1.626 | 5.200e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=107.52` | `lg_mf` | 1.62652 | 1.626 | 5.200e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=118.54` | `mf` | 1.633416 | 1.634 | 5.840e-04 | 0.036% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=118.54` | `lg_mf` | 1.633416 | 1.634 | 5.840e-04 | 0.036% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=122.07` | `mf` | 1.635242 | 1.636 | 7.580e-04 | 0.046% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=1.7/xr=122.07` | `lg_mf` | 1.635242 | 1.636 | 7.580e-04 | 0.046% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=7.25` | `mf` | 1.00325 | 1.003 | 2.500e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=7.25` | `lg_mf` | 1.00325 | 1.003 | 2.500e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=8.66` | `mf` | 1.02224 | 1.022 | 2.400e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=8.66` | `lg_mf` | 1.02224 | 1.022 | 2.400e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=10.13` | `mf` | 1.04621 | 1.046 | 2.100e-04 | 0.020% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=10.13` | `lg_mf` | 1.04621 | 1.046 | 2.100e-04 | 0.020% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=10.45` | `mf` | 1.05165 | 1.051 | 6.500e-04 | 0.062% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=10.45` | `lg_mf` | 1.05165 | 1.051 | 6.500e-04 | 0.062% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=12.7` | `mf` | 1.0892 | 1.089 | 2.000e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=12.7` | `lg_mf` | 1.0892 | 1.089 | 2.000e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=16.79` | `mf` | 1.15843 | 1.158 | 4.300e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=16.79` | `lg_mf` | 1.15843 | 1.158 | 4.300e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=19.32` | `mf` | 1.20144 | 1.201 | 4.400e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=19.32` | `lg_mf` | 1.20144 | 1.201 | 4.400e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=20.13` | `mf` | 1.2143 | 1.214 | 3.000e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=20.13` | `lg_mf` | 1.2143 | 1.214 | 3.000e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=29.07` | `mf` | 1.3077 | 1.307 | 7.000e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=29.07` | `lg_mf` | 1.3077 | 1.307 | 7.000e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=37.27` | `mf` | 1.384065 | 1.384 | 6.500e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=37.27` | `lg_mf` | 1.384065 | 1.384 | 6.500e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=41.49` | `mf` | 1.41745 | 1.417 | 4.500e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=41.49` | `lg_mf` | 1.41745 | 1.417 | 4.500e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=46.66` | `mf` | 1.4433 | 1.443 | 3.000e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=46.66` | `lg_mf` | 1.4433 | 1.443 | 3.000e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=50.49` | `mf` | 1.46196 | 1.462 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=50.49` | `lg_mf` | 1.46196 | 1.462 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=53.93` | `mf` | 1.474755 | 1.475 | 2.450e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=53.93` | `lg_mf` | 1.474755 | 1.475 | 2.450e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=55.06` | `mf` | 1.47924 | 1.479 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=55.06` | `lg_mf` | 1.47924 | 1.479 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=64.17` | `mf` | 1.51468 | 1.515 | 3.200e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=64.17` | `lg_mf` | 1.51468 | 1.515 | 3.200e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=67.68` | `mf` | 1.526576 | 1.526 | 5.760e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=67.68` | `lg_mf` | 1.526576 | 1.526 | 5.760e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=72.77` | `mf` | 1.538432 | 1.539 | 5.680e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=72.77` | `lg_mf` | 1.538432 | 1.539 | 5.680e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=78.99` | `mf` | 1.549182 | 1.549 | 1.820e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=78.99` | `lg_mf` | 1.549182 | 1.549 | 1.820e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=81.89` | `mf` | 1.553646 | 1.553 | 6.460e-04 | 0.042% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=81.89` | `lg_mf` | 1.553646 | 1.553 | 6.460e-04 | 0.042% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=103.62` | `mf` | 1.583068 | 1.583 | 6.800e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=103.62` | `lg_mf` | 1.583068 | 1.583 | 6.800e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=107.52` | `mf` | 1.588528 | 1.589 | 4.720e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=107.52` | `lg_mf` | 1.588528 | 1.589 | 4.720e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=118.54` | `mf` | 1.599832 | 1.6 | 1.680e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=118.54` | `lg_mf` | 1.599832 | 1.6 | 1.680e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=122.07` | `mf` | 1.602656 | 1.603 | 3.440e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.3/xr=122.07` | `lg_mf` | 1.602656 | 1.603 | 3.440e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=7.25` | `mf` | 1.001 | 1.001 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=7.25` | `lg_mf` | 1.001 | 1.001 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=8.66` | `mf` | 1.00664 | 1.006 | 6.400e-04 | 0.064% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=8.66` | `lg_mf` | 1.00664 | 1.006 | 6.400e-04 | 0.064% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=10.13` | `mf` | 1.02269 | 1.022 | 6.900e-04 | 0.068% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=10.13` | `lg_mf` | 1.02269 | 1.022 | 6.900e-04 | 0.068% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=10.45` | `mf` | 1.02685 | 1.027 | 1.500e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=10.45` | `lg_mf` | 1.02685 | 1.027 | 1.500e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=12.7` | `mf` | 1.0561 | 1.056 | 1.000e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=12.7` | `lg_mf` | 1.0561 | 1.056 | 1.000e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=16.79` | `mf` | 1.10927 | 1.109 | 2.700e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=16.79` | `lg_mf` | 1.10927 | 1.109 | 2.700e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=19.32` | `mf` | 1.14216 | 1.142 | 1.600e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=19.32` | `lg_mf` | 1.14216 | 1.142 | 1.600e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=20.13` | `mf` | 1.15243 | 1.152 | 4.300e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=20.13` | `lg_mf` | 1.15243 | 1.152 | 4.300e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=29.07` | `mf` | 1.25177 | 1.252 | 2.300e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=29.07` | `lg_mf` | 1.25177 | 1.252 | 2.300e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=37.27` | `mf` | 1.32016 | 1.32 | 1.600e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=37.27` | `lg_mf` | 1.32016 | 1.32 | 1.600e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=41.49` | `mf` | 1.35243 | 1.352 | 4.300e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=41.49` | `lg_mf` | 1.35243 | 1.352 | 4.300e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=46.66` | `mf` | 1.38729 | 1.387 | 2.900e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=46.66` | `lg_mf` | 1.38729 | 1.387 | 2.900e-04 | 0.021% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=50.49` | `mf` | 1.412205 | 1.412 | 2.050e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=50.49` | `lg_mf` | 1.412205 | 1.412 | 2.050e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=53.93` | `mf` | 1.427685 | 1.427 | 6.850e-04 | 0.048% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=53.93` | `lg_mf` | 1.427685 | 1.427 | 6.850e-04 | 0.048% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=55.06` | `mf` | 1.43277 | 1.432 | 7.700e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=55.06` | `lg_mf` | 1.43277 | 1.432 | 7.700e-04 | 0.054% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=64.17` | `mf` | 1.473182 | 1.473 | 1.820e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=64.17` | `lg_mf` | 1.473182 | 1.473 | 1.820e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=67.68` | `mf` | 1.484504 | 1.484 | 5.040e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=67.68` | `lg_mf` | 1.484504 | 1.484 | 5.040e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=72.77` | `mf` | 1.497648 | 1.497 | 6.480e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=72.77` | `lg_mf` | 1.497648 | 1.497 | 6.480e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=78.99` | `mf` | 1.512576 | 1.512 | 5.760e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=78.99` | `lg_mf` | 1.512576 | 1.512 | 5.760e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=81.89` | `mf` | 1.517646 | 1.517 | 6.460e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=81.89` | `lg_mf` | 1.517646 | 1.517 | 6.460e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=103.62` | `mf` | 1.551792 | 1.552 | 2.080e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=103.62` | `lg_mf` | 1.551792 | 1.552 | 2.080e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=107.52` | `mf` | 1.558032 | 1.558 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=107.52` | `lg_mf` | 1.558032 | 1.558 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=118.54` | `mf` | 1.572248 | 1.572 | 2.480e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=118.54` | `lg_mf` | 1.572248 | 1.572 | 2.480e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=122.07` | `mf` | 1.57607 | 1.576 | 7.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=2.8/xr=122.07` | `lg_mf` | 1.57607 | 1.576 | 7.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=10.13` | `mf` | 1.00904 | 1.009 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=10.13` | `lg_mf` | 1.00904 | 1.009 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=10.45` | `mf` | 1.0116 | 1.012 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=10.45` | `lg_mf` | 1.0116 | 1.012 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=12.7` | `mf` | 1.0296 | 1.03 | 4.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=12.7` | `lg_mf` | 1.0296 | 1.03 | 4.000e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=16.79` | `mf` | 1.07369 | 1.074 | 3.100e-04 | 0.029% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=16.79` | `lg_mf` | 1.07369 | 1.074 | 3.100e-04 | 0.029% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=19.32` | `mf` | 1.10152 | 1.102 | 4.800e-04 | 0.044% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=19.32` | `lg_mf` | 1.10152 | 1.102 | 4.800e-04 | 0.044% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=20.13` | `mf` | 1.11043 | 1.11 | 4.300e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=20.13` | `lg_mf` | 1.11043 | 1.11 | 4.300e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=29.07` | `mf` | 1.20877 | 1.209 | 2.300e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=29.07` | `lg_mf` | 1.20877 | 1.209 | 2.300e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=37.27` | `mf` | 1.273525 | 1.274 | 4.750e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=37.27` | `lg_mf` | 1.273525 | 1.274 | 4.750e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=41.49` | `mf` | 1.305175 | 1.305 | 1.750e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=41.49` | `lg_mf` | 1.305175 | 1.305 | 1.750e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=46.66` | `mf` | 1.34395 | 1.344 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=46.66` | `lg_mf` | 1.34395 | 1.344 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=50.49` | `mf` | 1.371205 | 1.371 | 2.050e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=50.49` | `lg_mf` | 1.371205 | 1.371 | 2.050e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=53.93` | `mf` | 1.386685 | 1.387 | 3.150e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=53.93` | `lg_mf` | 1.386685 | 1.387 | 3.150e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=55.06` | `mf` | 1.3923 | 1.392 | 3.000e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=55.06` | `lg_mf` | 1.3923 | 1.392 | 3.000e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=64.17` | `mf` | 1.434182 | 1.434 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=64.17` | `lg_mf` | 1.434182 | 1.434 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=67.68` | `mf` | 1.446576 | 1.447 | 4.240e-04 | 0.029% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=67.68` | `lg_mf` | 1.446576 | 1.447 | 4.240e-04 | 0.029% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=72.77` | `mf` | 1.461756 | 1.462 | 2.440e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=72.77` | `lg_mf` | 1.461756 | 1.462 | 2.440e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=78.99` | `mf` | 1.479172 | 1.479 | 1.720e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=78.99` | `lg_mf` | 1.479172 | 1.479 | 1.720e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=81.89` | `mf` | 1.485402 | 1.485 | 4.020e-04 | 0.027% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=81.89` | `lg_mf` | 1.485402 | 1.485 | 4.020e-04 | 0.027% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=103.62` | `mf` | 1.523516 | 1.524 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=103.62` | `lg_mf` | 1.523516 | 1.524 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=107.52` | `mf` | 1.530536 | 1.531 | 4.640e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=107.52` | `lg_mf` | 1.530536 | 1.531 | 4.640e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=118.54` | `mf` | 1.545956 | 1.546 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=118.54` | `lg_mf` | 1.545956 | 1.546 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=122.07` | `mf` | 1.550484 | 1.55 | 4.840e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=3.3/xr=122.07` | `lg_mf` | 1.550484 | 1.55 | 4.840e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=16.79` | `mf` | 1.0379 | 1.038 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=16.79` | `lg_mf` | 1.0379 | 1.038 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=19.32` | `mf` | 1.0632 | 1.063 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=19.32` | `lg_mf` | 1.0632 | 1.063 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=20.13` | `mf` | 1.0713 | 1.071 | 3.000e-04 | 0.028% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=20.13` | `lg_mf` | 1.0713 | 1.071 | 3.000e-04 | 0.028% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=29.07` | `mf` | 1.1607 | 1.161 | 3.000e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=29.07` | `lg_mf` | 1.1607 | 1.161 | 3.000e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=37.27` | `mf` | 1.224525 | 1.225 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=37.27` | `lg_mf` | 1.224525 | 1.225 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=41.49` | `mf` | 1.256175 | 1.256 | 1.750e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=41.49` | `lg_mf` | 1.256175 | 1.256 | 1.750e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=46.66` | `mf` | 1.29495 | 1.295 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=46.66` | `lg_mf` | 1.29495 | 1.295 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=50.49` | `mf` | 1.322205 | 1.322 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=50.49` | `lg_mf` | 1.322205 | 1.322 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=53.93` | `mf` | 1.337685 | 1.338 | 3.150e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=53.93` | `lg_mf` | 1.337685 | 1.338 | 3.150e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=55.06` | `mf` | 1.34277 | 1.343 | 2.300e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=55.06` | `lg_mf` | 1.34277 | 1.343 | 2.300e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=64.17` | `mf` | 1.384182 | 1.384 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=64.17` | `lg_mf` | 1.384182 | 1.384 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=67.68` | `mf` | 1.399792 | 1.4 | 2.080e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=67.68` | `lg_mf` | 1.399792 | 1.4 | 2.080e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=72.77` | `mf` | 1.41831 | 1.418 | 3.100e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=72.77` | `lg_mf` | 1.41831 | 1.418 | 3.100e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=78.99` | `mf` | 1.43697 | 1.437 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=78.99` | `lg_mf` | 1.43697 | 1.437 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=81.89` | `mf` | 1.44378 | 1.444 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=81.89` | `lg_mf` | 1.44378 | 1.444 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=103.62` | `mf` | 1.48724 | 1.487 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=103.62` | `lg_mf` | 1.48724 | 1.487 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=107.52` | `mf` | 1.49504 | 1.495 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=107.52` | `lg_mf` | 1.49504 | 1.495 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=118.54` | `mf` | 1.510956 | 1.511 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=118.54` | `lg_mf` | 1.510956 | 1.511 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=122.07` | `mf` | 1.515484 | 1.515 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=4.5/xr=122.07` | `lg_mf` | 1.515484 | 1.515 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=16.79` | `mf` | 1.0379 | 1.038 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=16.79` | `lg_mf` | 1.0379 | 1.038 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=19.32` | `mf` | 1.0632 | 1.063 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=19.32` | `lg_mf` | 1.0632 | 1.063 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=20.13` | `mf` | 1.0713 | 1.071 | 3.000e-04 | 0.028% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=20.13` | `lg_mf` | 1.0713 | 1.071 | 3.000e-04 | 0.028% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=29.07` | `mf` | 1.1607 | 1.161 | 3.000e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=29.07` | `lg_mf` | 1.1607 | 1.161 | 3.000e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=37.27` | `mf` | 1.224525 | 1.225 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=37.27` | `lg_mf` | 1.224525 | 1.225 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=41.49` | `mf` | 1.256175 | 1.256 | 1.750e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=41.49` | `lg_mf` | 1.256175 | 1.256 | 1.750e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=46.66` | `mf` | 1.29495 | 1.295 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=46.66` | `lg_mf` | 1.29495 | 1.295 | 5.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=50.49` | `mf` | 1.322205 | 1.322 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=50.49` | `lg_mf` | 1.322205 | 1.322 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=53.93` | `mf` | 1.337685 | 1.338 | 3.150e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=53.93` | `lg_mf` | 1.337685 | 1.338 | 3.150e-04 | 0.024% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=55.06` | `mf` | 1.34277 | 1.343 | 2.300e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=55.06` | `lg_mf` | 1.34277 | 1.343 | 2.300e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=64.17` | `mf` | 1.384182 | 1.384 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=64.17` | `lg_mf` | 1.384182 | 1.384 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=67.68` | `mf` | 1.399792 | 1.4 | 2.080e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=67.68` | `lg_mf` | 1.399792 | 1.4 | 2.080e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=72.77` | `mf` | 1.41831 | 1.418 | 3.100e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=72.77` | `lg_mf` | 1.41831 | 1.418 | 3.100e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=78.99` | `mf` | 1.43697 | 1.437 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=78.99` | `lg_mf` | 1.43697 | 1.437 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=81.89` | `mf` | 1.44378 | 1.444 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=81.89` | `lg_mf` | 1.44378 | 1.444 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=103.62` | `mf` | 1.48724 | 1.487 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=103.62` | `lg_mf` | 1.48724 | 1.487 | 2.400e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=107.52` | `mf` | 1.49504 | 1.495 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=107.52` | `lg_mf` | 1.49504 | 1.495 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=118.54` | `mf` | 1.510956 | 1.511 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=118.54` | `lg_mf` | 1.510956 | 1.511 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=122.07` | `mf` | 1.515484 | 1.515 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/total/cpt=7/xr=122.07` | `lg_mf` | 1.515484 | 1.515 | 4.840e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=16.79` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=19.32` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=20.13` | `mf` | 1.0013 | 1.001 | 3.000e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=20.13` | `lg_mf` | 1.0013 | 1.001 | 3.000e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=29.07` | `mf` | 1.08563 | 1.086 | 3.700e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=29.07` | `lg_mf` | 1.08563 | 1.086 | 3.700e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=37.27` | `mf` | 1.126715 | 1.127 | 2.850e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=37.27` | `lg_mf` | 1.126715 | 1.127 | 2.850e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=41.49` | `mf` | 1.14496 | 1.145 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=41.49` | `lg_mf` | 1.14496 | 1.145 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=46.66` | `mf` | 1.16464 | 1.165 | 3.600e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=46.66` | `lg_mf` | 1.16464 | 1.165 | 3.600e-04 | 0.031% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=50.49` | `mf` | 1.17947 | 1.179 | 4.700e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=50.49` | `lg_mf` | 1.17947 | 1.179 | 4.700e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=53.93` | `mf` | 1.188825 | 1.189 | 1.750e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=53.93` | `lg_mf` | 1.188825 | 1.189 | 1.750e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=55.06` | `mf` | 1.19218 | 1.192 | 1.800e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=55.06` | `lg_mf` | 1.19218 | 1.192 | 1.800e-04 | 0.015% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=64.17` | `mf` | 1.21017 | 1.211 | 8.300e-04 | 0.069% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=64.17` | `lg_mf` | 1.21017 | 1.211 | 8.300e-04 | 0.069% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=67.68` | `mf` | 1.214216 | 1.214 | 2.160e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=67.68` | `lg_mf` | 1.214216 | 1.214 | 2.160e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=72.77` | `mf` | 1.21977 | 1.22 | 2.300e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=72.77` | `lg_mf` | 1.21977 | 1.22 | 2.300e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=78.99` | `mf` | 1.226788 | 1.227 | 2.120e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=78.99` | `lg_mf` | 1.226788 | 1.227 | 2.120e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=81.89` | `mf` | 1.230268 | 1.23 | 2.680e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=81.89` | `lg_mf` | 1.230268 | 1.23 | 2.680e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=103.62` | `mf` | 1.251448 | 1.251 | 4.480e-04 | 0.036% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=103.62` | `lg_mf` | 1.251448 | 1.251 | 4.480e-04 | 0.036% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=107.52` | `mf` | 1.253008 | 1.253 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=107.52` | `lg_mf` | 1.253008 | 1.253 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=118.54` | `mf` | 1.256708 | 1.257 | 2.920e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=118.54` | `lg_mf` | 1.256708 | 1.257 | 2.920e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=122.07` | `mf` | 1.257828 | 1.258 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=1.7/xr=122.07` | `lg_mf` | 1.257828 | 1.258 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=16.79` | `mf` | 1.01711 | 1.017 | 1.100e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=16.79` | `lg_mf` | 1.01711 | 1.017 | 1.100e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=19.32` | `mf` | 1.0412 | 1.041 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=19.32` | `lg_mf` | 1.0412 | 1.041 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=20.13` | `mf` | 1.04904 | 1.049 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=20.13` | `lg_mf` | 1.04904 | 1.049 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=29.07` | `mf` | 1.12356 | 1.124 | 4.400e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=29.07` | `lg_mf` | 1.12356 | 1.124 | 4.400e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=37.27` | `mf` | 1.178255 | 1.178 | 2.550e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=37.27` | `lg_mf` | 1.178255 | 1.178 | 2.550e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=41.49` | `mf` | 1.202705 | 1.203 | 2.950e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=41.49` | `lg_mf` | 1.202705 | 1.203 | 2.950e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=46.66` | `mf` | 1.22797 | 1.228 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=46.66` | `lg_mf` | 1.22797 | 1.228 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=50.49` | `mf` | 1.245715 | 1.246 | 2.850e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=50.49` | `lg_mf` | 1.245715 | 1.246 | 2.850e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=53.93` | `mf` | 1.25679 | 1.257 | 2.100e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=53.93` | `lg_mf` | 1.25679 | 1.257 | 2.100e-04 | 0.017% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=55.06` | `mf` | 1.26071 | 1.261 | 2.900e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=55.06` | `lg_mf` | 1.26071 | 1.261 | 2.900e-04 | 0.023% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=64.17` | `mf` | 1.28534 | 1.285 | 3.400e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=64.17` | `lg_mf` | 1.28534 | 1.285 | 3.400e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=67.68` | `mf` | 1.291824 | 1.292 | 1.760e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=67.68` | `lg_mf` | 1.291824 | 1.292 | 1.760e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=72.77` | `mf` | 1.299878 | 1.3 | 1.220e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=72.77` | `lg_mf` | 1.299878 | 1.3 | 1.220e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=78.99` | `mf` | 1.308586 | 1.309 | 4.140e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=78.99` | `lg_mf` | 1.308586 | 1.309 | 4.140e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=81.89` | `mf` | 1.312646 | 1.312 | 6.460e-04 | 0.049% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=81.89` | `lg_mf` | 1.312646 | 1.312 | 6.460e-04 | 0.049% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=103.62` | `mf` | 1.339172 | 1.339 | 1.720e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=103.62` | `lg_mf` | 1.339172 | 1.339 | 1.720e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=107.52` | `mf` | 1.341512 | 1.341 | 5.120e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=107.52` | `lg_mf` | 1.341512 | 1.341 | 5.120e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=118.54` | `mf` | 1.348124 | 1.348 | 1.240e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=118.54` | `lg_mf` | 1.348124 | 1.348 | 1.240e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=122.07` | `mf` | 1.350242 | 1.35 | 2.420e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.3/xr=122.07` | `lg_mf` | 1.350242 | 1.35 | 2.420e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=16.79` | `mf` | 1.0189 | 1.019 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=16.79` | `lg_mf` | 1.0189 | 1.019 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=19.32` | `mf` | 1.04552 | 1.046 | 4.800e-04 | 0.046% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=19.32` | `lg_mf` | 1.04552 | 1.046 | 4.800e-04 | 0.046% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=20.13` | `mf` | 1.05404 | 1.054 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=20.13` | `lg_mf` | 1.05404 | 1.054 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=29.07` | `mf` | 1.12863 | 1.129 | 3.700e-04 | 0.033% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=29.07` | `lg_mf` | 1.12863 | 1.129 | 3.700e-04 | 0.033% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=37.27` | `mf` | 1.18162 | 1.182 | 3.800e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=37.27` | `lg_mf` | 1.18162 | 1.182 | 3.800e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=41.49` | `mf` | 1.207195 | 1.207 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=41.49` | `lg_mf` | 1.207195 | 1.207 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=46.66` | `mf` | 1.23463 | 1.235 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=46.66` | `lg_mf` | 1.23463 | 1.235 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=50.49` | `mf` | 1.25496 | 1.255 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=50.49` | `lg_mf` | 1.25496 | 1.255 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=53.93` | `mf` | 1.26872 | 1.269 | 2.800e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=53.93` | `lg_mf` | 1.26872 | 1.269 | 2.800e-04 | 0.022% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=55.06` | `mf` | 1.27324 | 1.273 | 2.400e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=55.06` | `lg_mf` | 1.27324 | 1.273 | 2.400e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=64.17` | `mf` | 1.303842 | 1.304 | 1.580e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=64.17` | `lg_mf` | 1.303842 | 1.304 | 1.580e-04 | 0.012% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=67.68` | `mf` | 1.312968 | 1.313 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=67.68` | `lg_mf` | 1.312968 | 1.313 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=72.77` | `mf` | 1.323432 | 1.324 | 5.680e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=72.77` | `lg_mf` | 1.323432 | 1.324 | 5.680e-04 | 0.043% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=78.99` | `mf` | 1.334182 | 1.334 | 1.820e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=78.99` | `lg_mf` | 1.334182 | 1.334 | 1.820e-04 | 0.014% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=81.89` | `mf` | 1.339024 | 1.339 | 2.400e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=81.89` | `lg_mf` | 1.339024 | 1.339 | 2.400e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=103.62` | `mf` | 1.372172 | 1.372 | 1.720e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=103.62` | `lg_mf` | 1.372172 | 1.372 | 1.720e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=107.52` | `mf` | 1.375016 | 1.375 | 1.600e-05 | 0.001% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=107.52` | `lg_mf` | 1.375016 | 1.375 | 1.600e-05 | 0.001% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=118.54` | `mf` | 1.383124 | 1.383 | 1.240e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=118.54` | `lg_mf` | 1.383124 | 1.383 | 1.240e-04 | 0.009% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=122.07` | `mf` | 1.385656 | 1.386 | 3.440e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=2.8/xr=122.07` | `lg_mf` | 1.385656 | 1.386 | 3.440e-04 | 0.025% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=10.13` | `mf` | 1.00026 | 1 | 2.600e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=10.13` | `lg_mf` | 1.00026 | 1 | 2.600e-04 | 0.026% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=10.45` | `mf` | 1.0009 | 1.001 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=10.45` | `lg_mf` | 1.0009 | 1.001 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=12.7` | `mf` | 1.0064 | 1.007 | 6.000e-04 | 0.060% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=12.7` | `lg_mf` | 1.0064 | 1.007 | 6.000e-04 | 0.060% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=16.79` | `mf` | 1.0309 | 1.031 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=16.79` | `lg_mf` | 1.0309 | 1.031 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=19.32` | `mf` | 1.0562 | 1.056 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=19.32` | `lg_mf` | 1.0562 | 1.056 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=20.13` | `mf` | 1.06417 | 1.064 | 1.700e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=20.13` | `lg_mf` | 1.06417 | 1.064 | 1.700e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=29.07` | `mf` | 1.13763 | 1.138 | 3.700e-04 | 0.033% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=29.07` | `lg_mf` | 1.13763 | 1.138 | 3.700e-04 | 0.033% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=37.27` | `mf` | 1.193255 | 1.194 | 7.450e-04 | 0.062% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=37.27` | `lg_mf` | 1.193255 | 1.194 | 7.450e-04 | 0.062% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=41.49` | `mf` | 1.220195 | 1.22 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=41.49` | `lg_mf` | 1.220195 | 1.22 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=46.66` | `mf` | 1.24996 | 1.25 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=46.66` | `lg_mf` | 1.24996 | 1.25 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=50.49` | `mf` | 1.271205 | 1.271 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=50.49` | `lg_mf` | 1.271205 | 1.271 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=53.93` | `mf` | 1.286685 | 1.286 | 6.850e-04 | 0.053% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=53.93` | `lg_mf` | 1.286685 | 1.286 | 6.850e-04 | 0.053% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=55.06` | `mf` | 1.29177 | 1.291 | 7.700e-04 | 0.060% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=55.06` | `lg_mf` | 1.29177 | 1.291 | 7.700e-04 | 0.060% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=64.17` | `mf` | 1.32551 | 1.326 | 4.900e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=64.17` | `lg_mf` | 1.32551 | 1.326 | 4.900e-04 | 0.037% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=67.68` | `mf` | 1.33604 | 1.336 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=67.68` | `lg_mf` | 1.33604 | 1.336 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=72.77` | `mf` | 1.34854 | 1.348 | 5.400e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=72.77` | `lg_mf` | 1.34854 | 1.348 | 5.400e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=78.99` | `mf` | 1.360182 | 1.36 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=78.99` | `lg_mf` | 1.360182 | 1.36 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=81.89` | `mf` | 1.36578 | 1.366 | 2.200e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=81.89` | `lg_mf` | 1.36578 | 1.366 | 2.200e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=103.62` | `mf` | 1.40462 | 1.405 | 3.800e-04 | 0.027% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=103.62` | `lg_mf` | 1.40462 | 1.405 | 3.800e-04 | 0.027% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=107.52` | `mf` | 1.40852 | 1.409 | 4.800e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=107.52` | `lg_mf` | 1.40852 | 1.409 | 4.800e-04 | 0.034% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=118.54` | `mf` | 1.41954 | 1.42 | 4.600e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=118.54` | `lg_mf` | 1.41954 | 1.42 | 4.600e-04 | 0.032% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=122.07` | `mf` | 1.42307 | 1.423 | 7.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=3.3/xr=122.07` | `lg_mf` | 1.42307 | 1.423 | 7.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=10.13` | `mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=10.13` | `lg_mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=10.45` | `mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=10.45` | `lg_mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=12.7` | `mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=12.7` | `lg_mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=16.79` | `mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=16.79` | `lg_mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=19.32` | `mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=19.32` | `lg_mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=20.13` | `mf` | 1.08404 | 1.084 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=20.13` | `lg_mf` | 1.08404 | 1.084 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=29.07` | `mf` | 1.15356 | 1.154 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=29.07` | `lg_mf` | 1.15356 | 1.154 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=37.27` | `mf` | 1.217525 | 1.218 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=37.27` | `lg_mf` | 1.217525 | 1.218 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=41.49` | `mf` | 1.24794 | 1.248 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=41.49` | `lg_mf` | 1.24794 | 1.248 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=46.66` | `mf` | 1.27996 | 1.28 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=46.66` | `lg_mf` | 1.27996 | 1.28 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=50.49` | `mf` | 1.302205 | 1.302 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=50.49` | `lg_mf` | 1.302205 | 1.302 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=53.93` | `mf` | 1.317685 | 1.317 | 6.850e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=53.93` | `lg_mf` | 1.317685 | 1.317 | 6.850e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=55.06` | `mf` | 1.32224 | 1.322 | 2.400e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=55.06` | `lg_mf` | 1.32224 | 1.322 | 2.400e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=64.17` | `mf` | 1.358178 | 1.358 | 1.780e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=64.17` | `lg_mf` | 1.358178 | 1.358 | 1.780e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=67.68` | `mf` | 1.370112 | 1.37 | 1.120e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=67.68` | `lg_mf` | 1.370112 | 1.37 | 1.120e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=72.77` | `mf` | 1.384094 | 1.384 | 9.400e-05 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=72.77` | `lg_mf` | 1.384094 | 1.384 | 9.400e-05 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=78.99` | `mf` | 1.397778 | 1.398 | 2.220e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=78.99` | `lg_mf` | 1.397778 | 1.398 | 2.220e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=81.89` | `mf` | 1.404158 | 1.404 | 1.580e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=81.89` | `lg_mf` | 1.404158 | 1.404 | 1.580e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=103.62` | `mf` | 1.449068 | 1.449 | 6.800e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=103.62` | `lg_mf` | 1.449068 | 1.449 | 6.800e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=107.52` | `mf` | 1.455032 | 1.455 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=107.52` | `lg_mf` | 1.455032 | 1.455 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=118.54` | `mf` | 1.471956 | 1.472 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=118.54` | `lg_mf` | 1.471956 | 1.472 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=122.07` | `mf` | 1.476898 | 1.477 | 1.020e-04 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=4.5/xr=122.07` | `lg_mf` | 1.476898 | 1.477 | 1.020e-04 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=10.13` | `mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=10.13` | `lg_mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=10.45` | `mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=10.45` | `lg_mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=12.7` | `mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=12.7` | `lg_mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=16.79` | `mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=16.79` | `lg_mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=19.32` | `mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=19.32` | `lg_mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=20.13` | `mf` | 1.08404 | 1.084 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=20.13` | `lg_mf` | 1.08404 | 1.084 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=29.07` | `mf` | 1.15356 | 1.154 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=29.07` | `lg_mf` | 1.15356 | 1.154 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=37.27` | `mf` | 1.217525 | 1.218 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=37.27` | `lg_mf` | 1.217525 | 1.218 | 4.750e-04 | 0.039% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=41.49` | `mf` | 1.24794 | 1.248 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=41.49` | `lg_mf` | 1.24794 | 1.248 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=46.66` | `mf` | 1.27996 | 1.28 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=46.66` | `lg_mf` | 1.27996 | 1.28 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=50.49` | `mf` | 1.302205 | 1.302 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=50.49` | `lg_mf` | 1.302205 | 1.302 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=53.93` | `mf` | 1.317685 | 1.317 | 6.850e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=53.93` | `lg_mf` | 1.317685 | 1.317 | 6.850e-04 | 0.052% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=55.06` | `mf` | 1.32224 | 1.322 | 2.400e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=55.06` | `lg_mf` | 1.32224 | 1.322 | 2.400e-04 | 0.018% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=64.17` | `mf` | 1.358178 | 1.358 | 1.780e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=64.17` | `lg_mf` | 1.358178 | 1.358 | 1.780e-04 | 0.013% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=67.68` | `mf` | 1.370112 | 1.37 | 1.120e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=67.68` | `lg_mf` | 1.370112 | 1.37 | 1.120e-04 | 0.008% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=72.77` | `mf` | 1.384094 | 1.384 | 9.400e-05 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=72.77` | `lg_mf` | 1.384094 | 1.384 | 9.400e-05 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=78.99` | `mf` | 1.397778 | 1.398 | 2.220e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=78.99` | `lg_mf` | 1.397778 | 1.398 | 2.220e-04 | 0.016% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=81.89` | `mf` | 1.404158 | 1.404 | 1.580e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=81.89` | `lg_mf` | 1.404158 | 1.404 | 1.580e-04 | 0.011% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=103.62` | `mf` | 1.449068 | 1.449 | 6.800e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=103.62` | `lg_mf` | 1.449068 | 1.449 | 6.800e-05 | 0.005% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=107.52` | `mf` | 1.455032 | 1.455 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=107.52` | `lg_mf` | 1.455032 | 1.455 | 3.200e-05 | 0.002% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=118.54` | `mf` | 1.471956 | 1.472 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=118.54` | `lg_mf` | 1.471956 | 1.472 | 4.400e-05 | 0.003% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=122.07` | `mf` | 1.476898 | 1.477 | 1.020e-04 | 0.007% | 0.003 abs | PASS |
| `remote_dc_only/symmetrical/cpt=7/xr=122.07` | `lg_mf` | 1.476898 | 1.477 | 1.020e-04 | 0.007% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=6.13` | `mf` | 1.05982 | 1.06 | 1.800e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=6.13` | `lg_mf` | 1.06547 | 1.065 | 4.700e-04 | 0.044% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=7.25` | `mf` | 1.0755 | 1.076 | 5.000e-04 | 0.046% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=7.25` | `lg_mf` | 1.0865 | 1.086 | 5.000e-04 | 0.046% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=8.66` | `mf` | 1.0959 | 1.096 | 1.000e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=8.66` | `lg_mf` | 1.11254 | 1.113 | 4.600e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=10.13` | `mf` | 1.11682 | 1.117 | 1.800e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=10.13` | `lg_mf` | 1.14047 | 1.14 | 4.700e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=10.45` | `mf` | 1.1213 | 1.121 | 3.000e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=10.45` | `lg_mf` | 1.14655 | 1.146 | 5.500e-04 | 0.048% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=12.7` | `mf` | 1.1538 | 1.154 | 2.000e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=12.7` | `lg_mf` | 1.1886 | 1.189 | 4.000e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=16.79` | `mf` | 1.20748 | 1.208 | 5.200e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=16.79` | `lg_mf` | 1.25527 | 1.255 | 2.700e-04 | 0.022% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=19.32` | `mf` | 1.23784 | 1.238 | 1.600e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=19.32` | `lg_mf` | 1.28716 | 1.287 | 1.600e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=20.13` | `mf` | 1.24717 | 1.247 | 1.700e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=20.13` | `lg_mf` | 1.29717 | 1.297 | 1.700e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=29.07` | `mf` | 1.32863 | 1.329 | 3.700e-04 | 0.028% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=29.07` | `lg_mf` | 1.37563 | 1.376 | 3.700e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=37.27` | `mf` | 1.375985 | 1.376 | 1.500e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=37.27` | `lg_mf` | 1.42862 | 1.428 | 6.200e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=41.49` | `mf` | 1.396215 | 1.396 | 2.150e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=41.49` | `lg_mf` | 1.450215 | 1.45 | 2.150e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=46.66` | `mf` | 1.41331 | 1.414 | 6.900e-04 | 0.049% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=46.66` | `lg_mf` | 1.46831 | 1.469 | 6.900e-04 | 0.047% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=50.49` | `mf` | 1.425735 | 1.426 | 2.650e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=50.49` | `lg_mf` | 1.482715 | 1.482 | 7.150e-04 | 0.048% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=53.93` | `mf` | 1.430895 | 1.431 | 1.050e-04 | 0.007% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=53.93` | `lg_mf` | 1.494755 | 1.494 | 7.550e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=55.06` | `mf` | 1.43259 | 1.433 | 4.100e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=55.06` | `lg_mf` | 1.49871 | 1.498 | 7.100e-04 | 0.047% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=64.17` | `mf` | 1.446838 | 1.447 | 1.620e-04 | 0.011% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=64.17` | `lg_mf` | 1.521838 | 1.522 | 1.620e-04 | 0.011% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=67.68` | `mf` | 1.452288 | 1.452 | 2.880e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=67.68` | `lg_mf` | 1.527288 | 1.528 | 7.120e-04 | 0.047% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=72.77` | `mf` | 1.457662 | 1.458 | 3.380e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=72.77` | `lg_mf` | 1.534878 | 1.535 | 1.220e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=78.99` | `mf` | 1.461394 | 1.461 | 3.940e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=78.99` | `lg_mf` | 1.544384 | 1.544 | 3.840e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=81.89` | `mf` | 1.463134 | 1.463 | 1.340e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=81.89` | `lg_mf` | 1.548646 | 1.549 | 3.540e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=103.62` | `mf` | 1.476172 | 1.476 | 1.720e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=103.62` | `lg_mf` | 1.563724 | 1.564 | 2.760e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=107.52` | `mf` | 1.478512 | 1.478 | 5.120e-04 | 0.035% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=107.52` | `lg_mf` | 1.564504 | 1.565 | 4.960e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=118.54` | `mf` | 1.484124 | 1.485 | 8.760e-04 | 0.059% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=118.54` | `lg_mf` | 1.566708 | 1.567 | 2.920e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=122.07` | `mf` | 1.486242 | 1.487 | 7.580e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=1.7/xr=122.07` | `lg_mf` | 1.567828 | 1.568 | 1.720e-04 | 0.011% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=6.13` | `mf` | 1.01904 | 1.019 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=6.13` | `lg_mf` | 1.0253 | 1.025 | 3.000e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=7.25` | `mf` | 1.028 | 1.028 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=7.25` | `lg_mf` | 1.03725 | 1.037 | 2.500e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=8.66` | `mf` | 1.03862 | 1.039 | 3.800e-04 | 0.037% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=8.66` | `lg_mf` | 1.05492 | 1.055 | 8.000e-05 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=10.13` | `mf` | 1.05004 | 1.05 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=10.13` | `lg_mf` | 1.07369 | 1.074 | 3.100e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=10.45` | `mf` | 1.0526 | 1.052 | 6.000e-04 | 0.057% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=10.45` | `lg_mf` | 1.07785 | 1.078 | 1.500e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=12.7` | `mf` | 1.071 | 1.071 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=12.7` | `lg_mf` | 1.1061 | 1.106 | 1.000e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=16.79` | `mf` | 1.1119 | 1.112 | 1.000e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=16.79` | `lg_mf` | 1.15827 | 1.158 | 2.700e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=19.32` | `mf` | 1.1362 | 1.137 | 8.000e-04 | 0.070% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=19.32` | `lg_mf` | 1.19016 | 1.19 | 1.600e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=20.13` | `mf` | 1.14417 | 1.145 | 8.300e-04 | 0.072% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=20.13` | `lg_mf` | 1.20017 | 1.2 | 1.700e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=29.07` | `mf` | 1.22663 | 1.226 | 6.300e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=29.07` | `lg_mf` | 1.2877 | 1.288 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=37.27` | `mf` | 1.27662 | 1.276 | 6.200e-04 | 0.049% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=37.27` | `lg_mf` | 1.34789 | 1.348 | 1.100e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=41.49` | `mf` | 1.298705 | 1.298 | 7.050e-04 | 0.054% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=41.49` | `lg_mf` | 1.373705 | 1.373 | 7.050e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=46.66` | `mf` | 1.32064 | 1.321 | 3.600e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=46.66` | `lg_mf` | 1.39564 | 1.396 | 3.600e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=50.49` | `mf` | 1.33647 | 1.336 | 4.700e-04 | 0.035% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=50.49` | `lg_mf` | 1.412205 | 1.412 | 2.050e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=53.93` | `mf` | 1.34679 | 1.346 | 7.900e-04 | 0.059% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=53.93` | `lg_mf` | 1.42672 | 1.427 | 2.800e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=55.06` | `mf` | 1.34965 | 1.35 | 3.500e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=55.06` | `lg_mf` | 1.43177 | 1.432 | 2.300e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=64.17` | `mf` | 1.37234 | 1.372 | 3.400e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=64.17` | `lg_mf` | 1.462174 | 1.463 | 8.260e-04 | 0.056% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=67.68` | `mf` | 1.37936 | 1.379 | 3.600e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=67.68` | `lg_mf` | 1.470432 | 1.471 | 5.680e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=72.77` | `mf` | 1.386216 | 1.386 | 2.160e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=72.77` | `lg_mf` | 1.48154 | 1.482 | 4.600e-04 | 0.031% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=78.99` | `mf` | 1.391192 | 1.392 | 8.080e-04 | 0.058% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=78.99` | `lg_mf` | 1.49398 | 1.494 | 2.000e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=81.89` | `mf` | 1.39389 | 1.394 | 1.100e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=81.89` | `lg_mf` | 1.49978 | 1.5 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=103.62` | `mf` | 1.411896 | 1.412 | 1.040e-04 | 0.007% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=103.62` | `lg_mf` | 1.518724 | 1.519 | 2.760e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=107.52` | `mf` | 1.414512 | 1.414 | 5.120e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=107.52` | `lg_mf` | 1.519504 | 1.52 | 4.960e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=118.54` | `mf` | 1.421832 | 1.422 | 1.680e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=118.54` | `lg_mf` | 1.522416 | 1.522 | 4.160e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=122.07` | `mf` | 1.424242 | 1.424 | 2.420e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.3/xr=122.07` | `lg_mf` | 1.523414 | 1.523 | 4.140e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=6.13` | `mf` | 1.00526 | 1.005 | 2.600e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=6.13` | `lg_mf` | 1.00752 | 1.007 | 5.200e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=7.25` | `mf` | 1.00775 | 1.008 | 2.500e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=7.25` | `lg_mf` | 1.0135 | 1.013 | 5.000e-04 | 0.049% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=8.66` | `mf` | 1.01132 | 1.011 | 3.200e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=8.66` | `lg_mf` | 1.02826 | 1.028 | 2.600e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=10.13` | `mf` | 1.01426 | 1.014 | 2.600e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=10.13` | `lg_mf` | 1.0433 | 1.043 | 3.000e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=10.45` | `mf` | 1.0149 | 1.015 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=10.45` | `lg_mf` | 1.0465 | 1.047 | 5.000e-04 | 0.048% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=12.7` | `mf` | 1.0236 | 1.024 | 4.000e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=12.7` | `lg_mf` | 1.07 | 1.07 | 2.220e-16 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=16.79` | `mf` | 1.05632 | 1.057 | 6.800e-04 | 0.064% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=16.79` | `lg_mf` | 1.11269 | 1.113 | 3.100e-04 | 0.028% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=19.32` | `mf` | 1.07656 | 1.077 | 4.400e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=19.32` | `lg_mf` | 1.1392 | 1.139 | 2.000e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=20.13` | `mf` | 1.08304 | 1.083 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=20.13` | `lg_mf` | 1.1473 | 1.147 | 3.000e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=29.07` | `mf` | 1.15256 | 1.153 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=29.07` | `lg_mf` | 1.2327 | 1.233 | 3.000e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=37.27` | `mf` | 1.197985 | 1.198 | 1.500e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=37.27` | `lg_mf` | 1.29289 | 1.293 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=41.49` | `mf` | 1.21945 | 1.219 | 4.500e-04 | 0.037% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=41.49` | `lg_mf` | 1.31945 | 1.319 | 4.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=46.66` | `mf` | 1.24397 | 1.244 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=46.66` | `lg_mf` | 1.34397 | 1.344 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=50.49` | `mf` | 1.262205 | 1.262 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=50.49` | `lg_mf` | 1.36245 | 1.362 | 4.500e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=53.93` | `mf` | 1.277685 | 1.277 | 6.850e-04 | 0.054% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=53.93` | `lg_mf` | 1.378685 | 1.379 | 3.150e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=55.06` | `mf` | 1.28224 | 1.282 | 2.400e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=55.06` | `lg_mf` | 1.3843 | 1.384 | 3.000e-04 | 0.022% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=64.17` | `mf` | 1.31234 | 1.312 | 3.400e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=64.17` | `lg_mf` | 1.419676 | 1.42 | 3.240e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=67.68` | `mf` | 1.31936 | 1.319 | 3.600e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=67.68` | `lg_mf` | 1.429504 | 1.43 | 4.960e-04 | 0.035% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=72.77` | `mf` | 1.327324 | 1.327 | 3.240e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=72.77` | `lg_mf` | 1.44154 | 1.442 | 4.600e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=78.99` | `mf` | 1.334788 | 1.335 | 2.120e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=78.99` | `lg_mf` | 1.45398 | 1.454 | 2.000e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=81.89` | `mf` | 1.338268 | 1.338 | 2.680e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=81.89` | `lg_mf` | 1.45978 | 1.46 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=103.62` | `mf` | 1.362896 | 1.363 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=103.62` | `lg_mf` | 1.479724 | 1.48 | 2.760e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=107.52` | `mf` | 1.365512 | 1.366 | 4.880e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=107.52` | `lg_mf` | 1.481008 | 1.481 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=118.54` | `mf` | 1.373832 | 1.374 | 1.680e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=118.54` | `lg_mf` | 1.484708 | 1.485 | 2.920e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=122.07` | `mf` | 1.376656 | 1.377 | 3.440e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=2.8/xr=122.07` | `lg_mf` | 1.485828 | 1.486 | 1.720e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=6.13` | `lg_mf` | 1.00013 | 1 | 1.300e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=7.25` | `lg_mf` | 1.00275 | 1.003 | 2.500e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=8.66` | `lg_mf` | 1.01196 | 1.012 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=10.13` | `lg_mf` | 1.02191 | 1.022 | 9.000e-05 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=10.45` | `lg_mf` | 1.02415 | 1.024 | 1.500e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=12.7` | `mf` | 1.0035 | 1.004 | 5.000e-04 | 0.050% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=12.7` | `lg_mf` | 1.0389 | 1.039 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=16.79` | `mf` | 1.02395 | 1.024 | 5.000e-05 | 0.005% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=16.79` | `lg_mf` | 1.07211 | 1.072 | 1.100e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=19.32` | `mf` | 1.0366 | 1.037 | 4.000e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=19.32` | `lg_mf` | 1.09488 | 1.095 | 1.200e-04 | 0.011% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=20.13` | `mf` | 1.04065 | 1.041 | 3.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=20.13` | `lg_mf` | 1.10204 | 1.102 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=29.07` | `mf` | 1.09649 | 1.097 | 5.100e-04 | 0.046% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=29.07` | `lg_mf` | 1.18063 | 1.181 | 3.700e-04 | 0.031% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=37.27` | `mf` | 1.13935 | 1.139 | 3.500e-04 | 0.031% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=37.27` | `lg_mf` | 1.24089 | 1.241 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=41.49` | `mf` | 1.16045 | 1.16 | 4.500e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=41.49` | `lg_mf` | 1.26745 | 1.268 | 5.500e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=46.66` | `mf` | 1.1863 | 1.186 | 3.000e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=46.66` | `lg_mf` | 1.2943 | 1.294 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=50.49` | `mf` | 1.205205 | 1.205 | 2.050e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=50.49` | `lg_mf` | 1.313695 | 1.314 | 3.050e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=53.93` | `mf` | 1.220685 | 1.22 | 6.850e-04 | 0.056% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=53.93` | `lg_mf` | 1.33165 | 1.332 | 3.500e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=55.06` | `mf` | 1.22524 | 1.225 | 2.400e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=55.06` | `lg_mf` | 1.3373 | 1.338 | 7.000e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=64.17` | `mf` | 1.256174 | 1.257 | 8.260e-04 | 0.066% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=64.17` | `lg_mf` | 1.376344 | 1.377 | 6.560e-04 | 0.048% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=67.68` | `mf` | 1.264432 | 1.265 | 5.680e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=67.68` | `lg_mf` | 1.388112 | 1.388 | 1.120e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=72.77` | `mf` | 1.274986 | 1.275 | 1.400e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=72.77` | `lg_mf` | 1.402648 | 1.402 | 6.480e-04 | 0.046% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=78.99` | `mf` | 1.286182 | 1.286 | 1.820e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=78.99` | `lg_mf` | 1.416778 | 1.417 | 2.220e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=81.89` | `mf` | 1.290268 | 1.291 | 7.320e-04 | 0.057% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=81.89` | `lg_mf` | 1.42278 | 1.423 | 2.200e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=103.62` | `mf` | 1.315896 | 1.316 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=103.62` | `lg_mf` | 1.442724 | 1.443 | 2.760e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=107.52` | `mf` | 1.318512 | 1.319 | 4.880e-04 | 0.037% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=107.52` | `lg_mf` | 1.444008 | 1.444 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=118.54` | `mf` | 1.326832 | 1.327 | 1.680e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=118.54` | `lg_mf` | 1.446708 | 1.447 | 2.920e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=122.07` | `mf` | 1.329656 | 1.329 | 6.560e-04 | 0.049% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=3.3/xr=122.07` | `lg_mf` | 1.447828 | 1.448 | 1.720e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=16.79` | `lg_mf` | 1.02053 | 1.02 | 5.300e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=19.32` | `lg_mf` | 1.03924 | 1.039 | 2.400e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=20.13` | `lg_mf` | 1.04491 | 1.045 | 9.000e-05 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=29.07` | `mf` | 1.03535 | 1.035 | 3.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=29.07` | `lg_mf` | 1.11049 | 1.11 | 4.900e-04 | 0.044% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=37.27` | `mf` | 1.07635 | 1.076 | 3.500e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=37.27` | `lg_mf` | 1.16989 | 1.17 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=41.49` | `mf` | 1.09745 | 1.097 | 4.500e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=41.49` | `lg_mf` | 1.198195 | 1.198 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=46.66` | `mf` | 1.1233 | 1.123 | 3.000e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=46.66` | `lg_mf` | 1.22663 | 1.227 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=50.49` | `mf` | 1.14147 | 1.141 | 4.700e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=50.49` | `lg_mf` | 1.247695 | 1.248 | 3.050e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=53.93` | `mf` | 1.15179 | 1.152 | 2.100e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=53.93` | `lg_mf` | 1.266615 | 1.267 | 3.850e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=55.06` | `mf` | 1.15518 | 1.155 | 1.800e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=55.06` | `lg_mf` | 1.27283 | 1.273 | 1.700e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=64.17` | `mf` | 1.18251 | 1.183 | 4.900e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=64.17` | `lg_mf` | 1.31668 | 1.317 | 3.200e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=67.68` | `mf` | 1.19304 | 1.193 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=67.68` | `lg_mf` | 1.33072 | 1.331 | 2.800e-04 | 0.021% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=72.77` | `mf` | 1.20831 | 1.208 | 3.100e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=72.77` | `lg_mf` | 1.34831 | 1.348 | 3.100e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=78.99` | `mf` | 1.22697 | 1.227 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=78.99` | `lg_mf` | 1.36697 | 1.367 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=81.89` | `mf` | 1.23189 | 1.232 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=81.89` | `lg_mf` | 1.37378 | 1.374 | 2.200e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=103.62` | `mf` | 1.252172 | 1.252 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=103.62` | `lg_mf` | 1.392724 | 1.392 | 7.240e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=107.52` | `mf` | 1.254512 | 1.255 | 4.880e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=107.52` | `lg_mf` | 1.393 | 1.393 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=118.54` | `mf` | 1.261124 | 1.261 | 1.240e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=118.54` | `lg_mf` | 1.394708 | 1.395 | 2.920e-04 | 0.021% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=122.07` | `mf` | 1.263242 | 1.263 | 2.420e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=4.5/xr=122.07` | `lg_mf` | 1.395414 | 1.395 | 4.140e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=16.79` | `lg_mf` | 1.02053 | 1.02 | 5.300e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=19.32` | `lg_mf` | 1.03924 | 1.039 | 2.400e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=20.13` | `lg_mf` | 1.04491 | 1.045 | 9.000e-05 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=29.07` | `mf` | 1.03535 | 1.035 | 3.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=29.07` | `lg_mf` | 1.11049 | 1.11 | 4.900e-04 | 0.044% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=37.27` | `mf` | 1.07635 | 1.076 | 3.500e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=37.27` | `lg_mf` | 1.16989 | 1.17 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=41.49` | `mf` | 1.09745 | 1.097 | 4.500e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=41.49` | `lg_mf` | 1.198195 | 1.198 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=46.66` | `mf` | 1.1233 | 1.123 | 3.000e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=46.66` | `lg_mf` | 1.22663 | 1.227 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=50.49` | `mf` | 1.14147 | 1.141 | 4.700e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=50.49` | `lg_mf` | 1.247695 | 1.248 | 3.050e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=53.93` | `mf` | 1.15179 | 1.152 | 2.100e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=53.93` | `lg_mf` | 1.266615 | 1.267 | 3.850e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=55.06` | `mf` | 1.15518 | 1.155 | 1.800e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=55.06` | `lg_mf` | 1.27283 | 1.273 | 1.700e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=64.17` | `mf` | 1.18251 | 1.183 | 4.900e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=64.17` | `lg_mf` | 1.31668 | 1.317 | 3.200e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=67.68` | `mf` | 1.19304 | 1.193 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=67.68` | `lg_mf` | 1.33072 | 1.331 | 2.800e-04 | 0.021% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=72.77` | `mf` | 1.20831 | 1.208 | 3.100e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=72.77` | `lg_mf` | 1.34831 | 1.348 | 3.100e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=78.99` | `mf` | 1.22697 | 1.227 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=78.99` | `lg_mf` | 1.36697 | 1.367 | 3.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=81.89` | `mf` | 1.23189 | 1.232 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=81.89` | `lg_mf` | 1.37378 | 1.374 | 2.200e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=103.62` | `mf` | 1.252172 | 1.252 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=103.62` | `lg_mf` | 1.392724 | 1.392 | 7.240e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=107.52` | `mf` | 1.254512 | 1.255 | 4.880e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=107.52` | `lg_mf` | 1.393 | 1.393 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=118.54` | `mf` | 1.261124 | 1.261 | 1.240e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=118.54` | `lg_mf` | 1.394708 | 1.395 | 2.920e-04 | 0.021% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=122.07` | `mf` | 1.263242 | 1.263 | 2.420e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/total/cpt=7/xr=122.07` | `lg_mf` | 1.395414 | 1.395 | 4.140e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=16.79` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=19.32` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=20.13` | `lg_mf` | 1.00143 | 1.001 | 4.300e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=29.07` | `mf` | 1.05042 | 1.051 | 5.800e-04 | 0.055% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=29.07` | `lg_mf` | 1.09163 | 1.092 | 3.700e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=37.27` | `mf` | 1.083445 | 1.084 | 5.550e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=37.27` | `lg_mf` | 1.131715 | 1.132 | 2.850e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=41.49` | `mf` | 1.096235 | 1.097 | 7.650e-04 | 0.070% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=41.49` | `lg_mf` | 1.149215 | 1.149 | 2.150e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=46.66` | `mf` | 1.10532 | 1.105 | 3.200e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=46.66` | `lg_mf` | 1.16631 | 1.167 | 6.900e-04 | 0.059% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=50.49` | `mf` | 1.111735 | 1.112 | 2.650e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=50.49` | `lg_mf` | 1.17898 | 1.179 | 2.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=53.93` | `mf` | 1.116895 | 1.117 | 1.050e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=53.93` | `lg_mf` | 1.186825 | 1.187 | 1.750e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=55.06` | `mf` | 1.11912 | 1.119 | 1.200e-04 | 0.011% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=55.06` | `lg_mf` | 1.18912 | 1.189 | 1.200e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=64.17` | `mf` | 1.132004 | 1.132 | 4.000e-06 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=64.17` | `lg_mf` | 1.207506 | 1.207 | 5.060e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=67.68` | `mf` | 1.136216 | 1.136 | 2.160e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=67.68` | `lg_mf` | 1.213288 | 1.213 | 2.880e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=72.77` | `mf` | 1.140108 | 1.14 | 1.080e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=72.77` | `lg_mf` | 1.21977 | 1.22 | 2.300e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=78.99` | `mf` | 1.142596 | 1.142 | 5.960e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=78.99` | `lg_mf` | 1.226788 | 1.227 | 2.120e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=81.89` | `mf` | 1.143756 | 1.143 | 7.560e-04 | 0.066% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=81.89` | `lg_mf` | 1.230268 | 1.23 | 2.680e-04 | 0.022% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=103.62` | `mf` | 1.150724 | 1.151 | 2.760e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=103.62` | `lg_mf` | 1.252896 | 1.253 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=107.52` | `mf` | 1.151504 | 1.152 | 4.960e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=107.52` | `lg_mf` | 1.255512 | 1.256 | 4.880e-04 | 0.039% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=118.54` | `mf` | 1.153708 | 1.154 | 2.920e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=118.54` | `lg_mf` | 1.263832 | 1.264 | 1.680e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=122.07` | `mf` | 1.154414 | 1.154 | 4.140e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=1.7/xr=122.07` | `lg_mf` | 1.266242 | 1.266 | 2.420e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=16.79` | `lg_mf` | 1.01727 | 1.017 | 2.700e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=19.32` | `lg_mf` | 1.05016 | 1.05 | 1.600e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=20.13` | `lg_mf` | 1.05991 | 1.06 | 9.000e-05 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=29.07` | `mf` | 1.04956 | 1.05 | 4.400e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=29.07` | `lg_mf` | 1.12049 | 1.121 | 5.100e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=37.27` | `mf` | 1.087715 | 1.088 | 2.850e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=37.27` | `lg_mf` | 1.17162 | 1.172 | 3.800e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=41.49` | `mf` | 1.10347 | 1.104 | 5.300e-04 | 0.048% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=41.49` | `lg_mf` | 1.197195 | 1.197 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=46.66` | `mf` | 1.11931 | 1.119 | 3.100e-04 | 0.028% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=46.66` | `lg_mf` | 1.22563 | 1.226 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=50.49` | `mf` | 1.131225 | 1.131 | 2.250e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=50.49` | `lg_mf` | 1.245715 | 1.246 | 2.850e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=53.93` | `mf` | 1.139825 | 1.14 | 1.750e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=53.93` | `lg_mf` | 1.25679 | 1.257 | 2.100e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=55.06` | `mf` | 1.14265 | 1.143 | 3.500e-04 | 0.031% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=55.06` | `lg_mf` | 1.26071 | 1.261 | 2.900e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=64.17` | `mf` | 1.162672 | 1.163 | 3.280e-04 | 0.028% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=64.17` | `lg_mf` | 1.28534 | 1.286 | 6.600e-04 | 0.051% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=67.68` | `mf` | 1.168288 | 1.168 | 2.880e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=67.68` | `lg_mf` | 1.292896 | 1.293 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=72.77` | `mf` | 1.17477 | 1.175 | 2.300e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=72.77` | `lg_mf` | 1.301324 | 1.301 | 3.240e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=78.99` | `mf` | 1.181788 | 1.182 | 2.120e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=78.99` | `lg_mf` | 1.308788 | 1.309 | 2.120e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=81.89` | `mf` | 1.184512 | 1.184 | 5.120e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=81.89` | `lg_mf` | 1.312646 | 1.313 | 3.540e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=103.62` | `mf` | 1.201896 | 1.202 | 1.040e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=103.62` | `lg_mf` | 1.337896 | 1.338 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=107.52` | `mf` | 1.205016 | 1.205 | 1.600e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=107.52` | `lg_mf` | 1.340512 | 1.34 | 5.120e-04 | 0.038% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=118.54` | `mf` | 1.212832 | 1.213 | 1.680e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=118.54` | `lg_mf` | 1.347124 | 1.347 | 1.240e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=122.07` | `mf` | 1.215242 | 1.215 | 2.420e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.3/xr=122.07` | `lg_mf` | 1.349656 | 1.35 | 3.440e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=10.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=10.45` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=12.7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=16.79` | `lg_mf` | 1.02669 | 1.027 | 3.100e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=19.32` | `lg_mf` | 1.05584 | 1.056 | 1.600e-04 | 0.015% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=20.13` | `lg_mf` | 1.06504 | 1.065 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=29.07` | `mf` | 1.03349 | 1.033 | 4.900e-04 | 0.047% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=29.07` | `lg_mf` | 1.13249 | 1.132 | 4.900e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=37.27` | `mf` | 1.07435 | 1.075 | 6.500e-04 | 0.060% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=37.27` | `lg_mf` | 1.180985 | 1.181 | 1.500e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=41.49` | `mf` | 1.093215 | 1.093 | 2.150e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=41.49` | `lg_mf` | 1.205195 | 1.205 | 1.950e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=46.66` | `mf` | 1.11231 | 1.112 | 3.100e-04 | 0.028% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=46.66` | `lg_mf` | 1.23363 | 1.234 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=50.49` | `mf` | 1.125715 | 1.126 | 2.850e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=50.49` | `lg_mf` | 1.25496 | 1.255 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=53.93` | `mf` | 1.13679 | 1.137 | 2.100e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=53.93` | `lg_mf` | 1.26872 | 1.269 | 2.800e-04 | 0.022% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=55.06` | `mf` | 1.14018 | 1.14 | 1.800e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=55.06` | `lg_mf` | 1.27324 | 1.273 | 2.400e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=64.17` | `mf` | 1.166008 | 1.166 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=64.17` | `lg_mf` | 1.30551 | 1.306 | 4.900e-04 | 0.038% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=67.68` | `mf` | 1.174432 | 1.174 | 4.320e-04 | 0.037% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=67.68` | `lg_mf` | 1.31604 | 1.316 | 4.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=72.77` | `mf` | 1.183878 | 1.184 | 1.220e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=72.77` | `lg_mf` | 1.326878 | 1.327 | 1.220e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=78.99` | `mf` | 1.193384 | 1.194 | 6.160e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=78.99` | `lg_mf` | 1.335586 | 1.336 | 4.140e-04 | 0.031% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=81.89` | `mf` | 1.196512 | 1.197 | 4.880e-04 | 0.041% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=81.89` | `lg_mf` | 1.339646 | 1.34 | 3.540e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=103.62` | `mf` | 1.214172 | 1.214 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=103.62` | `lg_mf` | 1.368896 | 1.369 | 1.040e-04 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=107.52` | `mf` | 1.216512 | 1.216 | 5.120e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=107.52` | `lg_mf` | 1.372016 | 1.372 | 1.600e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=118.54` | `mf` | 1.222124 | 1.222 | 1.240e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=118.54` | `lg_mf` | 1.381832 | 1.382 | 1.680e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=122.07` | `mf` | 1.224242 | 1.224 | 2.420e-04 | 0.020% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=2.8/xr=122.07` | `lg_mf` | 1.384656 | 1.385 | 3.440e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=10.13` | `lg_mf` | 1.00026 | 1 | 2.600e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=10.45` | `lg_mf` | 1.0009 | 1.001 | 1.000e-04 | 0.010% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=12.7` | `lg_mf` | 1.0064 | 1.007 | 6.000e-04 | 0.060% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=16.79` | `lg_mf` | 1.03869 | 1.038 | 6.900e-04 | 0.066% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=19.32` | `lg_mf` | 1.0642 | 1.064 | 2.000e-04 | 0.019% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=20.13` | `lg_mf` | 1.07204 | 1.072 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=29.07` | `mf` | 1.02649 | 1.027 | 5.100e-04 | 0.050% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=29.07` | `lg_mf` | 1.14456 | 1.145 | 4.400e-04 | 0.038% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=37.27` | `mf` | 1.07035 | 1.071 | 6.500e-04 | 0.061% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=37.27` | `lg_mf` | 1.19662 | 1.197 | 3.800e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=41.49` | `mf` | 1.09096 | 1.091 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=41.49` | `lg_mf` | 1.22194 | 1.222 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=46.66` | `mf` | 1.11164 | 1.112 | 3.600e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=46.66` | `lg_mf` | 1.25163 | 1.252 | 3.700e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=50.49` | `mf` | 1.126715 | 1.127 | 2.850e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=50.49` | `lg_mf` | 1.273205 | 1.273 | 2.050e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=53.93` | `mf` | 1.13972 | 1.139 | 7.200e-04 | 0.063% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=53.93` | `lg_mf` | 1.288685 | 1.289 | 3.150e-04 | 0.024% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=55.06` | `mf` | 1.14371 | 1.143 | 7.100e-04 | 0.062% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=55.06` | `lg_mf` | 1.29377 | 1.294 | 2.300e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=64.17` | `mf` | 1.171842 | 1.172 | 1.580e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=64.17` | `lg_mf` | 1.32951 | 1.33 | 4.900e-04 | 0.037% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=67.68` | `mf` | 1.181504 | 1.182 | 4.960e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=67.68` | `lg_mf` | 1.340576 | 1.341 | 4.240e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=72.77` | `mf` | 1.192986 | 1.193 | 1.400e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=72.77` | `lg_mf` | 1.352986 | 1.353 | 1.400e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=78.99` | `mf` | 1.20498 | 1.205 | 2.000e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=78.99` | `lg_mf` | 1.364182 | 1.364 | 1.820e-04 | 0.013% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=81.89` | `mf` | 1.20889 | 1.209 | 1.100e-04 | 0.009% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=81.89` | `lg_mf` | 1.369402 | 1.369 | 4.020e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=103.62` | `mf` | 1.228448 | 1.229 | 5.520e-04 | 0.045% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=103.62` | `lg_mf` | 1.40462 | 1.405 | 3.800e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=107.52` | `mf` | 1.230512 | 1.23 | 5.120e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=107.52` | `lg_mf` | 1.40852 | 1.409 | 4.800e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=118.54` | `mf` | 1.235416 | 1.235 | 4.160e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=118.54` | `lg_mf` | 1.41954 | 1.42 | 4.600e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=122.07` | `mf` | 1.236828 | 1.237 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=3.3/xr=122.07` | `lg_mf` | 1.42307 | 1.423 | 7.000e-05 | 0.005% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=10.13` | `lg_mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=10.45` | `lg_mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=12.7` | `lg_mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=16.79` | `lg_mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=19.32` | `lg_mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=20.13` | `lg_mf` | 1.08417 | 1.084 | 1.700e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=29.07` | `mf` | 1.02649 | 1.027 | 5.100e-04 | 0.050% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=29.07` | `lg_mf` | 1.16363 | 1.164 | 3.700e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=37.27` | `mf` | 1.073985 | 1.074 | 1.500e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=37.27` | `lg_mf` | 1.224525 | 1.224 | 5.250e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=41.49` | `mf` | 1.095705 | 1.096 | 2.950e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=41.49` | `lg_mf` | 1.25294 | 1.253 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=46.66` | `mf` | 1.11797 | 1.118 | 3.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=46.66` | `lg_mf` | 1.28529 | 1.285 | 2.900e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=50.49` | `mf` | 1.13496 | 1.135 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=50.49` | `lg_mf` | 1.30845 | 1.308 | 4.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=53.93` | `mf` | 1.14872 | 1.148 | 7.200e-04 | 0.063% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=53.93` | `lg_mf` | 1.32565 | 1.326 | 3.500e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=55.06` | `mf` | 1.15271 | 1.153 | 2.900e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=55.06` | `lg_mf` | 1.3313 | 1.331 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=64.17` | `mf` | 1.183676 | 1.184 | 3.240e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=64.17` | `lg_mf` | 1.366842 | 1.367 | 1.580e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=67.68` | `mf` | 1.193504 | 1.194 | 4.960e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=67.68` | `lg_mf` | 1.376504 | 1.377 | 4.960e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=72.77` | `mf` | 1.206094 | 1.206 | 9.400e-05 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=72.77` | `lg_mf` | 1.389648 | 1.39 | 3.520e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=78.99` | `mf` | 1.219778 | 1.22 | 2.220e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=78.99` | `lg_mf` | 1.404576 | 1.405 | 4.240e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=81.89` | `mf` | 1.224646 | 1.225 | 3.540e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=81.89` | `lg_mf` | 1.411536 | 1.412 | 4.640e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=103.62` | `mf` | 1.251448 | 1.251 | 4.480e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=103.62` | `lg_mf` | 1.45962 | 1.46 | 3.800e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=107.52` | `mf` | 1.253008 | 1.253 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=107.52` | `lg_mf` | 1.464024 | 1.464 | 2.400e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=118.54` | `mf` | 1.256708 | 1.257 | 2.920e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=118.54` | `lg_mf` | 1.476248 | 1.476 | 2.480e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=122.07` | `mf` | 1.257828 | 1.258 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=4.5/xr=122.07` | `lg_mf` | 1.480484 | 1.48 | 4.840e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=6.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=6.13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=7.25` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=7.25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=8.66` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=8.66` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=10.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=10.13` | `lg_mf` | 1.00104 | 1.001 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=10.45` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=10.45` | `lg_mf` | 1.0036 | 1.004 | 4.000e-04 | 0.040% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=12.7` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=12.7` | `lg_mf` | 1.0226 | 1.022 | 6.000e-04 | 0.059% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=16.79` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=16.79` | `lg_mf` | 1.05632 | 1.056 | 3.200e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=19.32` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=19.32` | `lg_mf` | 1.07756 | 1.077 | 5.600e-04 | 0.052% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=20.13` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=20.13` | `lg_mf` | 1.08417 | 1.084 | 1.700e-04 | 0.016% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=29.07` | `mf` | 1.02649 | 1.027 | 5.100e-04 | 0.050% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=29.07` | `lg_mf` | 1.16363 | 1.164 | 3.700e-04 | 0.032% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=37.27` | `mf` | 1.073985 | 1.074 | 1.500e-05 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=37.27` | `lg_mf` | 1.224525 | 1.224 | 5.250e-04 | 0.043% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=41.49` | `mf` | 1.095705 | 1.096 | 2.950e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=41.49` | `lg_mf` | 1.25294 | 1.253 | 6.000e-05 | 0.005% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=46.66` | `mf` | 1.11797 | 1.118 | 3.000e-05 | 0.003% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=46.66` | `lg_mf` | 1.28529 | 1.285 | 2.900e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=50.49` | `mf` | 1.13496 | 1.135 | 4.000e-05 | 0.004% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=50.49` | `lg_mf` | 1.30845 | 1.308 | 4.500e-04 | 0.034% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=53.93` | `mf` | 1.14872 | 1.148 | 7.200e-04 | 0.063% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=53.93` | `lg_mf` | 1.32565 | 1.326 | 3.500e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=55.06` | `mf` | 1.15271 | 1.153 | 2.900e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=55.06` | `lg_mf` | 1.3313 | 1.331 | 3.000e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=64.17` | `mf` | 1.183676 | 1.184 | 3.240e-04 | 0.027% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=64.17` | `lg_mf` | 1.366842 | 1.367 | 1.580e-04 | 0.012% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=67.68` | `mf` | 1.193504 | 1.194 | 4.960e-04 | 0.042% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=67.68` | `lg_mf` | 1.376504 | 1.377 | 4.960e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=72.77` | `mf` | 1.206094 | 1.206 | 9.400e-05 | 0.008% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=72.77` | `lg_mf` | 1.389648 | 1.39 | 3.520e-04 | 0.025% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=78.99` | `mf` | 1.219778 | 1.22 | 2.220e-04 | 0.018% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=78.99` | `lg_mf` | 1.404576 | 1.405 | 4.240e-04 | 0.030% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=81.89` | `mf` | 1.224646 | 1.225 | 3.540e-04 | 0.029% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=81.89` | `lg_mf` | 1.411536 | 1.412 | 4.640e-04 | 0.033% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=103.62` | `mf` | 1.251448 | 1.251 | 4.480e-04 | 0.036% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=103.62` | `lg_mf` | 1.45962 | 1.46 | 3.800e-04 | 0.026% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=107.52` | `mf` | 1.253008 | 1.253 | 8.000e-06 | 0.001% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=107.52` | `lg_mf` | 1.464024 | 1.464 | 2.400e-05 | 0.002% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=118.54` | `mf` | 1.256708 | 1.257 | 2.920e-04 | 0.023% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=118.54` | `lg_mf` | 1.476248 | 1.476 | 2.480e-04 | 0.017% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=122.07` | `mf` | 1.257828 | 1.258 | 1.720e-04 | 0.014% | 0.003 abs | PASS |
| `local_ac_dc/symmetrical/cpt=7/xr=122.07` | `lg_mf` | 1.480484 | 1.48 | 4.840e-04 | 0.033% | 0.003 abs | PASS |

### `ieee80_annex_b1` — IEEE 80 earthing grid, Annex B example 1 (70 m square, no rods) (PASS)

- **Study:** `hand_check`
- **Reference:** IEEE Std 80-2000/2013 Annex B Example 1 published results (Cs, touch/step limits, Rg, GPR, n, Km, Kii, Kh, Ki, Em, Ks); Es against the example's own factors (published 548.9 V does not reconcile: 400*0.406*2.272*1908/1155 = 609.6 V)
- **Messages:** Es compared with 609.6 V: the published 548.9 V does not follow from the example's own Ks, Ki, IG, LS

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `grid B1` | `cs` | 0.742857 | 0.74 | 0.002857 | 0.386% | 0.005 abs | PASS |
| `grid B1` | `e_touch_tolerable_v` | 840.547932 | 838.2 | 2.347932 | 0.280% | 0.5% rel | PASS |
| `grid B1` | `e_step_tolerable_v` | 2696.097141 | 2686.6 | 9.497141 | 0.354% | 0.5% rel | PASS |
| `grid B1` | `rg_ohm` | 2.775694 | 2.78 | 0.004306 | 0.155% | 0.5% rel | PASS |
| `grid B1` | `gpr_v` | 5296.023509 | 5304 | 7.976491 | 0.150% | 0.5% rel | PASS |
| `grid B1` | `n` | 11 | 11 | 0 | 0.000% | 1e-09 abs | PASS |
| `grid B1` | `km` | 0.889559 | 0.89 | 4.414e-04 | 0.050% | 0.005 abs | PASS |
| `grid B1` | `kii` | 0.570063 | 0.57 | 6.339e-05 | 0.011% | 0.005 abs | PASS |
| `grid B1` | `kh` | 1.224745 | 1.225 | 2.551e-04 | 0.021% | 0.001 abs | PASS |
| `grid B1` | `ki` | 2.272 | 2.272 | 0 | 0.000% | 0.001 abs | PASS |
| `grid B1` | `em_v` | 1001.614324 | 1002.1 | 0.485676 | 0.048% | 0.5% rel | PASS |
| `grid B1` | `ks` | 0.406135 | 0.406 | 1.352e-04 | 0.033% | 0.0005 abs | PASS |
| `grid B1` | `es_v` | 609.726919 | 609.523898 | 0.203021 | 0.033% | 0.2% rel | PASS |

### `ansi_motor_hand` — ANSI C37.010 induction motor hand check (PASS)

- **Study:** `hand_check`
- **Reference:** IEEE C37.010 hand calculation: 13.8 kV, 60 Hz, 500 MVA X/R=15 utility + 1500 hp (>1000: 1.0/1.5) + 300 hp (50-1000: 1.2/3.0) + 30 hp (<50: 1.67/neglected) motors
- **Messages:** IEEE C37.010 (3ph, e_over_x, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=on): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `B1 (momentary E/X)` | `momentary_ex_ka` | 21.384924 | 21.384924 | 0 | 0.000% | 0.0001% rel | PASS |
| `B1 (momentary 1.6x)` | `momentary_asym_1_6_ka` | 34.215878 | 34.215878 | 0 | 0.000% | 0.0001% rel | PASS |
| `B1 (momentary peak exact)` | `momentary_peak_exact_ka` | 54.858875 | 54.858875 | 0 | 0.000% | 0.0001% rel | PASS |
| `B1 (interrupting E/X)` | `interrupting_ex_ka` | 21.225573 | 21.225573 | 0 | 0.000% | 0.0001% rel | PASS |
| `B1 (interrupting X/R)` | `interrupting_xr` | 15.172707 | 15.172707 | 0 | 0.000% | 0.0001% rel | PASS |
| `B1 (interrupting MF)` | `mf` | 1.0709 | 1.0709 | 0 | 0.000% | 1e-09 abs | PASS |
| `B1 (interrupting asym)` | `interrupting_asym_ka` | 22.730461 | 22.730461 | 0 | 0.000% | 0.0001% rel | PASS |

### `factory_ansi_1ph` — Factory substation ANSI C37.010 1ph (SLG) SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on factory RAW+SEQ (50 Hz, PV out of service); VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (2.5 cyc @ 50 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** IEEE C37.010 (1ph, e_over_z, total basis, CPT=2.5 cycles @ 50 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `lg_symm_ka` | 25.469647 | 25.47 | 3.526e-04 | 0.001% | 0.5% rel | PASS |
| `bus-04kv` | `lg_xr` | 4.565189 | 4.57 | 0.004811 | 0.105% | 0.5% rel | PASS |
| `bus-04kv` | `lg_mf` | 1.006956 | 1.007 | 4.367e-05 | 0.004% | 0.003 abs | PASS |
| `bus-04kv` | `lg_asym_ka` | 25.646823 | 25.647 | 1.774e-04 | 0.001% | 0.5% rel | PASS |
| `bus-11kv` | `lg_symm_ka` | 13.121597 | 13.122 | 4.030e-04 | 0.003% | 0.5% rel | PASS |
| `bus-11kv` | `lg_xr` | 10 | 10 | 0 | 0.000% | 0.5% rel | PASS |
| `bus-11kv` | `lg_mf` | 1.06 | 1.06 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11kv` | `lg_asym_ka` | 13.908893 | 13.909 | 1.072e-04 | 0.001% | 0.5% rel | PASS |
| `bus-mcc` | `lg_symm_ka` | 13.131009 | 13.131 | 8.886e-06 | 0.000% | 0.5% rel | PASS |
| `bus-mcc` | `lg_xr` | 1.494581 | 1.49 | 0.004581 | 0.307% | 0.02 abs | PASS |
| `bus-mcc` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-mcc` | `lg_asym_ka` | 13.131009 | 13.131 | 8.886e-06 | 0.000% | 0.5% rel | PASS |

### `ieee14_ansi_1ph` — IEEE 14-bus ANSI C37.010 1ph (SLG) SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case14 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** IEEE C37.010 (1ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `lg_symm_ka` | 4.695204 | 4.695 | 2.035e-04 | 0.004% | 0.5% rel | PASS |
| `bus-0` | `lg_xr` | 9.733789 | 9.73 | 0.003789 | 0.039% | 0.5% rel | PASS |
| `bus-0` | `lg_mf` | 1.027338 | 1.027 | 3.379e-04 | 0.033% | 0.003 abs | PASS |
| `bus-0` | `lg_asym_ka` | 4.82356 | 4.824 | 4.395e-04 | 0.009% | 0.5% rel | PASS |
| `bus-1` | `lg_symm_ka` | 2.905784 | 2.906 | 2.164e-04 | 0.007% | 0.5% rel | PASS |
| `bus-1` | `lg_xr` | 5.295134 | 5.3 | 0.004866 | 0.092% | 0.5% rel | PASS |
| `bus-1` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-1` | `lg_asym_ka` | 2.905784 | 2.906 | 2.164e-04 | 0.007% | 0.5% rel | PASS |
| `bus-10` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-10` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-10` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-11` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-11` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-12` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-12` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-12` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-13` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-13` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-2` | `lg_symm_ka` | 1.494048 | 1.494 | 4.798e-05 | 0.003% | 0.5% rel | PASS |
| `bus-2` | `lg_xr` | 4.313483 | 4.31 | 0.003483 | 0.081% | 0.5% rel | PASS |
| `bus-2` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-2` | `lg_asym_ka` | 1.494048 | 1.494 | 4.798e-05 | 0.003% | 0.5% rel | PASS |
| `bus-3` | `lg_symm_ka` | 2.730296 | 2.73 | 2.956e-04 | 0.011% | 0.5% rel | PASS |
| `bus-3` | `lg_xr` | 6.357026 | 6.36 | 0.002974 | 0.047% | 0.5% rel | PASS |
| `bus-3` | `lg_mf` | 1.000714 | 1 | 7.141e-04 | 0.071% | 0.003 abs | PASS |
| `bus-3` | `lg_asym_ka` | 2.732245 | 2.73 | 0.002245 | 0.082% | 0.5% rel | PASS |
| `bus-4` | `lg_symm_ka` | 2.783341 | 2.783 | 3.407e-04 | 0.012% | 0.5% rel | PASS |
| `bus-4` | `lg_xr` | 6.70626 | 6.71 | 0.00374 | 0.056% | 0.5% rel | PASS |
| `bus-4` | `lg_mf` | 1.001413 | 1 | 0.001413 | 0.141% | 0.003 abs | PASS |
| `bus-4` | `lg_asym_ka` | 2.787272 | 2.783 | 0.004272 | 0.154% | 0.5% rel | PASS |
| `bus-5` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-5` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-5` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-6` | `lg_symm_ka` | 17.091124 | 17.091 | 1.235e-04 | 0.001% | 0.5% rel | PASS |
| `bus-6` | `lg_xr` | 8.814675 | 8.81 | 0.004675 | 0.053% | 0.5% rel | PASS |
| `bus-6` | `lg_mf` | 1.018332 | 1.019 | 6.679e-04 | 0.066% | 0.003 abs | PASS |
| `bus-6` | `lg_asym_ka` | 17.404439 | 17.411 | 0.006561 | 0.038% | 0.5% rel | PASS |
| `bus-7` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-7` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-8` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-8` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-8` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-9` | `lg_symm_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-9` | `lg_asym_ka` | 0 | 0.001 | 0.001 | 100.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-9` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |

### `ieee30_ansi_1ph` — IEEE 30-bus ANSI C37.010 1ph (SLG) SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case30 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** IEEE C37.010 (1ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `lg_symm_ka` | 4.345096 | 4.345 | 9.596e-05 | 0.002% | 0.5% rel | PASS |
| `bus-0` | `lg_xr` | 10.12584 | 10.13 | 0.00416 | 0.041% | 0.5% rel | PASS |
| `bus-0` | `lg_mf` | 1.031133 | 1.031 | 1.326e-04 | 0.013% | 0.003 abs | PASS |
| `bus-0` | `lg_asym_ka` | 4.48037 | 4.481 | 6.301e-04 | 0.014% | 0.5% rel | PASS |
| `bus-1` | `lg_symm_ka` | 2.327062 | 2.327 | 6.202e-05 | 0.003% | 0.5% rel | PASS |
| `bus-1` | `lg_xr` | 5.061266 | 5.06 | 0.001266 | 0.025% | 0.5% rel | PASS |
| `bus-1` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-1` | `lg_asym_ka` | 2.327062 | 2.327 | 6.202e-05 | 0.003% | 0.5% rel | PASS |
| `bus-10` | `lg_symm_ka` | 0.527914 | 0.528 | 8.558e-05 | 0.016% | 0.5% rel | PASS |
| `bus-10` | `lg_xr` | 11.587857 | 11.59 | 0.002143 | 0.018% | 0.5% rel | PASS |
| `bus-10` | `lg_mf` | 1.044879 | 1.045 | 1.214e-04 | 0.012% | 0.003 abs | PASS |
| `bus-10` | `lg_asym_ka` | 0.551606 | 0.552 | 3.935e-04 | 0.071% | 0.5% rel | PASS |
| `bus-11` | `lg_symm_ka` | 0.873226 | 0.873 | 2.260e-04 | 0.026% | 0.5% rel | PASS |
| `bus-11` | `lg_xr` | 8.044859 | 8.04 | 0.004859 | 0.060% | 0.5% rel | PASS |
| `bus-11` | `lg_mf` | 1.011404 | 1.011 | 4.037e-04 | 0.040% | 0.003 abs | PASS |
| `bus-11` | `lg_asym_ka` | 0.883184 | 0.883 | 1.840e-04 | 0.021% | 0.5% rel | PASS |
| `bus-12` | `lg_symm_ka` | 0.595001 | 0.595 | 7.641e-07 | 0.000% | 0.5% rel | PASS |
| `bus-12` | `lg_xr` | 10.833538 | 10.83 | 0.003538 | 0.033% | 0.5% rel | PASS |
| `bus-12` | `lg_mf` | 1.037502 | 1.038 | 4.982e-04 | 0.048% | 0.003 abs | PASS |
| `bus-12` | `lg_asym_ka` | 0.617314 | 0.618 | 6.856e-04 | 0.111% | 0.5% rel | PASS |
| `bus-13` | `lg_symm_ka` | 0.606512 | 0.607 | 4.878e-04 | 0.080% | 0.5% rel | PASS |
| `bus-13` | `lg_xr` | 3.461131 | 3.46 | 0.001131 | 0.033% | 0.02 abs | PASS |
| `bus-13` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-13` | `lg_asym_ka` | 0.606512 | 0.607 | 4.878e-04 | 0.080% | 0.5% rel | PASS |
| `bus-14` | `lg_symm_ka` | 0.754559 | 0.755 | 4.414e-04 | 0.058% | 0.5% rel | PASS |
| `bus-14` | `lg_xr` | 4.476412 | 4.48 | 0.003588 | 0.080% | 0.5% rel | PASS |
| `bus-14` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-14` | `lg_asym_ka` | 0.754559 | 0.755 | 4.414e-04 | 0.058% | 0.5% rel | PASS |
| `bus-15` | `lg_symm_ka` | 0.69342 | 0.693 | 4.202e-04 | 0.061% | 0.5% rel | PASS |
| `bus-15` | `lg_xr` | 4.400694 | 4.4 | 6.935e-04 | 0.016% | 0.5% rel | PASS |
| `bus-15` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-15` | `lg_asym_ka` | 0.69342 | 0.693 | 4.202e-04 | 0.061% | 0.5% rel | PASS |
| `bus-16` | `lg_symm_ka` | 0.785939 | 0.786 | 6.094e-05 | 0.008% | 0.5% rel | PASS |
| `bus-16` | `lg_xr` | 5.30682 | 5.31 | 0.00318 | 0.060% | 0.5% rel | PASS |
| `bus-16` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-16` | `lg_asym_ka` | 0.785939 | 0.786 | 6.094e-05 | 0.008% | 0.5% rel | PASS |
| `bus-17` | `lg_symm_ka` | 0.59374 | 0.594 | 2.604e-04 | 0.044% | 0.5% rel | PASS |
| `bus-17` | `lg_xr` | 3.575795 | 3.58 | 0.004205 | 0.117% | 0.02 abs | PASS |
| `bus-17` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-17` | `lg_asym_ka` | 0.59374 | 0.594 | 2.604e-04 | 0.044% | 0.5% rel | PASS |
| `bus-18` | `lg_symm_ka` | 0.599997 | 0.6 | 2.945e-06 | 0.000% | 0.5% rel | PASS |
| `bus-18` | `lg_xr` | 3.739807 | 3.74 | 1.928e-04 | 0.005% | 0.02 abs | PASS |
| `bus-18` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-18` | `lg_asym_ka` | 0.599997 | 0.6 | 2.945e-06 | 0.000% | 0.5% rel | PASS |
| `bus-19` | `lg_symm_ka` | 0.629453 | 0.629 | 4.529e-04 | 0.072% | 0.5% rel | PASS |
| `bus-19` | `lg_xr` | 3.958495 | 3.96 | 0.001505 | 0.038% | 0.02 abs | PASS |
| `bus-19` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-19` | `lg_asym_ka` | 0.629453 | 0.629 | 4.529e-04 | 0.072% | 0.5% rel | PASS |
| `bus-2` | `lg_symm_ka` | 1.669228 | 1.669 | 2.275e-04 | 0.014% | 0.5% rel | PASS |
| `bus-2` | `lg_xr` | 4.806798 | 4.81 | 0.003202 | 0.067% | 0.5% rel | PASS |
| `bus-2` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-2` | `lg_asym_ka` | 1.669228 | 1.669 | 2.275e-04 | 0.014% | 0.5% rel | PASS |
| `bus-20` | `lg_symm_ka` | 0.822105 | 0.822 | 1.045e-04 | 0.013% | 0.5% rel | PASS |
| `bus-20` | `lg_xr` | 5.449671 | 5.45 | 3.291e-04 | 0.006% | 0.5% rel | PASS |
| `bus-20` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-20` | `lg_asym_ka` | 0.822105 | 0.822 | 1.045e-04 | 0.013% | 0.5% rel | PASS |
| `bus-21` | `lg_symm_ka` | 0.818121 | 0.818 | 1.209e-04 | 0.015% | 0.5% rel | PASS |
| `bus-21` | `lg_xr` | 5.271292 | 5.27 | 0.001292 | 0.025% | 0.5% rel | PASS |
| `bus-21` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-21` | `lg_asym_ka` | 0.818121 | 0.818 | 1.209e-04 | 0.015% | 0.5% rel | PASS |
| `bus-22` | `lg_symm_ka` | 0.608313 | 0.608 | 3.130e-04 | 0.051% | 0.5% rel | PASS |
| `bus-22` | `lg_xr` | 3.465177 | 3.47 | 0.004823 | 0.139% | 0.02 abs | PASS |
| `bus-22` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-22` | `lg_asym_ka` | 0.608313 | 0.608 | 3.130e-04 | 0.051% | 0.5% rel | PASS |
| `bus-23` | `lg_symm_ka` | 0.682296 | 0.682 | 2.960e-04 | 0.043% | 0.5% rel | PASS |
| `bus-23` | `lg_xr` | 3.454937 | 3.45 | 0.004937 | 0.143% | 0.02 abs | PASS |
| `bus-23` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-23` | `lg_asym_ka` | 0.682296 | 0.682 | 2.960e-04 | 0.043% | 0.5% rel | PASS |
| `bus-24` | `lg_symm_ka` | 0.538772 | 0.539 | 2.278e-04 | 0.042% | 0.5% rel | PASS |
| `bus-24` | `lg_xr` | 3.737397 | 3.74 | 0.002603 | 0.070% | 0.02 abs | PASS |
| `bus-24` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-24` | `lg_asym_ka` | 0.538772 | 0.539 | 2.278e-04 | 0.042% | 0.5% rel | PASS |
| `bus-25` | `lg_symm_ka` | 0.279153 | 0.279 | 1.529e-04 | 0.055% | 0.5% rel | PASS |
| `bus-25` | `lg_xr` | 2.251615 | 2.25 | 0.001615 | 0.072% | 0.02 abs | PASS |
| `bus-25` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-25` | `lg_asym_ka` | 0.279153 | 0.279 | 1.529e-04 | 0.055% | 0.5% rel | PASS |
| `bus-26` | `lg_symm_ka` | 0.586601 | 0.587 | 3.985e-04 | 0.068% | 0.5% rel | PASS |
| `bus-26` | `lg_xr` | 7.75918 | 7.76 | 8.203e-04 | 0.011% | 0.5% rel | PASS |
| `bus-26` | `lg_mf` | 1.008833 | 1.009 | 1.674e-04 | 0.017% | 0.003 abs | PASS |
| `bus-26` | `lg_asym_ka` | 0.591783 | 0.592 | 2.173e-04 | 0.037% | 0.5% rel | PASS |
| `bus-27` | `lg_symm_ka` | 1.256695 | 1.257 | 3.055e-04 | 0.024% | 0.5% rel | PASS |
| `bus-27` | `lg_xr` | 4.191577 | 4.19 | 0.001577 | 0.038% | 0.5% rel | PASS |
| `bus-27` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-27` | `lg_asym_ka` | 1.256695 | 1.257 | 3.055e-04 | 0.024% | 0.5% rel | PASS |
| `bus-28` | `lg_symm_ka` | 0.335699 | 0.336 | 3.006e-04 | 0.089% | 0.5% rel | PASS |
| `bus-28` | `lg_xr` | 3.431392 | 3.43 | 0.001392 | 0.041% | 0.02 abs | PASS |
| `bus-28` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-28` | `lg_asym_ka` | 0.335699 | 0.336 | 3.006e-04 | 0.089% | 0.5% rel | PASS |
| `bus-29` | `lg_symm_ka` | 0.310652 | 0.311 | 3.482e-04 | 0.112% | 0.5% rel | PASS |
| `bus-29` | `lg_xr` | 3.225044 | 3.23 | 0.004956 | 0.153% | 0.02 abs | PASS |
| `bus-29` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-29` | `lg_asym_ka` | 0.310652 | 0.311 | 3.482e-04 | 0.112% | 0.5% rel | PASS |
| `bus-3` | `lg_symm_ka` | 1.730727 | 1.731 | 2.729e-04 | 0.016% | 0.5% rel | PASS |
| `bus-3` | `lg_xr` | 4.728108 | 4.73 | 0.001892 | 0.040% | 0.5% rel | PASS |
| `bus-3` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-3` | `lg_asym_ka` | 1.730727 | 1.731 | 2.729e-04 | 0.016% | 0.5% rel | PASS |
| `bus-4` | `lg_symm_ka` | 1.164955 | 1.165 | 4.476e-05 | 0.004% | 0.5% rel | PASS |
| `bus-4` | `lg_xr` | 4.140425 | 4.14 | 4.250e-04 | 0.010% | 0.5% rel | PASS |
| `bus-4` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-4` | `lg_asym_ka` | 1.164955 | 1.165 | 4.476e-05 | 0.004% | 0.5% rel | PASS |
| `bus-5` | `lg_symm_ka` | 1.635583 | 1.636 | 4.173e-04 | 0.026% | 0.5% rel | PASS |
| `bus-5` | `lg_xr` | 4.640927 | 4.64 | 9.273e-04 | 0.020% | 0.5% rel | PASS |
| `bus-5` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-5` | `lg_asym_ka` | 1.635583 | 1.636 | 4.173e-04 | 0.026% | 0.5% rel | PASS |
| `bus-6` | `lg_symm_ka` | 1.258912 | 1.259 | 8.786e-05 | 0.007% | 0.5% rel | PASS |
| `bus-6` | `lg_xr` | 3.974008 | 3.97 | 0.004008 | 0.101% | 0.02 abs | PASS |
| `bus-6` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-6` | `lg_asym_ka` | 1.258912 | 1.259 | 8.786e-05 | 0.007% | 0.5% rel | PASS |
| `bus-7` | `lg_symm_ka` | 1.333466 | 1.333 | 4.658e-04 | 0.035% | 0.5% rel | PASS |
| `bus-7` | `lg_xr` | 4.48908 | 4.49 | 9.197e-04 | 0.020% | 0.5% rel | PASS |
| `bus-7` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-7` | `lg_asym_ka` | 1.333466 | 1.333 | 4.658e-04 | 0.035% | 0.5% rel | PASS |
| `bus-8` | `lg_symm_ka` | 0.927401 | 0.927 | 4.006e-04 | 0.043% | 0.5% rel | PASS |
| `bus-8` | `lg_xr` | 7.505724 | 7.51 | 0.004276 | 0.057% | 0.5% rel | PASS |
| `bus-8` | `lg_mf` | 1.006552 | 1.006 | 5.515e-04 | 0.055% | 0.003 abs | PASS |
| `bus-8` | `lg_asym_ka` | 0.933476 | 0.933 | 4.764e-04 | 0.051% | 0.5% rel | PASS |
| `bus-9` | `lg_symm_ka` | 0.930749 | 0.931 | 2.513e-04 | 0.027% | 0.5% rel | PASS |
| `bus-9` | `lg_xr` | 7.325973 | 7.33 | 0.004027 | 0.055% | 0.5% rel | PASS |
| `bus-9` | `lg_mf` | 1.004934 | 1.005 | 6.625e-05 | 0.007% | 0.003 abs | PASS |
| `bus-9` | `lg_asym_ka` | 0.935341 | 0.935 | 3.408e-04 | 0.036% | 0.5% rel | PASS |

### `ieee39_ansi_1ph` — IEEE 39-bus ANSI C37.010 1ph (SLG) SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3 SLG) on case39 RAW+SEQ with typical SC data; VoltEngine aligned: (2X1+X0)/3, decrement_mode=local, basis=total, contact_parting_s=0.05 (3.0 cyc @ 60 Hz), E=1.0 pu, impedance_method=e_over_z, R=0->X/40 branches & X/80 machines, include_motors=False.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-14
- **Messages:** IEEE C37.010 (1ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-0` | `lg_symm_ka` | 1.127143 | 1.127 | 1.431e-04 | 0.013% | 0.5% rel | PASS |
| `bus-0` | `lg_xr` | 13.253245 | 13.25 | 0.003245 | 0.024% | 0.5% rel | PASS |
| `bus-0` | `lg_mf` | 1.060532 | 1.061 | 4.676e-04 | 0.044% | 0.003 abs | PASS |
| `bus-0` | `lg_asym_ka` | 1.195372 | 1.196 | 6.281e-04 | 0.053% | 0.5% rel | PASS |
| `bus-1` | `lg_symm_ka` | 1.496698 | 1.497 | 3.018e-04 | 0.020% | 0.5% rel | PASS |
| `bus-1` | `lg_xr` | 12.723954 | 12.72 | 0.003954 | 0.031% | 0.5% rel | PASS |
| `bus-1` | `lg_mf` | 1.055516 | 1.056 | 4.844e-04 | 0.046% | 0.003 abs | PASS |
| `bus-1` | `lg_asym_ka` | 1.579788 | 1.58 | 2.117e-04 | 0.013% | 0.5% rel | PASS |
| `bus-10` | `lg_symm_ka` | 1.659176 | 1.659 | 1.763e-04 | 0.011% | 0.5% rel | PASS |
| `bus-10` | `lg_xr` | 12.499658 | 12.5 | 3.418e-04 | 0.003% | 0.5% rel | PASS |
| `bus-10` | `lg_mf` | 1.053497 | 1.054 | 5.031e-04 | 0.048% | 0.003 abs | PASS |
| `bus-10` | `lg_asym_ka` | 1.747937 | 1.748 | 6.286e-05 | 0.004% | 0.5% rel | PASS |
| `bus-11` | `lg_symm_ka` | 1.422228 | 1.422 | 2.285e-04 | 0.016% | 0.5% rel | PASS |
| `bus-11` | `lg_xr` | 13.662413 | 13.66 | 0.002413 | 0.018% | 0.5% rel | PASS |
| `bus-11` | `lg_mf` | 1.064624 | 1.065 | 3.759e-04 | 0.035% | 0.003 abs | PASS |
| `bus-11` | `lg_asym_ka` | 1.514139 | 1.514 | 1.388e-04 | 0.009% | 0.5% rel | PASS |
| `bus-12` | `lg_symm_ka` | 1.602755 | 1.603 | 2.454e-04 | 0.015% | 0.5% rel | PASS |
| `bus-12` | `lg_xr` | 12.523872 | 12.52 | 0.003872 | 0.031% | 0.5% rel | PASS |
| `bus-12` | `lg_mf` | 1.053715 | 1.054 | 2.852e-04 | 0.027% | 0.003 abs | PASS |
| `bus-12` | `lg_asym_ka` | 1.688846 | 1.689 | 1.537e-04 | 0.009% | 0.5% rel | PASS |
| `bus-13` | `lg_symm_ka` | 1.560659 | 1.561 | 3.411e-04 | 0.022% | 0.5% rel | PASS |
| `bus-13` | `lg_xr` | 12.559328 | 12.56 | 6.723e-04 | 0.005% | 0.5% rel | PASS |
| `bus-13` | `lg_mf` | 1.054034 | 1.054 | 3.395e-05 | 0.003% | 0.003 abs | PASS |
| `bus-13` | `lg_asym_ka` | 1.644987 | 1.645 | 1.254e-05 | 0.001% | 0.5% rel | PASS |
| `bus-14` | `lg_symm_ka` | 1.426839 | 1.427 | 1.610e-04 | 0.011% | 0.5% rel | PASS |
| `bus-14` | `lg_xr` | 12.395149 | 12.4 | 0.004851 | 0.039% | 0.5% rel | PASS |
| `bus-14` | `lg_mf` | 1.052556 | 1.053 | 4.437e-04 | 0.042% | 0.003 abs | PASS |
| `bus-14` | `lg_asym_ka` | 1.501828 | 1.502 | 1.715e-04 | 0.011% | 0.5% rel | PASS |
| `bus-15` | `lg_symm_ka` | 1.475182 | 1.475 | 1.819e-04 | 0.012% | 0.5% rel | PASS |
| `bus-15` | `lg_xr` | 12.518645 | 12.52 | 0.001355 | 0.011% | 0.5% rel | PASS |
| `bus-15` | `lg_mf` | 1.053668 | 1.054 | 3.322e-04 | 0.032% | 0.003 abs | PASS |
| `bus-15` | `lg_asym_ka` | 1.554352 | 1.555 | 6.483e-04 | 0.042% | 0.5% rel | PASS |
| `bus-16` | `lg_symm_ka` | 1.440223 | 1.44 | 2.233e-04 | 0.016% | 0.5% rel | PASS |
| `bus-16` | `lg_xr` | 12.492004 | 12.49 | 0.002004 | 0.016% | 0.5% rel | PASS |
| `bus-16` | `lg_mf` | 1.053428 | 1.054 | 5.720e-04 | 0.054% | 0.003 abs | PASS |
| `bus-16` | `lg_asym_ka` | 1.517172 | 1.518 | 8.284e-04 | 0.055% | 0.5% rel | PASS |
| `bus-17` | `lg_symm_ka` | 1.411731 | 1.412 | 2.689e-04 | 0.019% | 0.5% rel | PASS |
| `bus-17` | `lg_xr` | 12.54851 | 12.55 | 0.00149 | 0.012% | 0.5% rel | PASS |
| `bus-17` | `lg_mf` | 1.053937 | 1.054 | 6.341e-05 | 0.006% | 0.003 abs | PASS |
| `bus-17` | `lg_asym_ka` | 1.487875 | 1.488 | 1.249e-04 | 0.008% | 0.5% rel | PASS |
| `bus-18` | `lg_symm_ka` | 1.377157 | 1.377 | 1.572e-04 | 0.011% | 0.5% rel | PASS |
| `bus-18` | `lg_xr` | 12.488063 | 12.49 | 0.001937 | 0.016% | 0.5% rel | PASS |
| `bus-18` | `lg_mf` | 1.053393 | 1.054 | 6.074e-04 | 0.058% | 0.003 abs | PASS |
| `bus-18` | `lg_asym_ka` | 1.450687 | 1.451 | 3.129e-04 | 0.022% | 0.5% rel | PASS |
| `bus-19` | `lg_symm_ka` | 1.381239 | 1.381 | 2.389e-04 | 0.017% | 0.5% rel | PASS |
| `bus-19` | `lg_xr` | 13.015399 | 13.02 | 0.004601 | 0.035% | 0.5% rel | PASS |
| `bus-19` | `lg_mf` | 1.058154 | 1.059 | 8.460e-04 | 0.080% | 0.003 abs | PASS |
| `bus-19` | `lg_asym_ka` | 1.461563 | 1.462 | 4.365e-04 | 0.030% | 0.5% rel | PASS |
| `bus-2` | `lg_symm_ka` | 1.482138 | 1.482 | 1.381e-04 | 0.009% | 0.5% rel | PASS |
| `bus-2` | `lg_xr` | 12.709961 | 12.71 | 3.899e-05 | 0.000% | 0.5% rel | PASS |
| `bus-2` | `lg_mf` | 1.05539 | 1.056 | 6.104e-04 | 0.058% | 0.003 abs | PASS |
| `bus-2` | `lg_asym_ka` | 1.564233 | 1.565 | 7.668e-04 | 0.049% | 0.5% rel | PASS |
| `bus-20` | `lg_symm_ka` | 1.347363 | 1.347 | 3.628e-04 | 0.027% | 0.5% rel | PASS |
| `bus-20` | `lg_xr` | 12.956144 | 12.96 | 0.003856 | 0.030% | 0.5% rel | PASS |
| `bus-20` | `lg_mf` | 1.057605 | 1.058 | 3.947e-04 | 0.037% | 0.003 abs | PASS |
| `bus-20` | `lg_asym_ka` | 1.424978 | 1.426 | 0.001022 | 0.072% | 0.5% rel | PASS |
| `bus-21` | `lg_symm_ka` | 1.36938 | 1.369 | 3.795e-04 | 0.028% | 0.5% rel | PASS |
| `bus-21` | `lg_xr` | 13.036888 | 13.04 | 0.003112 | 0.024% | 0.5% rel | PASS |
| `bus-21` | `lg_mf` | 1.058369 | 1.059 | 6.311e-04 | 0.060% | 0.003 abs | PASS |
| `bus-21` | `lg_asym_ka` | 1.449309 | 1.45 | 6.913e-04 | 0.048% | 0.5% rel | PASS |
| `bus-22` | `lg_symm_ka` | 1.283895 | 1.284 | 1.053e-04 | 0.008% | 0.5% rel | PASS |
| `bus-22` | `lg_xr` | 13.131837 | 13.13 | 0.001837 | 0.014% | 0.5% rel | PASS |
| `bus-22` | `lg_mf` | 1.059318 | 1.06 | 6.816e-04 | 0.064% | 0.003 abs | PASS |
| `bus-22` | `lg_asym_ka` | 1.360053 | 1.361 | 9.467e-04 | 0.070% | 0.5% rel | PASS |
| `bus-23` | `lg_symm_ka` | 1.382142 | 1.382 | 1.418e-04 | 0.010% | 0.5% rel | PASS |
| `bus-23` | `lg_xr` | 12.828512 | 12.83 | 0.001488 | 0.012% | 0.5% rel | PASS |
| `bus-23` | `lg_mf` | 1.056457 | 1.057 | 5.434e-04 | 0.051% | 0.003 abs | PASS |
| `bus-23` | `lg_asym_ka` | 1.460173 | 1.461 | 8.271e-04 | 0.057% | 0.5% rel | PASS |
| `bus-24` | `lg_symm_ka` | 1.442038 | 1.442 | 3.760e-05 | 0.003% | 0.5% rel | PASS |
| `bus-24` | `lg_xr` | 11.016245 | 11.02 | 0.003755 | 0.034% | 0.5% rel | PASS |
| `bus-24` | `lg_mf` | 1.039162 | 1.04 | 8.376e-04 | 0.081% | 0.003 abs | PASS |
| `bus-24` | `lg_asym_ka` | 1.498511 | 1.499 | 4.887e-04 | 0.033% | 0.5% rel | PASS |
| `bus-25` | `lg_symm_ka` | 1.300793 | 1.301 | 2.071e-04 | 0.016% | 0.5% rel | PASS |
| `bus-25` | `lg_xr` | 11.85142 | 11.85 | 0.00142 | 0.012% | 0.5% rel | PASS |
| `bus-25` | `lg_mf` | 1.047514 | 1.048 | 4.858e-04 | 0.046% | 0.003 abs | PASS |
| `bus-25` | `lg_asym_ka` | 1.362599 | 1.363 | 4.010e-04 | 0.029% | 0.5% rel | PASS |
| `bus-26` | `lg_symm_ka` | 1.300245 | 1.3 | 2.449e-04 | 0.019% | 0.5% rel | PASS |
| `bus-26` | `lg_xr` | 12.281017 | 12.28 | 0.001017 | 0.008% | 0.5% rel | PASS |
| `bus-26` | `lg_mf` | 1.051529 | 1.052 | 4.708e-04 | 0.045% | 0.003 abs | PASS |
| `bus-26` | `lg_asym_ka` | 1.367245 | 1.367 | 2.454e-04 | 0.018% | 0.5% rel | PASS |
| `bus-27` | `lg_symm_ka` | 1.110419 | 1.11 | 4.190e-04 | 0.038% | 0.5% rel | PASS |
| `bus-27` | `lg_xr` | 11.777403 | 11.78 | 0.002597 | 0.022% | 0.5% rel | PASS |
| `bus-27` | `lg_mf` | 1.046774 | 1.047 | 2.260e-04 | 0.022% | 0.003 abs | PASS |
| `bus-27` | `lg_asym_ka` | 1.162358 | 1.162 | 3.578e-04 | 0.031% | 0.5% rel | PASS |
| `bus-28` | `lg_symm_ka` | 1.187325 | 1.187 | 3.255e-04 | 0.027% | 0.5% rel | PASS |
| `bus-28` | `lg_xr` | 11.899693 | 11.9 | 3.074e-04 | 0.003% | 0.5% rel | PASS |
| `bus-28` | `lg_mf` | 1.047997 | 1.048 | 3.074e-06 | 0.000% | 0.003 abs | PASS |
| `bus-28` | `lg_asym_ka` | 1.244313 | 1.244 | 3.134e-04 | 0.025% | 0.5% rel | PASS |
| `bus-29` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-29` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-29` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-3` | `lg_symm_ka` | 1.583338 | 1.583 | 3.384e-04 | 0.021% | 0.5% rel | PASS |
| `bus-3` | `lg_xr` | 12.704555 | 12.7 | 0.004555 | 0.036% | 0.5% rel | PASS |
| `bus-3` | `lg_mf` | 1.055341 | 1.056 | 6.590e-04 | 0.062% | 0.003 abs | PASS |
| `bus-3` | `lg_asym_ka` | 1.670962 | 1.672 | 0.001038 | 0.062% | 0.5% rel | PASS |
| `bus-30` | `lg_symm_ka` | 1.725608 | 1.726 | 3.917e-04 | 0.023% | 0.5% rel | PASS |
| `bus-30` | `lg_xr` | 10.291412 | 10.29 | 0.001412 | 0.014% | 0.5% rel | PASS |
| `bus-30` | `lg_mf` | 1.032623 | 1.033 | 3.773e-04 | 0.037% | 0.003 abs | PASS |
| `bus-30` | `lg_asym_ka` | 1.781902 | 1.782 | 9.772e-05 | 0.005% | 0.5% rel | PASS |
| `bus-31` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-31` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-31` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-32` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-32` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-32` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-33` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-33` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-33` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-34` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-34` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-34` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-35` | `lg_symm_ka` | 0.954733 | 0.955 | 2.668e-04 | 0.028% | 0.5% rel | PASS |
| `bus-35` | `lg_xr` | 16.318814 | 16.32 | 0.001186 | 0.007% | 0.5% rel | PASS |
| `bus-35` | `lg_mf` | 1.090188 | 1.09 | 1.881e-04 | 0.017% | 0.003 abs | PASS |
| `bus-35` | `lg_asym_ka` | 1.040839 | 1.041 | 1.612e-04 | 0.015% | 0.5% rel | PASS |
| `bus-36` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-36` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-36` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-37` | `lg_symm_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-37` | `lg_asym_ka` | 0 | 0 | 0 | 0.000% | 0.01 kA abs (reference 0: no zero-seq path) | PASS |
| `bus-37` | `lg_mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-38` | `lg_symm_ka` | 1.096756 | 1.097 | 2.436e-04 | 0.022% | 0.5% rel | PASS |
| `bus-38` | `lg_xr` | 13.75663 | 13.76 | 0.00337 | 0.024% | 0.5% rel | PASS |
| `bus-38` | `lg_mf` | 1.065566 | 1.066 | 4.337e-04 | 0.041% | 0.003 abs | PASS |
| `bus-38` | `lg_asym_ka` | 1.168667 | 1.169 | 3.334e-04 | 0.029% | 0.5% rel | PASS |
| `bus-4` | `lg_symm_ka` | 1.705125 | 1.705 | 1.251e-04 | 0.007% | 0.5% rel | PASS |
| `bus-4` | `lg_xr` | 12.630243 | 12.63 | 2.432e-04 | 0.002% | 0.5% rel | PASS |
| `bus-4` | `lg_mf` | 1.054672 | 1.055 | 3.278e-04 | 0.031% | 0.003 abs | PASS |
| `bus-4` | `lg_asym_ka` | 1.798348 | 1.799 | 6.520e-04 | 0.036% | 0.5% rel | PASS |
| `bus-5` | `lg_symm_ka` | 1.755658 | 1.756 | 3.416e-04 | 0.019% | 0.5% rel | PASS |
| `bus-5` | `lg_xr` | 12.645459 | 12.65 | 0.004541 | 0.036% | 0.5% rel | PASS |
| `bus-5` | `lg_mf` | 1.054809 | 1.055 | 1.909e-04 | 0.018% | 0.003 abs | PASS |
| `bus-5` | `lg_asym_ka` | 1.851885 | 1.852 | 1.154e-04 | 0.006% | 0.5% rel | PASS |
| `bus-6` | `lg_symm_ka` | 1.598904 | 1.599 | 9.625e-05 | 0.006% | 0.5% rel | PASS |
| `bus-6` | `lg_xr` | 12.778716 | 12.78 | 0.001284 | 0.010% | 0.5% rel | PASS |
| `bus-6` | `lg_mf` | 1.056008 | 1.056 | 8.443e-06 | 0.001% | 0.003 abs | PASS |
| `bus-6` | `lg_asym_ka` | 1.688456 | 1.689 | 5.441e-04 | 0.032% | 0.5% rel | PASS |
| `bus-7` | `lg_symm_ka` | 1.588898 | 1.589 | 1.017e-04 | 0.006% | 0.5% rel | PASS |
| `bus-7` | `lg_xr` | 12.729667 | 12.73 | 3.327e-04 | 0.003% | 0.5% rel | PASS |
| `bus-7` | `lg_mf` | 1.055567 | 1.056 | 4.330e-04 | 0.041% | 0.003 abs | PASS |
| `bus-7` | `lg_asym_ka` | 1.677189 | 1.678 | 8.114e-04 | 0.048% | 0.5% rel | PASS |
| `bus-8` | `lg_symm_ka` | 1.167895 | 1.168 | 1.052e-04 | 0.009% | 0.5% rel | PASS |
| `bus-8` | `lg_xr` | 13.458465 | 13.46 | 0.001535 | 0.011% | 0.5% rel | PASS |
| `bus-8` | `lg_mf` | 1.062585 | 1.063 | 4.154e-04 | 0.039% | 0.003 abs | PASS |
| `bus-8` | `lg_asym_ka` | 1.240987 | 1.241 | 1.295e-05 | 0.001% | 0.5% rel | PASS |
| `bus-9` | `lg_symm_ka` | 1.659655 | 1.66 | 3.452e-04 | 0.021% | 0.5% rel | PASS |
| `bus-9` | `lg_xr` | 12.60371 | 12.6 | 0.00371 | 0.029% | 0.5% rel | PASS |
| `bus-9` | `lg_mf` | 1.054433 | 1.055 | 5.666e-04 | 0.054% | 0.003 abs | PASS |
| `bus-9` | `lg_asym_ka` | 1.749995 | 1.751 | 0.001005 | 0.057% | 0.5% rel | PASS |

### `tr60909_4_sc_3ph` — IEC TR 60909-4 HV test network 3ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** IEC TR 60909-4 (2000 ed. clause 6 / 2021 ed. clause 9) Table 1 published Ik'' at busbars 1-8 (380/110/30/10 kV network with power-station units, three-winding transformers and asynchronous motors)
- **Provenance:** tool=IEC TR 60909-4 published results (Table 1), version=2000 ed. clause 6 / 2021 ed. clause 9
- **Messages:** Buses missing in reference: ['bus-h', 'bus-hg1', 'bus-hg2', 'bus-t5lv', 'bus-t6lv']

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-1` | `ikss_ka` | 40.644726 | 40.6447 | 2.598e-05 | 0.000% | 0.5% rel | PASS |
| `bus-2` | `ikss_ka` | 31.783059 | 31.7831 | 4.090e-05 | 0.000% | 0.5% rel | PASS |
| `bus-3` | `ikss_ka` | 19.672956 | 19.673 | 4.418e-05 | 0.000% | 0.5% rel | PASS |
| `bus-4` | `ikss_ka` | 16.227656 | 16.2277 | 4.431e-05 | 0.000% | 0.5% rel | PASS |
| `bus-5` | `ikss_ka` | 33.189413 | 33.1894 | 1.264e-05 | 0.000% | 0.5% rel | PASS |
| `bus-6` | `ikss_ka` | 37.562881 | 37.5629 | 1.884e-05 | 0.000% | 0.5% rel | PASS |
| `bus-7` | `ikss_ka` | 25.589465 | 25.5895 | 3.528e-05 | 0.000% | 0.5% rel | PASS |
| `bus-8` | `ikss_ka` | 13.577772 | 13.5778 | 2.836e-05 | 0.000% | 0.5% rel | PASS |

### `tr60909_4_sc_1ph` — IEC TR 60909-4 HV test network 1ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** IEC TR 60909-4 Table 3 published Ik'' (line-to-earth) at busbars 2-5; earthing points: T4 MV star, T1 HV star via 22 ohm reactor R1, Q2 feeder
- **Provenance:** tool=IEC TR 60909-4 published results (Table 3), version=2000 ed. clause 6 / 2021 ed. clause 9
- **Messages:** Buses missing in reference: ['bus-1', 'bus-6', 'bus-7', 'bus-8', 'bus-h', 'bus-hg1', 'bus-hg2', 'bus-t5lv', 'bus-t6lv']

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-2` | `ikss_ka` | 15.972216 | 15.9722 | 1.560e-05 | 0.000% | 0.5% rel | PASS |
| `bus-3` | `ikss_ka` | 10.410564 | 10.4106 | 3.569e-05 | 0.000% | 0.5% rel | PASS |
| `bus-4` | `ikss_ka` | 9.049797 | 9.0498 | 2.908e-06 | 0.000% | 0.5% rel | PASS |
| `bus-5` | `ikss_ka` | 17.0452 | 17.0452 | 3.563e-07 | 0.000% | 0.5% rel | PASS |

### `tr60909_4_sc_2ph` — IEC TR 60909-4 HV test network 2ph SC (max) (PASS)

- **Study:** `short_circuit_iec`
- **Reference:** TR 60909-4 publishes no 2ph results; reference values computed with DIgSILENT PowerFactory IEC 60909 (as recorded in pandapower's test_iec60909_4) on the identical network
- **Provenance:** tool=DIgSILENT PowerFactory (IEC 60909), version=values as recorded in pandapower test_iec60909_4.py (test_iec_60909_4_2ph)
- **Messages:** Buses missing in reference: ['bus-h', 'bus-hg1', 'bus-hg2', 'bus-t5lv', 'bus-t6lv']

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-1` | `ikss_ka` | 35.199365 | 35.1994 | 3.477e-05 | 0.000% | 0.5% rel | PASS |
| `bus-2` | `ikss_ka` | 27.524937 | 27.5249 | 3.659e-05 | 0.000% | 0.5% rel | PASS |
| `bus-3` | `ikss_ka` | 17.03728 | 17.0373 | 2.050e-05 | 0.000% | 0.5% rel | PASS |
| `bus-4` | `ikss_ka` | 14.053562 | 14.0536 | 3.793e-05 | 0.000% | 0.5% rel | PASS |
| `bus-5` | `ikss_ka` | 28.742874 | 28.7429 | 2.552e-05 | 0.000% | 0.5% rel | PASS |
| `bus-6` | `ikss_ka` | 32.530409 | 32.5304 | 9.321e-06 | 0.000% | 0.5% rel | PASS |
| `bus-7` | `ikss_ka` | 22.161127 | 22.1611 | 2.652e-05 | 0.000% | 0.5% rel | PASS |
| `bus-8` | `ikss_ka` | 11.758695 | 11.7586 | 9.517e-05 | 0.001% | 0.5% rel | PASS |

### `ansi_3w_3ph` — Three-winding transformer ANSI C37.010 3ph SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ exported from the same grid; 3W star-point model check at all three windings (115/13.8/4.16 kV)
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-15
- **Messages:** IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-hv` | `symm_ka` | 10.040874 | 10.041 | 1.258e-04 | 0.001% | 0.5% rel | PASS |
| `bus-hv` | `xr` | 20 | 20 | 3.553e-15 | 0.000% | 0.5% rel | PASS |
| `bus-hv` | `mf` | 1.058 | 1.058 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-hv` | `asym_ka` | 10.623245 | 10.621 | 0.002245 | 0.021% | 0.5% rel | PASS |
| `bus-lv` | `symm_ka` | 21.351763 | 21.352 | 2.369e-04 | 0.001% | 0.5% rel | PASS |
| `bus-lv` | `xr` | 23.617826 | 23.62 | 0.002174 | 0.009% | 0.5% rel | PASS |
| `bus-lv` | `mf` | 1.083943 | 1.084 | 5.739e-05 | 0.005% | 0.003 abs | PASS |
| `bus-lv` | `asym_ka` | 23.144086 | 23.143 | 0.001086 | 0.005% | 0.5% rel | PASS |
| `bus-mv` | `symm_ka` | 10.914055 | 10.914 | 5.500e-05 | 0.001% | 0.5% rel | PASS |
| `bus-mv` | `xr` | 24.194504 | 24.19 | 0.004504 | 0.019% | 0.5% rel | PASS |
| `bus-mv` | `mf` | 1.088362 | 1.088 | 3.615e-04 | 0.033% | 0.003 abs | PASS |
| `bus-mv` | `asym_ka` | 11.878438 | 11.875 | 0.003438 | 0.029% | 0.5% rel | PASS |

### `ansi_motors_momentary` — ANSI motors (induction + synchronous) momentary duty vs PSS/E (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on RAW+SEQ with CIMIND induction machine (1500 hp, LRC 6) and synchronous motor (X''d 0.2). PSS/E interrupting symm uses the 1.0xX'' (first-cycle) motor network, so this case compares VoltEngine momentary symm/XR and the multiplying factor; VoltEngine's interrupting network applies the C37.010 bracket multipliers (1.5x here), a documented convention difference of 1.7-2.8% on this grid.
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-15
- **Messages:** IEEE C37.010 (3ph, e_over_z, total basis, CPT=3 cycles @ 60 Hz, E=1 pu, motors=on): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-indmt` | `symm_ka` | 17.881342 | 17.882 | 6.580e-04 | 0.004% | 0.5% rel | PASS |
| `bus-indmt` | `xr` | 14.916333 | 14.92 | 0.003667 | 0.025% | 0.5% rel | PASS |
| `bus-indmt` | `mf` | 1.018177 | 1.021 | 0.002823 | 0.276% | 0.01 abs | PASS |
| `bus-synmt` | `symm_ka` | 14.994372 | 14.995 | 6.278e-04 | 0.004% | 0.5% rel | PASS |
| `bus-synmt` | `xr` | 14.439298 | 14.44 | 7.015e-04 | 0.005% | 0.5% rel | PASS |
| `bus-synmt` | `mf` | 1.013557 | 1.018 | 0.004443 | 0.436% | 0.01 abs | PASS |
| `bus-utility` | `symm_ka` | 22.062542 | 22.063 | 4.581e-04 | 0.002% | 0.5% rel | PASS |
| `bus-utility` | `xr` | 15.901083 | 15.9 | 0.001083 | 0.007% | 0.5% rel | PASS |
| `bus-utility` | `mf` | 1.026456 | 1.028 | 0.001544 | 0.150% | 0.01 abs | PASS |

### `ansi_30cycle_delayed` — ANSI 30-cycle delayed network vs PSS/E transient reactance (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3, OPTIONS(1)=transient) at CPT 30 cycles on RAW+SEQ exported from the same grid with generator X'd written into SEQ ZXPPDV (PSS/E builds its symmetrical network from ZXPPDV regardless of OPTIONS(1)). PSS/E has no separate 30-cycle network; X'd in place of X''d is its equivalent of VoltEngine's delayed network (generators at X'd, motors omitted).
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=100.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'transient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.5, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-15
- **Messages:** IEEE C37.010 (3ph, e_over_z, total basis, CPT=30 cycles @ 60 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-hv` | `delayed_sym_ka` | 10.418854 | 10.419 | 1.461e-04 | 0.001% | 0.5% rel | PASS |
| `bus-hv` | `delayed_xr` | 21.588293 | 21.59 | 0.001707 | 0.008% | 0.5% rel | PASS |
| `bus-lv` | `delayed_sym_ka` | 24.037924 | 24.038 | 7.619e-05 | 0.000% | 0.5% rel | PASS |
| `bus-lv` | `delayed_xr` | 30.534649 | 30.53 | 0.004649 | 0.015% | 0.5% rel | PASS |
| `bus-mv` | `delayed_sym_ka` | 15.104521 | 15.105 | 4.791e-04 | 0.003% | 0.5% rel | PASS |
| `bus-mv` | `delayed_xr` | 54.419017 | 54.42 | 9.833e-04 | 0.002% | 0.5% rel | PASS |

### `factory_ansi_2ph` — Factory substation ANSI C37.010 2ph (line-to-line) SC (PASS)

- **Study:** `short_circuit_ansi`
- **Reference:** PSS/E Xplore 36.7.1 ANSI (ansi_3) on factory RAW+SEQ (50 Hz, PV out of service); ansi_3 has no line-to-line output columns (its report is fixed 3ph / LG / LLG), so the reference scales PSS/E's 3ph symm/asym/MVA by sqrt(3)/2 with X/R and factor unchanged — exact for Z2=Z1. VoltEngine aligned as in factory_ansi_3ph (decrement_mode=local, basis=total, contact_parting_s=0.05, E=1.0 pu, impedance_method=e_over_z, include_motors=False) with fault=2ph (Z2=Z1, 3ph MF curves).
- **Provenance:** tool=PSS/E Xplore, version=36.7.1, input_kind=raw, sbase_mva=1.0, ansi_options={'activity': 'ANSI (ansi_3)', 'generator_reactance': 'subtransient', 'decrement': 'local (ac+dc, tables 1-2)', 'basis': 'total', 'contact_parting_s': 0.05, 'prefault_pu': 1.0, 'r_from_x_divisors': [40.0, 80.0, 40.0, 80.0], 'report': 'R and X considered (option 4 = 5)'}, ll_from_3ph=symm/asym/MVA scaled by sqrt(3)/2 from PSS/E ansi_3 3ph duty (ansi_3 has no LL columns); xr/mf unchanged, precision=PSS/E report rounding: kA 3 decimals, X/R 2 decimals, factor 3 decimals, date=2026-12-15
- **Messages:** IEEE C37.010 (2ph, e_over_z, total basis, CPT=2.5 cycles @ 50 Hz, E=1 pu, motors=off): separate R/X networks, transformer taps retained, phase shift/loads/shunts/charging zeroed.

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `bus-04kv` | `symm_ka` | 21.516027 | 21.516401 | 3.739e-04 | 0.002% | 0.5% rel | PASS |
| `bus-04kv` | `xr` | 4.62845 | 4.63 | 0.00155 | 0.033% | 0.5% rel | PASS |
| `bus-04kv` | `mf` | 1.005771 | 1.005 | 7.707e-04 | 0.077% | 0.003 abs | PASS |
| `bus-04kv` | `asym_ka` | 21.64019 | 21.633315 | 0.006875 | 0.032% | 0.5% rel | PASS |
| `bus-11kv` | `symm_ka` | 11.363636 | 11.363985 | 3.490e-04 | 0.003% | 0.5% rel | PASS |
| `bus-11kv` | `xr` | 10 | 10 | 0 | 0.000% | 0.5% rel | PASS |
| `bus-11kv` | `mf` | 1.035 | 1.035 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-11kv` | `asym_ka` | 11.761364 | 11.761491 | 1.274e-04 | 0.001% | 0.5% rel | PASS |
| `bus-mcc` | `symm_ka` | 14.999516 | 14.99956 | 4.349e-05 | 0.000% | 0.5% rel | PASS |
| `bus-mcc` | `xr` | 2.033947 | 2.03 | 0.003947 | 0.194% | 0.02 abs | PASS |
| `bus-mcc` | `mf` | 1 | 1 | 0 | 0.000% | 0.003 abs | PASS |
| `bus-mcc` | `asym_ka` | 14.999516 | 14.99956 | 4.349e-05 | 0.000% | 0.5% rel | PASS |

### `rbts_bus2_reliability` — RBTS Bus 2 distribution reliability (Allan et al. 1991, C3) (PASS)

- **Study:** `reliability`
- **Reference:** Allan, Billinton, Sjarief, Goel & So, 'A reliability test system for educational purposes — basic distribution system data and results', IEEE Trans. Power Systems 6(2), 1991 (RBTS Bus 2, configuration C3: lateral fuses, main disconnectors, alternate supply, load-point transformers repaired). System SAIFI 0.248, SAIDI 3.61 h, ENS 38.4 MWh/yr and per-feeder indices as published; load-point failure rates from Allan's FMEA component sums (LP1 0.240/yr, LP8/LP9 0.140/yr published; LP1 U = 3.58 h/yr published)
- **Provenance:** configuration=C3: disconnectors + fuses + alternate supply + transformer repair, date=2026-12-15
- **Messages:** F2 SAIDI/ENS not compared: Allan's FMEA counts LP9's immediately upstream section at repair; VoltEngine credits tie backfeed at the feeder-end node (F2 has 2 of 1908 customers; system effect <0.5%).; Busbar failures (Allan 0.001/yr per load point) are not modelled; effect <0.5% on load-point lambda.; LP8/LP9 are small users without load-point transformers in Allan's data, matching the published lambda of 0.140/yr.; ENS reference 38.4 MWh/yr is Allan's published value; recomputation from his per-feeder table gives 37.7 MWh/yr (1.8% spread, inside tolerance).

| element | quantity | VoltEngine | reference | abs delta | rel delta | tolerance | pass |
|---|---|---:|---:|---:|---:|---|---|
| `system` | `saifi` | 0.248255 | 0.248 | 2.555e-04 | 0.103% | 3% rel | PASS |
| `system` | `saidi` | 3.609878 | 3.61 | 1.222e-04 | 0.003% | 4% rel | PASS |
| `system` | `ens_mwh` | 37.250208 | 38.4 | 1.149792 | 2.994% | 6% rel | PASS |
| `f1` | `saifi` | 0.248014 | 0.248 | 1.445e-05 | 0.006% | 3% rel | PASS |
| `f1` | `saidi` | 3.616028 | 3.62 | 0.003972 | 0.110% | 4% rel | PASS |
| `f1` | `ens_mwh` | 13.101674 | 13.172 | 0.070326 | 0.534% | 6% rel | PASS |
| `f2` | `saifi` | 0.139787 | 0.14 | 2.127e-04 | 0.152% | 3% rel | PASS |
| `f3` | `saifi` | 0.249936 | 0.25 | 6.389e-05 | 0.026% | 3% rel | PASS |
| `f3` | `saidi` | 3.620789 | 3.62 | 7.890e-04 | 0.022% | 4% rel | PASS |
| `f3` | `ens_mwh` | 11.11546 | 11.203 | 0.08754 | 0.781% | 6% rel | PASS |
| `f4` | `saifi` | 0.247149 | 0.247 | 1.493e-04 | 0.060% | 3% rel | PASS |
| `f4` | `saidi` | 3.60252 | 3.61 | 0.00748 | 0.207% | 4% rel | PASS |
| `f4` | `ens_mwh` | 12.090197 | 12.248 | 0.157803 | 1.288% | 6% rel | PASS |
| `lp1` | `lambda_per_year` | 0.23925 | 0.239 | 2.500e-04 | 0.105% | 3% rel | PASS |
| `lp1` | `u_h_per_year` | 3.57525 | 3.58 | 0.00475 | 0.133% | 5% rel | PASS |
| `lp2` | `lambda_per_year` | 0.25225 | 0.252 | 2.500e-04 | 0.099% | 3% rel | PASS |
| `lp3` | `lambda_per_year` | 0.252309 | 0.252 | 3.086e-04 | 0.122% | 3% rel | PASS |
| `lp4` | `lambda_per_year` | 0.239311 | 0.239 | 3.107e-04 | 0.130% | 3% rel | PASS |
| `lp5` | `lambda_per_year` | 0.252323 | 0.252 | 3.226e-04 | 0.128% | 3% rel | PASS |
| `lp6` | `lambda_per_year` | 0.249074 | 0.249 | 7.362e-05 | 0.030% | 3% rel | PASS |
| `lp7` | `lambda_per_year` | 0.252325 | 0.252 | 3.247e-04 | 0.129% | 3% rel | PASS |
| `lp8` | `lambda_per_year` | 0.13975 | 0.14 | 2.500e-04 | 0.179% | 3% rel | PASS |
| `lp9` | `lambda_per_year` | 0.139825 | 0.14 | 1.753e-04 | 0.125% | 3% rel | PASS |
| `lp10` | `lambda_per_year` | 0.2425 | 0.243 | 5.000e-04 | 0.206% | 3% rel | PASS |
| `lp11` | `lambda_per_year` | 0.252316 | 0.252 | 3.161e-04 | 0.125% | 3% rel | PASS |
| `lp12` | `lambda_per_year` | 0.255566 | 0.256 | 4.342e-04 | 0.170% | 3% rel | PASS |
| `lp13` | `lambda_per_year` | 0.252393 | 0.252 | 3.928e-04 | 0.156% | 3% rel | PASS |
| `lp14` | `lambda_per_year` | 0.255642 | 0.256 | 3.581e-04 | 0.140% | 3% rel | PASS |
| `lp15` | `lambda_per_year` | 0.242705 | 0.243 | 2.947e-04 | 0.121% | 3% rel | PASS |
| `lp16` | `lambda_per_year` | 0.25225 | 0.252 | 2.500e-04 | 0.099% | 3% rel | PASS |
| `lp17` | `lambda_per_year` | 0.2425 | 0.243 | 5.000e-04 | 0.206% | 3% rel | PASS |
| `lp18` | `lambda_per_year` | 0.242599 | 0.243 | 4.010e-04 | 0.165% | 3% rel | PASS |
| `lp19` | `lambda_per_year` | 0.255597 | 0.256 | 4.030e-04 | 0.157% | 3% rel | PASS |
| `lp20` | `lambda_per_year` | 0.255649 | 0.256 | 3.507e-04 | 0.137% | 3% rel | PASS |
| `lp21` | `lambda_per_year` | 0.252455 | 0.252 | 4.553e-04 | 0.181% | 3% rel | PASS |
| `lp22` | `lambda_per_year` | 0.255705 | 0.256 | 2.947e-04 | 0.115% | 3% rel | PASS |
