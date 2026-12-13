# Map data

- `companies.csv` and `contacts.csv`: fictional sample companies and people.
- `world_companies.csv.gz`: about 100,000 real companies from
  [Wikidata](https://www.wikidata.org), under CC0 (no permission needed).
  Downloaded on 13 December 2026 through the QLever endpoint. Kept: items that are
  businesses, still active, with an official website, a country and a place
  (their own coordinates or their headquarters'), ranked by how many Wikipedia
  articles they have. Left out: schools, libraries, universities, museums and other
  places that are not companies, and adult or weapons businesses. The industry is
  worked out from Wikidata's industry, type, description and name; `size_range` is
  `Unknown` when Wikidata has no number of employees. `wikidata_id` links each row
  to its source (for example `Q95` is Google).

The people at the real companies are invented by `recon/territory/world.py` when
the seed runs, with emails under `example.com`.
