import math

import pandapower
import pandapower.networks as pn
from pandapower.networks import power_system_test_cases as _cases
from voltengine.cgm.models import Annotation
from voltengine.solvers.import_pandapower import from_pandapower

# PyInstaller imports ``pandapower.__init__`` as a separate module, which can
# make the case loader resolve its JSON files under ``.../pandapower/__init__``.
# The package-level directory is correct in both source and frozen builds.
_cases.pp_dir = pandapower.pp_dir

_NAMES = {'ieee9': 'case9', 'ieee14': 'case14', 'ieee30': 'case30', 'ieee33bw': 'case33bw', 'ieee39': 'case39'}
_PUBLISHED_RATINGS = {
    'ieee9': {'gen-0': 192.0, 'gen-1': 128.0},
}
_PUBLISHED_DESC = (
    'Generator ratings are published values from Anderson and Fouad, '
    'Power System Control and Stability, Table 2.1.'
)
_ESTIMATED_DESC = (
    'Generator ratings are estimated from maximum active power at 0.9 power factor '
    'and reactive power limits because the source case has none.'
)
_ESTIMATED_NOTE = 'Generator ratings (MVA) are estimates. The source case gives none.'
_NO_GEN_DESC = 'This benchmark case has no synchronous generators.'


def _missing(value) -> bool:
    if value is None:
        return True
    try:
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return True


def _estimate_sn_mva(row) -> float:
    """MVA from the largest MW at 0.9 power factor, or from the Mvar limits when these are higher.

    A machine that gives no MW is a synchronous condenser: only its Mvar limits count.
    """
    p_mw = float(row.get('p_mw', 0.0))
    if p_mw == 0.0:
        p_max = 0.0
    else:
        raw_max = row.get('max_p_mw')
        p_max = p_mw if _missing(raw_max) else max(p_mw, float(raw_max))
    q_min = 0.0 if _missing(row.get('min_q_mvar')) else abs(float(row['min_q_mvar']))
    q_max = 0.0 if _missing(row.get('max_q_mvar')) else abs(float(row['max_q_mvar']))
    return max(round(max(p_max / 0.9, q_min, q_max), 1), 0.1)


def _apply_ratings(grid, net, key: str):
    published = _PUBLISHED_RATINGS.get(key)
    if published is not None:
        gens = []
        for g in grid.generators:
            sn = published.get(g.id, g.sn_mva)
            limit = None if (g.max_p_mw is not None and g.max_p_mw > sn) else g.max_p_mw
            if g.id in published or limit != g.max_p_mw:
                gens.append(g.model_copy(update={'sn_mva': sn, 'max_p_mw': limit}))
            else:
                gens.append(g)
        return grid.model_copy(update={'generators': gens, 'description': _PUBLISHED_DESC})

    rows = {f'gen-{i}': row for i, row in net.gen.iterrows()}
    gens = []
    any_estimated = False
    for g in grid.generators:
        row = rows.get(g.id)
        if row is not None and _missing(row.get('sn_mva')):
            sn = _estimate_sn_mva(row)
            tags = {**g.tags, 'estimated_sn_mva': format(sn, 'g')}
            limit = None if (g.max_p_mw is not None and g.max_p_mw > sn) else g.max_p_mw
            gens.append(g.model_copy(update={'sn_mva': sn, 'max_p_mw': limit, 'tags': tags}))
            any_estimated = True
        elif g.max_p_mw is not None and g.max_p_mw > g.sn_mva:
            gens.append(g.model_copy(update={'max_p_mw': None}))
        else:
            gens.append(g)
    update = {'generators': gens, 'description': _ESTIMATED_DESC if any_estimated else _NO_GEN_DESC}
    if any_estimated:
        # The description is not on screen, a note on the drawing is.
        note = Annotation(
            id='note-ratings',
            text=_ESTIMATED_NOTE,
            x=min(b.layout.x for b in grid.buses),
            y=max(b.layout.y for b in grid.buses) + 150.0,
        )
        update['annotations'] = [*grid.annotations, note]
    return grid.model_copy(update=update)


def list_benchmarks():
    """Return supported benchmark identifiers in stable order."""
    return list(_NAMES)


def load_benchmark(name: str, ratings: bool = True):
    """Load a benchmark grid by name.

    When ``ratings`` is true (default), generators get published ratings for
    ``ieee9`` or estimated ratings for the other cases. Pass ``ratings=False``
    to keep the 1 MVA placeholders from pandapower import, as needed for
    comparing with stored short-circuit references made with that placeholder.
    """
    key = name.lower()
    try:
        fn = getattr(pn, _NAMES[key])
    except KeyError:
        raise ValueError(f'Unknown benchmark {name!r}; available: {", ".join(_NAMES)}') from None
    net = fn()
    grid = from_pandapower(net, grid_id=key, name=name)
    grid = grid.model_copy(
        update={
            'generators': [
                g.model_copy(update={'max_p_mw': 0.0}) if g.p_mw == 0.0 else g
                for g in grid.generators
            ]
        }
    )
    if not ratings:
        return grid
    return _apply_ratings(grid, net, key)
