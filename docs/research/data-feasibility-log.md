## 1. Executive summary

VibeOut is a university entertainment-discovery project that aims to match a user's current desired experience and persistent preferences to suitable media. This workstream investigates whether a usable multilingual catalog can support that analytical objective. It is a proof of concept, not a production ingestion system or evidence that the recommendation method already works.

Initial provider selection and acquisition are complete for the four in-scope categories. The locally reported datasets contain **15,837 unique provider-keyed candidate records**, against an approved initial target of 16,000 (98.98%). Movies, music and podcasts reached their numeric targets. TV series fell short by 163 Hebrew-language records. Music met geographic discovery targets, not verified lyrical-language quotas. None of the datasets has passed final eligibility or analytical validation.

The next action is a read-only audit of all four JSONL datasets, followed by targeted preparation and enrichment. The objective is to demonstrate a reproducible, evaluated content-matching prototype, not merely a large catalog.

### Evidence and authority

- Approved Domain 1–3 handoffs govern product behavior; the provisional questionnaire/recommendation architecture handoff supplies research candidates, not final models.
- The original POC-01 charter, source register and metadata coverage plan prepared on 2026-12-02 provide the initial feasibility protocol. This log records subsequent implementation decisions and departures from that protocol.
- Acquisition measurements below originate from supervisor-supplied terminal reports in the development conversation, not an independent inspection of the local repository or datasets.
- **Confirmed** means a supervisor decision; **Observed** means supported by supplied execution output; **Provisional** means a selected candidate requiring further validation; **Open** means unresolved; **Deferred** means intentionally postponed. Proposed future techniques are not approved production architecture.

## 2. Scope and controlling requirements

| Category | Recommendation unit | POC scope |
|---|---|---|
| Movies | Individual film | Included |
| TV series | Entire series, not episode | Included |
| Music | Individual song/track | Included; recording identity is an initial proxy |
| Podcasts | Entire show/channel, not episode | Included |
| YouTube | Individual standard video | Separate workstream, excluded here |

YouTube remains a product category. The supervisor reported existing Google Cloud YouTube API infrastructure (project `copper-moon-516109-u1`) and explicitly directed this workstream to leave YouTube out. Its credentials, quota, data coverage and implementation are not independently verified here.

Product constraints retained from the approved handoffs:

- Attempt one eligible result per enabled category; return an explicit empty state when none is eligible. Do not cross-fill slots or fabricate results.
- Global exclusions cover explicit sexual/adult-only content, illegal/prohibited content and promotional trailers, previews or nonstandard uploads. Detailed classification policy remains open.
- Missing metadata required to evaluate **any active restriction**, including a preferred/soft restriction, makes a candidate ineligible (D2-53). Known deviations from soft preferences are not automatically exclusions. Missing unrelated metadata need not exclude a candidate.
- Dislikes exclude the underlying content across categories in future recommendations until reversed. Provider ID deduplication is not sufficient to establish underlying-work identity.
- Current mood and desired entertainment experience are distinct inference targets. Profile preferences and questionnaire-derived signals remain separate contributors.
- English/Hebrew interface languages are separate from accepted entertainment languages. Paid access and geographic availability are not product eligibility factors.
- Source facts must remain separate from derived annotations. No invented runtime, release date, rating, episode count or listening statistics.
- The academic project ultimately requires integrated web, persistent data and a meaningful evaluated analytical component. This local POC is not a substitute for the final integrated system.

## 3. Decision register

