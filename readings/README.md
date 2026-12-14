# Readings

A reading records what one edition's English translation says, as data: every place, person, group, institution, grant, right, due, date and formula it names, and the relations it states between them. Each observation carries the exact words it rests on and the paragraph they stand in.

Readings are general by design. They are made without reference to any use, and nothing here depends on what is later built from them.

## What a reading is not

- **Not a new reading of the inscription.** It records the editor's translation, never the plates, the stone or the Sanskrit.
- **Not an identification.** A place in a reading is a name in a text. Whether it denotes a located place is decided elsewhere.
- **Not an inference.** A reference the text leaves implicit ("to him", "this village") may be resolved, but the resolution is marked as such.

## Rules

- A reader is given `instructions.md` and one translation, and nothing else: no files, no tools, no other reader's output, and no statement of what readings are for.
- Every reading is stored with the reader, model, CLI and version, the hash of the instructions, the hash of the input and the source pin.
- A reading that fails `schema.json`, or quotes words not found verbatim in the paragraph it cites, is refused, never repaired.
- The input is the translation's paragraphs, numbered from 1 in document order, each with its edition line label. A reading cites the number. The label is kept for the reader, but it is not unique.
- Nothing outside this directory writes into it, and nothing in it refers to any product built from it.
- `known/` holds texts with known answers and the answers to them. They are used only to measure readers and never enter any build.
- `verification.md` sets what a batch of readings must meet before it is used.

## Licence

Readings are adaptations of the DHARMA editions and carry their licence, CC BY-SA 4.0, with the attribution in `DATA-LICENSE.md`.
