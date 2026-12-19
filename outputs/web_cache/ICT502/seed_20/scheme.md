# ICT502 — Seed 20 marking scheme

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

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

```sql
CREATE TABLE TOURNAMENT (
  TourID NUMBER(10) PRIMARY KEY,
  TourName VARCHAR2(20) NOT NULL,
  TourStartDate DATE,
  TourEndDate DATE,
  TourPrizePool NUMBER(10),
  CONSTRAINT chk_tour_dates CHECK (TourEndDate >= TourStartDate),
  CONSTRAINT chk_tour_prize CHECK (TourPrizePool >= 10000)
);
```

*5 marks*

### Part b)

### i) Matches won by a right-handed player

```sql
SELECT m.MatchID, t.TourName,
       p1.PlyName AS "Name Player 1",
       p2.PlyName AS "Name Player 2",
       w.PlyName AS "Winner"
FROM MATCH m
JOIN TOURNAMENT t ON m.TourID = t.TourID
JOIN PLAYERS p1 ON m.Player1 = p1.PlyID
JOIN PLAYERS p2 ON m.Player2 = p2.PlyID
JOIN PLAYERS w ON m.WinnerPlayer = w.PlyID
WHERE w.PlyHand = 'Right-handed';
```

```text
RA:
π MatchID, TourName, PlyName1, PlyName2, WinnerName (
  σ WinnerHand = 'Right-handed' (
    MATCH ⋈ TourID=TourID TOURNAMENT
          ⋈ Player1=PlyID (ρ PlyID→P1ID, PlyName→PlyName1, PlyHand→P1Hand PLAYERS)
          ⋈ Player2=PlyID (ρ PlyID→P2ID, PlyName→PlyName2, PlyHand→P2Hand PLAYERS)
          ⋈ WinnerPlayer=PlyID (ρ PlyID→WID, PlyName→WinnerName, PlyHand→WinnerHand PLAYERS)
  )
)
```

### ii) Number of players under 20 whose coach has no expertise

```sql
SELECT COUNT(*) AS "Number of Players"
FROM PLAYERS p
JOIN COACH c ON p.CoachID = c.CoachID
WHERE MONTHS_BETWEEN(SYSDATE, p.PlyDOB) / 12 < 20
  AND c.CoachExpertise IS NULL;
```

```text
RA:
ℱ COUNT(PlyID) (
  σ (Age < 20) ∧ (CoachExpertise = NULL) (
    PLAYERS ⋈ CoachID=CoachID COACH
  )
)
```

*15 marks*

**Marking points**

- 5 marks: part a — CREATE TABLE TOURNAMENT ( TourID NUMBER(10) PRIMARY KEY, TourName VARCHAR2(20) NOT NULL, TourStartDate DATE, TourEndDate DATE, TourPrizePool NUMBER(10), CONSTRAINT chk_tour_dates CHECK (TourEndDate >= TourStartDate), CON
- 15 marks: part b — i) SQL: SELECT m.MatchID, t.TourName, p1.PlyName AS "Name Player 1", p2.PlyName AS "Name Player 2", w.PlyName AS "Winner" FROM MATCH m JOIN TOURNAMENT t ON m.TourID = t.TourID JOIN PLAYERS p1 ON m.Player1 = p1.PlyID JOIN

## QUESTION 3

Source: `ICT502-2018-DEC` · 20 marks · `model_unofficial`

### Part a)

| Outcome | Meaning | Effect |
|---|---|---|
| COMMIT | The transaction completes successfully. | Changes are made permanent (durable) and locks are released. |
| ROLLBACK / ABORT | The transaction fails or is cancelled. | All changes are undone, the database returns to its pre-transaction state, and locks are released. |

*4 marks*

### Part b)

| Problem | Description |
|---|---|
| Lost update | Two transactions read the same data and one overwrites the other's update. |
| Uncommitted dependency (dirty read) | A transaction reads data written by another transaction that has not yet committed and may roll back. |
| Inconsistent analysis (unrepeatable read) | A transaction reads the same data twice and gets different values because another transaction changed it in between. |