| ID | Decision | Status / rationale |
|---|---|---|
| P01-01 | Python local scripts and JSONL datasets; no production DB yet | Confirmed streamlined POC direction; existing Windows/VS Code/.venv/requests environment reused |
| P01-02 | TMDB primary for movies and TV | Confirmed provisional source selection; broad metadata and shared interface |
| P01-03 | TVmaze supplementary for TV runtime/identity gaps | Provisional; matching yield not established |
| P01-04 | ListenBrainz discovery + MusicBrainz factual/tag enrichment | Confirmed provisional; successful multilingual artist discovery and full-scale recording acquisition |
| P01-05 | AcousticBrainz optional, not core dependency | Provisional historical feature source; overlap unknown |
| P01-06 | Podcast Index primary; RSS supplementary candidate | Confirmed provisional; successful multilingual show discovery |
| P01-07 | YouTube outside this workstream | Confirmed; handled elsewhere |
| P01-08 | 4,000 items per category, 16,000 total | Confirmed; supersedes original proposed 1,000/category |
| P01-09 | 50% English, 15% Hebrew, 15% Arabic, 20% other | Confirmed target, subject to availability; not ranking quotas |
| P01-10 | Prioritize implementation, defer exhaustive planning and enrichment | Confirmed; known rights restrictions remain applicable |
| P01-11 | Preserve collected candidates; handle shortcomings during preparation | Working decision; no claim of final eligibility |
| P01-12 | Separate raw acquisition outputs, processed records and reports | Working implementation convention; no final schema |
| P01-13 | Experimental matching and baseline evaluation after preparation | Confirmed POC direction; no production ranker or questionnaire implementation authorized by this log |

## 4. Provider investigation and selection history

### 4.1 Movies — TMDB

OMDb was rejected by the supervisor (no detailed rejection rationale recorded). OFDb was identified as discontinued; IMDb's standard terms were considered unsuitable for the intended persistent catalog. Wikidata/Wikipedia were considered possible supplements, not adopted. TMDB was selected provisionally despite unresolved retention and downstream analytical-use terms.

Initial inspection retrieved Interstellar with release certifications. The daily movie ID export (2026-12-02) yielded 1,281,417 unique IDs, of which 1,214,610 had `video=false`, 66,800 `video=true`, and 7 unknown. Popularity below 1 accounted for approximately 95.79% of the export. A 300-record balanced popularity-stratum sample (50 per stratum) successfully retrieved all details; spoken language 86.67%, release date 95%, runtime 90%, genre 88.67%, overview 92.33%, keywords 72.67%, any certification 68%. Language/date/runtime/overview joint coverage was 87%; adding genres, keywords and certifications reduced it to 61.33%. The sample was deliberately balanced, not a catalog-wide estimate.

### 4.2 TV series — TMDB with TVmaze supplement

TVmaze was initially a primary candidate. An index sample of 1,181 unique series across five pages found language 99.92%, release date 99.66%, average runtime 98.73%, description 95.68%, genres 76.38%. Language/date/runtime joint coverage was 98.98%. A separate 30-series episode sample retrieved 4,080 episodes, with only two missing runtimes; 29 series had complete runtime coverage in their returned episodes. Specials and unindexed episodes may not be represented.

The supervisor subsequently chose TMDB for both movies and TV, retaining TVmaze for supplementary enrichment. TMDB TV ID export contained 238,304 unique IDs, approximately 61.21% below popularity 1. The 300-series balanced sample retrieved all details; spoken language 80.67%, release date 92.33%, series runtime 51.33%, genres 79%, overview 68%, keywords 48.33%, any content rating 39.67%. Language/date/runtime/overview joint coverage was 41.33%; adding genres, keywords and ratings reduced it to 24.33%. Of 146 missing-runtime series, 71 had IMDb or TVDB IDs for potential matching. A Game of Thrones inspection illustrated the potential: missing TMDB series runtime versus TVmaze runtime of 61 minutes.

### 4.3 Music — ListenBrainz + MusicBrainz

MusicBrainz was initially investigated as a factual catalog with AcousticBrainz historical acoustic/mood enrichment. Work-language queries returned 704,218 English, 33,558 Hebrew and 1,055 generic Arabic language-tagged works. These counts include non-song works and exclude unknown languages; they are not recording catalog sizes. A Queen live recording had duration and a work link but lacked genres, tags, release date and AcousticBrainz features. One missing recording does not establish AcousticBrainz-wide coverage.

Alternatives considered:

| Source | Decision / observed issue |
|---|---|
| Spotify | Not adopted under standard analytical/AI-use restrictions |
| Last.fm | On hold: supervisor reported Pro requirement; academic permission also unresolved; no purchase made in this workstream |
| Deezer | On hold: new developer registration reported unavailable |
| Apple Music | Not adopted due to intended-use/retention concerns |
| Jamendo | Public test client returned suspended application error; own credentials not tested |
| Anghami | No suitable public interface established |
| Wikidata | Potential supplementary identity/language source, not implemented |
| GlobalMood | Possible independent music-emotion evaluation dataset; license and suitability not assessed |

