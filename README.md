# VibeOut

VibeOut is a questionnaire-driven entertainment discovery web application and academic research project focused on personalized, mood-aware content recommendations.

## Project Overview

VibeOut aims to reduce the effort required to discover entertainment across multiple platforms by combining persistent user preferences with information inferred from an indirect, adaptive questionnaire.

The application targets five recommendation categories:

- **Movies** — individual films
- **TV Shows** — entire series
- **Music** — individual songs
- **Podcasts** — entire podcast shows
- **YouTube** — individual standard videos

Each completed questionnaire produces a new recommendation set, with at most one eligible recommendation per enabled category.

The recommendation methodology distinguishes between the user's current mood and desired entertainment experience while respecting individual preferences and content restrictions.

## Academic Objectives

The project integrates three required pillars:

1. Web interface and user experience.
2. Persistent database and content-data management.
3. Evaluated algorithmic and analytical methods.

The primary research direction focuses on adaptive questionnaires, emotional and experiential inference, interpretable content annotation, and personalized recommendation methods.

The project will evaluate whether emotional and experiential matching provides measurable value over simpler recommendation approaches, such as genre-based and popularity-based matching.

## Current Status

**POC-01 — Data Feasibility and Analytical Validation**

Initial provider investigation, feasibility experiments, and dataset acquisition have been completed across four media categories.

### Dataset Acquisition

| Category | Primary Data Sources | Collected | Target |
|---|---|---:|---:|
| Movies | TMDB | 4,000 | 4,000 |
| TV Shows | TMDB | 3,837 | 4,000 |
| Music | ListenBrainz + MusicBrainz | 4,000 | 4,000 |
| Podcasts | Podcast Index | 4,000 | 4,000 |
| **Total** | | **15,837** | **16,000** |

**Acquisition target achieved: 98.98%.**

The acquisition pipelines support multilingual discovery, metadata normalization, incremental persistence, deduplication, interrupted-run recovery, and metadata coverage reporting.

The datasets prioritize English, Hebrew, and Arabic content while incorporating additional languages. Music discovery groups are geographically derived and require further lyrical-language validation.

TVmaze and AcousticBrainz have been identified as supplementary metadata enrichment sources.

YouTube remains part of the application scope but is handled through a separate development workstream.

### Development Progress

- [x] Development environment and repository initialization
- [x] Content provider investigation and selection
- [x] API connectivity and metadata feasibility experiments
- [x] Provider-specific acquisition pipelines
- [x] Initial dataset acquisition
- [ ] Dataset auditing and quality assessment
- [ ] Metadata enrichment and consolidated normalization
- [ ] Content eligibility validation
- [ ] Emotional and experiential annotation
- [ ] Experimental recommendation prototype
- [ ] Algorithmic evaluation and baseline comparison
- [ ] Production application development

### Next Steps

The next phase focuses on transforming the acquired datasets into usable analytical inputs through data auditing, targeted enrichment, normalization, and content eligibility validation.

Subsequent research will investigate interpretable emotional and experiential annotations, profile-to-content matching, and independent evaluation of recommendation relevance.

For detailed provider decisions, experimental results, implementation history, known limitations, and planned development, see the [Data Feasibility Log](docs/data-feasibility-log.md).

## Repository Structure

```text
VibeOut/
├── docs/
│   └──data-feasibility-log.md
│
├── datasets/
│   └── data_feasibility/
│       ├── collect_movies.py
│       ├── collect_tv.py
│       ├── collect_music.py
│       ├── collect_podcasts.py
│       ├── raw/
│       └── outputs/
│
└── README.md
```

- `docs/` — project decisions, research documentation, and development logs.
- `datasets/data_feasibility/` — provider experiments, acquisition pipelines, and data feasibility research.
- `raw/` — locally acquired candidate datasets.
- `outputs/` — generated acquisition and metadata coverage reports.

Locally acquired provider datasets are not intended for public distribution.

## Technology and Development

### Current Research Environment

- Python
- REST APIs
- JSON and JSONL
- Requests
- Git and GitHub
- Visual Studio Code

### Data Providers

- [TMDB](https://www.themoviedb.org/) — movie and television metadata.
- [TVmaze](https://www.tvmaze.com/) — supplementary television metadata.
- [MusicBrainz](https://musicbrainz.org/) — music recording metadata.
- [ListenBrainz](https://listenbrainz.org/) — music discovery and listening statistics.
- [AcousticBrainz](https://acousticbrainz.org/) — candidate acoustic feature enrichment.
- [Podcast Index](https://podcastindex.org/) — podcast discovery and metadata.
- [YouTube Data API](https://developers.google.com/youtube/v3) — separate YouTube development workstream.

The production application stack, analytical models, and final recommendation architecture have not yet been finalized.

## Research Limitations

VibeOut is currently a research-oriented proof of concept rather than a production-ready application.

The acquired records are preliminary dataset candidates and have not yet passed final content eligibility validation. Metadata completeness, multilingual representation, source licensing, retention permissions, analytical annotation validity, and recommendation effectiveness remain under investigation.

Dataset acquisition demonstrates initial engineering feasibility, but does not establish the effectiveness of the proposed recommendation methodology.

## Project Status

**Active development — Data Preparation and Analytical Research.**

VibeOut is being developed as a university final project, with an emphasis on reproducibility, interpretable analytical methods, and evidence-based evaluation.