*3 marks*

### Part c)

### i) Transaction table for Schedule 1.0

| Time | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---:|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | R(X) |  | R(Y) | W(X) |  |  |  |  |  | R(A) |  |  |
| T2 |  | R(X) |  |  | R(Y) |  |  |  |  |  | W(Z) |  |
| T3 |  |  |  |  |  | R(Y) |  | R(A) |  |  |  | W(X) |
| T4 |  |  |  |  |  |  | W(A) |  | R(Z) |  |  |  |

### ii) Precedence graph and serializability

| Item | Conflicting operations in schedule order | Edge |
|---|---|---|
| X | R2(X) before W1(X) | T2 → T1 |
| X | R2(X) before W3(X) | T2 → T3 |
| X | W1(X) before W3(X) | T1 → T3 |
| Y | R1(Y), R2(Y), R3(Y) are read-read only | No edge |
| A | W4(A) before R3(A) | T4 → T3 |
| A | W4(A) before R1(A) | T4 → T1 |
| Z | R4(Z) before W2(Z) | T4 → T2 |

```mermaid
%% caption: Precedence graph for Schedule 1.0 — acyclic
flowchart LR
  T4([T4]) --> T1([T1])
  T4 --> T2([T2])
  T4 --> T3([T3])
  T2 --> T1
  T2 --> T3
  T1 --> T3
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  class T1,T2,T3,T4 txn
```

The graph is acyclic (T4 is a source, T3 is a sink; T4, T2, T1, T3 is a topological order). Schedule 1.0 is conflict-serializable and equivalent to the serial schedule T4, T2, T1, T3.

*9 marks*

### Part d)

| Recovery tool / facility | How recovery uses it |
|---|---|
| Backup (database backup, e.g. RMAN/export dump) | Restores a previous consistent copy of the database or affected data files, replacing the corrupted block/file. |
| Transaction log / redo and undo (archive log) | After restoring the backup, redo is applied (roll forward) to redo committed transactions and undo information rolls back uncommitted transactions. |

Alternatively, DBCC/DBMS recovery utilities or the flashback facility can recover the corrupted block.

*4 marks*

**Marking points**

- 1 mark: part (a) — correct explanation of COMMIT outcome (changes made permanent/durable).
- 1 mark: part (a) — correct explanation of ROLLBACK/ABORT outcome (changes undone, database restored).
- 2 marks: part (a) — clarity/completeness of the two explanations (1 mark each).
- 1 mark: part (b) — lost update identified.
- 1 mark: part (b) — uncommitted dependency/dirty read identified.
- 1 mark: part (b) — inconsistent analysis/unrepeatable read identified.
- 2 marks: part (c)(i) — correct transaction table with T1–T4 rows and operations placed in correct time order.
- 2 marks: part (c)(ii) — correct identification of conflicting operations.
- 2 marks: part (c)(ii) — correct precedence graph edges (T2→T1, T2→T3, T1→T3, T4→T3, T4→T1, T4→T2).
- 2 marks: part (c)(ii) — correct drawing of the precedence graph.
- 1 mark: part (c)(ii) — correct conclusion on serializability (no cycle → serializable) with equivalent serial order.
- 1 mark: part (d) — one correct tool/facility named (backup or log).
- 1 mark: part (d) — second correct tool/facility named.
- 2 marks: part (d) — correct explanation of how recovery is done using the tools (restore backup + apply redo/undo logs).

## QUESTION 4

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

A centralized database has one central database (and DBMS) stored at a single node/site. All other nodes (terminals/clients) have no database of their own and send requests over the communication network to the central node, which processes them and returns results. Key features: single database copy, single controlling DBMS, all data/processing at the central node, and remote nodes only request/display data.

```mermaid
%% caption: Centralized database architecture
flowchart LR
  T1[Terminal 1] --> N((Communication network))
  T2[Terminal 2] --> N
  T3[Terminal 3] --> N
  N --> C[Central node]
  C --> D[(Single database)]
  C --> M[DBMS]
  classDef client fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef server fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef store fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class T1,T2,T3 client
  class N,C,M server
  class D store
```

