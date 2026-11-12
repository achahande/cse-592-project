# Prompts

Prompt templates for the LLM experiments. They're loaded by `niabench.llm.prompts`.

| Prompt | Task | Answer format |
|---|---|---|
| `full_model/naive_v1` | RQ1: guess values for **all** variables | one `xi = <integer>` line per variable, at the end |
| `single_variable/naive_v1` | RQ2: guess the value of **one** variable (the LLM picks which) | one `xi = <integer>` line, at the end |

## Format

A template is a `.txt` file with a `### system` section and a `### user` section. The system section is optional.

Placeholders use double braces and are filled from the benchmark:

| Placeholder | Value |
|---|---|
| `{{variables}}` | `x1, x2, x3` |
| `{{num_vars}}` | `3` |
| `{{constraints}}` | numbered constraints in readable form, as in `formula.txt` |
| `{{notes}}` | semantic notes, e.g. the div/mod definition when the formula uses them; otherwise empty |

An unknown placeholder is an error. Runs of blank lines left by empty placeholders are collapsed.

## Rules

- **Never edit a prompt once results exist for it.** Copy it to a new version (`naive_v2.txt`) instead. Otherwise old results silently stop matching their prompt.
- **Every LLM result should record the prompt name and its `sha256`** (available as `PromptTemplate.sha256`).
- **Keep the answer format fixed within a task**, so one parser handles every prompt version.
- **Never include information the LLM must not see**, such as the planted model, the Z3 verdict or the benchmark id.

## Usage

```sh
python scripts/ask_llm.py --prompt full_model/naive_v1 --benchmark benchmarks/synth/unbounded/000013-unknown
python scripts/ask_llm.py --prompt single_variable/naive_v1 --benchmark <folder> --provider gemini
```

```python
from niabench.llm.prompts import load_prompt, prompt_for_benchmark
messages, template = prompt_for_benchmark("full_model/naive_v1", folder)
```
