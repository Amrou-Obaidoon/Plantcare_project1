# AI-Based PlantCare Diagnosis System

CMPS 449 project — Flask web app that diagnoses plant diseases from leaf images and
gives treatment advice, PDF reports, batch runs and an administrator module.

## Requirements

- Python 3.10 or newer
- Windows 10/11, macOS or Ubuntu 20.04 LTS

## Setup

```bash
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

Open <http://127.0.0.1:3000>. The SQLite database, its schema and the nine seeded
disease categories (27 treatments) are created automatically on first start, so there
is no migration step.

Set the port with the `PORT` environment variable if 3000 is taken.

## Admin login

- URL: <http://127.0.0.1:3000/admin/login>
- Username: `admin`
- Password: `PlantCare@2026`

Change these before any real use with `PLANTCARE_ADMIN_USER`, `PLANTCARE_ADMIN_PASSWORD`
and `PLANTCARE_SECRET_KEY` (the bootstrap account is created from them on first start).

## User accounts

Plant owners need an account. Open <http://127.0.0.1:3000/register> to create one, then
sign in at <http://127.0.0.1:3000/login>. The diagnosis pages, batch runs, result pages,
leaf images and PDF reports need a signed-in user; without a session they redirect to
the sign-in page.

Passwords are stored as salted hashes in the `User` table. The administrator sign-in is
separate and uses the `Administrator` table.

### Forgotten password

There is no email. A user who forgets the password asks the administrator for a reset
code. The administrator opens <http://127.0.0.1:3000/admin/users> and clicks "Create reset
code" for that account; the code is shown once on screen. The user opens
<http://127.0.0.1:3000/reset-password>, enters the username, the code and a new password.
The code works once and expires after 30 minutes; a newer code replaces an older one.
After 5 wrong codes for a username, that username waits 5 minutes before another try.
Usernames are case-sensitive, so `Alice` and `alice` keep separate counters. The counters
live in memory, so a restart clears them.

A signed-in user can open <http://127.0.0.1:3000/my-diagnoses> to see their own past
diagnoses with the date, the condition and a link to each result, so they do not need to
remember numbers.

Each diagnosis is linked to the account that made it. Another signed-in user cannot open
the result page, download the PDF report or view the stored leaf image; the request gets
the same 404 page as a missing diagnosis, so numbers cannot be used to probe for other
people's results.

The administrator can open every diagnosis. <http://127.0.0.1:3000/admin/diagnoses>
lists the newest 50 with the owner account, the date, the condition and an Open link.
Diagnoses recorded before this rule was added have no owner, so only the administrator
can open them.

## Using a trained model

Out of the box the app runs a deterministic symptom analyser, and the UI labels which
engine produced each result. To use the trained EfficientNet-B0 classifier, put both
files in `models/`:

```
models/plantcare_efficientnetb0.keras
models/class_indices.json
```

Then restart the app. The classifier expects 224x224 RGB images scaled to `[0, 1]`
(rescaling to `[0, 255]` happens inside the model), and `class_indices.json` maps the
output indices to the class labels. `models/metrics.json` is optional and only shown in
the admin statistics. Alternative paths can be set with `PLANTCARE_MODEL` and
`PLANTCARE_CLASS_INDEX`.

## Training the model (optional)

```bash
pip install -r requirements-training.txt
python training/train_efficientnet_b0.py --data-dir path/to/dataset
```

The dataset folder must contain one sub-folder per class (for example a PlantVillage
subset). The script splits every class into training, validation and held-out test
images with a fixed seed. The reported metrics come from the test split, which is
never used for training or model selection. A fine-tuned model replaces the
frozen-backbone model only when it scores higher on the validation split.

The script writes the model, `class_indices.json` and `metrics.json` next to the
model file (`models/` by default). It prints a warning, and records the gap in
`metrics.json`, when a class is too small for the test split or has no images at
all, so a test score never looks complete when it is not.

Useful options:

- `--test-split 0` — no held-out test split; the metrics then come from the
  validation split and `metrics.json` says so.
- `--validation-split` — per-class share used for validation and early stopping.
- `--output path/model.keras` — write the model and its two JSON files elsewhere.

## Replacing the live model

The training script writes the model, `class_indices.json` and `metrics.json` into the
folder you gave to `--output` (for example `candidate/`). Keep that folder as the
candidate set.

`training/promote_model.py` shows the candidate metrics next to the live metrics, copies
the live files into a dated backup folder, and then copies the candidate files into
`models/`. The copy happens only after you type `yes`:

```bash
python training/promote_model.py --candidate candidate
```

The backup folder is named `models_backup_<date>_<time>` and sits next to `models/`. Any
answer except `yes` stops the script, and nothing changes. The script also warns when the
candidate test accuracy is lower than the live one, or when the candidate has no
held-out test images.

After the copy, the script loads the new model and checks that its output classes match
`class_indices.json`. If the model does not load, or the class counts differ, it copies
the backup back, removes files that had no backup, and stops with an error.

After the copy, restart the app and check the engine line on `/` and the model status on
`/admin/stats`. The class labels in `class_indices.json` must match the `ClassLabel` values
in the knowledge base, or an upload reports that the condition is not known.

## Rolling back

Stop the app, copy the backup back, and restart:

```bash
cp models_backup_<date>_<time>/* models/
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `3000` | HTTP port |
| `PLANTCARE_SECRET_KEY` | dev value | Flask session signing key |
| `PLANTCARE_ADMIN_USER` / `PLANTCARE_ADMIN_PASSWORD` | `admin` / `PlantCare@2026` | Bootstrap administrator |
| `PLANTCARE_MODEL` / `PLANTCARE_CLASS_INDEX` | `models/...` | Trained model and label map |
| `PLANTCARE_CONFIDENCE_THRESHOLD` | `0.60` | Below this the result is flagged as low confidence |
| `PLANTCARE_RETENTION_HOURS` | `24` | Age at which uploaded and pre-processed images are purged (PDF reports are kept) |

## Limits

- Accepted formats: JPG, JPEG, PNG, BMP — 10 MB per image
- Batch diagnosis: up to 100 images per run
- Uploads are stored under `instance/` and are not meant to be kept long term
