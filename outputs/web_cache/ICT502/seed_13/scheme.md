# ICT502 — Seed 13 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

| Characteristic | Explanation |
|---|---|
| Subject-oriented | Organised around major subjects (e.g. sales, customers, products) rather than around applications. |
| Integrated | Data from multiple heterogeneous sources is cleaned, transformed and made consistent (names, formats, codes). |
| Non-volatile | Data is loaded and accessed but not updated in place; it is read-only for analysis, preserving history. |
| Time-variant | Data is stored with a time dimension, holding historical snapshots over long periods to support trend analysis. |

*4 marks*

### Part b)

A single corporate Enterprise Data Warehouse (EDW) sits at the centre, fed by the operational source systems, with three dependent departmental data marts hanging off the EDW. Each mart holds only the subset relevant to its department; users query their mart rather than the EDW directly.

```mermaid
%% caption: Enterprise data warehouse with three dependent data marts
flowchart LR
  S[Operational / Source Systems] -->|"extract, transform, load"| E["Enterprise Data Warehouse<br/>central, historical + operational, corporate"]
  E --> F["Finance Data Mart<br/>profits, investment, forecasts"]
  E --> D["Development Data Mart<br/>innovations, R&D costs, project success"]
  E --> P["Production Data Mart<br/>output, downtime, supply chain"]
  F --> FU[Finance users]
  D --> DU[Development analysts]
  P --> PU[Production users]
  classDef source fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef core fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef mart fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class S source
  class E core
  class F,D,P,FU,DU,PU mart
```

*4 marks*

### Part c)

### i) Fact table and dimensions

| Component | Tables / columns |
|---|---|
| Fact table | CP World Sales fact table (Table 2.0), identifier SaleID, measures Sales and Revenue. |
| Dimension attributes | Product, Category, Location, Year. |
| Model | Single fact table in this simplified star schema. |

### ii) Data cube for sales by product and location in 2025

Slice on Year = 2025, giving a 2-D cube Product × Location with Sales as the measure:

| Product | Kuala Lumpur | Penang | Selangor | Johor | Sabah | Sarawak |
|---|---:|---:|---:|---:|---:|---:|
| Laptop | 60 | — | — | 25 | — | — |
| Smartphone | — | 45 | — | — | — | 30 |
| Desk Chair | — | — | — | — | — | — |
| Notebook | — | — | — | — | 40 | — |

Cells with — have no 2025 transaction. Supporting 2025 rows: S004 Smartphone/Selangor 35; S007 Notebook/Sabah 70; S009 Laptop/Johor 25; S010 Laptop/KL 60; S011 Smartphone/Penang 45; S013 Notebook/Sabah 40; S015 Smartphone/Sarawak 30.

### iii) Dice for Sarawak

Restrict the cube to Location = Sarawak, returning all products/categories/years for that location:

| SaleID | Product | Category | Location | Year | Sales | Revenue |
|---|---|---|---|---:|---:|---:|
| S008 | Notebook | Stationery | Sarawak | 2024 | 30 | 4500 |
| S015 | Smartphone | Electronics | Sarawak | 2025 | 30 | 15000 |

Only these two rows in Table 2.0 have Location = Sarawak.

*12 marks*

**Marking points**

- 1 mark (a): subject-oriented, with explanation
- 1 mark (a): integrated, with explanation
- 1 mark (a): non-volatile, with explanation
- 1 mark (a): time-variant, with explanation
- 1 mark (b): single corporate EDW shown at centre
- 1 mark (b): three departmental data marts (Finance, Development, Production) shown
- 1 mark (b): each mart connected to / fed by the EDW (dependent marts)
- 1 mark (b): each mart labelled with its department-specific data (profits/investments/forecasting; innovations/R&D/project success; output/downtime/supply chain)
- 2 marks (c i): correctly identifies the Sales fact table (1 mark) and its measures Sales and Revenue (1 mark)
- 8 marks (c ii): slice on Year = 2025 (2 marks); Product dimension axis (2 marks); Location dimension axis (2 marks); correct Sales measure values placed in cells (2 marks)
- 2 marks (c iii): dice on Location = Sarawak (1 mark) returning the correct Sarawak rows S008 and S015 (1 mark)