*3 marks*

### Part b)

| Aspect | Homogeneous DDBMS | Heterogeneous DDBMS |
|---|---|---|
| DBMS at each site | Same DBMS product/version (same vendor). | Different DBMS products from different vendors. |
| Data model / language | Same data model, schema and query language. | May differ in data model, schema and query language. |
| Complexity | Lower. | Higher; needs translation/middleware. |
| Integration / communication | Easy, direct; every node "speaks the same language". | Difficult; requires gateways, wrappers or a multi-database query processor. |
| Performance / overhead | Better. | Extra overhead from translation; less efficient. |

*4 marks*

### Part c)

| Transparency | What the user does not need to know |
|---|---|
| Fragmentation transparency | The user is unaware that a relation has been horizontally or vertically fragmented. |
| Replication transparency | The user is unaware that copies of data are stored at several sites. |
| Location (distribution) transparency | The user does not need to know at which site the data is stored. |
| Network transparency | The user is unaware of the communication network details. |
| DBMS (heterogeneity) transparency | The user is unaware of the different DBMSs used at the sites. |
| Performance/transaction transparency | The user is unaware of how queries/transactions are executed and kept consistent across sites. |

Any three of these are acceptable.

*3 marks*

### Part d)

### i) Horizontal fragmentation of PRODUCT

| Fragment | Predicate |
|---|---|
| PRODUCT_H | σ(PROD_TYPE = 'Healthcare')(PRODUCT) |
| PRODUCT_F | σ(PROD_TYPE = 'Food')(PRODUCT) |
| PRODUCT_E | σ(PROD_TYPE = 'Electronic')(PRODUCT) |

Each fragment holds all columns but only rows of one product type. The fragments are complete and disjoint, so reconstruction is by union.

### ii) Relational algebra and reconstruction

```text
PRODUCT_H = σ PROD_TYPE = 'Healthcare' (PRODUCT)
PRODUCT_F = σ PROD_TYPE = 'Food' (PRODUCT)
PRODUCT_E = σ PROD_TYPE = 'Electronic' (PRODUCT)
Reconstruction: PRODUCT = PRODUCT_H ∪ PRODUCT_F ∪ PRODUCT_E
```

### iii) Derived fragmentation of BOOK_PROD

BOOK_PROD cannot be fragmented on PROD_TYPE directly because it has no PROD_TYPE column. Each BOOK_PROD fragment contains the tuples whose PROD_ID belongs to the corresponding PRODUCT fragment:

```text
BOOK_PROD_H = BOOK_PROD ⋉ PRODUCT_H
BOOK_PROD_F = BOOK_PROD ⋉ PRODUCT_F
BOOK_PROD_E = BOOK_PROD ⋉ PRODUCT_E
```

Equivalently, `BOOK_PROD ⋉ (σ PROD_TYPE='Healthcare'(PRODUCT))`, etc.

### iv) Order-price query for each product type

For each product type, join the BOOK_PROD fragment with its PRODUCT fragment, group by product, compute `SUM(QUANTITY × PRICE)` as TOTAL, and keep groups with TOTAL < 5000:

```text
Healthcare:
σ TOTAL < 5000 (
  γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE) → TOTAL
    (BOOK_PROD_H ⋈ PRODUCT_H)
)

Food:
σ TOTAL < 5000 (
  γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE) → TOTAL
    (BOOK_PROD_F ⋈ PRODUCT_F)
)

Electronic:
σ TOTAL < 5000 (
  γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE) → TOTAL
    (BOOK_PROD_E ⋈ PRODUCT_E)
)
```

If the sum is required per booking rather than per product, group by B_ID instead of PROD_ID; the expression structure is unchanged.

*10 marks*

**Marking points**

