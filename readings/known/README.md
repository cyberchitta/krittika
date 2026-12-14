# Known-answer texts

Eight invented charters written in the style of the Vengi translations, `k1.txt` to `k8.txt`, one paragraph per block, each block opening with its line label. They exercise what a reader most often gets wrong:

- a donee's father, grandfather, gotra, school and residence (k1, k8);
- "this village" (k1, k2, k8), "To him" (k3), "your district" (k7);
- a hamlet of a village (k4);
- "the one known as X", "X by name", and a mother named as a parent (k4);
- a deity as donee and a monastery as residence (k5);
- a renamed village and a gift passed on by its donees (k6);
- places named only in the praise (k7);
- a title before a name, a grandfather named by a title alone, and a gift to a donee's son (k8).

`answers.json` lists, for each text, the observations and relations a correct reading must contain. It is a checklist, not a full reading: a reader may record more.

## Scoring

- **Observations.** One counts as found when the reading has an observation of the same `kind`, in the same paragraph, whose `raw` overlaps the expected `raw`. Each expected attribute must be present, with a value that contains the expected value or is contained in it, ignoring case.
- **Relations.** One counts as found when the reading has a relation of the same `kind` whose `from` and `to` are observations whose `raw` overlaps the expected `from_raw` and `to_raw`. Where the expected endpoint is a grant, any `grant` observation in that text will do. A relation expected with `resolved: true` must be marked resolved. One expected with `false` may be either.
- Relations are scored after references are collapsed. Each end of a relation follows `refers_to` to the observations that refer to nothing further, fanning out where a reference names several, and a relation whose end moved counts as resolved. The `refers_to` relations are scored as given.
- A reader's score is the share of the checklist's items found.

These texts are read in the same batch as the corpus and never enter any build.
