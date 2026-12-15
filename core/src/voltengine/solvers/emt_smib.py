"""EMT transient simulation of a synchronous machine on an infinite bus.

Task_now Step 5 EMT path. Rotor-frame (dq) transient model with dynamic
stator fluxes, integrated with fixed-step RK4 at sub-millisecond steps; the
network is algebraic in the synchronously-rotating frame (standard dq-EMT
interface), so stator-flux dynamics produce the fault-inception DC offset
and decaying-DC current phenomena that RMS phasor engines cannot represent.
Terminal abc waveforms are reconstructed from the rotating-frame solution.

Model (pu on machine base; rotor frame with axis 1 along internal emf Ē′;
states δ, ω, ψ1, ψ2, λE):

- Current flux ψ̂ = x′·Î (dynamic states ψ1, ψ2):
  ψ̇1 = ω0(Ē′ − V1 + ωψ2),  ψ̇2 = ω0(−V2 − ωψ1)   (Ra neglected ≈ 0 pu)
  ⟹ steady state V̂ = Ē′ − jx′Î (voltage behind transient reactance).
- Internal emf Ē′ = ω·λE with flux decay (ω≈1 form):
  T′d0·λ̇E ≈ (Efd − ωλE − (xd − x′)·Idemag)/ω, Idemag = −Im(Î)
- Swing: δ̇ = ω0(ω−1);  ω̇ = (Pm − Te − D(ω−1))/(2H), Te = Pe/ω,
  Pe = Re(V̂·conj(Î)) (guarded near ω = 0).
- Network: infinite bus V∞∠0 through R+jX; optional terminal fault shunt
  Zf = Rf (per-phase resistance, balanced) during [t_on, t_off], solved
  algebraically in the sync frame each step.
- Efd, Pm constant (no exciter/governor in the EMT path). Initial states
  solve the steady-state phasor equations for the requested P0 and
  terminal-voltage magnitude: exact equilibrium at t = 0.

Excluded (documented): salient-pole x′q ≠ x′d, subtransient/damper branches,
network travelling-wave/line-capacitance transients, saturation,
unbalanced faults. For detailed controls use the ANDES
GENROU+EXST1+TGOV1 RMS path.

Waveforms ``va_pu``/``ia_pu`` are instantaneous pu reconstructed as
√2·Re(phasor·e^{jω0t}) (settled RMS = phasor pu). ``delta_deg`` is the
textbook rotor angle (internal emf behind x′ relative to V∞).

Validation (tests/test_emt_smib.py): steady-state invariance, analytic
round-rotor δ0 and small-signal period, abc RMS/peak, fault dip + recovery,
DC-offset evidence in fault current waveform.
"""

from __future__ import annotations

import cmath
import math

import numpy as np


def _newton(func, x0, tol=1e-11, max_iter=60):
    x = np.array(x0, dtype=float)
    for _ in range(max_iter):
        f = np.array(func(x), dtype=float)
        if np.max(np.abs(f)) < tol:
            return x
        n = len(x)
        jac = np.empty((n, n))
        for j in range(n):
            h = 1e-7 * max(1.0, abs(x[j]))
            xp = x.copy()
            xp[j] += h
            jac[:, j] = (np.array(func(xp), dtype=float) - f) / h
        try:
            step = np.linalg.solve(jac, f)
        except np.linalg.LinAlgError as exc:
            raise ValueError("EMT initial-condition solve failed (singular Jacobian).") from exc
        x = x - step
        if not np.all(np.isfinite(x)):
            raise ValueError("EMT initial-condition solve diverged.")
    if np.max(np.abs(func(x))) >= 1e-8:
        raise ValueError("EMT initial-condition solve did not converge; check P0/Vterm feasibility.")
    return x