- a) 1 mark: single central node drawn containing the database (and DBMS).
- a) 1 mark: multiple client/terminal nodes connected to the central node via a communication network.
- a) 1 mark: correct labelling showing all data/processing at the central site (no local data at clients).
- b) 1 mark: correct definition of homogeneous DDBMS (same DBMS/data model at all sites).
- b) 1 mark: correct definition of heterogeneous DDBMS (different DBMS/data models at sites).
- b) 1 mark: at least two valid points of difference (e.g. complexity, need for translation/middleware).
- b) 1 mark: clear, correct comparison (table or paired statements) covering integration/performance.
- c) 1 mark: fragmentation transparency correctly named/explained.
- c) 1 mark: replication transparency correctly named/explained.
- c) 1 mark: location (or network/DBMS/transaction) transparency correctly named/explained.
- d i) 1 mark: identifies horizontal fragmentation.
- d i) 1 mark: justifies by the PROD_TYPE predicate (rows split by product type).
- d ii) 1 mark: correct selection operator σ used.
- d ii) 1 mark: correct predicate PROD_TYPE = 'Healthcare'/'Food'/'Electronic' for each fragment.
- d ii) 1 mark: all three fragments shown (and/or union reconstruction) correctly.
- d iii) 1 mark: identifies derived horizontal fragmentation.
- d iii) 1 mark: correct semi-join with the PRODUCT fragments (BOOK_PROD ⋉ PRODUCT_x).
- d iv) 1 mark: correct join of BOOK_PROD fragment with matching PRODUCT fragment for each type.
- d iv) 1 mark: correct aggregation SUM(QUANTITY*PRICE) grouped per product.
- d iv) 1 mark: correct selection σ TOTAL < 5000 applied to the aggregated result for each type.

## QUESTION 5

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| STAFF | StaffID PK, StaffName, StaffEmail, StaffPhone, Department, Position |
| COURSE | CourseID PK, CourseTitle, CourseType {Technical, Non-Technical}, DurationHours, CourseFee |
| TRAINING_APPLICATION | ApplicationID PK, ApplicationDate, ApprovalStatus {Approved, Rejected, Pending}, ApprovalDate, Remarks, StaffID FK, CourseID FK, ManagerID FK |
| EXTERNAL_COMPANY | CompanyID PK, CompanyName, CompanyAddress, ContactPerson, ContactPhone |
| TECHNICAL_COURSE | CourseID PK/FK → COURSE (subtype) |
| NON_TECHNICAL_COURSE | CourseID PK/FK → COURSE (subtype) |

### Relationships, cardinality and modality

| Relationship | Cardinality / modality | Rule |
|---|---|---|
| APPLIES (STAFF — TRAINING_APPLICATION) | 1 : N; staff partial, application total | One staff can make many applications; each application is made by exactly one staff. |
| FOR (TRAINING_APPLICATION — COURSE) | M : N resolved through the application entity; course partial, application total | One course can appear in many applications; each application is for exactly one course. |
| APPROVES (STAFF as Manager — TRAINING_APPLICATION) | 1 : N; manager partial, application total | One manager can approve/reject many applications; each application is approved/rejected by exactly one manager. |
| MANAGES (STAFF as Manager — STAFF as Subordinate) | Unary 1 : N; manager partial, subordinate total | One manager supervises many staff; each staff has exactly one manager; the top manager has no manager. |
| COOPERATES_WITH (COURSE — EXTERNAL_COMPANY) | 1 : N for technical courses only; company partial, course partial overall | One external company can cooperate on many technical courses; each technical course links to exactly one company. Non-technical courses have no company. |

