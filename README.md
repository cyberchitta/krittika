# Krittika

A gazetteer of place-names attested in South Asian inscriptions: attested toponyms, not archaeological sites.

Each place-name is recorded as it appears in a published edition, and any claim that it denotes a located place is recorded separately, with its basis, its confidence and who made it. Archaeological sites, monuments and artefacts are not held here; places link out to registers that hold them (MAHSA, ASI, Wikidata, GeoNames).

Coverage is planned for five regions (coastal Andhra and Telangana, the Tamil country, Gujarat, Bengal, Odisha) over roughly 300–1200 CE, starting from the DHARMA project's TEI editions.

## Status

Scaffold only. No data yet.

## Layout

| Path | Kind | Rule |
| --- | --- | --- |
| `sources/` | Upstream | Never edited, never versioned. Fetched at the pins in `sources.toml`. |
| `extract/` | Code | One module per corpus. |
| `review/` | Human judgment | Hand-maintained. No script writes here. |
| `build/` | Code | Fetches `sources/`; assembles extract outputs and review files into `data/`. |
| `data/` | Generated | Committed, always rebuildable. |
| `protocol/` | Criteria | Written before any identification work starts. |
| `reports/` | Generated | Coverage and name-collision worklists. |
| `readings/` | Input | Each text read whole, by more than one reader; see `readings/README.md`. Not part of a release. |

## Setup

```bash
git clone https://github.com/cyberchitta/krittika.git
cd krittika
uv sync
uv run build/fetch_sources.py   # upstream corpora, at their pins
```

## Licence

Code: 0BSD. Data: CC BY 4.0 for Krittika's own identifications and coordinates, CC BY-SA 4.0 for tables extracted from the DHARMA editions. `DATA-LICENSE.md` says which file is which and how to credit the sources.
