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

All files are UTF-8. `poems.json` contains a `poems` array of `{poem_id, text}` objects. `pairs.json` contains a `pairs` array of `{pair_id, poem_a, poem_b}` objects. `prompt_templates.json` records the three prompt conditions and the required response format.

## Shuffled-grade ablation

`run_shuffled_grade.py` implements the local shuffled-grade prompt condition.
It preserves OOV assignments and the frequency of each non-OOV grade, and
changes every non-OOV assignment using a seeded rotation of grouped labels.
This is one deterministic constrained permutation, not a uniform draw over all
possible permutations.

Start a local Ollama server and install the model you intend to evaluate.
Supply a private UTF-8 JSON file mapping each character in the 17 input passages
to `A`, `B`, `C`, `D`, `E`, or `OOV`. Additional entries are ignored. Only use
grade data you are authorized to use. The inventory, shuffled mapping and
expert references are not distributed here. Do not commit your grade file or
experiment outputs.

From this directory, for example

```bash
python run_shuffled_grade.py --grades /private/grades.json --model qwen3:8b --stage pilot --output /private/lsc-pilot
python run_shuffled_grade.py --grades /private/grades.json --model qwen3:8b --stage formal --output /private/lsc-formal
```

The pilot uses the first six unordered pairs in both orders. The formal run
uses all 136 pairs in both orders (272 requests per model). The output directory
must be outside the repository. Each run writes choices and configuration
locally. Use a new directory for each model and run. The script does not include
expert-reference scoring. Model tags can change, so record the Ollama version
and model digest separately when reproducing a specific run.