## QUESTION 2

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT *
FROM STUDENT
WHERE ST_REGISTERDATE <= ADD_MONTHS(SYSDATE, -24)
  AND ST_REGISTERDATE >= ADD_MONTHS(SYSDATE, -36);
```

```text
RA:
π_{ST_ID, ST_NAME, ST_PHONE, ST_REGISTERDATE, ST_ADDRESS}(
  σ_{ST_REGISTERDATE ≤ SYSDATE−24 months
     ∧ ST_REGISTERDATE ≥ SYSDATE−36 months}(STUDENT)
)
```

*6 marks*

### Part b)

```sql
SELECT S.*
FROM STUDENT S
JOIN REPORT R ON S.ST_ID = R.ST_ID
JOIN SUBJECT J ON R.SUBJ_ID = J.SUBJ_ID
WHERE R.GRADE = 'A'
  AND J.SUBJ_NAME = 'Database Engineering'
  AND R.SEM_ID = '2018-JUN';
```

```text
RA:
π_{STUDENT.*}(
  σ_{GRADE='A' ∧ SUBJ_NAME='Database Engineering' ∧ SEM_ID='2018-JUN'}(
    STUDENT ⨝_{STUDENT.ST_ID=REPORT.ST_ID} REPORT
    ⨝_{REPORT.SUBJ_ID=SUBJECT.SUBJ_ID} SUBJECT
  )
)
```

*8 marks*

### Part c)

```sql
SELECT SEM_ID, COUNT(DISTINCT ST_ID) AS NUM_REGISTERED_STUDENTS
FROM REPORT
GROUP BY SEM_ID
ORDER BY SEM_ID DESC;
```

```text
RA:
ℱ_{SEM_ID, COUNT(DISTINCT ST_ID) → NUM_REGISTERED_STUDENTS}(REPORT)
then sort by SEM_ID descending (τ_{SEM_ID DESC}).
```

*6 marks*

**Marking points**

- 1 mark (a): Correct identification that duration is measured from ST_REGISTERDATE to the current date.
- 1 mark (a): Correct lower bound condition ST_REGISTERDATE <= SYSDATE − 24 months (registered at least 2 years).
- 1 mark (a): Correct upper bound condition ST_REGISTERDATE >= SYSDATE − 36 months (registered at most 3 years).
- 1 mark (a): Both conditions combined with AND in a syntactically correct SQL SELECT.
- 1 mark (a): SELECT * (or all STUDENT attributes) to display all student details.
- 1 mark (a): Correct equivalent relational algebra selection/projection on STUDENT.
- 1 mark (b): STUDENT joined to REPORT on ST_ID.
- 1 mark (b): REPORT joined to SUBJECT on SUBJ_ID.
- 1 mark (b): Condition GRADE = 'A'.
- 1 mark (b): Condition SUBJ_NAME = 'Database Engineering'.
- 1 mark (b): Condition SEM_ID = '2018-JUN'.
- 1 mark (b): Projects all STUDENT details (S.* / all STUDENT attributes).
- 1 mark (b): Syntactically correct, runnable SQL overall.
- 1 mark (b): Correct equivalent relational algebra (joins + selection + projection).
- 1 mark (c): GROUP BY SEM_ID.
- 1 mark (c): COUNT of registered students (COUNT(ST_ID) or COUNT(DISTINCT ST_ID)).
- 1 mark (c): Correct SELECT list including SEM_ID and the count with an alias.
- 1 mark (c): ORDER BY SEM_ID DESC (latest semester first).
- 1 mark (c): Syntactically correct, runnable SQL overall.
- 1 mark (c): Correct equivalent relational algebra using grouping/aggregation ℱ and descending sort on SEM_ID.

## QUESTION 3

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

### i) Recovery timeline (checkpoint at Time 7, crash at Time 12)

| Time | Event |
|---:|---|
| 1 | T1 Start |
| 2 | T1 Insert Staff row 20; T2 Start |
| 3 | T2 Update Staff row 1 deptid 10 → 90 |
| 4 | T1 Commit; T3 Start |
| 5 | T3 Update Staff row 5 salary 2000 → 3500 |
| 6 | T3 Commit |
| 7 | CHECKPOINT (active at checkpoint: T2) |
| 8 | T5 Start |
| 9 | T5 Update Staff row 3 salary 3400 → 2100; T4 Start |
| 10 | T4 Update Staff row 5 city Jasin → Tapah |
| 11 | T4 Commit; T2 Update Staff row 34 deptid 20 → 10 |
| 12 | CRASH |

Recovery from the checkpoint:

| Transaction | Status | Action |
|---|---|---|
| T1, T3 | Committed before/at checkpoint | No action needed. |
| T4 | Committed after checkpoint | REDO its updates. |
| T2, T5 | Active at crash, not committed | UNDO their updates. |

### ii) Immediate update: values after recovery

| Row | Column | Value after crash | Value after recovery | Reason |
|---:|---|---:|---:|---|
| 1 | deptid | 90 | 10 | T2 uncommitted; the 90 written at Time 3 is undone. |
| 34 | deptid | 10 | 20 | T2 uncommitted; the 10 written at Time 11 is undone. |

### iii) Justification

Under immediate update the buffer is flushed at each update, so uncommitted changes are physically in the database at failure time. T2 never committed (still active at the crash), so it is in the UNDO list. The recovery manager uses before-images in the log: row 1 deptid is restored from 90 to 10 and row 34 deptid from 10 to 20.

*10 marks*

### Part b)

### i) Transaction table

| Step | Transaction | Operation |
|---:|---|---|
| 1 | T1 | R(A) |
| 2 | T2 | W(A) |
| 3 | T3 | R(B) |
| 4 | T1 | W(C) |
| 5 | T4 | R(C) |
| 6 | T2 | W(B) |
| 7 | T3 | R(A) |
| 8 | T4 | W(B) |
| 9 | T3 | W(C) |
| 10 | T4 | W(A) |

### ii) Precedence graph

| Item | Conflicts | Edges |
|---|---|---|
| A | R1(A) before W2(A); R1(A) before R3(A); R1(A) before W4(A); W2(A) before R3(A); W2(A) before W4(A); R3(A) before W4(A) | T1→T2, T1→T3, T1→T4, T2→T3, T2→T4, T3→T4 |
| B | R3(B) before W2(B); R3(B) before W4(B); W2(B) before W4(B) | T3→T2, T3→T4, T2→T4 |
| C | W1(C) before R4(C); W1(C) before W3(C) | T1→T4, T1→T3 |

```mermaid
%% caption: Precedence graph with the T2–T3 cycle
flowchart LR
  T1([T1]) --> T2([T2])
  T1 --> T3([T3])
  T1 --> T4([T4])
  T2 --> T3
  T2 --> T4
  T3 --> T2
  T3 --> T4
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  classDef cycle fill:#FDECEA,stroke:#C53030,stroke-width:2px,color:#742A2A
  class T1,T4 txn
  class T2,T3 cycle
