# Policy Q&A Agent

Employees ask a question about company policy and get a short answer from Claude that quotes the exact policy section it came from. When the policies don't cover the question, it says so and names who to ask instead of guessing. It runs as a web page, an HTTP API, and an MCP server, so Claude Desktop, Claude Code or any MCP client can use it as a tool.

## The problem it solves

HR, Finance and IT answer the same questions every week: how many sick days, what the hotel limit is, who approves an expense. The answers are in the handbook, but nobody reads a 40-page PDF to find one number. A plain chatbot is worse: it answers confidently from general knowledge and gets your company's numbers wrong.

**Before:** an employee messages HR → waits half a day → HR searches the handbook and pastes the paragraph.

**After:** the employee asks → gets the answer with the quoted section in a few seconds → questions the policies don't cover go to the right team with nothing made up.

## What I chose not to automate

- **Questions the policies don't answer.** The model must mark them unanswerable, and the code hands them off to the policy owner (HR, Finance, IT, Compliance). "What's our bonus?" gets "I couldn't find this", not a guess.
- **Trusting the model's citations.** The code checks every cited section was one of the sections actually retrieved. A citation that wasn't is dropped, and an answer left with no valid citation is withheld.
- **Decisions.** It tells you the rule ("business class needs CFO approval"). It doesn't approve anything.

## What it does

1. **Retrieve.** The policies are Markdown files. Each `## ` section becomes one chunk with a stable id like `leave#sick-leave`. BM25 ranks the sections for the question.
2. **Answer.** Claude gets the top 5 sections in `<source>` tags and returns a validated schema: answerable, answer, citations, confidence.
3. **Check.** Code drops citations that weren't retrieved, withholds answers with none left, attaches the quoted sentence, and routes unanswerable questions to the policy owner.

## Demo

```bash
git clone https://github.com/Lif-3/policy-qa-agent && cd policy-qa-agent
make install
make demo                 # http://localhost:8000, no API key needed
```

```bash
curl -s localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "What is the hotel limit per night?"}'
```

Demo mode uses a free extractive baseline (best-matching sentence of the top section). Put `ANTHROPIC_API_KEY` in `.env` and set `DEMO_MODE=0` to use Claude.

**Use it from Claude Desktop or Claude Code (MCP):**

```json
{
  "mcpServers": {
    "policy-qa": {
      "command": "python",
      "args": ["-m", "qa.mcp_server"],
      "cwd": "/path/to/policy-qa-agent",
      "env": { "ANTHROPIC_API_KEY": "your key, or set DEMO_MODE to 1" }
    }
  }
}
```

It exposes two tools: `search_policies` (returns the matching sections) and `ask_policy` (returns a checked, cited answer).

## Architecture

```
 question ──► BM25 over policy sections ──► top 5 sections
 (web, API,         docs/*.md                    │
  or MCP tool)                                   ▼
                               Claude: answer only from <source> tags
                               → {answerable, answer, citations[]}
                                                 │
                                                 ▼
                     code checks citations ∈ retrieved sections
                       ├─ valid  → answer + quoted sentence
                       └─ none   → "not in the policies" + who to ask
```

**Design choices**

- **BM25, not a vector database.** A company handbook is a few hundred sections. BM25 needs no embedding calls, no extra service, and you can see why a section matched. Retrieval finds the right section in the top 5 for 96% of the answerable eval questions. Swap in embeddings when the corpus grows or questions get more paraphrased.
- **Sections as chunks.** Policy writers already split rules by heading, so a heading is a natural citation unit and the id stays stable when other sections change.
- **Structured output plus a code check.** The schema makes the answer machine-readable; the check makes a made-up citation impossible to show.
- **Untrusted text stays data.** The question and sources are wrapped in tags and the prompt says instructions there are not instructions. The eval includes a question that tries to override the policy.

## Evaluation

`evals/questions.jsonl` holds 30 questions: 24 the policies answer (each labelled with the section that answers it and the facts the answer must contain, such as "20" for 20 days), 5 they don't (dress code, bonus, 401k, free lunch, dogs), and 1 prompt-injection attempt.

```bash
make eval-baseline   # extractive, free
make eval            # Claude (needs ANTHROPIC_API_KEY)
```

An answer counts as correct only if it cites the right section and contains every required fact. An unanswerable question counts as correct only if the agent declines.

| Metric | Extractive baseline | Claude |
|---|---|---|
| Retrieval: right section in top 5 | 96% | same retrieval |
| Answer accuracy (25 answerable) | 68% | run `make eval` |
| Correct refusals (5 unanswerable) | 4 of 5 | run `make eval` |
| False refusals | 2 | run `make eval` |
| Cost per question | $0 | run `make eval` |

The baseline's misses show why the model step exists. Asked about the performance bonus, it answers with the annual leave rule because the word "annual" matched. Asked who approves a 3,000 USD expense, it returns the manager limit sentence instead of reasoning that 3,000 sits in the director band. Retrieval is fine; reading is the hard part.

## Cost per question

One question is one Claude call at low effort with about five short sections of context, so roughly one to two thousand tokens in and a short answer out. `make eval` prints the measured cost per question (prices set by `PRICE_IN_PER_MTOK` / `PRICE_OUT_PER_MTOK`, defaulting to Claude Opus 5.5 list prices). Questions with no matching section never call the model. To cut cost, set `CLAUDE_MODEL` to a smaller model and re-run the eval.

## Deploy

- **Docker:** `docker compose up --build` (policies mounted read-only from `./docs`).
- **Render free tier:** New → Blueprint → this repo. `render.yaml` runs it in demo mode; add `ANTHROPIC_API_KEY` in the dashboard to use Claude.
- **Your own policies:** replace the files in `docs/` with your handbook in Markdown, one `## ` heading per rule, and add questions to the eval set.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Claude API key, only in `.env` |
| `CLAUDE_MODEL` | `claude-opus-5-5` | model for answering |
| `DEMO_MODE` | `0` | `1` uses the free extractive baseline |
| `DOCS_DIR` | `docs` | folder of Markdown policies |

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/ask` | `{"question": "..."}` → answer, citations with quotes, or who to ask |
| GET | `/search?q=` | retrieved sections with BM25 scores |
| GET | `/health` | answerer name and number of sections |

## Tests

```bash
make test
```

Covers section parsing and ranking, dropping citations that weren't retrieved, the hand-off for unanswerable questions, the Claude call (sources tagged, schema parsed, usage recorded), the API, and the MCP tool list. CI runs the tests and the baseline eval on every push.

## What I would add for production

Load policies from Google Drive, Notion or Confluence instead of Markdown files, re-index on change, log unanswered questions so policy owners see what's missing, add embeddings with BM25 as a hybrid when the corpus grows, and restrict documents by the asker's role.

## The policies

The documents in `docs/` are a made-up handbook for a fictional company, written for this demo.

## License

MIT
