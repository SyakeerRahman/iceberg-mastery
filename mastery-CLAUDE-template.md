# CLAUDE.md — Mastery Project Template

> **How to use this file:** Copy it to the root of a new project, rename to `CLAUDE.md`, and replace `<TOPIC>` with the subject (e.g. `dbt`, `mlops`, `kubernetes`). Claude Code reads `CLAUDE.md` automatically at the start of every session.

---

## What this project is

A complete, hands-on learning module about **<TOPIC>**, structured into three skill tiers (beginner → amateur → pro), each with lessons plus runnable hands-on labs. If the topic warrants real runnable code (most do), the repo also includes a `sample-project/` that the labs reference.

The goal is that a learner who reads the lessons in order and does every lab leaves with **operational competence**, not just trivia. Style favors short, opinionated prose over comprehensive reference docs.

## Repo shape (build to this exact layout)

```
<topic>-mastery/
├── README.md                 # roadmap + how to use the module
├── cheatsheet.md             # commands/patterns grouped by intent
├── glossary.md               # every term in plain English
├── 01-beginner/
│   ├── README.md             # tier overview + checkpoint
│   ├── 01-<concept>.md       # lessons, numbered
│   ├── 02-<concept>.md
│   ├── ...
│   └── hands-on/
│       ├── lab-01-<name>.md
│       ├── lab-02-<name>.md
│       └── lab-03-<name>.md
├── 02-amateur/               # same shape, deeper
├── 03-pro/                   # same shape, deeper still
└── sample-project/           # optional but recommended
    ├── README.md
    ├── docker-compose.yaml   # or equivalent
    ├── <real code>
    └── tests/
```

Counts that worked well in past mastery repos: **5 lessons + 3 labs** for beginner/amateur tiers, **7 lessons + 3 labs** for pro. Adjust to topic depth — don't pad.

## Lesson file conventions

- **Size:** roughly 3–7 KB each. If a lesson runs longer, split it.
- **Open** with a one-sentence answer or a single "the mental model" diagram. No fluff intro paragraphs.
- **Use concrete examples** — real commands, real code. Not pseudocode.
- **Cross-platform**: when commands differ on Windows vs macOS/Linux, show both.
- **End** with a "What's next →" link to the next file. This is the navigation.
- **Numbering** in filenames: `01-`, `02-`, ... So they sort naturally on disk and in the UI.
- **No emojis** unless the user explicitly asks for them.
- **No comments at the top of code blocks just describing the language.** The code speaks.

### Lesson skeleton

```markdown
# N. <Lesson title>

## The one-sentence answer

<one tight sentence>

## <Section showing the mental model / structure>

<diagram or pithy explanation>

## <Sections showing real commands / code>

\`\`\`bash
real-command --with --flags
\`\`\`

## Common pitfalls

- thing one
- thing two

## What's next

<one-line teaser>

→ [NN-next-lesson.md](NN-next-lesson.md)
```

## Lab file conventions

Labs are the heart of the module. They must run on the learner's machine. Every lab includes:

```markdown
# Lab N — <Title>

**Goal:** <one sentence>

**Time:** ~NN min.

**You'll practice:** <comma-separated skills>

**Prereq:** <earlier labs / tools required>

---

## Step 1 — <verb phrase>

\`\`\`bash
real commands the learner runs
\`\`\`

<one or two sentences explaining what just happened>

## Step 2 — ...
...

## Break it on purpose

<deliberate failures the learner triggers to internalize behavior>

## Checkpoint

1. <question testing recall>
2. <question testing understanding>
3. <question testing application>
4. <question testing edge cases>

→ Next: [next-lab.md](next-lab.md)
```

**Always include the "Break it on purpose" section.** This is the difference between "I read it" and "I understand it."

## Tier README conventions

Each tier's `README.md` includes:
1. One-paragraph "you'll learn" and "you'll be able to" pitch.
2. **Prerequisites** — what they need to know coming in.
3. Lesson list (links).
4. Lab list (links).
5. A **checkpoint** with 4–6 concrete capabilities. "You're ready for Tier N+1 when you can…"

## Top-level README conventions

