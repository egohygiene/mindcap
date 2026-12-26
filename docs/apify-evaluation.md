# Should Mindcap use Apify for public pages?

**Defer a hosted adapter** (#45, reviewed 2026-12-26). For a single authorized
page, saving the original bytes locally is simpler and preserves more evidence.
Browser rendering, extraction and managed retries might help a future multi-page
job. That benefit needs a measured example and separate spending approval.
This evaluation used synthetic bytes only. No account, token, live target, plugin
registration or change to the [handoff](source-bundle-handoff.md) is required.

## Scope and cost of that choice

- [Website Content Crawler](https://apify.com/apify/website-content-crawler)
  is the Apify-maintained, pay-per-usage Actor `apify/website-content-crawler`.
  [Actor terms §8](https://docs.apify.com/legal/actor-terms-and-conditions)
  grant a revocable, nontransferable use license during the agreement.
  [Platform terms](https://docs.apify.com/legal/general-terms-and-conditions)
  also apply. Neither establishes permission to copy a particular page or
  redistribute Actor code. Recheck the selected build and terms before use.
- [Pricing](https://apify.com/pricing) advertised $5 of free usage and $0.20
  per compute unit on Free. A 1 GB run for 6 minutes would consume 0.1 CU
  ($0.02 for compute alone). Storage, proxies, transfer and retries can add
  costs. Check entitlements, a hard spend limit, timeout and abort path first.
- Require a specific approved public URL, declared purpose, rights and site
  rules. Set [inputs](https://apify.com/apify/website-content-crawler/input-schema)
  `respectRobotsTxtFile=true`, `maxCrawlDepth=0`, `maxCrawlPages=1`.
  Page limits alone cannot constrain redirects or browser subrequests. Decline
  if destination and public-network restrictions cannot be enforced. Never send
  profiles, login state, signed URLs, private hosts, credentials or private text.
- The service can process input URLs, page bodies, logs and output even for
  a public request. Keep tokens out of URLs, fixtures and bundles. Restrict
  access, verify deletion after private export and check log/back-up retention.
  [Storage](https://docs.apify.com/storage) can persist indefinitely when named.
  Unnamed retention is plan-dependent. Reject a run with unclear retention.

## Repeatable example

Run `uv run --frozen pytest -q tests/test_apify_evaluation.py`. The fixture
models one invented URL on `example.invalid`. The two paths yield the same
UTF-8 text, “Read the guide”, from different originals.

| Evidence | Local / manual | Simulated Actor export |
| --- | --- | --- |
| Preserved bytes | Exact HTML including CRLF | Entire JSON dataset response, without reserialization |
| Text unit | Extracted from the one element | Row's text, checked against the expected URL |
| Provenance | Original page available | Export proves the returned row only. Markdown or cleaned HTML cannot recover the original response |
| Failed acquisition | Retain diagnostics privately, no verified page means no bundle | Empty or mismatched rows fail closed. An interrupted run with a verified row is partial with `RUN_INTERRUPTED` |

The [dataset API](https://docs.apify.com/storage/dataset) supports JSON and
JSONL among other formats. Preserve the format received. A real export must
also verify pagination, build, final URL, run outcome and capture clock.
The test uses a fixed UTC instant and producer revision for reproducibility.
Use the acquisition timestamp in `captured_at`, keep export time separate,
and never infer capture time from a download. Both paths identify the same
source and unit by a digest of the exact approved URL. Neither uses a job ID
as source identity. Each manifest SHA-256 is checked against the archived bytes,
including the normalized member and its linked raw member. The bundle remains
private and advertises no remote fetch. A URL digest does not anonymize a URL.

Revisit only with a separate decision on authorized inputs, measured quality
against saved originals, cost ceiling and verified deletion. Until then use a
local save and the existing private handoff. Scheduling (#35) and downstream
knowledge review (egohygiene/mindgarden#11) stay separate.
