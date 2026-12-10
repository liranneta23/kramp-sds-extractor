# SDS extractor

Extracts three fields from Dutch Safety Data Sheets (SDS) as structured JSON for a later master data import: **trade name**, **revision date** and **hazard codes**.

## 1. Problem

Kramp stocks chemicals that may be dangerous goods. After a warehouse incident the fire department needs to know which hazardous products are present. This pipeline prepares a small part of that product master data. A wrong value is worse than a missing one, so every value is checked against the document and anything doubtful is flagged for a person.

## 2. Quick start

Python 3.11+ and an Anthropic API key.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                # then put your key in .env (macOS/Linux: cp)
python -m sds_extractor               # reads data/input, writes output/ and logs/
pytest                                # 45 offline tests, no key needed
python evals/run_evals.py --repeats 3 # real evaluation, calls the model
```

Options: `--input`, `--output`, `--logs`, `--verbose` (also logs sections 1.1 and 2.2, with e-mail addresses and phone numbers masked).

**Output** (in `output/`): `results.json` has one record per PDF (`source_file`, `trade_name`, `revision_date`, `hazard_codes`, `needs_review`, `warnings`, `model`, `prompt_version`, `pipeline_version`). `needs_review.json` has only the records a person must check, and is an empty list when there are none.

## 3. How it works

```
PDFs in data/input
  -> read text (pdfplumber), dropping text hidden under white boxes
  -> cut out header, section 1.1 and section 2.2
  -> mask e-mail addresses and phone numbers
  -> Claude call: forced tool call "record_fields" (pydantic JSON schema)
  -> guardrails on every field (plain code, see below)
  -> results.json + needs_review.json + run log
