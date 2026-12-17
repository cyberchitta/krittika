# Verification

What a batch of readings must meet before anything is built from it. These are set before the batch is read.

## Readers

- **Rules:** `extract/`, as committed, projected onto the reading schema where it can be. Its readings are stored under the reader name `rules`; every other reader is an agent.
- **Claude:** `claude -p --output-format json --tools "" --strict-mcp-config --setting-sources ""`, model `claude-opus-5-5`.
- **Grok:** `grok -p --output-format json --permission-mode dontAsk --sandbox read-only --disable-web-search --disallowed-tools <every built-in tool>`, model `grok-4.7`, at its default reasoning effort.

Each agent reader runs from an empty directory, with `instructions.md` as its system prompt and one translation as its prompt. A reading whose run record shows more than one turn used a tool and is refused.

## Mechanical checks

Every reading must:

- pass `schema.json`;
- have unique observation IDs and relations whose `from` and `to` name them;
- have each `raw` occur verbatim in the paragraph it cites.

A reading that fails is refused. A refused text is read once more, from scratch, with nothing from the first attempt; a text refused twice has no reading from that reader. Both attempts are kept, and every batch reports how many texts each reader had refused once and twice.

## Comparison

Readers are compared by kind and by where their words stand: the same paragraph and overlapping spans. They are never compared by name. Relations are compared between the aligned observations after references are collapsed, as `known/README.md` sets out for scoring. Each observation falls into one of four groups:

- agreed by every agent reader;
- disagreed on an attribute or relation;
- found by one agent reader only;
- found by the rules only.

A batch reports the four counts per text and in total, for observations and for relations. Agreement is the share agreed of what every agent reader found, so it does not count observations one reader found and the other did not; those are reported apart. Only texts with an accepted reading from at least two agent readers are compared.
## Adjudication

Disagreements and single-reader finds go to an adjudicator from a third model family, run isolated like the readers. It is shown the paragraph and the competing observations, without saying which reader made which. It rules for one of them or for neither, or answers `unsure`.

- **Adjudicators:** in the pilot, both Codex (`codex exec`, default model, every tool feature switched off) and Antigravity (`agy`, Gemini, deny-all `PreToolUse` hook) adjudicate the same disagreements. The one with more known-answer cases right, and fewer `unsure`, adjudicates the batch.
- Only `unsure` cases go to the owner.

## Known-answer texts

The 8 texts in `known/` are read in the same batch as the corpus. A reader is shown no identifier, so it cannot tell them apart from the corpus texts. Each agent reader must find at least 95% of the checklist items in `known/answers.json`, with their stated attributes and relations correct.

## Sample

- The readings are committed first.
- The sample is then drawn with that commit's hash as the seed: 100 items, 80 agreed observations stratified by kind in proportion to their counts and 20 of the adjudicator's rulings.
- Each item is put to the owner as a claim about the English, beside its paragraph, to answer yes or no. No knowledge of the field is needed.
- The batch passes if at most 2 are wrong.

## Owner's time

The owner's part is the sample and the `unsure` cases: at most about one hour a batch. More than 20 `unsure` cases fails the batch, and the fix goes into the instructions, not to the owner.

## Rulings

The owner's rulings on `unsure` cases go in `review/reading-rulings.csv`, one row per disagreement, keyed on text, paragraph, `raw` and kind. Its columns are `ins_id, paragraph, raw, kind, ruling, value, note, date`. `ruling` names a reader, or is `neither`, in which case `value` gives the reading. No script writes to it. A ruling whose key no longer matches a disagreement is reported, not dropped.
