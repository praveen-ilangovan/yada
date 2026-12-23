---
name: persistent-python
description: How to use the python tool's persistent namespace and llm_query(prompt) — what persists, how calls behave, errors, limits and resource costs, with generic examples.
---

# Persistent Python and llm_query

This session has two tools: `bash` and `python`. This note describes how the `python` tool and the `llm_query`
function behave. It does not say how to investigate anything; that is up to you.

## The python tool

- **One process, one namespace.** Every `python` call runs in the same Python 3.12 process, which lasts the whole
  session. Whatever a call defines stays available to later calls: variables, functions, classes, imports and open
  objects (for example an opened file or a parsed document).
- **bash is separate.** A `bash` call runs in a new shell and cannot see Python variables. The two share files in
  `/workspace` and `/tmp`. To pass data between them, write a file.
- **Output.** You see what the code prints to stdout and stderr, up to 16,384 bytes of each; anything beyond is cut,
  and the full size is reported. If the last statement is an expression, its value is printed (as `repr`), unless it
  is `None`. A value printed whole is cut at the same limit.
- **Errors.** An uncaught exception shows its traceback, and the status is `error`. Statements that ran before the
  exception have taken effect; the rest of the code did not run.
- **Time.** A call is stopped after 7,200 seconds; the status is `interrupted` and the namespace is kept, including
  anything assigned before the interruption. In all, python calls may run for 14,400 seconds per session; after that,
  python calls are refused without running.
- **Restarts.** If the process ends (for example, it runs out of memory) or does not stop when interrupted, it is
  restarted, the status is `restarted`, and the namespace is empty. Files written to `/workspace` or `/tmp` survive a
  restart; variables do not.
- **Resources.** 1 CPU and 1 GB of memory in total, for the Python process and bash commands together. Processes started from Python (for example with
  `subprocess`) are stopped when the call ends. There is no network.

## llm_query(prompt)

`llm_query(prompt: str) -> str` sends `prompt` to a language model and returns the reply text.

- **The model:** qwen3.8-27b. Its context window of 262,144 tokens (roughly 1,000,000 characters of English text)
  holds the prompt and the reply together; the reply is at most 16,384 tokens, including the model's reasoning.
- **No context but the prompt.** Each call is a single message. The model has no system prompt, no memory of earlier
  calls, no tools and no access to files: everything it should consider must be in the prompt string.
- **The reply is model output.** It is what the model wrote, not text taken from a file; it can be wrong, incomplete
  or paraphrased.
- **One at a time, and slow for long inputs.** Calls run sequentially. Measured on this machine, the model reads a
  prompt at about 200 tokens per second and writes its reply, reasoning included, at about 12–15 tokens per second.
  For example, a prompt of about 80,000 tokens (about 500,000 characters of plain words) took about 7 minutes to read,
  and the reply of about 6,000 tokens another 12 minutes. A short prompt with a short reply takes a few seconds. The
  time counts towards the python call's 7,200-second limit.
- **Replies can be empty.** The model reasons before it answers, and its reasoning is not returned; if the reasoning
  uses up the reply's length, or the model stops after reasoning, the returned string can be empty.
- **Limits.** At most 400 calls per session, and 3,600 seconds per call. Every call counts towards the 400, including
  calls that fail.
- **Errors** are exceptions, predefined in the namespace (no import is needed). Catching `LLMQueryError` catches all
  of them:
  - `LLMContextExceededError`: the prompt is longer than the context window. It was not sent, and nothing was cut.
  - `LLMQueryTimeoutError`: no reply within the time limit.
  - `LLMBudgetExhaustedError`: the session's calls are used up.
  - `LLMQueryError`: any other failure.
- **Not available from bash**, only in the python namespace.

## Generic examples

These show the mechanics only.

A value defined in one call is available in the next:

```python
# one call
import json

with open("/workspace/records.json") as f:
    records = json.load(f)
len(records)
```

```python
# a later call: records is still defined
def field_values(name):
    return sorted({r.get(name) for r in records if name in r})


field_values("colour")[:10]
```

One llm_query call; the reply is a string:

```python
reply = llm_query("Translate into French: 'The meeting is moved to Tuesday.'")
print(reply)
```

llm_query inside a loop, with `LLMQueryError` caught for each call:

```python
texts = {
    "a": "The delivery arrived two days late and the box was damaged.",
    "b": "Quick response from support; the issue was fixed the same day.",
    "c": "The app closes every time I open the settings page.",
}
replies, failures = {}, {}
for key, text in texts.items():
    try:
        replies[key] = llm_query(f"In one word, is this feedback positive or negative?\n\n{text}")
    except LLMQueryError as error:
        failures[key] = str(error)
print(len(replies), "replies;", len(failures), "failures")
```

What `LLMContextExceededError` looks like:

```python
prompt = "List the dates mentioned in:\n\n" + notes  # notes: a string defined earlier
print(len(prompt), "characters")
try:
    dates = llm_query(prompt)
except LLMContextExceededError as error:
    print(error)  # says how many tokens the prompt was
```

Files outlive a restart, and bash can read them:

```python
import json

with open("/workspace/replies.json", "w") as f:
    json.dump(replies, f, indent=1)
```