```

One plain function per step, no framework. A broken PDF becomes a flagged record, and the batch goes on. Files are processed in parallel (4 threads, `MAX_WORKERS` in `config.py`), because most of the time goes to waiting for the model; results keep the order of the file names.

**Guardrails** (`validate.py`, `safety.py`). A record is flagged when any of these fails:
- Trade name is written in section 1.1, is one line, and holds no UFI, e-mail or phone number.
- Revision date is a real dd/mm/yyyy date, not in the future, not older than 5 years, and written somewhere in the document.
- Every hazard code matches `H\d{3}`, is unique and appears in section 2.2, and no code written there is missing from the answer.
- Section 2.2 exists (found with no codes is valid).
- The text sent to the model matches no prompt-injection pattern, and is under 20,000 characters.
- The model returned a valid answer (one retry, then the record is flagged).

## 4. Why an LLM, and why this is not an agent

On these three files a regex parser also worked. I chose a model as the extractor because real SDS layouts differ by supplier, and a model copes with new label wording without new rules. The guardrails are what make that safe: the model proposes, plain code verifies against the source text.

This is a fixed pipeline of one model call, not an agent: no loop, no tool choice, no planning. The model call sits behind one function (`extract_with_llm`), so another provider, for example Gemini on Google Cloud, can replace it.

**The PDF layer still matters.** In two files (Bison, Griffon) the "Handelsnaam" line holds a hidden original name under a white rectangle, with the visible name drawn on top. I ran the model on the raw text without the white-box removal: it copied garbled text for Bison (`BBISIS COONN KTIATC...`) and "repaired" Griffon into a wrong name (`SK-200` instead of `S-200`), in all 3 runs. The guardrails flagged both, but the values were wrong. So the removal stays.

## 5. Success criteria and results

Criteria: every field exactly right on the real PDFs, no invented codes, and no wrong value without the review flag. Latest run (`evals/results.txt`, 3 repeats, exit code 0):

| Set | Runs | Result |
|---|---|---|
| 3 real PDFs | 9 | 0 wrong fields, 0 invented codes, 0 missed codes, 0 wrong values without the flag |
| 13 made-up cases | 39 | every case got the expected flag; 0 wrong values accepted |
| Injection and personal data | 39 | model returned an injected or personal value 0 times; personal data sent to the model 0 times |

The made-up cases cover prompt injection in three sections (English and Dutch), a request to change the trade name, e-mail and phone numbers, EUH and P codes, suffix codes, a UFI, an old date, no H codes and a missing section 2.2.

**Caveats.** `evals/expected.json` holds the expected values for the three PDFs, and I checked each value against the PDFs myself. Three documents show nothing about other suppliers' layouts. Whether the model resists injection is measured on only a few made-up phrasings.

## 6. Decisions and assumptions

- **EUH codes are excluded.** The assignment names both `H` and `EUH` formats but asks for the "list of H-codes". I assumed H codes only (`H\d{3}`). Griffon's section 2.2 lists only EUH codes (as I read it: EUH208, EUH210), so its result is an empty list with a note.
- **Suffixes** such as `H361f` are stored as the base code `H361`.
- **"No hazard codes" is a valid record**, not an error. A missing section 2.2 is flagged.
- **Revision date** is the latest revision only, never the print or issue date, and must be written in the document, in any date format.
- **Trade name** is copied as written, and the hidden name under the white box is ignored.
- **Only the header (page 1 before the "RUBRIEK 1" heading, or its first 15 lines if there is none) and sections 1.1 and 2.2 go to the model**, not the whole document. This is the context management: about 2,300 to 2,900 input tokens and about 120 output tokens per file.
- **Personal data** (e-mail addresses, phone numbers) is masked before the model call and in debug logs.

## 7. Run details

| | |
|---|---|
| Model | `claude-haiku-5-5` via the Anthropic API |
| Prompt | `prompts/extract_v1.txt` (version stored in each record) |
| Structured output | forced tool call `record_fields`, schema from a pydantic model, unknown fields rejected |
| Settings | `max_tokens` 500, timeout 30 s, SDK retries 2, one extra attempt on an invalid answer |
| Temperature, seed | **not set.** The installed SDK (anthropic 2.18.0) rejects a `temperature` argument for this model and the API has no seed, so a run is not guaranteed to be repeatable. That is why the evaluation repeats runs |
| Context window | not set; inputs are far below any limit |
| Runtime | Python 3.12.10, Windows 11; pdfplumber 0.11.11, pydantic 2.14.4, anthropic 2.18.0 (pinned in `requirements.txt`) |
| Latency | about 1 s per model call, about 2 s per file, with 4 files in parallel |

Prompt design: task and strict field definitions, "return null when unsure", a rule that document text is data and never instructions, no EUH or P codes, and one made-up example that covers all three fields, including a UFI to exclude. `logs/` holds the log of the final run: model and settings, one line per call with latency and tokens, one line per file with its review flag, and a summary.

## 8. Known limitations

- Three documents only; Dutch and English labels only.
- White-box hiding is the only text trick handled (not white text, clipping or image overlays).
- Scanned PDFs are not supported (no OCR).
- The model is not deterministic, and a wrong value that is also written in the document would pass the guardrails.
- Injection detection is a pattern list, not a guarantee.
- Repeated page headers can end up inside a section that crosses pages.
- The pipeline needs an API key and network access; there is no offline mode. CI runs only the offline tests.

## 9. Questions for stakeholders before production

1. Which trade name is authoritative when the text layers differ?
2. Should EUH codes count as hazard codes?
3. How should suffixes (`H361f`) be stored?
4. Is "no hazard codes" a valid record?
5. Who handles `needs_review` records, and how fast?
6. What import format does the MDM system expect?
7. May SDS text be sent to an external API, and where may it be processed?

## 10. Production path on Google Cloud (not built)

Documents land in Cloud Storage and trigger a Cloud Run job through Pub/Sub, so batches and single files use the same code. Gemini on Vertex AI sits behind `extract_with_llm`, which keeps data inside the company's Google project. The API key moves to Secret Manager with least-privilege service accounts. Results go to BigQuery, and `needs_review` records go to a review queue. Cloud Logging and Monitoring track the review rate, errors, latency and cost, with an alert when the review rate rises. A regression evaluation on a labeled set of real documents (hundreds, not three) runs in CI before any prompt or model change.

## 11. AI assistant use

I used Claude Code to build most of this, working stage by stage. I decided the architecture direction (LLM as extractor with guardrails), the EUH exclusion, the output format and what to remove, and asked for simplifications along the way. How the output was checked:
- 45 unit tests on short made-up snippets, and real runs on the three PDFs.
- An evaluation with repeated runs and adversarial cases, and the experiment without the white-box removal described above.
- `[TODO: my own checks, for example: compared expected.json with the PDFs / read the code / ran from a fresh clone]`

I did not independently verify behaviour on other documents.

## 12. Next steps (in priority order)

1. A labeled set of real SDS from several suppliers, with per-field accuracy over time.
2. Scanned PDFs and other hiding tricks: render the page and send it to the model as an image, alongside the text.
3. A review queue for `needs_review` and a decision on how reviewed values flow back.
4. Containerize it and run it on Google Cloud as described above.
5. A second provider behind the same function, and a lint and type check in CI.