ListenBrainz was selected for artist-based recording discovery and popularity. The initial script failed with HTTP 401, non-JSON response and Latin-script artist searches missing regional artists. Native Hebrew/Arabic names, broader MusicBrainz search and an account token corrected the experiment. Nine established artists yielded 180 records, 179 unique IDs, 98.89% duration coverage and complete recording/release identities and listener counts; the Arabic group returned 60 records, with 98.33% duration coverage. This supported source selection but did not prove language or acoustic coverage.

### 4.4 Podcasts — Podcast Index

Podcast Index was selected over Apple Podcasts and Listen Notes. Apple remained an alternative; Listen Notes' persistent-storage restrictions made it a poor fit. Initial keyword discovery returned 256 unique feed IDs (106 English-query, 59 Hebrew-query, 91 Arabic-query). Descriptions 98.44%, language 100%, categories 94.92%, author 98.83%, episode count and explicit flag 100% field presence. Normalized matching language precision was 102/106 English, 57/59 Hebrew and 58/91 Arabic. Arabic-script search also returned Persian shows. Legacy Hebrew `iw`, regional language codes and capitalization required normalization. This justified selecting Podcast Index; detailed episode metadata and source rights remained open.

## 5. Implementation and operating environment

Local repository reported as `C:\VibeOut`; Python virtual environment and `requests` reused. Secrets are environment variables, not embedded in collectors or this document.

| Variable | Purpose |
|---|---|
| `TMDB_ACCESS_TOKEN` | TMDB API authentication |
| `VIBEOUT_CONTACT_EMAIL` | MusicBrainz identifying User-Agent |
| `LISTENBRAINZ_TOKEN` | ListenBrainz authentication |
| `PODCASTINDEX_API_KEY` | Podcast Index authentication |
| `PODCASTINDEX_API_SECRET` | Podcast Index signed request authentication |

All listed paths are relative to the repository. No remote repository modifications are claimed.

```text
datasets/data_feasibility/
  inspect_tvmaze.py
  sample_tvmaze.py
  analyze_tvmaze.py
  inspect_tvmaze_episodes.py
  inspect_tmdb.py
  inspect_tmdb_catalog.py
  sample_tmdb.py
  inspect_tmdb_tv.py
  sample_tmdb_tv.py
  inspect_music.py
  inspect_music_languages.py
  inspect_listenbrainz.py
  inspect_podcasts.py
  collect_movies.py
  collect_tv.py
  collect_music.py
  collect_podcasts.py
  raw/
    movies/movies.jsonl
    tv/tv_series.jsonl
    music/music.jsonl
    podcasts/podcasts.jsonl
  outputs/
    movies/collection_report.json
    tv/collection_report.json
    music/collection_report.json
    podcasts/collection_report.json
  processed/                         # planned preparation outputs
```

Additional proposed/attempted scripts include `inspect_lastfm.py`, `inspect_jamendo.py` and `analyze_music_enrichment.py`; actual local presence of every historical script has not been checked. Last.fm enrichment and the separate acoustic/language experiment were not completed.

Collectors support `--persist` for JSONL append and ID-based resume and `--smoke` for small runs in their supplied versions. Resume restarts discovery rather than restoring exact cursors. Reports may describe only the current run's rejections while coverage includes previously saved records. Local modifications may differ from supplied code. Existing data and outputs should be ignored by Git (`datasets/data_feasibility/raw/`, `datasets/data_feasibility/outputs/`); ignore status has not been checked. Do not publish source data or credentials.

Historical invocation pattern (not authorization for new persistent collection):

```powershell
python datasets/data_feasibility/collect_movies.py --persist
python datasets/data_feasibility/collect_tv.py --persist
python datasets/data_feasibility/collect_music.py --persist
python datasets/data_feasibility/collect_podcasts.py --persist
```

## 6. Acquisition implementation history

### Movies

