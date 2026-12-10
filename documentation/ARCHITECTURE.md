# Architecture

How data flows from the vendors to the published list, the public record and the site.

## System overview

```mermaid
flowchart TB
  subgraph Sources
    TI[Tiingo]
    AV[Alpha Vantage]
    FR[FRED TB3MS]
    GN[Google News]
  end

  subgraph Ingestion
    FD[fetch_data.py]
    FN[fetch_news.py]
  end

  subgraph Local["Local, not committed"]
    CA[(cache/)]
    PR[(prices.csv)]
    PA[(prices_alphavantage.csv)]
  end

  subgraph Engine
    UN[universe.py]
    CM[capture_model.py]
    XC[crosscheck.py]
    FT[frontier.py]
  end

  subgraph Publication
    PB[publish.py]
    BS[build_site.py]
  end

  subgraph Repo["Public repository"]
    TR[(track/)]
    NW[(news/)]
    DC[(docs/)]
  end

  TI --> FD
  AV --> FD
  FR --> FD
  FD --> CA
  CA --> PR
  CA --> PA
  UN --> FD
  UN --> CM
  PR --> CM
  PR --> XC
  PA --> XC
  CM --> PB
  XC --> PB
  FT --> PB
  PB --> TR
  GN --> FN
  FN --> NW
  TR --> BS
  NW --> BS
  CM --> BS
  BS --> DC
  DC --> GP[GitHub Pages]
```

| Component | Role |
|---|---|
| `universe.py` | The 59 tickers, substitutions and exclusions |
| `fetch_data.py` | Downloads, caches and normalizes vendor data to one value per closed month |
| `capture_model.py` | Capture ratios, ranking, backtest and statistics |
| `crosscheck.py` | Confirms Tiingo prices against Alpha Vantage, series by series |
| `frontier.py`, `frontier_viz.py` | Efficient frontier chart and interactive page |
| `publish.py` | Writes the list, manifest and images; appends to `track/picks.csv` |
| `fetch_news.py` | Headlines from an allowlist of newsrooms |
| `build_site.py` | Generates the GitHub Pages site in `docs/` |

## Monthly publication

```mermaid
sequenceDiagram
  participant S as Scheduler
  participant F as fetch_data.py
  participant P as publish.py
  participant X as crosscheck.py
  participant B as build_site.py
  participant G as GitHub

  S->>F: days 1-6, 20:30
  F->>F: refresh FRED, Tiingo, Alpha Vantage
  S->>P: once prices reach month-end
  P->>P: rank and select top 10
  P->>X: compare vendors
  X-->>P: cross-check summary
  P->>P: write list, manifest, images
  S->>B: rebuild site
  S->>G: commit track/, news/, docs/
  G->>G: run tests and append-only check
  G->>G: deploy GitHub Pages
```

> [!IMPORTANT]
> `publish.py` stops if prices do not reach the previous month-end, and refuses to overwrite a published month. CI rejects any change to an existing row of `track/picks.csv`.

## Publication record

```mermaid
erDiagram
  PICKS ||--|| MANIFEST : "one per month"
  PICKS ||--|| LIST_PAGE : "one per month"
  PICKS {
    date as_of
    int rank
    string column
    string symbol
  }
  MANIFEST {
    string commit
    string prices_sha256
    string regime
    json cross_check
    json picks_with_captures
  }
  LIST_PAGE {
    md newsletter_text
    png social_card
    png frontier_chart
  }
```

| File | Content |
|---|---|
| `track/picks.csv` | Every published list, append-only |
| `track/YYYY-MM.json` | Reproducibility manifest (§ [OPERATIONS](OPERATIONS.md)) |
| `track/YYYY-MM.md`, `.png`, `-frontier.png` | Newsletter text, social card, frontier chart |

## Trust boundaries

| Boundary | Control |
|---|---|
| Vendor data quality | Second vendor cross-check; Bloomberg validation (`validate_data.py`) |
| Look-ahead | Signal uses data up to t-1 only; `test_no_lookahead` |
| Record tampering | Append-only check in CI; git history |
| Code regressions | Test suite on every push |
| Vendor licensing | Raw prices stay in `cache/`, never committed |
