# Extracted Fields

I keep the title, employer, and location from the original posting. I also retain its source and job ID or URL, plus publication and collection dates where available. Those fields keep observations traceable when I deduplicate reposts or compare archives with the live data.

Jobs v2 extracts the following from the cleaned posting text. Each extraction cites the words that support it.

- Skills, with a label for required, preferred, or mentioned. The first trend report counts mentions because these labels are harder to distinguish reliably.
- Named AI tools and the context in which the posting mentions AI. The context can be use in software development, AI in the product, or a general mention.
- Software engineering group, seniority, years of experience, workplace mode, salary as stated, and posting language. Missing values stay missing.

Review the [full Jobs v2 specification](https://github.com/alexeygrigorev/research-dump/blob/7bcf7cc507187b4747850ffcf644c3da7378f04e/agentic-engineering-field-guide/data/historical/extracted/SCHEMA.md) and [processing commands](../data/processed/).

## Questions for a Future Extraction

The next extraction should identify the development activity described in the posting. I would start with coding, review, and testing. The same field can cover debugging, planning, and operations. I would also add labels for required tool use and examples of how a team works. Keep these fields versioned separately from Jobs v2 and attach evidence to each label.

To check those labels, review samples of postings with and without tool mentions from different periods. Include cases where the job is about building an AI product and cases where the employer uses broad AI language. Compare the error rates before using the new fields in a trend.
