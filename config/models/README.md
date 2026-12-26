# Model profiles

One file per model: which model YADA talks to and how, and its **safe operating bounds**. `YADA_LLM_PROFILE` selects
one by name (the file name without `.toml`) or by path; there is no default profile. The schema, with every field, is
`yada.model_profile.ModelProfile`; an unknown or misspelt field is refused, and so is any secret (the API key is the
`YADA_LLM_API_KEY` setting).

| Field | Meaning |
|---|---|
| `provider` | The integration protocol: `ollama`, `openai_compatible` or `openai_responses` (how YADA talks to the model, not who provides it) |
| `provider_name` | Optional: who provides the model, as people see it (`Ollama`, `OpenAI`, `OpenRouter`…); presentation only, recorded with each run. Set it only when the provider is known; without it, the app names the protocol (ADR 0013) |
| `display_name` | Optional: how the app shows the model; the profile's name when omitted |
| `name` | The model as the provider names it |
| `context_window` | The most tokens one call may hold, prompt and response together (for Ollama, the window the model is loaded with, so its memory) |
| `max_output_tokens` | The most tokens one response may have, reasoning included; less than `context_window` |
| `revision`, `url`, `temperature`, `seed`, `reasoning_effort`, `output_limit_parameter`, `reasoning_field`, `timeout_seconds`, `max_retries` | Optional; see the schema |
| `curator` | Optional table: how the model is run as the context curator. Ollama profiles only; see below |

The bounds are the model's **operating** limits, chosen per model (they may be set below what the model can take, as
the hosted profiles are): selecting a profile sets the agent's budget, with no other setting. Every call gets the
output limit `max_output_tokens` and a prompt budget of `context_window − max_output_tokens − 1,024` (a margin for the
size estimate) (`yada.agent.budget`): 244,736 tokens for the seven profiles of the v0.1 evaluation (a 262,144-token
window, 16,384 output), 27,648 for `gpt-oss-20b`. There is no default profile: `YADA_LLM_PROFILE` must select one.

## The curator table

A profile may declare, in a `[curator]` table, how a model is run as the context curator (`yada.model_profile.
CuratorProfile`; product decisions of 2026-12-05 and 2026-12-18). Any profile may declare one: the table states its own
provider. Every value is stated in the table: nothing is taken from the profile's other fields, and nothing is merged.

| Field | Meaning |
|---|---|
| `provider` | `ollama` (the default: `OllamaCurator`) or `openai_responses` (`ResponsesCurator`, called with `YADA_LLM_API_KEY`) |
| `name` | The model as its provider names it |
| `context_window`, `max_output_tokens` | The most one curator call may hold and generate (for Ollama, `num_ctx` and `num_predict`); the output less than the window |
| `url` | The server: for Ollama, `http://localhost:11434` when omitted (never the profile's `url`); for the Responses API, OpenAI's API when omitted |
| `reasoning_effort` | `openai_responses` only: how much the curator reasons |
| `temperature`, `top_p`, `top_k`, `seed` | Sampling, sent only when set (`top_p`, `top_k` and `seed`: Ollama only) |
| `timeout_seconds` | How long one curator call may take; 3,600 when omitted |

Both curators use the same prompts, tools and rules (`yada.agent.curation`). Only `gemma4-31b` declares one: the
configuration the v0.1 evaluation curated with. The command line and the benchmark runner configure their curator with
`YADA_CURATOR_*` (`YADA_CURATOR_PROVIDER`, `YADA_CURATOR_MODEL`, `YADA_CURATOR_REASONING_EFFORT`, …); with
`YADA_CURATOR_CALL_LOG` set, a Responses API curator appends every call (timing, tokens, output) to that file.
