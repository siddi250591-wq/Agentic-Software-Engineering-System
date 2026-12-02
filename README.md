# Simple Agentic Engineering Assignment

This is a small Python prototype that takes a software requirement, makes a plan,
produces code and tests, validates the result, and asks a person to approve it.
The example application is a URL shortener with SQLite persistence and click counts.

I kept the project small so the workflow is easy to follow. It uses functions
rather than an agent framework, a distributed scheduler or a web dashboard.

## Quick start

Use Python 3.11 or later. The offline demo needs no API key or external Python packages.
Open a terminal in this folder and run:

```bash
python main.py
```

The default requirement is the mandatory URL shortener requirement. The script
prints its plan and saves it in `output/plan.json`. Read the plan and type
`approve` to let generation proceed. After validation, review `output/project/`,
`output/changes.diff` and `output/summary.json`. Type `approve` again to approve
the candidate. Neither approval deploys anything or modifies an input repository.
Use a new output directory for each run, for example `python main.py --out my-run`.

The default `demo` mode uses supplied reference templates. It demonstrates the
workflow without pretending that it is doing live AI reasoning. The optional
`live` mode makes separate model calls for planning, development, testing,
documentation and repair. Real model calls and Docker execution have not been
verified in this environment; the offline workflow has been run and tested.

To inspect saved examples immediately, open `examples/results/greenfield.json`
and the application in `examples/results/sample_project/`.

## How it works

1. The planning function identifies the problem, assumptions, questions and tasks.
2. An unclear request stops before generation. A supplied clarification lets the
   planner reconsider it. A person must approve the resulting plan.
3. The workflow provides a small API contract. Developer and tester roles receive
   the same contract and work independently, in parallel.
4. Validation waits for both outputs. It checks Python syntax and actually runs
   the tests. The test runner must discover at least seven tests and pass them.
5. If acceptance tests or syntax checks fail, the repair role can change only
   the application. Tests stay unchanged. There is at most one repair and rerun.
   Missing infrastructure does not trigger a code repair.
6. The documentation role writes the setup and limitations. The workflow produces
   a code diff and a summary containing the plan and validation logs.
7. A person reviews the generated files and decides whether to approve delivery.

This is more than a line of prompts: the API contract coordinates independent
code/test work, validation joins their outputs, and test failures feed a bounded
repair loop. Python code enforces these rules; a model response cannot bypass them.

## Project files

| File | Purpose |
|---|---|
| `main.py` | Coordinates the workflow and asks for approval. Start reading here. |
| `agents.py` | Contains the planning, generation and repair role functions. |
| `model.py` | Sends optional live model requests and retries transient failures once. |
| `validate.py` | Checks syntax and runs a fixed test command with a timeout. |
| `reference/app.py` | Contains the small reference URL shortener used in offline mode. |
| `reference/test_app.py` | Contains its unit and HTTP integration tests. |
| `reference/API.md` | Defines the shared API and testable Python interfaces. |
| `examples/` | Contains sample requirements, existing code and actual result reports. |
| `tests/test_workflow.py` | Tests the workflow's approval, clarification and repair behavior. |
| `demo.py` | Recreates the example evidence using labeled simulated approvals. |
| `EXPLAIN.md` | Explains the design and terms in simple sentences. |

## Run the generated URL shortener

After completing a run:

```bash
cd output/project
python -m unittest discover -v
python app.py --port 8080 --db links.db
```

Use another terminal to create a short link:

```bash
curl -H 'Content-Type: application/json' -d '{"url":"https://example.com"}' http://127.0.0.1:8080/links
```

The response includes a code. Replace `CODE` below with that value:

```bash
curl -i http://127.0.0.1:8080/CODE
curl http://127.0.0.1:8080/links/CODE/stats
```

The first request returns HTTP 302 and the original URL in its `Location` header.
The second returns the number of successful resolution requests. This count
includes bots and repeated requests. It does not represent unique people.
On Windows, use `py` for Python if needed and `curl.exe` or Postman for API calls.

## Required scenarios

### Greenfield: build a new application

```bash
python main.py --out new-app
```

This uses the mandatory requirement and starts with no existing application.

### Brownfield: enhance an existing application

```bash
python main.py --existing examples/existing_app.py --out enhancement --requirement "Add a statistics API to the existing URL shortener without changing redirects."
```

