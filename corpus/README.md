# Knowledge base corpus

`sources.json` lists the public AWS documentation pages used by step 4, one entry per page. The list is also the catalogue: step 4 can only propose a service that is in it.

```
python corpus/fetch.py   # downloads the pages, writes passages.jsonl (about 10 s)
```

The text belongs to AWS, so `passages.jsonl` is not committed. The script warns when a page is empty, or when a service is closed to new customers.

For now the search is local (`backend/retrieval.py`, BM25). The plan is still a Bedrock Knowledge Base with the same pages.
