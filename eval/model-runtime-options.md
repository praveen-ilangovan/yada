# Local models and inference runtimes for YADA (research, 2026-11-25)

**Research only:** nothing has been installed, changed or benchmarked. Model facts come from model cards and
third-party write-ups (linked at the end); many speed figures are community or vendor claims. They are marked
*unverified* and must be measured on this machine before any decision.

## 1. Hardware and current integration

**Machine:** MacBook Pro (Mac16,5), with:
- Apple M4 Max: 16 CPU cores (12 performance, 4 efficiency), 40 GPU cores, Metal 3;
- 64 GB of unified memory, at about 546 GB/s;
- macOS 15.6;
- 364 GB of free disk.

**Memory available to models:**
- The GPU may use about 48 GB by default: `iogpu.wired_limit_mb` is unset (0), so macOS uses its default share of
  about 75%. This share can be raised.
- That 48 GB has to hold the model weights, the KV cache, YADA's embedding model (0.6 GB) and anything else the
  GPU is running.

**Installed:**

| Software | Version | What it has |
|---|---|---|
| Ollama | 0.34.3 | `gpt-oss:20b` (13 GB) and `qwen3-embedding:0.6b` |
| LM Studio (`lms`) | | an 8B Llama fine-tune and a Nomic embedder; neither is relevant |
| Homebrew `mlx` | 0.32.1 | the library only: no `mlx-lm` |
| llama.cpp | not installed | |
| vLLM | not installed | |

**YADA's LLM integration:**
- `src/yada/llm.py` defines a provider-neutral `Llm` protocol: `model()` and `chat(messages, tools,
  max_output_tokens, response_schema)`.
  - `Message` objects carry tool calls and reasoning.
  - `LlmModel` records the provider, name, revision, context window and capabilities.
- Ollama is the only provider (`providers/llm/ollama.py`, 235 lines). It uses Ollama's native API, maps
  `response_schema` to `format`, and pins the revision by digest.
- The settings are `llm_provider` (an enum with only `OLLAMA`), `llm_model` (`gpt-oss:20b`), `llm_model_revision`,
  `llm_url`, `llm_context_tokens` (32,768), `llm_max_output_tokens` (4,096), temperature, seed and timeout.
- The protocol was designed for more providers, so adding one should not touch the agent.

**Ollama's log (note, 2026-11-28):**
- Ollama runs as a Homebrew service and logs to `/opt/homebrew/var/log/ollama.log` (stdout and stderr, per its
  launchd plist).
- Ollama 0.34.3 starts llama-server with `--log-verbosity 4`, and nothing in its configuration lowers it.
- At that level, every request logs the server's whole prompt-cache listing. A burst of many small requests therefore
  fills the log fast. On 2026-11-10 one 80-minute burst of tiny `/api/generate` calls wrote about 60 GB: each request
  logged about 34,000 lines. Normal use has added about 17 MB a day since.
- On 2026-11-28 the log was 68 GB. It was emptied with Ollama stopped (`brew services stop ollama`), and its last
  50 MB (10 to 28 November) was kept in `ollama.log.2026-11-28.tail`.
- Check the log's size before long runs, especially runs that make many small requests, such as token counting with
  `prompt_eval_count`.

## 2. Candidate models

The names in the request needed two corrections:
- **"GLM-4.7-32B" does not exist.** GLM-4.7 is a 358B mixture-of-experts (MoE) model with 32B parameters active per
  token, about 135 GB, so it cannot run here. The local member of the family is **GLM-4.7-Flash** (30B total,
  about 3B active).
- **There is no "Gemma 4 27B".** Gemma 4 comes as a **31B dense** model and a **26B-A4B MoE** (plus 12B and edge
  sizes).

The figures below are for 4-bit quantization unless noted.