20-item smoke test passed but exposed future releases, French-only other-language sample and early termination before alternative sort streams. Added release cutoff, round-robin streams and a 100-item pilot. The pilot collected 100 unique movies across 13 languages. Final collector introduced retries, incremental JSONL, nonempty external-ID filtering, released-status screening and four sort streams: popularity descending, vote count descending, earliest release and latest release. Descriptions and recorded release dates were required; missing runtime/ratings/genres retained as unknown. Adult/video flags were preliminary screening only.

### TV series

Reused movie API client; bounded release periods (1950–1999, 2000s, 2010s, recent) plus popularity and vote count. Preserved episode and season counts, status/type, country-specific ratings and external identifiers. Series duration is median of reported distinct positive runtime values, not a measured median of episodes; last-episode duration is separate. English-localized description required at discovery and detail stages. This caused a likely avoidable regional shortfall. TVmaze enrichment was deliberately deferred.

### Music

Country-based MusicBrainz artist discovery, shuffled artist pages (seed 42), round-robin country streams, up to 20 accepted recordings per discovery artist, ListenBrainz top-recording retrieval and MusicBrainz recording enrichment. Artist-associated country is explicitly not lyrical language. Recording MBID deduplicated; video recordings and missing durations rejected. Work relationships, reported languages, genres, tags and ISRCs preserved; explicit status unknown. Initial full run stopped after 782 records on a non-JSON ListenBrainz response after retries. Added diagnostics, bounded retries and per-artist/per-recording recoverable failure handling; auth/configuration errors remain fatal. Resumed successfully without discarding saved records. Optional work-language lookups were proposed; execution flags are not independently verified.

### Podcasts

Trending, recent-feed and native-language keyword queries, category diversity, language normalization, round-robin response buffers, incremental persistence and deduplication by provider ID, known GUID and normalized feed URLs. Missing descriptions, explicitly dead feeds and zero indexed episodes rejected; unknown counts retained. Detailed lookup was omitted for speed. The final dataset exposed the resulting metadata deficiency: lightweight recent/trending records dominate, unlike initial keyword-search records. Some discovery tasks terminate early, so other languages are concentrated in six languages. No episode enrichment performed yet.

## 7. Consolidated acquisition results

Reported execution snapshot, 2026-12-04 to 2026-12-05.

| Category | Target | Collected | Completion | Reported execution time |
|---|---:|---:|---:|---:|
| Movies | 4,000 | 4,000 | 100% | 30.78 min |
| TV series | 4,000 | 3,837 | 95.93% | 30.96 min |
| Music | 4,000 | 4,000 | 100% | 131.40 min (26.20 + 105.20) |
| Podcasts | 4,000 | 4,000 | 100% | 3.63 min |
| **Total** | **16,000** | **15,837** | **98.98%** | **196.77 min (~3 h 17 min)** |

Timing excludes initial inspections/pilots, manual work and waiting between runs. Provider IDs are reported unique within each category; underlying content uniqueness is not established.

| Group | Target/category | Movies | TV | Music* | Podcasts | Total |
|---|---:|---:|---:|---:|---:|---:|
| English | 2,000 | 2,000 | 2,000 | 2,000 | 2,000 | 8,000 |
| Hebrew | 600 | 600 | 437 | 600 | 600 | 2,237 |
| Arabic | 600 | 600 | 600 | 600 | 600 | 2,400 |
| Other | 800 | 800 | 800 | 800 | 800 | 3,200 |

*Music columns represent geographic discovery groups; movies/TV use reported original language; podcasts use normalized reported show language. These totals are not verified spoken/lyrical language totals.

### 7.1 Metadata presence

Percentages calculated/reported over each category's collected records. These are marginal field-presence rates, not factual validation or joint recommendation eligibility. A dash means not measured or not directly comparable.

| Field | Movies (4,000) | TV (3,837) | Music (4,000) | Podcasts (4,000) |
|---|---:|---:|---:|---:|
| Title | 100% | 100% | 100% | 100% |
| Reported original/show language | 100% | 100% | — | 100% |
| Spoken/work-level language evidence | 82.93% | 96.79% | 47.33% | — |
| Release/start date | 100% | 100% | 98.00% | 0% |
| Duration | 92.65% | 60.18% | 100% | 0% |
| Genres/categories | 86.83% | 94.47% | 37.57% | 99.83% |
| Description | 100% | 100% | — | 100% |
| Keywords/community tags | 56.38% | 71.25% | 39.85% | — |
| Rating/certification or explicit flag evidence | 44.62% | 67.16% | 0% explicit | 4.58% explicit |
| Episode count | — | 100% | — | 4.58% |
| External ID evidence | 77.10% | 92.70% | 50.62% ISRC | 84.60% iTunes |