def steady_state_initial(p0_pu, v_term_pu, v_inf_pu, r_pu, x_pu, xd_pu, xp_pu):
    """Phasor steady state (RMS pu): unknowns V-term angle, δ, E′ magnitude."""
    z_line = complex(r_pu, x_pu)
    if abs(z_line) == 0:
        raise ValueError("Line impedance must be non-zero for the EMT SMIB steady state.")

    def equations(u):
        phi, delta, emag = u
        v = v_term_pu * cmath.exp(1j * phi)
        i = (v - v_inf_pu) / z_line
        e = emag * cmath.exp(1j * delta)
        kvl = e - v - 1j * xp_pu * i
        return (kvl.real, kvl.imag, (v * i.conjugate()).real - p0_pu)

    u = _newton(equations, [0.2, 0.7, v_term_pu + xp_pu * abs(p0_pu)])
    phi, delta, emag = (float(v) for v in u)
    v = v_term_pu * cmath.exp(1j * phi)
    i = (v - v_inf_pu) / z_line
    id_demag = -(i * cmath.exp(-1j * delta)).imag
    return {
        "phi_rad": phi,
        "delta_rad": delta,
        "e_prime_pu": emag,
        "efd_pu": emag + (xd_pu - xp_pu) * id_demag,
        "i_rms": i,
        "v_rms": v,
        "q0_pu": (v * i.conjugate()).imag,
    }


