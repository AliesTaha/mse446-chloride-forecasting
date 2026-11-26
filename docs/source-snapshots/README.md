# Public response snapshots used for reproducibility

Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.

Source: Environment and Climate Change Canada (ECCC), MSC GeoMet. See the official [Data Services End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/) and [GeoMet API documentation](https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/). These sources were checked November 26, 2026. The licence page identifies version 2.1.1, August 2026, at its heading.

- `physical/` contains four compressed public responses: hydrometric and climate station inventories, plus the selected 2019 daily flow and climate feasibility queries. Exact URLs, retrieval details and response hashes are recorded in `docs/receipts/physical-source-summary.json`.
- `weather/` contains seven compressed daily climate response series used by the separately defined weather pilot. Exact requests, source IDs and response hashes are recorded in `docs/receipts/weather-acquisition.json`. The official [daily-climate collection](https://api.weather.gc.ca/collections/climate-daily?f=json) describes the service's subset of observing stations.

Gzip packaging preserves the pinned response content. The replay commands verify the recorded hashes before analysis. These are dated snapshots, not a claim that today's live API response is identical. Cleaning, complete-window rules and modeling are project processing steps documented separately; the project does not present them as ECCC methods or results.

The bulk Ontario PWQMN modeling files are downloaded separately and are not in this directory. Their attribution and checksum manifest are described in the repository README.
