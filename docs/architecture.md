# Architecture

Diagrams are kept as code (Mermaid), which GitHub renders directly.

## Backend pipeline

```mermaid
flowchart LR
  SCH[Scheduler 7am and 5pm] --> F[Fetch data]
  OM[Open-Meteo weather] --> F
  KP[NOAA SWPC Kp forecast] --> F
  SM[Sun and moon, local Python] --> S[Score windows]
  F --> S
  S <--> DB[(SQLite config and scores)]
  S --> N[Notifier]
  N --> P[Phone, ntfy app]
```

## Serving side

```mermaid
flowchart LR
  NOAA[NOAA aurora map, night only] --> PS[Public site, GitHub Pages]
  PS --> PA[Public API, read-only and cached]
  DB[(SQLite)] --> PA
  subgraph Behind Cloudflare login
    AP[Admin page] --> AA[Admin API]
  end
  AA --> DB
```

## Module map

| Diagram box | Code location |
|---|---|
| Scheduler | `backend/src/skyalerts/scheduler.py` |
| Fetch data | `backend/src/skyalerts/fetchers/` |
| Sun and moon | `backend/src/skyalerts/astro/` |
| Score windows | `backend/src/skyalerts/scoring/` |
| SQLite | `backend/src/skyalerts/store/` |
| Notifier | `backend/src/skyalerts/notify/` |
| Public and admin API | `backend/src/skyalerts/api/` |
| Window assembler | `backend/src/skyalerts/windows.py` |
