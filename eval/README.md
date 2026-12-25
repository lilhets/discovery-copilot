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

## Step 4 results (first version, not frozen)

`python eval/score_step4.py <run> ...` gives automatic checks only. They do not say if the design is good: there is no expected answer for step 4 yet.

| Version | Set | Valid | Citations accepted by the check |
| --- | --- | --- | --- |
| plan v1, design v1 | dev | 5/8 | not checked |
| plan v2, design v2 | dev | 6/8 | not checked |
| plan v3, design v3, verify v1 | dev | 7/8 | 76/111 |
| plan v3, design v3, verify v2 | 01_ludora and 05_kaplo only | 1/2 | 17/18 |

The citation check was compared with 50 citations labelled by hand: verify v1 agrees on 36, verify v2 on 42. Verify v2 was written after seeing the errors of v1 on the same citations, so 42 is optimistic.

Known problems, seen by reading the designs:

- The plan changes from one run to the next, and can ignore the database engine the customer already uses.
- 01_ludora is still invalid: "managed services" is read as a product.
- 02_verdan: nothing runs the failure prediction. 07_ravel: Windows file servers are sent to Amazon EFS, which does not fit Windows.
- Some options are wrong or useless ("add a component for budget tracking").
