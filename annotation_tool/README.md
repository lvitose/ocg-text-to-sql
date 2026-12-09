# OCG Benchmark — annotation tool

A Streamlit app for collaboratively writing and reviewing Text-to-SQL
benchmark questions over the OCG schema. Four annotators each contribute
30 questions and review 30 written by another annotator.

This tool lives at `annotation_tool/` inside this repository. It reads its CSV data and schema YAMLs
from the parent repo's `output/` and `config/` directories.

## Quick start

```bash
# 1. Clone the repo (one-time)
git clone https://github.com/lvitose/ocg-text-to-sql.git
cd ocg-text-to-sql

# 2. Set up the annotation tool. This creates a Python virtualenv,
#    generates a synthetic CSV dataset under
#    ../output/ if it isn't already there (≈30 seconds), copies the CSVs
#    and schema YAMLs into annotation_tool/, and builds a DuckDB file.
cd annotation_tool
./setup.sh

# 3. Run the app
.venv/bin/streamlit run app/My_Profile.py
# → opens http://localhost:8501
```

Requirements: Python 3.11+, ≈ 1 GB free disk for `.venv` + dataset.

The first `./setup.sh` takes 1–2 minutes total: ≈ 30 s for `pip install`,
≈ 30 s for synthetic data generation (only runs the first time, since
`output/*.csv` is gitignored), and a few seconds to build DuckDB.

If `../output/*.csv` already exists (e.g. you set up the parent repo
earlier), the data-generation step is skipped automatically and setup
finishes in seconds.

## Running the app

After the first-time setup, every subsequent session is just one command
from the `annotation_tool/` directory:

```bash
.venv/bin/streamlit run app/My_Profile.py
```

(Or activate the virtualenv first and drop the `.venv/bin/` prefix:
`source .venv/bin/activate && streamlit run app/My_Profile.py`.)

The app serves at <http://localhost:8501>. It auto-reloads when you save
changes to your `questions/<your_name>.yaml` outside the editor.

To stop the app, press **Ctrl+C** in the terminal that's running it.

When you open the app for the first time, head to **📖 Onboarding** in
the sidebar — it explains the schema, tier rules, and the writing
contract. Then go to **✏️ Write Questions** to start authoring.

## What the app gives you

| Page | What it does |
|---|---|
| 📖 **Onboarding** | Domain overview, schema map, tier rules, quality checklists, sample questions per tier. Read once. |
| 🗂️ **Schema Browser** | Every table with columns, FK relationships, sample rows, named metrics that touch it. Searchable, filterable by tier and business area. |
| ✏️ **Write Questions** | Editor with a **Run SQL** button. Saves to `questions/<your_name>.yaml` on every Save. Tier auto-validated against the SQL. |
| 📊 **My Progress** | Coverage matrix (tier × difficulty), business-area coverage, per-question quality flags, suggestions. |
| 🔍 **Review Mode** | Iterate through 30 questions assigned to you (one of the other annotators). Read, run their SQL, fill the review form. |

## Your contract

Each annotator writes **30 questions** with this distribution:

| Tier | Questions | Notes |
|---|---|---|
| OCG-14 | 12 | answerable on the core 14-table schema |
| OCG-24 | 11 | must reference at least one OCG-24-extension table |
| OCG-32 | 7 | must reference at least one OCG-32-extension table |
| **Total** | **30** | |

Plus difficulty mix: roughly **5 easy + 15 hard + 10 very_hard**.

The Onboarding page in the app explains tier rules and shows sample
questions per tier — read it once before starting.

## File layout

```
ocg-text-to-sql/
└── annotation_tool/
    ├── data/                # DuckDB file + CSVs (created by setup.sh, gitignored)
    ├── schema/              # YAML metadata copied from ../config (gitignored)
    ├── questions/           # ← annotator output, one YAML per person
    ├── reviews/             # ← review output, <reviewer>_reviews_<author>.yaml
    ├── submissions/         # ← finalised YAMLs to email in (gitignored)
    ├── app/
    │   ├── My_Profile.py    # Streamlit entry point
    │   ├── pages/           # numbered page files (Onboarding, Schema Browser, ...)
    │   └── lib/             # DB connection, tier inference, persistence helpers
    ├── .streamlit/config.toml   # light theme
    ├── requirements.txt
    ├── setup.sh
    └── README.md
```

## Annotator roster

The roster lives in `app/lib/persist.py`:

```python
ANNOTATORS = ['luka', 'maksim', 'marko', 'ratko', 'filip']
REVIEW_MAP = {
    'luka':   'filip',
    'filip':  'ratko',
    'ratko':  'marko',
    'marko':  'maksim',
    'maksim': 'luka',
}
```

Each name corresponds to a `questions/<name>.yaml` (their authored set)
and to one assigned review target via the round-robin map.

## Saving and syncing

- Saving a question rewrites `questions/<your_name>.yaml`.
- Saving a review rewrites `reviews/<your_name>_reviews_<author>.yaml`.
- Both are normal YAML — commit them with git when you're done for the day.

## Troubleshooting

**`Module not found: app.lib...`**
Make sure you launched Streamlit from the `annotation_tool/` directory:
```bash
cd annotation_tool
.venv/bin/streamlit run app/My_Profile.py
```

**`DuckDB file not found`**
Run `./setup.sh` again — the database file at `data/ocg.duckdb` is
created during setup from the CSV files.

**Streamlit shows a dark theme**
The light theme is configured in `.streamlit/config.toml`. If Streamlit
ignores it, force-reload via the menu (☰ → *Settings* → *Theme* → *Light*).
