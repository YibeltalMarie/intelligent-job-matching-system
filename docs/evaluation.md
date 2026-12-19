# Evaluating ranking quality

This follows Section 7.3 of the proposal.

## 1. Prepare data

Load the data you will evaluate on. For real results use real or consented, anonymized CVs and vacancies; synthetic data only tests the pipeline.

```bash
cd backend
python -m scripts.seed_data --reset          # or add your own records through the UI or API
```

## 2. Export a labeling sheet

```bash
python -m scripts.evaluate export-sheet --vacancies 30 --per-vacancy 20 --out labels_todo.csv
```

The sheet pools candidates from the combined ranking and the keyword baseline, so labels are not biased toward one method.

## 3. Label independently

Two team members copy the sheet (`labels_a.csv`, `labels_b.csv`) and fill the `grade` column without discussing it:

* 2: relevant, would be shortlisted
* 1: partly relevant
* 0: not relevant

## 4. Check agreement

```bash
python -m scripts.evaluate agreement labels_a.csv labels_b.csv
```

Report the raw agreement and Cohen's kappa. Settle every disagreement by discussion and save the agreed grades as `labels_final.csv`.

## 5. Run the evaluation

```bash
python -m scripts.evaluate run labels_final.csv --validation 0.4
```

The vacancies are split into a validation set (40 percent) and a test set (60 percent). Tune the weights in `.env` against the validation numbers only, then report the test numbers once. The script prints Precision@5, Precision@10, Recall@10, MRR and NDCG@10 for each mode:

* `keyword`: TF-IDF and skill coverage (baseline)
* `semantic`: embeddings only (enable embeddings first)
* `combined`: the full score
* `no_gap`: the full score without the Dijkstra feature (ablation)

## Pipeline check with silver labels

```bash
python -m scripts.evaluate silver --out silver_labels.csv
python -m scripts.evaluate run silver_labels.csv
```

Silver labels come from the role each synthetic record was generated for. They are easy by construction and only show that the evaluation runs end to end. Do not report them as results.
