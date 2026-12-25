"""Convert Motor elements to equivalent constant-power Load elements."""

from __future__ import annotations

from voltengine.cgm.models import Load, VoltGrid
from voltengine.solvers.bus_fusion import name_some


def motors_as_loads(grid: VoltGrid) -> VoltGrid:
    """Return a copy of ``grid`` with every motor replaced by an equivalent Load."""
    if not grid.motors:
        return grid
    converted: list[Load] = []
    for motor in grid.motors:
        p_mw, q_mvar = motor.electrical_power()
        converted.append(
            Load(
                id=motor.id,
                name=motor.name,
                in_service=motor.in_service,
                catalog_ref=motor.catalog_ref,
                tags=dict(motor.tags),
                reliability=motor.reliability,
                bus=motor.bus,
                p_mw=p_mw,
                q_mvar=q_mvar,
                scaling=1.0,
                kind="motor",
                layout=motor.layout.model_copy(),
            )
        )
    return grid.model_copy(update={"loads": [*grid.loads, *converted], "motors": []})


def motor_impedance_note(grid: VoltGrid, live_buses: set[str] | None = None) -> list[str]:
    """Warning messages when motors are modelled as constant impedance in stability studies."""
    motors = [
        m
        for m in grid.motors
        if m.in_service and (live_buses is None or m.bus in live_buses)
    ]
    if not motors:
        return []
    notes = [
        f"Motors ({len(motors)}) are modelled as constant impedance: "
        f"{name_some(grid, (m.id for m in motors))}. "
        "Slowing down, stalling, re-acceleration and the current they feed into the fault "
        "are not modelled, so the result can be too favourable."
    ]
    sync = [m for m in motors if m.kind == "synchronous"]
    if sync:
        notes.append(
            f"Synchronous motors ({len(sync)}) are not simulated as machines, so loss of "
            f"synchronism of these motors is not checked: "
            f"{name_some(grid, (m.id for m in sync))}."
        )
    return notes
