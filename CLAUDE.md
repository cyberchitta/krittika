# krittika

A gazetteer of place-names attested in inscriptions, with proposed identifications. The README states the scope; read it first.

## Invariants

Tests enforce the ones a test can reach.

- **Identity is a claim, never a string match.** Three layers: `attestations` (one row per naming event, purely observational), `identifications` (an attestation linked to a place, with relation, confidence, basis, evidence and who proposed it), `places` (created only when an identification is made). Two attestations with the same name are two unrelated rows until someone asserts otherwise.
- **The default is unmerged.** No code merges, deduplicates or links places by name. `name_search` exists for finding candidates, never for identity.
- **No join keyed on a name field outside the identification layer.** Joins go through IDs.
- **Grants locate through `land_att_id`, never the findspot.** Copper plates travel; the findspot measures discovery, not patronage.
- **No script writes to `review/`.** Identifications, date assignments, the reign table and corrections are human judgment and survive every rebuild. A mis-parse is fixed in `review/corrections.csv`, not as a special case in a parser.
- **`sources/` is never edited.** It is fetched from the pins in `sources.toml`; moving a pin is its own commit, and every generated file records the pins it was built from.
- **`*_raw` fields keep the edition's text exactly**, diacritics included. Normalisation goes in separate fields.
- **Empty means unknown.** Never `n/a`, `0` or a guessed value.
- **Coordinates are WGS84 decimal degrees to four places**, no more.
- **Every generated file carries a header** naming the script and commit that produced it.
- **No identification before `protocol/` exists.** The geocoding protocol and confidence rubric are written and committed first, so the criteria are not shaped by the records that matter to any argument. Their date must be verifiable from this repo's history.
- **No rows in `identifications` or `places` that are not backed by `review/identifications.csv`.**
- **`readings/` is self-contained.** Nothing outside it writes into it, and nothing in it refers to what is built from it. `instructions.md`, `schema.json`, `verification.md` and `known/` are fixed before a batch is read; a change to any of them means the batch is read again.

## Code

Python, run through uv (`uv sync`, `uv run …`); follows the `python-style` skill. Before every commit: `uv run ruff format`, `uv run ruff check`, `uv run basedpyright`, `uv run pytest`.

`uv run build/fetch_sources.py` brings `sources/` to the pins; it is idempotent.

`uv run build/assemble.py` rebuilds `data/` from the pins. `data/` is committed only once it has been checked.

`uv run python -m readings.run <claude|grok> OUT TEXT…` has a reader read texts in isolation; `uv run python -m extract.rules_reading OUT TEXT…` writes the rules' readings of the same texts; `uv run python -m readings.score OUT/<reader>` scores the known-answer texts; `uv run python -m readings.compare OUT` compares the readers. OUT stays outside `readings/` until a batch is accepted.
