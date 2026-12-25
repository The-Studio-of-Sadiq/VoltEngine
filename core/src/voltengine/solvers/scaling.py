"""Grid load/generation scaling utilities for VoltGrid."""

from __future__ import annotations

from voltengine.cgm.models import VoltGrid


def _deep_copy_grid(grid: VoltGrid) -> VoltGrid:
    return VoltGrid.model_validate(grid.model_dump())


def _get_element_by_id(grid: VoltGrid, element_id: str):
    for element in grid.all_elements():
        if element.id == element_id:
            return element
    raise ValueError(f"Element {element_id!r} not found")


def scale_grid(
    grid: VoltGrid,
    load_factor: float = 1.0,
    generation_factor: float | None = None,
    bus_ids: list[str] | None = None,
    element_ids: list[str] | None = None,
) -> VoltGrid:
    """Return a deep copy of grid with loads and/or generation scaled.

    Args:
        grid: The base grid to scale.
        load_factor: Multiplier for load p_mw and q_mvar (total and per phase), and motor loading_percent (must be >= 0).
        generation_factor: Multiplier for generator/static_generator p_mw (must be >= 0 if provided).
        bus_ids: If provided, only scale elements connected to these buses.
        element_ids: If provided, only scale these specific element IDs (loads, motors or generators).

    Returns:
        A new VoltGrid with scaled values.

    Raises:
        ValueError: If factors are negative, or bus_ids/element_ids reference unknown items.
    """
    if load_factor < 0:
        raise ValueError("load_factor must be >= 0")
    if generation_factor is not None and generation_factor < 0:
        raise ValueError("generation_factor must be >= 0")

    bus_set = set(bus_ids) if bus_ids is not None else None
    element_set = set(element_ids) if element_ids is not None else None

    if bus_set is not None:
        valid_buses = grid.bus_ids()
        unknown = bus_set - valid_buses
        if unknown:
            raise ValueError(f"Unknown bus IDs: {sorted(unknown)}")

    if element_set is not None:
        all_ids = {el.id for el in grid.all_elements()}
        unknown = element_set - all_ids
        if unknown:
            raise ValueError(f"Unknown element IDs: {sorted(unknown)}")

    new_grid = _deep_copy_grid(grid)

    if load_factor != 1.0:
        for load in new_grid.loads:
            if bus_set is not None and load.bus not in bus_set:
                continue
            if element_set is not None and load.id not in element_set:
                continue
            # The phase values too: the load flow reads them, and they must add up to the total.
            for name in ("p_mw", "q_mvar", "p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"):
                if getattr(load, name) is not None:
                    setattr(load, name, getattr(load, name) * load_factor)

        for motor in new_grid.motors:
            if bus_set is not None and motor.bus not in bus_set:
                continue
            if element_set is not None and motor.id not in element_set:
                continue
            motor.loading_percent = max(0.0, motor.loading_percent * load_factor)

    if generation_factor is not None and generation_factor != 1.0:
        for gen in new_grid.generators:
            if bus_set is not None and gen.bus not in bus_set:
                continue
            if element_set is not None and gen.id not in element_set:
                continue
            gen.p_mw = max(0.0, gen.p_mw * generation_factor)

        for sgen in new_grid.static_generators:
            if bus_set is not None and sgen.bus not in bus_set:
                continue
            if element_set is not None and sgen.id not in element_set:
                continue
            sgen.p_mw = max(0.0, sgen.p_mw * generation_factor)

    return new_grid
