# Architecture

Browser HTML/CSS/ES modules → same-origin FastAPI → SQLite (users, sessions, profiles, photos, settings, tool events).

Private, single-host application; SQLite transactions and foreign keys. Images are decoded/verified and re-encoded as JPEG before storage (EXIF stripped). The application backend sends no user data to model services and loads no third-party image URLs. Browser/OS speech voices may use remote speech services. Auth uses Argon2 and opaque random tokens whose SHA-256 hashes are stored server-side. CSRF token plus required custom header and same-origin checking protect mutations. All tools derive owner from session. Versioned profile writes prevent lost updates. Gallery automation executes in the browser with explicit start/stop, bounded intervals and browser speech APIs.

Use deterministic workflow methods from master policy §§15–17: typed contracts, explicit tool allowlist, resource limits, persisted traces, ownership checks, no arbitrary tool names or executable prompts, no retries for non-idempotent side effects, cancellation on navigation/logout. Autonomous agents, planner/executor, multi-agent, durable queues and graphs have no added value for these finite interactive actions. Tool text is inert data. Golden evaluation tests stateful trajectories and adversarial calls. Do not portray this workflow as an LLM agent.

No local inference is needed; do not load models, inspect private caches, or claim model compatibility/performance. Gemma/DeepEval would not improve exact database/authorization assertions. If a future writing assistant is requested, separately verify designated Qwen/Gemma artifacts, hardware and endpoints before integration.

Deployment: Python/ASGI with durable local volume and HTTPS reverse proxy. Sites supports static/Cloudflare Worker artifacts, not Python ASGI; no static facade will substitute for this backend. Wix migration would require mapping auth/CMS/media to Wix services. Neither platform migration is verified.
