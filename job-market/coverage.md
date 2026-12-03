# Coverage and Limits

I use the historical archive to compare job descriptions by publication date. Common Crawl and the Wayback Machine captured different sets of pages at different times. Some months are thin in the frozen extraction, and the share from Built In, Greenhouse, and Ashby changes across the period. I show Built In alone as a source check. [Data inventory](../data/) · [Archive counts by month](../analysis/archived-ai-mentions-by-month.csv)

The live data come from Built In searches for six software engineering title groups in Berlin, London, and New York. Its first full three-city crawl collected the available stock of postings. Later crawls mostly add newly seen postings. A difference between those two kinds of snapshot can reflect which vacancies were still open when I collected them. [Live crawl counts](README.md#live-built-in-snapshots)

I report the share of analyzed postings that explicitly mention a tool. Job descriptions can omit tools people use at work, and a named tool might be one of several examples. The extraction checks whether a quote appears in the source text. The manual check found some errors in the model's interpretation, especially in the difference between a requirement and an example. [Pilot quality review](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/PILOT_QA.md)

## Comparisons for the Next Release

Compare Built In postings at a fixed mix of title groups and regions, then repeat the comparison for employers present in both periods. Count employers as well as vacancies. A company can reuse the same tool requirement across many ads, so the two measures answer different questions.

Review labeled and unlabeled examples in each period before expanding the extraction. Check whether the quoted language is about using a tool to develop software or building an AI product. If the error rate changes between periods, it can affect the trend.
