# MLflow Docs → PDF

Converts the MLflow Classic ML documentation (MDX files) into a single PDF with a table of contents.

## Setup

```bash
git clone https://github.com/mlflow/mlflow.git mlflow-repo
python3 -m venv .venv
.venv/bin/pip install markdown weasyprint
```

## Usage

```bash
.venv/bin/python create_mlflow_pdf.py
# custom output path
.venv/bin/python create_mlflow_pdf.py --output my_output.pdf
```

Output defaults to `mlflow_classic_ml_docs.pdf` in the project root.

## Source

Reads from `mlflow-repo/docs/docs/classic-ml/` — MDX front-matter, JSX imports, and React components are stripped before conversion.
