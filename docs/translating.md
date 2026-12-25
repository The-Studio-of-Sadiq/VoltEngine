# Translating VoltEngine

Texts are kept in one JSON file per language, named by its language tag (`en`, `bn`, `pt-BR`).

| Folder | Texts |
|---|---|
| `apps/web/src/locales/` | Buttons, tabs, study names |
| `core/src/voltengine/locales/` | Explanations of problems |

## Add a language

1. Copy `en.json` to `<tag>.json` in both folders.
2. Translate the values. Set `language.name` to the name of the language in that language.
3. Run `npx vitest run` in `apps/web` and `pytest tests/test_locales.py` in `core`.

No code needs to change: the language appears in the settings menu, the API and the MCP tool.

## Rules

- Never change the keys.
- Keep everything in curly brackets, such as `{element}`, exactly as it is. It may stand anywhere in the sentence.
- Plural texts in `headline` have a form `one` (for 1) and `other`. A language without a difference needs only `other`. An exact number such as `"2"` can have its own form.
- A missing text is shown in English, but the tests ask for complete files.

## In code

- Do not write texts for users directly into the code. Add a key to `en.json` and to every other language, then use `t("key")` in the app or `load_texts(lang)` in the engine.
- Do not build sentences from pieces. Use one text with placeholders, because word order differs between languages.

Not everything is translated yet: much of the app still has fixed English texts ([issue 26](https://github.com/The-Studio-of-Sadiq/VoltEngine/issues/26)).