Classification signals and durations have different semantics by category. Description and release-date acceptance requirements inflate coverage by design.

### 7.2 Movie findings

- 15 original languages; 800 other-language movies across 12 languages (51–79 per language).
- Popularity bins (<0.1 / 0.1–<1 / 1–<5 / 5–<10 / 10–<25 / 25+): 760 / 1,754 / 427 / 242 / 667 / 150. Below 1: 62.85%.
- 654 records from the 1890s (16.35%); unrestricted ascending release date contributed 1,144 records. Inspect early cinema/shorts; do not categorically exclude old movies solely by age.
- Discovery contributions: ascending release 1,144; descending release 1,077; vote count 1,039; popularity 740.
- 220 reported rejections: 214 missing description, 4 missing release date, 2 language mismatch. Acceptance among those evaluated with recorded outcomes 94.79%, excluding skipped duplicates.
- Missing duration 294, spoken language 683, genre 527, keywords 1,745, certifications 2,215, external IDs 916.
- Leading genres: Drama 1,397, Comedy 892, Documentary 685, Action 522, Thriller 459 (nonexclusive).

### 7.3 TV findings

- Hebrew 437/600; 685 missing-description rejections and one unreleased status in Hebrew group. Native-language description fallback (`he-IL`) is a hypothesis for recovery, not a tested result. Discovery-stage rejection may have prevented usable detail retrieval.
- 1,528 missing series runtimes; 1,330 have IMDb/TVDB IDs, 1,154 have last-episode runtime. These groups overlap; they cannot be added. If every identifier candidate is successfully enriched, theoretical coverage is 3,639/3,837 (94.84%), not a predicted yield.
- 2,485 ended, 1,032 returning, 320 canceled. Five `Video` type records need category suitability review.
- Missing spoken languages 123, genres 212, keywords 1,103, ratings 1,260, external IDs 280.
- Popularity bins as above: 63 / 176 / 778 / 185 / 748 / 1,887; 68.67% at 10 or above. More mainstream-skewed than movies.
- Reported 940 rejections (English 8, Hebrew 686, Arabic 63, other 162 actually sum to **919**; use 919 from the detailed breakdown, correcting the earlier conversational total of 940). Historical distribution was much less concentrated at early dates. Audit actual records rather than assuming all report distributions reconcile.

### 7.4 Music findings

- 227 discovery artists; 4,000 unique MBIDs; all durations from MusicBrainz. Release date 3,920, related work 2,370, tags 1,594, genres 1,503, ISRCs 2,025, rating 1,044, explicit status 0.
- Language status: 1,893 work-level specific evidence, 1,943 unknown, 164 work has no linguistic content. Documented occurrences include English 1,344, Hebrew 264, generic Arabic 1. These are dataset-wide occurrences, not verified recording languages or per-group precision. A work-level instrumental indication is not proof every linked recording is instrumental. Local-use code `qaa` requires review.
- Listener bins 1–9 / 10–99 / 100–999 / 1,000–9,999 / 10,000+: 776 / 821 / 806 / 805 / 792. Strong descriptive popularity diversity, not representative sampling.
- 1,308 recordings from the 2000s; 80 unknown release dates. Alternate recordings of one song and non-music recordings remain possible.
- Initial and resumed runs reported 33 and 100 rejections respectively; counts are run-specific, not necessarily distinct rejected recordings. Arabic resumed run examined 91 artists, 55 with and 36 without returned recordings. The resumed artist statistics exclude previously skipped artists already at their cap.
- Leading tags/genres include rock, pop, electronic, pop rock and classic rock; their overlap means these are not independent semantic evidence channels.

### 7.5 Podcast findings

