# Packing workflow

The workflow runs once for a saved trip. It reads through the existing services,
uses Open-Meteo forecasts, and asks the model only to generate or repair a draft.
It does not expose model tools, write recommendations to the database, or ask
follow-up questions.

## Calling from the backend

Pass the authenticated user's ID and the request-scoped SQLAlchemy async session.
Do not accept a user ID from a request body. The trip service enforces ownership;
missing or unowned trips retain the existing `TripNotFound` behavior.

```python
from src.ai.agent import run_packing_agent
from src.ai.runtime import PackingContext

state = await run_packing_agent(
    trip_id,
    context=PackingContext(user_id=current_user.id, session=session),
)
```

`packing_agent` is also available for direct `ainvoke` calls with the same context.
`packet_agent` remains an alias for the original skeleton's exported name.
The graph accepts only `trip_id`; supplied snapshots, status, or repair counters
are not accepted as input. Services and credentials are outside graph state.
Model initialization is lazy, so input validation and offline tests do not need
an OpenAI API key. Actual generation uses `AgentSettings` from `config.py`.

The current change implements nodes, not a new HTTP endpoint or frontend form.
When adding the endpoint, return an explicit response containing `status`,
`missing_inputs`, `warnings`, and `result`; do not expose all internal graph state.
A missing/invalid `trip_id` is a request-schema error before graph execution.

## Input contract and outcomes

The saved trip must have valid dates, resolved destination coordinates and a valid
timezone, a nonblank name/destination, and at least one bag. Events are optional;
when present they need a name, valid enums and an in-range date if one is supplied.
The wardrobe must be loaded, but an empty wardrobe is a legitimate shortage.
Unknown laundry, warmth, formality, undated events and optional notes do not start
a dialogue or prevent submission.

The form should enforce the generation requirements before submission. Trip CRUD
still permits an empty bag list, so a saved draft can be completed later.

- `needs_input`: Missing or invalid trip fields; `missing_inputs` identifies them.
  No forecast/model request is made. End the run and submit again after updating
  the form. There is no interrupt, automatic rerun, question list or resume loop.
- `complete`: No blocking draft errors, no recorded wardrobe shortages and full
  usable weather coverage. Essentials still require ownership confirmation, and
  luggage capacity is always unknown with the current bag model.
- `partial`: The selected items are valid, but wardrobe shortages or forecast
  gaps/field warnings prevent a complete recommendation. Unmet needs are derived
  from validation rather than trusting the model's declaration.
- `failed`: An unusable draft remains after two repairs, or the model request
  fails/refuses after its own transport retries. `handle_unresolved` returns no
  public recommendation; the draft/report remain available for debugging.

Database/service failures propagate to the caller. They are not described as
missing user input. API errors are summarized without raw provider messages.

## Explicit MVP packing policy

`policy.py` centralizes the defaults. Everyday clothing coverage is measured as:

```
min(tops * 1, bottoms * 3) + dresses * 1
```

The target is the number of clothing days between washes, including arrival and
departure. This prefers a fresh everyday top each day when available, lets bottoms
be reworn three times, and supports dresses without requiring unnecessary tops
and bottoms. Too few eligible clothes yields a partial plan, not invented items.
Socks and underwear target one per day between washes; sleepwear targets one set.
A scheduled laundry interval only applies when laundry is available. The output
explicitly assumes washing/drying completes before the next day and garments can
be washed. Unknown/unscheduled laundry gives no reduction.

Weather rules are initial product heuristics: a layer below 15 C or at winds of
30 km/h; heavy outerwear below 5 C; a rain jacket at 40% rain probability or 1 mm
precipitation; a sun hat at 25 C or above. They do not guarantee comfort or safety.
Missing warmth metadata cannot prove a garment is a warm layer. Weather queries
use destination-local dates, Celsius, km/h and mm, and only cover the available
16-day window. Failed or malformed responses retain missing dates and warnings;
no seasonal temperatures are invented. Only transient failures are retried.

Event requirements use garment types/formality, with an outfit defined as a dress
or a top plus bottom, and footwear checked separately. Swimming adds untracked
swimwear. Hiking/workouts add activity-appropriate clothing/footwear; hiking gear
is a basic suggestion, not a complete specialist equipment checklist. Exact black
tie/white tie/custom dress codes need confirmation because current metadata cannot
prove them. The MVP permits suitable clothing reuse across events; it does not
solve a dated outfit/laundry schedule or verify fabric, fit, colors or specialist
gear. Trip/event notes inform the model, but free-text instructions are not all
machine-verifiable constraints.

A garment may satisfy several requirements but appears only once. Requirements
contain server-derived eligible IDs; listing a requirement ID on an ineligible
item fails validation. Untracked essentials cannot stand in for missing owned
clothing. The repair loop handles invalid/omitted selections, not genuine wardrobe
shortages. Luggage distribution uses actual bag IDs without claiming measured fit.

## Evaluation and tests

Inject `PackingContext.draft_model` (a structured-output async runnable),
`weather_client` (an HTTPX client) and `now` for repeatable offline evaluations.
The real model call receives LangGraph's runnable configuration for tracing.
Enable LangSmith through its environment settings when ready; inputs can contain
trip and wardrobe details, so select an appropriate tracing policy.

Run from `backend`:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_packing*.py'
```

Tests use mocked HTTP/model calls; they do not establish live model quality.
