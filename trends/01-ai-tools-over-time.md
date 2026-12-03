# AI Tools in Software Engineering Job Postings

AI development tools appeared in 16.3% of the archived software engineering postings I analyzed from November and December 2025. In the late-2026 archive sample, I found them in 42.1%. Only 197 postings from the late-2026 archive could be analyzed. The percentages describe these samples. [Clean archive used in the analysis](../data/historical/baseline/jobs-v2-vacancies.jsonl.gz) · [Analysis inputs and extraction rules](../job-market/) · [Archive sensitivity check](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/TRENDS.md#source-sensitivity-historical-origin-entities-only)

## Monthly Archive

The monthly series covers June 2025 to October 2026. Within archived Built In postings, AI development-tool mentions went from 15.8% in November 2025 (129 of 814) to 18.7% in February 2026 (102 of 545). They reached 31.4% in May (214 of 681) and 42.1% in October (83 of 197).

The share fell from 31.4% in May to 29.5% in June. July 2026 has only three usable postings in this extraction. I show the count so readers can see why a single month's percentage can be misleading. [Monthly counts by source](../analysis/archived-ai-mentions-by-month.csv)

## AI Tools in Archived Postings

I used cleaned, archived postings from Built In, Greenhouse, and Ashby. I grouped them by original publication date. I counted each vacancy once and included the postings I could analyze successfully.

- November to December 2025. Of 1,594 postings, 260 (16.3%) mentioned AI development tools. In 143 (9.0%), I found development tools mentioned without AI product work.
- March to May 2026. Of 1,732 postings, 478 (27.6%) mentioned AI development tools. In 274 (15.8%), I found development tools mentioned without AI product work.
- October to November 2026. Of 197 postings, 83 (42.1%) mentioned AI development tools. In 51 (25.9%), I found development tools mentioned without AI product work.

I separated development tools from AI work in the product. A description that mentions using an AI assistant to write code counts under development tools. One that describes building an AI feature counts under product work. A vacancy can include both. The smaller count for each period covers postings where I found development tools and no mention of building an AI feature. [How I distinguish the two kinds of work](../practice/) · [Extraction schema](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/SCHEMA.md)

## Checking the Increase Against One Job Board

The share also rose in the Built In archive alone. It went from 16.2% (227 of 1,404) to 27.6% (478 of 1,732), then to 42.1% (83 of 197). This compares the same job board, though the late archived cohort is small and comes from October. [Recount script](../analysis/recount_mentions.py)

I also checked the same November 1 to 25 publication window using Built In in both years. Development-tool mentions rose from 114 of 713 postings (16.0%) in 2025 to 768 of 1,655 (46.4%) in 2026. Of the 713 records in 2025, 710 came from archives. The later records all came from live crawls. The comparison aligns dates and provider, and the collection methods still differ. [Archive and live data](../data/) · [Recount script](../analysis/recount_mentions.py)

## Limits of the Data

I count language employers put in public job descriptions. A mention might appear under qualifications, describe a team practice, or give one example of a tool. The archive reflects what crawlers captured, and the live data reflect what Built In showed in three cities on collection days. The change shows how often employers mentioned these tools in the sample. My accounts of specifications, review, and verification come from [my project experiments](../practice/). [Extraction quality checks](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/reports/PILOT_QA.md)
