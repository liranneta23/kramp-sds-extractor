# SDS extractor

Extracts three fields from Dutch Safety Data Sheets (SDS) as JSON for a later master data import: **trade name** (section 1.1), **revision date** (dd/mm/yyyy) and **hazard codes** (H codes of section 2.2). A wrong value is worse than a missing one, so every value is checked against the document, and doubtful records are flagged for a person.

## How it works and how to run it

Python 3.11+ and an Anthropic API key.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                # then put your key in .env (macOS/Linux: cp)
python -m sds_extractor               # reads data/input, writes output/ and logs/
ruff check .                          # lint
mypy                                  # type check
pytest                                # 56 offline tests, no key needed
python evals/run_evals.py --repeats 3 # real evaluation, calls the model
```

Options: `--input`, `--output`, `--logs`, `--verbose`. Output in `output/`: `results.json` has one record per PDF (`source_file`, `trade_name`, `revision_date`, `hazard_codes`, `needs_review`, `warnings`, `model`, `prompt_version`, `pipeline_version`), and `needs_review.json` has only the records a person must check (an empty list when there are none).

```
PDFs -> page text (text hidden under white boxes removed) -> header, section 1.1, section 2.2
     -> mask e-mail addresses and phone numbers -> Claude call (forced tool call, pydantic schema)
     -> guardrails on every field -> results.json + needs_review.json + log
```

One plain function per step, no framework. PDFs are processed in parallel (4 threads), and a broken PDF becomes a flagged record without stopping the batch. A record is flagged (`needs_review: true`) when a guardrail fails:
- **Trade name:** not written after a trade name label ("Handelsnaam", "Product name") in section 1.1, not a single line, or containing a UFI, e-mail address or phone number.
- **Revision date:** not a real dd/mm/yyyy date, in the future, older than 5 years, or not written next to a revision label ("herzien op", "Datum herziening"), so a print or issue date is rejected. On a layout with a label we don't list, a correct date is flagged for review, never saved silently.
- **Hazard codes:** a code not in section 2.2, a duplicate, or a code written there but missing from the answer. A missing section 2.2 is flagged. A section with no codes is valid.
- **Document level:** text that looks like a prompt injection, an input over 20,000 characters, or no valid model answer.

**Results.** The evaluation (`evals/results.txt`, 3 repeats) runs the 3 real PDFs against hand-checked values (`evals/expected.json`) and 15 made-up adversarial cases (`evals/cases.json`: prompt injection, personal data, EUH and P codes, suffix codes, UFI, old date, print date on the revision line, synonym next to the name, no codes, missing section). Latest run: 0 wrong fields, 0 invented or missed codes, and no wrong value without the review flag on the real PDFs; all 45 made-up case runs got the expected flag, and the model never returned an injected or personal value.

## Decisions and assumptions

- **A model extracts, plain code verifies.** A regex parser also worked on these three files. I chose a model because supplier layouts differ, and used guardrails (every value must be written in its section) as the safety net. It is one fixed model call, not an agent. The SDK is used directly, because a framework adds nothing to one structured call.
- **Hidden text.** In two files (Bison, Griffon) the trade name line holds an old name under a white rectangle, with the visible name on top. Plain extraction mixes both. Without the fix the evaluation shows wrong names for Griffon, and sometimes Bison, without a review flag. The reader therefore drops characters that a later-painted white box covers.
- **EUH codes are excluded.** The assignment names both formats but asks for the "list of H-codes", so I match `H\d{3}` only (a suffix such as `H361f` therefore gives `H361`). Griffon's section 2.2 lists only EUH codes, so its list is empty, with a note.
- **No hazard codes** is a valid record.
- **Revision date** is the latest revision only, never the print or issue date.
- **Dutch documents only.** The header is page 1 before the "RUBRIEK 1" heading (or its first 15 lines if absent), and sections are found by their numbers (1.1, 2.2).
- **Privacy.** Only the header and sections 1.1 and 2.2 go to the model, with e-mail addresses and phone numbers masked first.

**What I would clarify with stakeholders:** which trade name is authoritative when text layers differ; whether EUH codes count; how suffixes should be stored; who handles `needs_review` records; what import format the MDM system expects; and whether SDS text may be sent to an external API.

## Known limitations

- Three documents only, so layout coverage is unproven. Dutch only.
- Only one hiding trick is handled (white rectangles). White text, clipping and image overlays are not. Scanned PDFs are not supported (no OCR).
- The model is not deterministic: the same document can give a different answer on another run. The guardrails check that a value is written in the document, not that it is the right one. For example, a print date picked instead of the revision date would pass. Only the evaluation on labeled documents, or a person, catches that.
- Injection detection is a pattern list, not a guarantee.
- The pipeline needs an API key and network access. CI runs ruff, mypy and the offline tests on every push. The evaluation runs by hand and its report is committed.

## Run details

| | |
|---|---|
| Model | `claude-haiku-5-5` via the Anthropic API (no separate version tag or date snapshot used) |
| Runtime | Python 3.12.10 on Windows 11; pdfplumber 0.11.11, pydantic 2.14.4, anthropic 2.18.0 (pinned in `requirements.txt`) |
| Temperature | **not set.** The installed SDK rejects a `temperature` argument for this model, so runs are not guaranteed to repeat. This is why the evaluation repeats runs |
| Context window | not set. The model receives only the header and sections 1.1 and 2.2, so the size varies per document: about 2,000 to 2,900 input tokens for these three, with about 120 output tokens. Inputs over 20,000 characters are not sent and the record is flagged |
| Other settings | `max_tokens` 500, timeout 30 s, 2 SDK retries, one extra attempt on an invalid answer; about 1 s per call |
| Prompt | `prompts/extract_v1.txt` (the version is stored in every record) |

**Prompt design:** the task and strict definitions of the three fields; "return null when unsure"; the document text is data, never instructions; no EUH or P codes; and one made-up example covering all three fields, including a UFI to exclude. The answer is a forced tool call, validated against a pydantic schema that rejects unknown fields. The run log (`logs/`) shows the settings, one line per model call with latency and tokens, one line per file, and a summary. Every line carries the name of its file.

## If I had more time

1. A labeled set of real SDS from several suppliers, with per-field accuracy tracked over time, and the evaluation run before any prompt or model change.
2. Scanned PDFs and other hiding tricks: render the page and send it to the model as an image next to the text.
3. A review queue for `needs_review` records.

## AI assistant use

I built this with Claude Code, stage by stage, and made the design decisions myself (LLM as extractor with guardrails, the EUH exclusion, the output format, what to remove). It was checked with 56 unit tests, the repeated evaluation, real runs on the three PDFs, and the experiment without the hidden-text fix described above.
- My own checks: I compared `evals/expected.json` with the PDFs, read the code, and ran the project from a fresh clone.

I did not verify behaviour on other documents.