| Model | Architecture | Context (native) | Tool calling | Agentic evidence (mostly self-reported) | Weights at Q4 | Expected speed on this Mac |
|---|---|---|---|---|---|---|
| **gpt-oss-20b** (baseline) | MoE 21B, 3.6B active, MXFP4 | 128K | yes (harmony format) | τ²-Bench 47.7 and SWE-bench Verified 34.0 (from GLM's table); fragile in our runs | 13 GB (installed) | fast (measured: W3 in 60 s) |
| **Qwen3.6-35B-A3B** | MoE 35B, 3B active | 262K (1M with YaRN) | yes; dedicated vLLM and SGLang parsers | TAU3-Bench 67.2, MCP-Atlas 62.8, MCPMark 37.0 (vs 18.1 for Gemma 4 31B), SWE-bench Verified 73.4 | about 21 GB (6-bit about 28 GB) | **measured on an M4 Max with 64 GB, MLX 6-bit:** 74 tok/s at 1K of context, falling to 4.6 tok/s at 128K; peak memory 28-31.5 GB |
| **Qwen3.8-27B** | dense 27B, vision-language | 262K (1M with YaRN) | yes (no detailed official specification found) | newest Qwen (August 2026); no agentic figures found | about 18 GB (Ollama `qwen3.8:27b`) | dense: about 15-30 tok/s estimated from memory bandwidth (*unverified*); prefill several times slower than the MoEs |
| **Gemma 4 31B** | dense 31B, multimodal | 256K | native function calling | τ²-Bench 76.9-86.4, depending on the source and variant (*inconsistent*); RULER at 32K: 96.8 | about 19 GB | similar to or slower than Qwen3.8-27B |
| Gemma 4 26B-A4B | MoE 26B, about 4B active | 256K | native | τ²-Bench 68.2-77.1 (*inconsistent*); below the 31B | about 16 GB | fast (MoE) |
| GLM-4.7-Flash | MoE 30B, about 3B active | 128K-200K (sources differ) | yes (`glm47` parser) | τ²-Bench 79.5 vs gpt-oss-20b 47.7; SWE-bench Verified 59.2 (self-reported) | about 18 GB (int8 30 GB) | about 50-80 tok/s claimed (*unverified*); mixed community reports on tool calling |

**Ruled out on memory:**
- gpt-oss-120b (about 65 GB);
- full GLM-4.7 (about 135 GB);
- Qwen3.8-Flash-Next 125B-A6B (about 111 GB at Q4).

None fits in 64 GB alongside the OS and the KV cache.

**Long context is a speed limit, not just a memory limit.** Qwen3.6's measured decode speed falls from 74 tok/s to
4.6 tok/s at 128K. YADA's 32K budget is a sensible operating point on this machine for every candidate. The
advertised 256K-262K windows are not practical here at interactive speed.

**What matters for YADA specifically** (from run-001 and run-002-w3):
- reliable tool-call syntax (gpt-oss produced malformed calls and called nonexistent tools);
- willingness to use navigation and reading tools rather than stopping after a few searches;
- faithful use of the evidence it is shown (swapped passages, misattribution).

No published benchmark measures this combination; only our own benchmark can.

## 3. Inference runtimes on Apple Silicon

| Runtime | Strengths | Weaknesses for YADA |
|---|---|---|
| **Ollama** | Already integrated and installed. Native API with tools, `format` (JSON Schema) and thinking; digests give exact model revisions, as YADA's provenance requires; a curated library; an MLX engine for Apple Silicon (in preview since 0.19, default for supported models in later versions; *check whether 0.34.3 uses it for each candidate*). | Less control (KV-cache quantization, speculative decoding); new models arrive after llama.cpp; its tool-call parsing sits between YADA and the model (the X3 500 errors came from it). |
| **llama.cpp** (`llama-server`) | Most control; OpenAI-compatible API with `--jinja` tool calling and JSON Schema output; new architectures supported first; GGUF. | Not installed; one process per model, managed by hand; no content digest (the GGUF file hash would have to serve). Tool parsing varies by chat template. |
| **MLX** (`mlx-lm` server, or LM Studio's MLX engine) | Usually the fastest decode on M-series chips (reports range from 1.4x to 3x faster than llama.cpp); measured Qwen3.6 data exists for this hardware class. | Tool-call parsing and structured output are less mature, and vary by model; LM Studio is a desktop application rather than a server we control; on long, prefill-heavy prompts the advantage can disappear. |
| **vLLM** | Production serving on NVIDIA GPUs; mature tool parsers. | On a Mac only through the community `vllm-metal` plugin (an MLX backend); its maturity is unsettled, and it is built for concurrent serving that a single-user local tool does not need. Relevant only if YADA is later served from a GPU server. |

**Recommendation:**
- **Keep Ollama as the runtime for the model comparison.** Every shortlisted model is reportedly in its library, it
  is already integrated, and it pins exact revisions. Holding the runtime fixed means differences come from the
  models.
- **Evaluate runtimes separately afterwards,** with the model held fixed. One candidate, for example
  Qwen3.6-35B-A3B, would run on Ollama, llama.cpp and MLX, comparing tool-call validity, speed and memory.
- **vLLM is not worth pursuing on this machine.**

## 4. Shortlist

| Role | Model | Why |
|---|---|---|
| Baseline | gpt-oss:20b | Run-001 and run-002-w3 reference |
| Primary candidate | **Qwen3.6-35B-A3B** | Strongest published tool and agent figures in this size class; MoE speed; measured on matching hardware; about 21-28 GB |
| Dense candidate | **Qwen3.8-27B** | Newest generation; tests whether a dense model reasons and investigates better, at a cost in speed |
| Different family | **Gemma 4 31B** | Native function calling, strong long-context retrieval (RULER), Google lineage: guards against conclusions about Qwen specifically |
| Reserve | GLM-4.7-Flash; Gemma 4 26B-A4B | Promising self-reported figures, but mixed tool-calling reports; faster alternatives if the dense models are too slow |
| Frontier reference | an OpenAI flagship | An upper bound: shows which failures are the agent's and which the model's |

Each local candidate needs about 16-28 GB, so one runs at a time beside the embedding model.

**Before installing:**
- Check the exact Ollama tags and licences.
- Some sources are low quality. In particular, one source gives the Qwen3.6 tag as `qwen3.6:35b-a3b`, and that
  needs checking.

## 5. Supporting several providers, including OpenAI

The `Llm` protocol already isolates the agent. Two providers would cover everything:

1. **`OpenAiCompatibleLlm`:** speaks the Chat Completions API (`tools`, `tool_calls`, and `response_format` with a
   `json_schema`) to a base URL. It would cover llama.cpp's `llama-server`, `mlx-lm`, LM Studio, vLLM and Ollama's
   own `/v1`.
   - **Revision:** these servers give no content digest. YADA would either:
     - record a revision the user configures (for example the GGUF's SHA-256), and say plainly that it cannot be
       verified; or
     - refuse to run unpinned for benchmarks.
   - **Reasoning:** where a server exposes it, reasoning arrives in non-standard fields (for example
     `reasoning_content`), so it needs mapping per server.
2. **`OpenAiLlm`:** the OpenAI API, for benchmarking only. Its revision is a dated model snapshot.
   - **Reasoning across tool calls:** reasoning models keep their reasoning between tool calls through the
     Responses API's reasoning items, which are encrypted and not readable. `Message.reasoning` would need an opaque,
     provider-specific form for this to round-trip.
   - **API key:** taken only from the environment (`OPENAI_API_KEY`), never stored in settings or sessions.
   - **Remote use:** this is YADA's first remote model, so it should be an explicit opt-in, recorded on each
     session. The benchmark corpus is public domain, so sending it out is acceptable for benchmarking.

**Changes elsewhere in YADA:**
- **Settings:** add values to `LlmProvider` (`openai_compatible`, `openai`); `llm_url` would serve as the base URL.
  Nothing else in the configuration changes.
- **Benchmark runner:** record the provider, model and revision in `run.json` (as it does now), and accept a model
  option. Everything else (questions, corpus, tools, budgets, 32K context, scoring) stays identical across models.
- **Context budget:** keep YADA's 32K budget for every model, including OpenAI's. Otherwise a larger window confounds
  the comparison. A separate "native context" run could follow.

**OpenAI cost** (prices *unverified*; sources disagree):
- **Per question:** about 25,000-35,000 input tokens per W3 run now. A stronger model that reads more might use
  100,000-200,000.
- **Five questions:** at about $8/$40 per million input/output tokens (the flagship), roughly $2-10; at about $2/$10
  (the mid tier), well under $2.
- **All 50 questions:** about $20-80 on the flagship.

This fits the $100 monthly credit if runs are deliberate. Check OpenAI's pricing page first.

## Sources

- Qwen3.8-27B: [Hugging Face, Qwen3.8-27B-FP8](https://huggingface.co/Qwen/Qwen3.8-27B-FP8); [Unsloth, Qwen3.8](https://unsloth.ai/docs/models/qwen3.8); [model lineup](https://codersera.com/blog/qwen-3-8-model-lineup-2026/)
- Qwen3.6-35B-A3B: [Hugging Face model card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B); [Qwen blog](https://qwen.ai/blog?id=qwen3.6-35b-a3b); [oMLX, M4 Max 64 GB benchmark](https://omlx.ai/benchmarks/performance/pyk1jf38); [Unsloth, Qwen3.6](https://unsloth.ai/docs/models/qwen3.6)
- GLM-4.7 / Flash: [Unsloth, GLM-4.7](https://unsloth.ai/docs/models/glm-4.7); [Hugging Face, GLM-4.7-Flash](https://huggingface.co/zai-org/GLM-4.7-Flash); [Ollama, glm-4.7-flash](https://ollama.com/library/glm-4.7-flash); [OpenRouter](https://openrouter.ai/z-ai/glm-4.7)
- Gemma 4: [model card](https://ai.google.dev/gemma/docs/core/model_card_4); [Hugging Face blog](https://huggingface.co/blog/gemma4); [technical report](https://arxiv.org/html/2607.02770v1); [Artificial Analysis comparison](https://artificialanalysis.ai/models/comparisons/gemma-4-26b-a4b-vs-gemma-4-31b)
- Runtimes: [Ollama goes MLX](https://gingter.org/2026/04/23/ollama-goes-mlx/); [MLX vs llama.cpp](https://hardnumbers.dev/articles/mlx-vs-llama-cpp-on-apple-silicon-same-model-two-engines); [Ollama, llama.cpp and MLX on Qwen3.5 35B](https://antekapetanovic.com/blog/qwen3.5-apple-silicon-benchmark/); [vllm-metal docs](https://docs.vllm.ai/projects/vllm-metal/en/latest/); [vLLM blog, vllm-metal](https://vllm.ai/blog/2026-09-22-vllm-metal-v0-28-0); [Docker Model Runner with vLLM](https://www.docker.com/blog/docker-model-runner-vllm-metal-macos/)
- OpenAI pricing (*unverified*): [benchlm](https://benchlm.ai/openai/api-pricing); [CloudZero](https://www.cloudzero.com/blog/openai-pricing/)