The supplied existing application already stores click counts but does not expose
its statistics route. The change enables that route. The plan records existing
function names and identifies the relevant data flow. The original file remains
untouched; `changes.diff` shows the application change. No data migration is needed.
Offline mode accepts only the exact supplied reference application. It refuses
arbitrary existing Python code rather than running unknown code on the host.
Live mode can propose changes to another small application with the same interface.

### Ambiguous: clarify an unclear request

```bash
python main.py --out unclear --requirement "Make our URL system better."
```

The workflow records its question and stops. Start a new run with a concrete answer:

```bash
python main.py --out clarified --requirement "Make our URL system better." --clarification "Build the reference URL shortener with SQLite persistence and total click analytics."
```

### Demonstrate error recovery

```bash
python main.py --out repair-example --inject-failure
```

This deliberately disables the statistics route before validation. The HTTP test
fails. A reference repair rule restores it and the full suite runs again, without
changing the test file. This is an injected demonstration, not a claim that a model
diagnosed the issue in offline mode.

### Improve tests or documentation

```bash
python main.py --existing reference/app.py --scope tests --out test-improvement
python main.py --existing reference/app.py --scope docs --out documentation-improvement
```

Both scopes preserve the application source exactly and regenerate supporting
contract, tests and documentation as a coherent set. The existing application
must support the full contract to pass validation.

## Tests and saved evidence

```bash
python -m unittest discover -s tests -v
python demo.py --out demo-results --approve-demo
```

The second command explicitly simulates the approvals for repeatable examples.
It cannot be used to bypass approvals in live mode. The reports label these
approvals as simulated, not independent human decisions.

The service suite has seven tests covering persistence, validation, missing codes,
click counts, concurrent increments and a real HTTP create/redirect/statistics
cycle. The workflow suite covers successful runs, source preservation, ambiguity,
clarification, both approval gates, repair, infrastructure failure and scope control.
The root `verification.log` contains the local workflow test output. The JSON
reports in `examples/results/` contain actual service test output for each candidate.

## Optional real AI mode

Set `OPENAI_API_KEY` and `OPENAI_MODEL` in your shell environment. Choose a model
that supports JSON-object responses. Do not place the key in a source file.
The client uses the OpenAI HTTPS Chat Completions endpoint, documented at:
https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create

Install Docker and prepare the Python image before running:

```bash
docker pull python:3.11-slim
python main.py --mode live --out live-output
```

The planning role receives the requirement and, if supplied, the existing app.
Developer and tester roles share the contract but do not see each other's new
output. A repair role receives the actual failure log. The human still approves
the plan and candidate interactively. Provider failures are reported without
silently switching to template output.

Unknown/model-generated code runs only in Docker with a fixed test command,
no external network, no API key, a read-only project, a non-root user and resource
limits. Syntax parsing does not execute the code on the host. A missing Docker
runtime blocks validation; it does not fall back to host execution. Windows users
need Docker Desktop Linux containers. No Python dependencies are installed inside
the container; generated code must use the standard library.

Only use the live option for source that you are authorized to send to the model
provider. This small reader does not perform comprehensive secret detection.
Do not use a personal workstation as a sandbox for hostile code; containers are
one boundary, not complete multi-tenant isolation.

## Design choices, risks and limitations

- SQLite makes the prototype easy to run, but it serializes writes. It does not
  demonstrate horizontal scalability. The redirect and count update share one
  transaction so concurrent requests do not lose increments.
- A future production design could use stateless API instances, replicated shared
  storage, a cache and durable asynchronous click processing. It would need clear
  rules for duplicate events, event loss and analytics delay. None of that
  infrastructure is implemented or benchmarked here.
- HTTP(S) URLs are redirected to, never fetched by the server. The prototype lacks
  authentication, ownership checks for analytics, expiry, abuse screening, rate
  limits, TLS, HA and operational monitoring. Python's basic HTTP server is for
  the demonstration, not direct public deployment.
- AI outputs and generated tests can share incorrect assumptions. Independent
  acceptance tests, security review and load testing are future improvements.
- The live model and Docker path remain unverified here. Offline mode is a
  reference workflow, not general AI software generation.
- Approvals are local interactive decisions. There is no enterprise identity,
  persistent resume engine, distributed scheduler or deployment integration.
  After an interrupted or failed run, inspect its output and start a new directory.

## Submission

Upload this folder's source files, README, explanation and example evidence to a
public GitHub repository. Do not upload API keys, `.env`, local databases or any
employer code. HR requested the repository link; a publicly deployed service is
not required by the assignment. This package has not been published to GitHub.
