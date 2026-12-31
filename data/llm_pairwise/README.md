# LSC Pairwise Evaluation Inputs

This directory provides the public text inputs and prompt specifications for the pairwise LLM evaluation reported in the associated study.

## Contents

- `poems.json`: 17 poem passages, identified by anonymous IDs. Text is normalized as used in the model prompts; punctuation is omitted.
- `pairs.json`: all 136 unordered pairs generated from the 17 passages. Pair ordering is canonical and does not encode an expert preference or difficulty label.
- `prompt_templates.json`: the three prompt conditions (Direct, Criteria, and Grade), including the shared task instruction and output schema. The Grade condition uses character-level grade sequences supplied at runtime; the underlying grade inventory is not included.
- `prompt_template.txt`: a compact prompt skeleton with placeholders.

## Scope and exclusions

These files contain input texts, pair identifiers, and prompt specifications only. They do **not** contain expert ratings, gold pairwise directions, reference scores, model outputs, character-grade mappings, or the internal reference files used to calculate the reported agreement metrics. Those materials are not part of this public release.

The character-grade inventory remains subject to the research group's data and intellectual-property restrictions and is not distributed here.

## Reconstructing the pair set

The 136 pairs are the complete set of unordered combinations of 17 poem IDs (`17 choose 2 = 136`). For a bidirectional evaluation, each pair can be presented in both A/B orders; reversing the presentation order does not add a new unordered pair.

## Data format

All files are UTF-8. `poems.json` stores an array of `{poem_id, text}` objects. `pairs.json` stores an array of `{pair_id, poem_a, poem_b}` objects. `prompt_templates.json` records the three prompt conditions and the required response format.
