# Evaluation

Scripts and results, re-run after every prompt change. Splits are in `splits.json`, results in `runs/`.

```
STEP=3 eval/run_repeats.sh <split> <N>   # run step 1, 2 or 3, N times
python eval/score_step3.py <run> ...     # scores
python eval/gate_step3.py 3 tune         # pass or stop, before a held-out set
```

The gate groups runs by time: run the repeats one after the other, not in parallel.

## Step 3 results

Strict = right model, right status and valid output.

| Version | Set | Correct |
| --- | --- | --- |
| v5 | dev, 3 repeats | 7/8, 8/8, 8/8 |
| v5 | stress, 2 repeats | 2/4, 2/4 |
| v7 | tune (01 to 16), 3 repeats, strict | 15/16, 15/16, 14/16 |
| v7 | tune, `Type:` line removed, 2 repeats, strict | 14/16, 15/16 |
| **v7** | **exam (17 to 24), 1 run, strict** | **7/8** |

Limits: 8 exam cases, synthetic transcripts, one run. The exam and the stress set are different, so 2/4 and 7/8 are not directly comparable. In the run without the `Type:` line, the requirements and questions given to step 3 still came from runs that had seen it.

Known failure (19_drevita): a system outside the project, but with a real reason to stay on site, makes the project hybrid.
