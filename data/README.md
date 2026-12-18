# Input data

Download [2021 Olympics in Tokyo on Kaggle](https://www.kaggle.com/datasets/arjunprasadsarkhel/2021-olympics-in-tokyo). Extract the five Excel files directly into this directory. Keep the original names, capitalization, header order and `Details` worksheet. The repository includes two aggregate Parquet datasets, while the input files stay local.

| Workbook | Columns in source order | Raw rows |
| --- | --- | ---: |
| Athletes.xlsx | Name, NOC, Discipline | 11,085 |
| Coaches.xlsx | Name, NOC, Discipline, Event | 394 |
| EntriesGender.xlsx | Discipline, Female, Male, Total | 46 |
| Medals.xlsx | Rank, Team/NOC, Gold, Silver, Bronze, Total, Rank by Total | 93 |
| Teams.xlsx | Name, Discipline, NOC, Event | 743 |

Run `python run.py` from the repository root. Each row count excludes the header. The workbook reader may warn about a missing default style. The pipeline reads cell values only.

This project targets the supplied Tokyo 2020 snapshot. If the source changes, compare its headers and counts before updating the checks. The data card credits the Tokyo 2020 website and lists [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The published aggregates reflect normalized field names, row deduplication, grouping and calculated shares. The same data license applies to those adapted statistics.
