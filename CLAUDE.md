# CLAUDE.md — Iceberg Mastery

A complete, hands-on learning module about **Apache Iceberg**, structured into three skill tiers (beginner → amateur → pro), each with lessons plus runnable hands-on labs that hit the real Docker Compose stack under `sample-project/`.

## Repo shape

```
iceberg-mastery/
├── README.md
├── cheatsheet.md
├── glossary.md
├── 01-beginner/    (5 lessons + 3 labs)
├── 02-amateur/     (5 lessons + 3 labs)
├── 03-pro/         (7 lessons + 3 labs)
└── sample-project/
    ├── README.md
    ├── docker-compose.yaml      # Spark + Iceberg REST + MinIO
    ├── spark-defaults.conf
    ├── notebooks/
    ├── scripts/
    ├── tests/
    └── .github/workflows/ci.yml
```

## Stack the labs run against

- **`tabulario/spark-iceberg`** — Spark 3.5 with Iceberg, PySpark, and Jupyter pre-installed.
- **`tabulario/iceberg-rest`** — the Iceberg REST catalog server.
- **`minio/minio`** — S3-compatible object store. Console at `localhost:9001`.
- **`minio/mc`** — one-shot init container that creates the `warehouse` bucket.

The catalog is named `demo` in Spark configs.

## Style rules

- Lessons: 3–7 KB, open with the one-sentence answer, no fluff.
- Labs: every lab has a **Break it on purpose** section and a **Checkpoint** with 4 questions.
- Real commands only. No placeholders, no `<TODO>`.
- Cross-platform commands when they differ.
- No emojis.

## Cross-references

- All labs assume `docker compose up -d` is running from `sample-project/`.
- Lessons link forward with `→ [NN-next-lesson.md](NN-next-lesson.md)`.
- Tier READMEs end with a Checkpoint section.

## Git pattern (Windows + PowerShell)

```powershell
$git = "C:\Program Files\Git\cmd\git.exe"
& $git init -b main
& $git add .
& $git commit -m "Add complete Iceberg learning module"
& $git remote add origin https://github.com/SyakeerRahman/iceberg-mastery.git
& $git push -u origin main
```

User identity already configured globally as `SyakeerRahman / syakeer33@gmail.com`. Don't push without explicit user consent.
