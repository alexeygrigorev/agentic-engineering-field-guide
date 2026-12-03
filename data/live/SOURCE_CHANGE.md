# Monthly crawl source

The monthly crawl uses Built In for Berlin, London, and New York. It collects the six software engineering roles documented in the live collector. A December 2026 Greenhouse staging trial is excluded from the monthly series and the published analysis.

The listing collector and detail downloader make direct HTTP requests. An HTTP access refusal or rate limit stops collection and prevents the scheduled run from publishing a snapshot.