- 4,000 unique provider IDs and feed URLs; only 183 known unique GUIDs; 1,245 unique author strings. Not proof of distinct underlying shows.
- Discovery: recent 2,582; trending 1,235; keyword 183. Exactly 183 records have episode count, explicit flag, GUID and medium; endpoint-specific sparse response is a strong hypothesis to verify at record level.
- Author present 1,412; categories 3,993; iTunes ID 3,384; website 180. Explicit flags: 178 non-explicit, 5 explicit, 3,817 unknown. Unknown is not clean; explicit does not necessarily mean globally prohibited sexual content.
- All release dates and typical episode durations missing. Episode count unknown for 3,817.
- Other languages: French 145, German 144, Japanese 143, Italian 140, Spanish 139, Korean 89. Nine total normalized languages.
- 167 discovery requests, 21,660 returned candidate occurrences; reports include unconsumed response buffers and repeated candidates. Do not infer acceptance rate by dividing accepted records by returned candidates.
- Leading categories: Education 780, News 760, Society 721, Culture 713, Business 624 (nonexclusive).

## 8. Source rights and known blockers

**Important deviation:** The original charter required source/field-level clearance before automated/bulk acquisition. The project subsequently prioritized acquisition and deferred comprehensive review. Bulk local persistence has occurred while TMDB and Podcast Index retention/analytical-use permissions remain unresolved. The supervisor's provider selection is not third-party permission. This log does not retroactively authorize the collected data or declare legal compliance.

Before further restricted-data acquisition, retention beyond permitted periods, processing/embedding or redistribution, verify applicable terms and resolve blockers. If existing storage is not permitted, delete/refresh or replace affected data as required; preserve lawful code and aggregate evidence where allowed. Do not assume a university/noncommercial context creates an exception. Do not publish raw data in GitHub or expose it to external model services without clearance.

