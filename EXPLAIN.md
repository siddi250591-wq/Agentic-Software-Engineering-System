# Understanding this project

## The main idea

There are two parts. The workflow is the program that coordinates engineering
work. The URL shortener is the application that the workflow produces.

A requirement is a request describing what software should do. The planner turns
that request into tasks, assumptions and questions. An agent is a function with a
specific job. In live mode, that function asks a language model to propose an
answer. In demo mode, it uses a known reference answer.

The model does not control the computer. It returns text. Our Python code decides
which file can receive that text and which fixed validation command can run.

## Follow one request

Suppose the request is: "Build a scalable URL shortener with APIs, persistence
and analytics."

1. `analyze()` creates a plan. It explains that our local implementation will use
   SQLite and count total successful link resolutions. It records that real
   horizontal scaling is outside this local prototype.
2. The program saves `plan.json`. You read it and approve the plan.
3. The workflow supplies `API.md`, a small interface agreement. For this first
   project, that agreement is written in advance rather than invented each time.
4. The developer role produces `app.py`. The tester role produces `test_app.py`.
   They use the same agreement, so the tests and application should expect the
   same requests, responses and Python functions.
5. The validator runs the tests. This is actual execution, not asking an AI
   whether its code looks correct.
6. A failure can trigger one implementation repair. The test file stays unchanged.
   The validator then runs all tests again. A second failure stops delivery.
7. The documentation role explains how to run the application. The workflow
   records the changes, risks, limits and test evidence.
8. You review the result and approve or reject delivery. There is no deployment.

## Why this is orchestration

Orchestration means coordinating tasks and their results. The contract is a shared
input. Code and tests can run at the same time, but validation must wait for both.
A test failure feeds back into a repair task, which then returns to validation.
That dependency and feedback behavior makes it more than unrelated prompts.

```mermaid
flowchart TD
    P["Plan and clarify"] --> H["Human plan approval"]
    H --> A["Shared API contract"]
    A --> C["Generate code"]
    A --> T["Generate tests"]
    C --> V["Run validation"]
    T --> V
    V -->|"Fail; one attempt"| R["Repair code only"]
    R --> V
    V -->|Pass| D["Document and human review"]
    D --> O["Approve or reject candidate"]
```

If the second validation fails, the workflow stops. An unclear requirement stops
before code generation. A missing Docker installation stops live validation.
These are ordinary branches in Python, not decisions that the AI can override.

## How the URL shortener works

A client sends a long address to `POST /links`. The application validates it,
generates a random short code, and saves the mapping in SQLite. SQLite is a small
database stored in a local file, so the mapping survives an application restart.

When a client requests `GET /CODE`, the application looks up the stored mapping,
increases its click count, and returns HTTP 302 with the original address. A
browser follows that redirect. The lookup and count update use one transaction,
which protects the count when requests arrive together.

A client can request `GET /links/CODE/stats` to read the count. This count measures
successful resolution requests, not unique humans. No visitor IP addresses or
user-agent data are stored.

The database primary key prevents duplicate short codes. A random collision
causes a bounded retry. SQL parameters keep URL text separate from SQL syntax.
The application never downloads the destination page.

## What the tests mean

A unit test checks one behavior, such as rejecting an invalid URL or reopening
a saved mapping. An integration test checks cooperating components. Our HTTP
test creates a real server, sends requests, checks the redirect, and reads the
statistics. The database and HTTP handling work together in that test.

Workflow tests are separate. They check that an unclear request stops work,
that approval is needed, that existing source stays unchanged, and that a failed
candidate can be repaired without changing its tests.

## How the existing-code example works

Greenfield means starting with no application. Brownfield means modifying an
existing application. The supplied existing application already creates links,
redirects them, and stores counts. Its statistics route is disabled. The change
makes that route available without changing the database schema.

The planner records existing function names and identifies `Handler.do_GET`,
`Store.resolve` and `Store.stats` as relevant. The input application is copied
as context and never edited. `changes.diff` shows the generated application
against that original input. The offline enhancement is intentionally small.

## How to explain the simple design

“I used plain Python functions for the agent roles and a small script for the
workflow. The plan is approved first. Code and tests share an API contract.
Tests run before delivery, and a failure allows one code-only repair. The final
files, test results and limitations are available for human review.”

“The default mode is a deterministic demonstration. The optional live mode uses
separate model calls. I distinguish those modes because reference templates do
not prove model reasoning quality.”

“SQLite makes the local prototype easy to run. It does not prove that the system
is horizontally scalable. A production architecture would need shared storage,
load balancing, caching and a carefully designed analytics pipeline.”

## What was intentionally left out

There is no agent framework, web dashboard, cloud infrastructure, enterprise
approval service or persistent resume engine. An interrupted run is restarted
in a new output directory. The project focuses on a small, understandable
end-to-end demonstration.

The production service still needs authentication, access control, rate limiting,
abuse prevention, TLS, backups, monitoring, load testing and HA. The live provider
and Docker path have not been executed in the supplied environment. Those limits
are part of the explanation, not capabilities to imply from passing local tests.