```

The graph contains a cycle T2 → T3 → T2 (from W2(A) before R3(A) and R3(B) before W2(B)), so the schedule is **NOT conflict-serializable**.

*10 marks*

**Marking points**

- a i) 1 mark: correct checkpoint position at Time 7 and crash at Time 12 on timeline
- a i) 1 mark: correct transaction states (T1, T3 committed before checkpoint; T4 committed after; T2, T5 active at crash)
- a i) 1 mark: correct REDO set (T4) and UNDO set (T2, T5)
- a i) 1 mark: timeline clearly shows recovery actions (redo/undo) after crash
- a ii) 1 mark: row 1 deptid = 10
- a ii) 1 mark: row 34 deptid = 20
- a ii) 1 mark: both values identified as old/before-image values
- a ii) 1 mark: correct values for both rows stated together
- a iii) 1 mark: explanation that immediate update writes uncommitted data to disk, so UNDO using before-images is required
- a iii) 1 mark: link to T2 being uncommitted at crash and restoration of old values
- b i) 1 mark: correct transaction table with all 10 operations assigned to correct transactions
- b i) 1 mark: table correctly ordered by step/time
- b ii) 1 mark: correct nodes T1, T2, T3, T4
- b ii) 1 mark: edge T1->T2
- b ii) 1 mark: edges T1->T3 and T1->T4
- b ii) 1 mark: edges T2->T3 and T2->T4
- b ii) 1 mark: edges T3->T2 and T3->T4
- b ii) 1 mark: correct graph drawn with all edges
- b ii) 1 mark: identification of cycle T2<->T3
- b ii) 1 mark: conclusion that schedule is not conflict-serializable

## QUESTION 4

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

The four blanks in the Query Processing figure:

| Blank | Stage / item | Role |
|---|---|---|
| (i) | Query | Input to Query Decomposition. |
| (ii) | Query Optimisation | Stage that uses database statistics. |
| (iii) | Query Evaluation / Query Execution Plan | The optimised plan produced using statistics. |
| (iv) | Query Results | Output of Runtime Query Execution. |

```mermaid
%% caption: Query processing pipeline
flowchart LR
  Q[Query] --> D[Query Decomposition]
  D --> O[Query Optimisation<br/>uses statistics]
  O --> P[Query Evaluation /<br/>Execution Plan]
  P --> E[Runtime Query Execution]
  E --> R[Query Results]
  classDef input fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef stage fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef output fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class Q input
  class D,O,P,E stage
  class R output