| Source | Working understanding from earlier review | Remaining action |
|---|---|---|
| [TMDB](https://developer.themoviedb.org/docs/faq) | Noncommercial API access with attribution; detailed terms not independently resolved; potential retention/ML restrictions flagged | Obtain authoritative applicable terms/permission for local catalog, duration, AI/ML processing, derived outputs and display |
| [TVmaze](https://www.tvmaze.com/api) | API data CC BY-SA | Verify attribution, share-alike and combined dataset/derivative treatment |
| [MusicBrainz](https://musicbrainz.org/doc/About/Data_License) | Core CC0; supplementary genres/tags/ratings CC BY-NC-SA 3.0 | Track field-level license and attribution; maintain meaningful User-Agent and request limits |
| [ListenBrainz](https://listenbrainz.org/) | Listening data CC0; linked metadata may have separate rights | Verify dataset/API terms and field provenance |
| [AcousticBrainz](https://acousticbrainz.org/) | Historical data reported CC0; collection ended in 2022 | Verify dump/API terms, feature provenance and actual overlap |
| [Podcast Index](https://github.com/Podcastindex-org/legal/blob/main/TermsOfService.md) | Third-party content copy/storage/modification restrictions identified | Resolve show/episode description retention, transformation and analytical use; RSS accessibility does not grant reuse rights |

Policy links are reference pointers, not freshly verified quotations. A field-level source register and exact retention/refresh decisions remain necessary before declaring POC compliance. YouTube compliance is outside this log.

## 9. Next phase — Data preparation (not started)

Preserve permitted acquisition files separately from processed artifacts. Use local deterministic scripts, not a production database. The first task is `audit_datasets.py`, reading the four JSONL files without network requests or mutation. Audit is intended to report permitted aggregate findings; resolve applicable rights before content processing that is not authorized.

| Order | Task | Expected output / decision |
|---|---|---|
| 1 | Audit actual records | Counts, malformed rows, duplicate IDs and possible underlying duplicates, invalid/missing fields, joint coverage, by-language and discovery-method breakdown, candidate attrition |
| 2 | Movie preparation | Inspect short/historical records and suspicious dates, resolve essential fields selectively, targeted replacement if needed |
| 3 | TV preparation | Test native Hebrew description fallback for 163 shortfall; test TVmaze external-ID matches, preserve runtime provenance and conflicts |
| 4 | Music preparation | Assess AcousticBrainz overlap; work-language evidence, genre/tag gaps, song identity/version and explicit-content evidence; exclude unsupported recommendations rather than fabricate labels |
| 5 | Podcast preparation | Verify detailed `podcasts/byfeedid` lookup; then eligible `episodes/byfeedid` requests for runtime and indexed-date evidence; repeat GUID/feed deduplication after enrichment |
| 6 | Consolidated normalization | Versioned processed records, source provenance, missingness and separate eligibility flags; report actual final eligible counts and unmet targets |

For podcast and TV runtimes distinguish provider-reported typical runtime, sampled episode median and individual episode runtime. Store sample size and method. Earliest indexed podcast episode is evidence that the show existed by that date (the show may have begun earlier), not a verified original start date. For music preserve partial release dates and work/recording distinctions. Never replace missing factual fields with LLM guesses.

Audit results should determine enrichment priorities, not the earlier marginal coverage alone. Retain unknown versus absent, conflicting, not applicable and failed retrieval states. Report how many candidates satisfy combinations of active restriction metadata, not just separate percentages. No arbitrary relaxation of mandatory global exclusions.

## 10. Analytical POC direction (planned)

1. **Prepare evidence:** use only lawfully usable descriptions, genres, keywords, community tags and verified acoustic features where available. Preserve original-language evidence and provenance; assess sparse and multilingual inputs.
2. **Define annotation protocol:** select and version emotion/desired-experience dimensions and separate interpretable labels, with scale definitions and uncertainty/abstention rules. No finalized taxonomy, model, prompt, embedding model or thresholds yet.
3. **Pilot and independently review:** sample across categories, languages, popularity and evidence quality; use human assessments independent of generated annotations. Measure agreement/error and category comparability. Do not call LLM output ground truth or user relevance labels.
4. **Experimental matching:** use synthetic desired-experience/profile inputs, apply eligibility first, compare explicit dimensional matching with simple genre/popularity baselines and possibly permitted embedding similarity. Select one eligible result per enabled category or explicit no-result. Weighted multi-signal ranking is a provisional candidate; no fixed weights or formula approved. No production ranker, learning-to-rank training or adaptive questionnaire implementation in this workstream merely because those methods appear in the architecture handoff.
5. **Evaluate:** report coverage, eligibility retention, annotation agreement, ranking relevance where independent judgments exist, multilingual failure cases, niche-content performance and reproducibility. Choose metrics/thresholds after evidence and supervisor review. Actual questionnaire inference, information-gain selection and stopping confidence require separate human study; do not infer them from catalog success.

The 70/30 immediate-decision/exploration product priority is not a ranking weight. Personal response persistence and research participant consent remain outside this POC. No real questionnaire-response tables or invented user-item labels.

## 11. Completion criteria and progress

| Stage | Status |
|---|---|
| Provider investigation and selection | Complete provisionally |
| Initial acquisition | Complete with 163-TV shortfall; music language quotas unverified |
| Read-only dataset audit | Next |
| Targeted preparation/enrichment | Pending |
| Global eligibility and active restriction validation | Pending |
| Annotation protocol and pilot | Pending |
| Experimental matching and baseline evaluation | Pending |
| Source rights clearance and reproducibility review | Outstanding |
| Final POC evidence and go/conditional/no-go assessment | Pending |

A convincing POC requires usable lawful data, meaningful validated annotations, constraint-respecting matching and measurable evidence relative to simpler baselines. Dataset size is an engineering target, not proof of success. No numeric annotation or ranking quality threshold has been approved. If a target cannot be reached, report actual shortfall and evidence rather than filling it with unrelated content.

## 12. Maintenance convention

Maintain this single log after meaningful implementation or decision changes. Append dated entries or revise affected sections with explicit change history. Keep code and execution reports as primary operational evidence. Distinguish supervisor-approved decisions, observations, hypotheses and proposed work. Do not mark unexecuted code or future tasks complete. Git commits, pushes and publication remain under supervisor control.

### Change history

| Date | Version | Change |
|---|---|---|
| 2026-12-02 | Predecessor | POC charter, source register and measurement plan prepared |
| 2026-12-02–05 | Development | Provider investigations, pilots, source selections and four collectors; 16,000 target approved; YouTube delegated; bulk acquisition performed |
| 2026-12-05 | 1.0 | Consolidated decisions, results, risks, rights deviations and next steps before dataset audit |
