# E1 Substations and several diagrams - design document

Approved by owner 2026-12-24. Schema 1.2.

## Substations, voltage levels, bays
- Substation: id, name, voltage levels list, bays list.
- Equipment outside substations stays at top level (backward compat).
- Changed in E4: a substation stores a list of busbars, its diagram and the position of its block. Equipment belongs to it through its busbars. Voltage levels and bays are not used yet.
- Changed in E3: the main drawing keeps its positions on the equipment. Only extra diagrams store their own positions, so existing files do not change.

## Diagrams
- A network can have multiple diagrams; one item can appear on several.
- Remove from diagram != delete from network.

## Conversion
- Old files open unchanged. A file becomes version 1.2 when it gets its first extra diagram. Older app versions cannot open version 1.2 files. This was accepted on 26 December 2026 (F19).
- Solvers ignore substations/diagrams; result matching excludes them.

## Busbar templates
- Single, double, breaker-and-a-half, ring; placed with switches connected.
- Busbars have kind `busbar`. Bays and the points between two switches have kind `node`. Switches between them have element type `bus`. No new fields.
- Solvers join buses connected by closed, in-service bus switches before a study (`solvers/bus_fusion.py`) and give every original bus its result afterwards.
- An arrangement is not stored as an object. The app recognises one by its connection points and switches, for example to move it as one piece in Tidy layout.