```

*4 marks*

### Part b)

| Problem of a centralized database | Explanation |
|---|---|
| Single point of failure / poor reliability and availability | All data and processing sit on one site, so a crash or network loss makes the whole system unavailable and can lose data. |
| Bottleneck and poor scalability / high communication cost | All users and transactions contend for one server, so performance degrades as load and geographic spread grow; remote users incur high communication delays and cost. |

*4 marks*

### Part c)

### i) STAFF fragmentation type

**Vertical fragmentation.** STAFF is split by columns (attributes) into a personal fragment and a work fragment, both sharing the key STAFFID so the original relation can be reconstructed by a join.

### ii) Personal and work fragments

```text
Personal = π(STAFFID, STAFFNAME, STAFFADDRESS, STAFFPHONE, STAFFEMAIL)(STAFF)
Work     = π(STAFFID, STAFFSALARY, STAFFROLE, STAFFDEPT)(STAFF)
```

### iii) SALES fragmentation type

**Horizontal fragmentation** (range/derived horizontal fragmentation on SALESDATE). SALES is split by rows into three fragments according to the year ranges 2011–2015, 2016–2020 and 2021–2025.

### iv) SALES fragments

| Fragment | Predicate |
|---|---|
| F1 | σ(SALESDATE ≥ '2011-01-01' ∧ SALESDATE ≤ '2015-12-31')(SALES) |
| F2 | σ(SALESDATE ≥ '2016-01-01' ∧ SALESDATE ≤ '2020-12-31')(SALES) |
| F3 | σ(SALESDATE ≥ '2021-01-01' ∧ SALESDATE ≤ '2025-12-31')(SALES) |

Reconstruction: SALES = F1 ∪ F2 ∪ F3.

*12 marks*

**Marking points**

- 1 mark: (a) blank (i) = Query
- 1 mark: (a) blank (ii) = Query Optimisation
- 1 mark: (a) blank (iii) = Query Evaluation Plan / optimised plan
- 1 mark: (a) blank (iv) = Query Results
- 2 marks: (b) first problem correctly identified and explained (e.g. single point of failure / poor availability)
- 2 marks: (b) second problem correctly identified and explained (e.g. bottleneck / poor scalability / high communication cost)
- 2 marks: (c)(i) names vertical fragmentation and explains splitting STAFF by columns into personal and work fragments with STAFFID as key
- 2 marks: (c)(ii) correct relational algebra: π(STAFFID, STAFFNAME, STAFFADDRESS, STAFFPHONE, STAFFEMAIL)(STAFF) and π(STAFFID, STAFFSALARY, STAFFROLE, STAFFDEPT)(STAFF)
- 2 marks: (c)(iii) names horizontal (range) fragmentation and explains splitting SALES by SALESDATE into the three year ranges
- 2 marks: (c)(iv) correct σ predicate for fragment 2011–2015
- 2 marks: (c)(iv) correct σ predicate for fragment 2016–2020
- 2 marks: (c)(iv) correct σ predicate for fragment 2021–2025

## QUESTION 5

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part )

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| SWIMMER | SwimmerID PK, Name, DateOfBirth, Gender, BuddyID FK → SWIMMER |
| COMPETITION | CompetitionID PK, CompetitionName, StartDate, EndDate |
| EVENT | EventID PK, EventName, Stroke, Distance, Gender, CompetitionID FK |
| ROUND | RoundID PK, RoundType {Heats, Semi-finals, Finals} |
| VENUE | VenueID PK, VenueName, Location, OwnershipType {Government, Private}, GovernmentAgencyName (nullable, government-owned only) |
| RESULT | ResultID PK, Time, Ranking, SwimmerID FK, EventID FK, RoundID FK |

### Relationships, cardinality and modality

| Relationship | Cardinality / modality | Rule |
|---|---|---|
| R1 COMPETITION — contains — EVENT | 1 : M; both mandatory | One competition consists of one or more events; each event belongs to exactly one competition. |
| R2 SWIMMER — participates in — EVENT via RESULT | M : N; result mandatory, swimmer/event optional on participation | A swimmer may participate in many events; an event has many swimmers. RESULT resolves the M:N: each result has exactly one swimmer and one event; a swimmer may have zero or many results; an event has one or more results. |
| R3 ROUND — recorded in — RESULT | 1 : M; result mandatory, round optional | Each result is recorded for exactly one round (heats/semi-final/final); a round has many results. |
| R4 SWIMMER — paired with — SWIMMER | Recursive 1 : 1; optional (0..1) on both ends | Each swimmer is paired with exactly one other swimmer (training buddy); a swimmer may be buddy to at most one swimmer. Implemented as BuddyID FK in SWIMMER. |
| R5 COMPETITION — held at — VENUE | M : 1; competition mandatory, venue optional | A competition is held at exactly one venue; a venue may host zero or many competitions. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Swimming competition ERD
erDiagram
  COMPETITION ||--|{ EVENT : "1 contains 1..M"
  SWIMMER ||--o{ RESULT : "0..M has 1..1"
  EVENT ||--|{ RESULT : "1 has 1..M"
  ROUND ||--o{ RESULT : "0..M records 1..1"
  SWIMMER ||--o| SWIMMER : "0..1 buddy 0..1"
  VENUE ||--o{ COMPETITION : "0..M hosts 1..1"
```

GovernmentAgencyName is a nullable attribute of VENUE, populated only when OwnershipType = 'Government' (conditional/optional attribute). The M:N Swimmer–Event participation is resolved through RESULT.

*20 marks*

**Marking points**

- 2 marks: SWIMMER entity with PK and attributes Name, DateOfBirth, Gender
- 2 marks: COMPETITION and EVENT entities correctly identified with PKs
- 2 marks: 1:M relationship COMPETITION–EVENT with correct cardinality and modality
- 3 marks: RESULT associative entity resolving M:N SWIMMER–EVENT, carrying Time and Ranking, with correct cardinality/modality
- 2 marks: ROUND entity linked to RESULT with correct cardinality/modality
- 2 marks: recursive 1:1 training-buddy relationship on SWIMMER with correct cardinality/modality
- 2 marks: VENUE entity with 1:M relationship to COMPETITION and correct cardinality/modality
- 2 marks: conditional attribute GovernmentAgencyName on VENUE for government-owned venues
- 2 marks: overall ERD clarity — all entities, keys, relationships, cardinality and modality shown consistently
- 1 mark: reasonable assumptions for unspecified data stated
