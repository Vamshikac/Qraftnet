# Task 6 local demo archive and frontend handoff

## Scope and inspected interfaces

Implemented on `ml-development` against the published reference at
`origin/feature/model-integration` commit `17d8fb1`. The latest published game
branch was `4f4e5ba`, merged at `origin/main` `79958fd`. Those refs were fetched
and inspected without merging or checking them out over the current worktree.
Their reference status does not select a production frontend.

The reference integration publishes `qraftnet:session-summary` and
`qraftnetDemo.latestSummary()`. Both return a detached
`qraftnet-demo-session-v1` summary. The game owns the anonymous UUID4, protocol,
ordered anchors and derived feature export. The simulator supplies rate,
channels, delivery counts, quality, and completed-recording features. The
webcam handoff supplies optional derived observations. The archive accepts
that finalized demo shape and projects it to `qraftnet-demo-archive-v1`.

The earlier local session lab uses a separate `qraftnet-local-session-v1`
contract and remains in-memory. Historical BALLADEER replay, physical EEG,
independent research artifacts and participant data remain outside the
archive. The API checks demo provenance and scopes EEG state to the same game
session. Synthetic waveform and preview arrays, raw gameplay event logs,
arbitrary text fields, webcam observations, and model scores are discarded
or rejected at ingestion. Webcam availability is retained. The API is for
operator-generated synthetic demonstrations only.

## Launch and verify

Use QRAFT-Net's existing Python 3.12 environment. Use a private local
directory **outside** the repository. The server requires a fresh operator
token from the environment and binds to `127.0.0.1` on port 8775 by default.
The token is a local single-operator control. Do not expose this service
to another host or place the token in frontend source.

```powershell
$env:QRAFTNET_DEMO_TOKEN = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$db = Join-Path $env:TEMP 'qraftnet-demo.sqlite3'
& .\.venv\Scripts\python.exe -B scripts/serve_demo_archive.py --database $db
```

`GET /api/demo/v1/health` returns the source and archive schema versions.
The protected routes use `Authorization: Bearer <operator token>`.

| Route | Behaviour |
| --- | --- |
| `PUT /api/demo/v1/sessions/{uuid}` | JSON from the reference demo. The URL and body UUIDs must match, as must any scoped EEG session. A new derivative returns 201, an identical projected retry returns 200, and a differing derivative for the same key returns 409. |
| `GET /api/demo/v1/sessions/{uuid}` | Retrieves the archived projection following authentication. An unknown key returns 404. |
| `GET /api/demo/v1/health` | Loopback readiness and schema versions. |

For a smoke test, export a session from a synthetic reference demo and
submit the downloaded JSON through a local client with the operator token.
An existing team client can register the documented finalized event and
send its detached payload through an approved same-origin local relay.
The archive deliberately has no browser cross-origin access. The relay and
production credential model remain team decisions. Endpoint integration can
be tested without changing game, webcam or frontend modules.

## Storage and interpretation

SQLite schema version 1 uses a `demo_reports` table keyed by archive schema
and anonymous session UUID. A transaction publishes one immutable
projection. The row records the source schema, completion status and
allowlisted JSON. Concurrent duplicate writes resolve to one row. Unknown
database schema versions are rejected. Absolute EEG measurement time
never enters a live demo archive. Game anchor sequence and browser
monotonic timestamps are retained, along with the separate simulator
software mapping and reported uncertainty when supplied. That mapping
does not validate physical event timing. Running simulator snapshots remain
marked provisional, with no final feature matrix stored for them.

Task 5's standalone virtual EEG and the archived reference monitor retain
their own acquisition boundaries. The archive consumes only the documented
synthetic summary. EEG-only, gameplay-only, and quality-guided BALLADEER
models stay in their original offline research tools. Astro Rescue feature
transfer and an eligible prospective temporal endpoint remain unvalidated,
so the archived prediction, temporal assessment, and fusion fields report
unavailable. No research experiments were rerun for Task 6.

## Team decisions before production

Vamshika and the team still need to agree on the canonical frontend branch,
same-origin relay and wiring, hosting and deployment, study roles and
authentication, consent and withdrawal, retention, protected storage, and
the schemas permitted to hold identifiable observations. They also need to
confirm the intended temporal endpoint, validation criteria and timing
benchmarks. The local demo store does not implement a real participant
registry or institutional workflow.

A local operator client can submit and retrieve a synthetic export as follows.
The client process must have the same operator token in its environment.
The local relay should retain it server-side if the team adds browser wiring.

```powershell
$summaryPath = 'C:/path/to/synthetic-demo-summary.json'
$summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
$headers = @{ Authorization = "Bearer $env:QRAFTNET_DEMO_TOKEN" }
$uri = "http://127.0.0.1:8775/api/demo/v1/sessions/$($summary.session_id)"
Invoke-RestMethod -Uri $uri -Method Put -Headers $headers -ContentType 'application/json' -InFile $summaryPath
Invoke-RestMethod -Uri $uri -Method Get -Headers $headers
```

The Edge compatibility smoke test used an isolated snapshot of `17d8fb1`,
the upstream simulated-clock browser fixture, and a disposable SQLite
database. The API accepted, deduplicated and retrieved its real frontend
export containing 12 completed synthetic rounds and 38 browser anchors.
The fixture's accelerated clock is expected to withhold software clock
mapping. A separate unit test checks mapped clock preservation.
