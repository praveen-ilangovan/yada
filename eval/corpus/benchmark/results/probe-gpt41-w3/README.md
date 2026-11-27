# Provider probe (2026-11-26): not a benchmark result

One investigation (W3) on OpenAI gpt-4.1 through the Chat Completions provider, the first live check of a complete YADA
investigation on a hosted model: tool calls, conversation history, the investigation state and `submit_answer` (28K
input / 0.9K output tokens, 12 s, about $0.04). Default budget (8 steps), not run-005's settings, and gpt-4.1 is not one
of the benchmark's models: it is kept as a record of the provider check, not compared with any run. Its `session.json`
records the revision truncated to 12 characters (fixed in c1f9205).
