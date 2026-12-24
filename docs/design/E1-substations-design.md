# E1 Substations and several diagrams — design document

Approved by owner 2026-12-24. Schema 1.2.

## Substations, voltage levels, bays
- Substation: id, name, voltage levels list, bays list.
- Equipment outside substations stays at top level (backward compat).
- Symbol positions move from equipment to diagrams (diagram membership).

## Diagrams
- A network can have multiple diagrams; one item can appear on several.
- Remove from diagram != delete from network.

## Conversion
- Old files (schema 1.1) convert on open; older app versions can still open (new parts ignored).
- Solvers ignore substations/diagrams; result matching excludes them.

## Busbar templates
- Single, double, breaker-and-a-half, ring; placed with switches connected.