The root `README.md` must have:
- The promise: "from zero to <something concrete>."
- A 3-row table of tiers (who it's for, time estimate).
- A roadmap diagram (ASCII is fine).
- Links to cheatsheet, glossary, sample-project.
- A "start here" link to `01-beginner/README.md`.

## cheatsheet.md and glossary.md

- **cheatsheet.md** is grouped by intent ("Spin it up", "Day-to-day", "Recovery"), not alphabetical. People look up commands by goal.
- **glossary.md** is one definition per term, plain English. Avoid circular definitions ("a foo is a kind of foo-thing").

## Sample project conventions (when applicable)

If the topic warrants runnable code:
- Put it under `sample-project/`.
- Make it run **locally with one command** — `docker compose up` is the gold standard.
- Avoid cloud credentials. Use local DBs, mock APIs, DuckDB instead of warehouses, Ollama instead of cloud LLMs, etc.
- Include a `tests/` directory with at least integrity tests (does it import?).
- Include a `.github/workflows/ci.yml` so the CI story is real.
- A `README.md` inside `sample-project/` explains layout, quickstart, and troubleshooting.

## Style rules

- **Be opinionated.** "Use this" beats "you could use this or that or maybe this other thing."
- **Be concise.** A lesson should fit on a phone screen if possible.
- **Use real commands.** Not `<placeholder>`. Show what the user types and what they see back.
- **Show small wins early.** Lab 1 of beginner tier should produce visible success within 20 minutes.
- **Don't apologize for the topic.** Skip "this is a tricky concept" — just teach it.
- **No marketing language.** ("Leverage", "robust", "best-in-class" — out.)
- **No tables of contents at the top of files** unless the file is genuinely long. The numbered filenames are the TOC.

## Things to NOT do

- Don't generate placeholder code with `# TODO` blocks. Either write it or skip it.
- Don't add a `LICENSE` or `CONTRIBUTING.md` unless asked — these are personal mastery repos.
- Don't add diagrams as image files. ASCII art renders everywhere.
- Don't pad with "in this lesson we'll learn..." paragraphs. Get to the point.
- Don't write tier-specific overviews longer than the lessons themselves.

## Build sequence (when the user asks for a new mastery module)

1. **Confirm scope in one short question** — module shape (lessons only / lessons + sample project / something else), and any per-topic setup choice (e.g. for Airflow: Docker Compose vs Astro CLI vs local Python).
2. **Set up a TodoWrite** with steps: top-level scaffolding → sample-project (if any) → beginner tier → amateur tier → pro tier → push.
3. **Write in this order:**
   - Top-level `README.md`, `cheatsheet.md`, `glossary.md` first (sets the voice).
   - `sample-project/` next if there is one — labs reference it.
   - Beginner tier (5 lessons + 3 labs), then Amateur, then Pro (7 lessons + 3 labs).
   - Each tier's `README.md` last in that tier (it summarizes what was just built).
4. **Batch Write calls in parallel** when files are independent.
5. **At the end:** offer to push to a new GitHub repo. Don't push without explicit consent.

## Git / GitHub push pattern (Windows specifics)

Local environment is **Windows + PowerShell**. Git is installed via winget at `C:\Program Files\Git\cmd\git.exe`. The PATH does NOT persist between PowerShell tool calls in this harness, so:

- Always reference git by its full path:
  ```powershell
  $git = "C:\Program Files\Git\cmd\git.exe"
  & $git <args>
  ```
- Or refresh PATH in each call:
  ```powershell
  $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
  ```

User identity (already configured globally):
- `user.name = SyakeerRahman`
- `user.email = syakeer33@gmail.com`

Push pattern after the module is built:
1. Ask the user to create an **empty** repo at https://github.com/new (no README/.gitignore/license). Suggest the name `<topic>-mastery`.
2. `git init -b main`
3. `git add .`
4. `git commit -m "Add complete <topic> learning module"`
5. `git remote add origin https://github.com/SyakeerRahman/<topic>-mastery.git`
6. `git push -u origin main`

Authentication uses Git Credential Manager (browser-based on first push).

## Interaction style with this user

- **Exploratory questions ("what could I learn next?")** → respond in 2–3 sentences with a recommendation and the main tradeoff. Don't build until asked.
- **Build requests** → confirm scope briefly (1 question max), then write. Use TodoWrite to track multi-step work.
- **Use AskUserQuestion sparingly.** Once at the start for genuine scope questions is fine. Repeated use within a single build is friction.
- **Status updates** during long builds: one short sentence between major tool batches. Not a running commentary.
- **End-of-build summary:** 1–3 lines. What was built, where, and the next action (usually "want me to push?").

## Recovery: if a build gets interrupted

If the user interrupts or redirects mid-build:
1. Stop immediately.
2. If files were partially written into the wrong location, clean them up.
3. Confirm the new direction before resuming.
4. Update the TodoWrite to match.

The two existing mastery repos in this account, for reference:
- `git-github-mastery` — pure lessons + labs, no sample-project (the labs literally are git commands).
- `airflow-mastery` — lessons + labs + runnable `sample-project/` with Docker Compose.

Use them as concrete examples of the conventions above.