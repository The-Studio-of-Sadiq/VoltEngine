# Manufacturer presets & datasheet intake (F2 / F5)

Status:
- **F2 manufacturer presets are BLOCKED pending owner-supplied datasheets.**
  No manufacturer values (Energypac, Adex, Walton, ABB, Schneider, Siemens,
  Havells, Sungrow, Huawei, or any other brand) are fabricated in this repo.
- **F3 generic presets exist** in `catalog/protection_presets.json`
  (IEC pack: IEC 60255 SI/VI/EI + definitive-time, IEC 60898-1 B/C/D classes;
  ANSI pack: IEEE C37.112 MI/VI/EI). Every preset record carries
  `"data_quality": "generic_typical"` and a `notes` field stating it is not
  manufacturer data. They are screening presets, not settings sign-off data.
- **F5 datasheet convention is implemented**: a catalog record may carry
  `datasheet_url` (must be `http://`/`https://`) and/or `datasheet_ref`
  (a file inside the pack, conventionally under `datasheets/`).
  `volt-pack validate <pack>` rejects bad URLs and missing refs. Datasheets
  added to a pack are covered by the pack SHA-256 registry lock.

## Intake checklist (per manufacturer device)

1. Obtain the manufacturer datasheet / TCC curve PDF (owner-supplied; do not
   transcribe from secondary websites without noting the source).
2. Add the file to the target pack under `datasheets/`.
3. Add/extend the catalog record with the datasheet values plus:
   `data_quality: "datasheet"`, `datasheet_ref: "<file under datasheets/>"`,
   and `datasheet_url` when a canonical public URL exists.
4. Run `volt-pack validate <pack-dir>` and `volt-pack lock` (updates
   `standards/registry.json` SHA-256 entries).
5. For relay/fuse/MCCB curves, also record the curve constants or sampled
   points the engine uses (see `catalog/relays_tcc.json` family constants)
   and note the datasheet page/table they came from in the record `notes`.

## Brands requested (F2 backlog)

Energypac, Adex, Walton, ABB, Schneider, Siemens, Havells, Sungrow, Huawei.
Each brand needs owner-supplied datasheets before any record is added.