def simulate_emt_smib(params: dict | None = None) -> dict:
    """Run the dq-flux EMT SMIB simulation. See module docstring for the model.

    Params (machine-base pu) with defaults: frequency_hz=50, H=5, D=1,
    xd=1.8, x_prime_pu=0.3 (alias ``xdp``), tdp0_s=8, r_pu=0.0, x_pu=0.4,
    v_inf_pu=1.0, p0_pu=0.8, v_term_pu=1.05, efd_pu=None (steady state),
    pm_pu=None (= p0_pu), tf=1.0, dt=0.00025,
    fault=None or {"t_on_s", "t_off_s", "rf_pu"}.
    """
    p = dict(params or {})
    freq = float(p.get("frequency_hz", 50.0))
    omega0 = 2.0 * math.pi * freq
    H = float(p.get("H", 5.0))
    D = float(p.get("D", 1.0))
    xd = float(p.get("xd", 1.8))
    xp = float(p.get("x_prime_pu", p.get("xdp", 0.3)))
    tdp0 = float(p.get("tdp0_s", 8.0))
    r_line = float(p.get("r_pu", 0.0))
    x_line = float(p.get("x_pu", 0.4))
    v_inf = float(p.get("v_inf_pu", 1.0))
    p0 = float(p.get("p0_pu", 0.8))
    v_term = float(p.get("v_term_pu", 1.05))
    tf = float(p.get("tf", 1.0))
    dt = float(p.get("dt", 0.00025))
    fault = p.get("fault")

    if min(freq, H, xd, xp, tdp0, v_term, v_inf) <= 0:
        raise ValueError("EMT parameters must be positive (frequency, H, xd, x', T'd0, voltages).")
    if xp > xd:
        raise ValueError("Transient reactance x' cannot exceed xd.")
    if tf <= 0 or dt <= 0:
        raise ValueError("tf and dt must be positive.")
    n_steps = int(round(tf / dt))
    if n_steps < 2 or n_steps > 200_000:
        raise ValueError(f"tf/dt gives {n_steps} steps; keep within 2..200000 (adjust dt).")

    t_on = t_off = rf = None
    if fault:
        t_on = float(fault["t_on_s"])
        t_off = float(fault["t_off_s"]) if fault.get("t_off_s") is not None else None
        rf = float(fault["rf_pu"])
        if rf < 0 or t_on < 0 or (t_off is not None and t_off <= t_on):
            raise ValueError("Fault needs rf_pu >= 0 and 0 <= t_on_s < t_off_s.")
        if rf == 0:
            rf = 1e-6

    ss = steady_state_initial(p0, v_term, v_inf, r_line, x_line, xd, xp)
    efd = float(p["efd_pu"]) if p.get("efd_pu") is not None else ss["efd_pu"]
    pm = float(p["pm_pu"]) if p.get("pm_pu") is not None else p0

    z_line = complex(r_line, x_line)
    # State: [delta, omega_pu, psi1, psi2, lambda_E] where psi = x'·Î_r (current flux)
    # and lambda_E is the source flux along axis 2 (Ē' = ω·lambda_E along axis 1).
    v_rot0 = ss["v_rms"] * cmath.exp(-1j * ss["delta_rad"])
    psi0 = 1j * (v_rot0 - ss["e_prime_pu"])  # steady state: Ê − V̂_r − jψ̂ = 0 (ω=1)
    y = np.array([ss["delta_rad"], 1.0, psi0.real, psi0.imag, ss["e_prime_pu"]], dtype=float)

    def fault_on(t):
        return t_on is not None and t >= t_on and (t_off is None or t < t_off)

    def network(i_sync, on):
        # Terminal voltage: V̂_t = V∞ + Ẑ·Î_L, Î_L = Î_m − Î_fault (KCL at terminal).
        if on:
            zf = complex(rf, 0.0)
            return (v_inf + z_line * i_sync) / (1.0 + z_line / zf)
        return v_inf + z_line * i_sync

    def deriv(yv, t):
        delta, omega, psi1, psi2, lam = yv
        psi = complex(psi1, psi2)  # ψ̃ = x'·Î_r (current flux linkage, pu)
        i_rot = psi / xp
        i_sync = i_rot * cmath.exp(1j * delta)
        v_sync = network(i_sync, fault_on(t))
        v_rot = v_sync * cmath.exp(-1j * delta)
        pe = (v_rot * i_rot.conjugate()).real
        omega_safe = max(omega, 0.05)
        te = pe / omega_safe
        id_demag = -i_rot.imag
        d = np.empty(5)
        d[0] = omega0 * (omega - 1.0)
        d[1] = (pm - te - D * (omega - 1.0)) / (2.0 * H)  # ω is in pu: dω/dt = ΔP/(2H)
        e_prime = omega_safe * lam
        d[2] = omega0 * (e_prime - v_rot.real + omega * psi2)
        d[3] = omega0 * (-v_rot.imag - omega * psi1)
        d[4] = (efd - omega_safe * lam - (xd - xp) * id_demag) / (omega_safe * tdp0)
        return d

    def outputs(yv, t):
        delta, omega, psi1, psi2, lam = yv
        psi = complex(psi1, psi2)
        i_rot = psi / xp
        i_sync = i_rot * cmath.exp(1j * delta)
        v_sync = network(i_sync, fault_on(t))
        ang = omega0 * t
        va = math.sqrt(2.0) * (v_sync * cmath.exp(1j * ang)).real
        ia = math.sqrt(2.0) * (i_sync * cmath.exp(1j * ang)).real
        return va, ia, abs(v_sync)

    stride = max(1, int(math.ceil(n_steps / 20000)))
    t_out, delta_out, omega_out, vm_out, va_out, ia_out = [], [], [], [], [], []

    def record(k, yv):
        t = k * dt
        va, ia, vm = outputs(yv, t)
        t_out.append(t)
        delta_out.append(math.degrees(float(yv[0])))
        omega_out.append(float(yv[1]))
        vm_out.append(vm)
        va_out.append(va)
        ia_out.append(ia)

    record(0, y)
    for k in range(n_steps):
        t = k * dt
        k1 = deriv(y, t)
        k2 = deriv(y + 0.5 * dt * k1, t + 0.5 * dt)
        k3 = deriv(y + 0.5 * dt * k2, t + 0.5 * dt)
        k4 = deriv(y + dt * k3, t + dt)
        y = y + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        if (k + 1) % stride == 0 or k + 1 == n_steps:
            record(k + 1, y)

    return {
        "study": "emt_smib",
        "solver": "emt-dq-flux-rk4 (Sauer-Pai transient model with stator fluxes)",
        "converged": bool(np.all(np.isfinite(y))),
        "t": t_out,
        "delta_deg": delta_out,
        "omega_pu": omega_out,
        "v_term_pu": vm_out,
        "va_pu": va_out,
        "ia_pu": ia_out,
        "initial": {
            "p0_pu": p0,
            "q0_pu": ss["q0_pu"],
            "v_term_pu": v_term,
            "efd_pu": efd,
            "delta0_deg": math.degrees(ss["delta_rad"]),
            "e_prime_pu": ss["e_prime_pu"],
        },
        "params": {
            "frequency_hz": freq, "H": H, "D": D, "xd": xd, "x_prime_pu": xp,
            "tdp0_s": tdp0, "r_pu": r_line, "x_pu": x_line, "v_inf_pu": v_inf,
            "pm_pu": pm, "tf": tf, "dt": dt, "fault": fault,
        },
        "messages": [
            "dq-flux EMT SMIB: stator fluxes dynamic (DC offset captured); round-rotor x'd=x'q=x', flux decay, constant Efd/Pm; salient-pole, subtransient, saturation, network travelling waves and unbalanced faults excluded.",
            "Fault is a balanced shunt resistance rf_pu at the machine terminal; va_pu/ia_pu are instantaneous pu (peak = sqrt(2) x phasor pu).",
        ],
    }
