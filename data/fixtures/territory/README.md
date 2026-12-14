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

## World fixture audit

The 13 December file has 100,000 rows, 100,000 distinct Wikidata IDs and
100,000 distinct exact `(name, country)` pairs. Of these, 6,657 pairs contain
non-ASCII text. There are 99,600 distinct names, so country matters. The
sample fixture also contains Polaris Networks in the United States of America.
The sample loads first and keeps its location and contacts.

Counts below are rows with at least one non-ASCII character in the field.
Maxima use the unmodified UTF-8 CSV values. Code point counts and UTF-16
code unit counts (`len(value.encode("utf-16-le")) // 2`) agree throughout this
file. All fields fit. For future files, supplementary characters can use two
[SQL Server nvarchar units](https://learn.microsoft.com/en-us/sql/t-sql/data-types/nchar-and-nvarchar-transact-sql?view=azuresqldb-current).

| Field | Non-ASCII rows | Max code points / UTF-16 units | Storage limit |
| --- | ---: | ---: | --- |
| name | 6,645 | 133 | 200 |
| website | 47 | 197 | 200 |
| industry | 0 | 28 | 100 |
| country | 15 | 32 | 100 |
| size_range | 0 | 10 | 20 |
| country_code | 0 | 3 | 3 |
| region_code | 0 | 30 | 60 |
| region | 7,538 | 47 | 100 |
| city | 7,635 | 84 | 100 |
| latitude | 0 | 9 | Float |
| longitude | 0 | 10 | Float |
| wikidata_id | 0 | 10 | Fixture only |

The loader compares keys exactly. Avoid folding accents or changing database
collations as part of this migration. For example, both Grand Hôtel and Grand
Hotel occur in Sweden. Generated fictional addresses can repeat and are not
company identifiers.