COURSE is a supertype with disjoint, total subtypes TECHNICAL_COURSE and NON_TECHNICAL_COURSE. TECHNICAL_COURSE inherits CourseID and has COOPERATES_WITH to EXTERNAL_COMPANY; NON_TECHNICAL_COURSE has no extra relationship.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Training application ERD
erDiagram
  STAFF ||--o{ TRAINING_APPLICATION : "1 applies 0..N"
  STAFF ||--o{ TRAINING_APPLICATION : "1 manager approves 0..N"
  TRAINING_APPLICATION }o--|| COURSE : "N for 1"
  STAFF ||--o{ STAFF : "1 manages 0..N"
  COURSE ||--o| TECHNICAL_COURSE : "ISA disjoint total"
  COURSE ||--o| NON_TECHNICAL_COURSE : "ISA disjoint total"
  TECHNICAL_COURSE ||--o{ EXTERNAL_COMPANY : "N cooperates with 1"
```

*12 marks*

### Part b)

| Report field | Aggregation |
|---|---|
| CourseID, CourseTitle | Grouping key |
| TotalApplications | COUNT(ApplicationID) |
| Approved | SUM(CASE WHEN ApprovalStatus='Approved' THEN 1 ELSE 0 END) |
| Rejected | SUM(CASE WHEN ApprovalStatus='Rejected' THEN 1 ELSE 0 END) |
| Pending | SUM(CASE WHEN ApprovalStatus='Pending' THEN 1 ELSE 0 END) |
| TotalHours | SUM(DurationHours) |

This is an aggregated (GROUP BY) Training Application Summary report that helps the manager monitor training progress against the 40-hour annual requirement.

*2 marks*

### Part c)

| Aspect | APPLIES relationship |
|---|---|
| Entities | STAFF and TRAINING_APPLICATION |
| Cardinality | 1:N (one-to-many). One STAFF member can submit many TRAINING_APPLICATION records, but each application is submitted by exactly one STAFF member. |
| STAFF participation | Partial: a staff member may exist without having submitted any training application (e.g. a newly hired staff member). |
| TRAINING_APPLICATION participation | Total: every training application must be linked to exactly one staff member; an application cannot exist without an applicant. |
| ERD notation | STAFF connects to APPLIES with cardinality 1 and a single line (partial); TRAINING_APPLICATION connects with cardinality N and a double line (total). |

*6 marks*

**Marking points**

- 1 mark: Correct identification of STAFF entity with suitable attributes and primary key.
- 1 mark: Correct identification of COURSE entity with suitable attributes and primary key.
- 1 mark: Correct identification of TRAINING_APPLICATION entity (associative entity resolving M:N between staff and course) with suitable attributes and primary key.
- 1 mark: Correct identification of EXTERNAL_COMPANY entity with suitable attributes and primary key.
- 1 mark: Correct supertype/subtype representation of COURSE into TECHNICAL_COURSE and NON_TECHNICAL_COURSE (disjoint, total).
- 1 mark: APPLIES relationship between STAFF and TRAINING_APPLICATION with correct 1:N cardinality.
- 1 mark: Correct participation/modality shown for APPLIES (staff partial, application total).
- 1 mark: APPROVES relationship between STAFF (manager) and TRAINING_APPLICATION with correct 1:N cardinality and participation.
- 1 mark: Unary MANAGES relationship on STAFF (manager–subordinate) with correct 1:N cardinality and participation.
- 1 mark: COOPERATES_WITH relationship between TECHNICAL_COURSE and EXTERNAL_COMPANY with correct cardinality and participation.
- 1 mark: All relationships labelled and cardinalities/modalities clearly indicated on the diagram.
- 1 mark: Overall diagram clarity, correct use of ERD notation (entities, attributes, keys, relationships, cardinality, modality).
- 1 mark (b): Identification of a valid aggregated report (e.g., counts of approved/rejected/pending applications per course or per staff).
- 1 mark (b): Clear description of the aggregated columns/measures (COUNT, SUM of hours, GROUP BY).
- 1 mark (c): Correct choice of one binary relationship from the ERD.
- 1 mark (c): Correct statement of cardinality (e.g., 1:N) for the chosen relationship.
- 1 mark (c): Correct explanation of cardinality meaning in business terms.
- 1 mark (c): Correct statement of participation/modality on one side (partial or total).
- 1 mark (c): Correct statement of participation/modality on the other side.
- 1 mark (c): Consistent use of ERD notation (single/double line) matching the stated participation.
