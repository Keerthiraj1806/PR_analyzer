# PR Oracle Engine — System Architecture

An autonomous, framework-agnostic GitOps auditing agent pipeline that catches webhooks, executes dynamic compliance profiles, and pushes real-time telemetry updates down an active Server-Sent Events data channel.

### System Topography
1. **The Gateway Broker (`FastAPI`):** A stateless router that intercepts GitHub pull request events, extracts raw diff patches, and hands execution threads down to the agent layer.
2. **The Autonomous Agent Core (`my-git-agent/`):** A fully self-contained agent bundle. It handles its own identity mapping (`SOUL.md`), evaluates strict security parameters (`RULES.md`), and executes deterministic code logic plugins (`skills/`).
3. **The Persistent Data Layer (`JSONL Memory`):** Rather than creating heavy database connection requirements, the engine tracks atomic repository events using a lightweight `.jsonl` logging format.
4. **The Telemetry Hub (`Next.js + Tailwind`):** A responsive streaming command panel that reads the active file system snapshot and updates layouts instantly without traditional polling mechanics.

### Core Design Principles Embraced
* **Strict Separation of Concerns:** Changing model routing types or corporate compliance thresholds does not break or alter a single line of backend application code.
* **Optimized Developer UX:** Includes an active multi-line code diff viewer tracking file modifications alongside generative AI reasoning reports.