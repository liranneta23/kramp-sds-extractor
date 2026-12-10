# SDS extractor

Reads Dutch Safety Data Sheets (SDS) and extracts three fields as JSON, ready for a master data import: **trade name** (section 1.1), **revision date** (dd/mm/yyyy) and **hazard codes** (the H codes in section 2.2). A wrong value is worse than a missing one, so every value is checked against the document, and anything doubtful is flagged for a person to review.

## How it works and how to run it

Python 3.11+ and an Anthropic API key.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                # then put your key in .env (macOS/Linux: cp)
python -m sds_extractor               # reads data/input, writes output/ and logs/
pytest                                # unit tests, no key needed
python evals/run_evals.py --repeats 3 # real evaluation, calls the model
```

Output: `output/results.json` has one record per PDF. `output/needs_review.json` has only the records a person should check.

```
PDF -> text (hidden text removed) -> header + sections 1.1 and 2.2
    -> hide e-mail addresses and phone numbers -> ask the model for the three fields (fixed answer structure)
    -> check every field with plain code -> results.json + needs_review.json + log
```

The checks (guardrails) flag a record for review when:
- the trade name does not follow a "Handelsnaam" or "Product name" label in section 1.1;
- the revision date is not a real date, is in the future, is over 5 years old, or does not stand next to a revision label such as "herzien op" (this rejects print and issue dates);
- a hazard code is not written in section 2.2, or a code written there is missing from the answer;
- the text looks like a prompt injection (an instruction hidden in the document).

A broken PDF becomes a flagged record, and the run continues.

**Results** (`evals/results.txt`, 3 repeats): on the 3 real PDFs there were 0 wrong fields, no invented or missed codes, and no wrong value without a review flag. I also wrote 15 tricky test cases (prompt injection, personal data, a print date next to the revision date, EUH codes, a missing section and more). All 45 runs gave the expected result.

## Decisions and assumptions

- **The model extracts, plain code checks.** A regex parser also worked on these three files. I used a model because suppliers lay out their documents differently, and the checks protect against wrong answers.
- **Hidden text.** In two files (Bison, Griffon) an old trade name is hidden under a white rectangle, with the visible name on top. Plain text extraction mixes the two, and without a fix the evaluation shows wrong names that nothing flags. So the reader ignores text that a later white box covers.
- **EUH codes are left out.** The assignment mentions both formats but asks for the "list of H-codes", so only codes like H225 are matched. Griffon has only EUH codes, so its list is empty, which is a valid result.
- **Revision date:** the latest revision only, never the print or issue date.
- **Dutch documents only.** The header is the top of page 1, before "RUBRIEK 1", and sections are found by their numbers (1.1, 2.2).
- **Privacy.** The model only sees the header and sections 1.1 and 2.2, with e-mail addresses and phone numbers hidden.

**What I would clarify with stakeholders:** whether EUH codes should count; who reviews the flagged records; which file format the master data management system needs for the import; where and by whom the extractor will run (a one-off script, a scheduled job or a service); whether more features are planned, since that decides how it should be built; and whether SDS text may be sent to an external API.

## Known limitations

- Only three documents, all Dutch, so other layouts are untested. If a date stands next to a label we don't know, a correct date is flagged for review.
- Only one text-hiding trick is handled (white rectangles). Scanned PDFs are not supported.
- The checks confirm that a value is written where it should be, not that it is the right one. Measuring accuracy needs more documents with known correct answers (see next steps).
- Prompt-injection detection is a list of patterns, not a guarantee.

## Run details

| | |
|---|---|
| Model | `claude-haiku-5-5` (Anthropic API), no separate version tag |
| Runtime | Python 3.12.10 on Windows 11. Library versions are pinned in `requirements.txt` (the model SDK is `anthropic` 2.18.0) |
| Temperature | **not set.** The SDK rejects it for this model, so the same input can give slightly different answers. That is why the evaluation runs several times |
| Context window | not set. The model gets only the header and sections 1.1 and 2.2: about 2,000 to 2,900 tokens in and about 120 out for these three. Inputs over 20,000 characters are not sent, and the record is flagged |
| Other settings | `max_tokens` 500, timeout 30 s, 2 retries on API errors, one extra try if the answer is invalid; about 1 s per call |
| Prompt | `prompts/extract_v1.txt` (full text in the repo). Design: clear rules for each field, "return null if unsure", the document text is treated as untrusted data (the first layer of the prompt injection defence), one made-up example, and the answer only through a forced tool call, checked against a pydantic schema |

## If I had more time

1. Test on more real SDS documents from different suppliers, with known correct answers, and re-run the evaluation before changing the prompt or the model.
2. Handle scanned PDFs and other hidden-text tricks: render the page as an image and let the model read it next to the text.
3. Add a review queue for the flagged records.

## AI assistant use

I built this with Claude Code, step by step, and made the design decisions myself. I checked it with unit tests, the repeated evaluation, real runs, and an experiment without the hidden-text fix. I also compared `evals/expected.json` with the PDFs, read the code, and ran the project from a fresh clone. I did not check other documents.
