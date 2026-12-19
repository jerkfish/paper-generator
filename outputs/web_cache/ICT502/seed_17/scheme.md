# ICT502 — Seed 17 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

i) Add the advisor column and foreign key:

```sql
ALTER TABLE Student ADD (AdvisorID NUMBER(8));
ALTER TABLE Student
  ADD CONSTRAINT fk_student_advisor
  FOREIGN KEY (AdvisorID) REFERENCES Lecturer(LectID);
```

ii) Copy the credits of Enterprise Programming into Database Engineering:

```sql
UPDATE Course
SET CourseCredits = (
  SELECT CourseCredits
  FROM Course
  WHERE CourseName = 'Enterprise Programming'
)
WHERE CourseName = 'Database Engineering';
```

iii) Commit behaviour:

| Aspect | DDL — ALTER TABLE in (i) | DML — UPDATE in (ii) |
|---|---|---|
| Nature | Data definition language; changes the schema. | Data manipulation language; changes rows. |
| Commit requirement | Needs a commit; in Oracle DDL performs an implicit commit. | Needs an explicit COMMIT only when the change is to be made permanent. |
| Rollback | The implicit commit makes the change permanent and it cannot be rolled back. | Can be rolled back before an explicit commit. |
| Sequence | The ALTER TABLE is already committed before the UPDATE runs. | No commit is required between (i) and (ii). |

*6 marks*

### Part b)

i) Lecturer with the most distinct courses taught in 2024:

```sql
SELECT L.LectName
FROM Lecturer L
JOIN CourseLecturer CL ON L.LectID = CL.LectID
JOIN Schedule S
  ON S.CourseID = CL.CourseID AND S.LectID = CL.LectID
WHERE S.ScYear = 2024
GROUP BY L.LectID, L.LectName
HAVING COUNT(DISTINCT CL.CourseID) = (
  SELECT MAX(cnt)
  FROM (
    SELECT COUNT(DISTINCT CL2.CourseID) AS cnt
    FROM CourseLecturer CL2
    JOIN Schedule S2
      ON S2.CourseID = CL2.CourseID AND S2.LectID = CL2.LectID
    WHERE S2.ScYear = 2024
    GROUP BY CL2.LectID
  )
);
```

```text
RA:
π LectName (
  Lecturer ⋈ LectID (
    γ LectID; COUNT(DISTINCT CourseID) → cnt (
      π LectID, CourseID (σ ScYear=2024 (Schedule))
    )
    ⋈ cnt = maxcnt (
      γ MAX(cnt) → maxcnt (
        γ LectID; COUNT(DISTINCT CourseID) → cnt (
          π LectID, CourseID (σ ScYear=2024 (Schedule))
        )
      )
    )
  )
)
```

ii) Students taught Database Engineering in 2024 by Hamiz Radzi:

```sql
SELECT DISTINCT S.StuName
FROM Student S
JOIN Registration R ON S.StuID = R.StuID
JOIN Course C ON R.CourseID = C.CourseID
JOIN Schedule Sc ON Sc.CourseID = C.CourseID
JOIN Lecturer L ON Sc.LectID = L.LectID
WHERE C.CourseName = 'Database Engineering'
  AND Sc.ScYear = 2024
  AND L.LectName = 'Hamiz Radzi';
```

```text
RA:
π StuName (
  Student ⋈ StuID (
    π StuID (
      Registration ⋈ CourseID (
        σ CourseName='Database Engineering' (Course)
        ⋈ CourseID (
          σ ScYear=2024 (Schedule)
          ⋈ LectID (σ LectName='Hamiz Radzi' (Lecturer))
        )
      )
    )
  )
)
```

*14 marks*

**Marking points**

- a i) 1 mark: correct ALTER TABLE Student ADD AdvisorID NUMBER(8)
- a i) 1 mark: correct FOREIGN KEY (AdvisorID) REFERENCES Lecturer(LectID)
- a ii) 1 mark: correct UPDATE Course ... WHERE CourseName='Database Engineering'
- a ii) 1 mark: correct subquery selecting CourseCredits for 'Enterprise Programming'
- a iii) 1 mark: identifies ALTER TABLE (DDL) as needing commit
- a iii) 1 mark: justification that DDL causes implicit commit / is auto-committed
- b i) 1 mark: joins Lecturer, CourseLecturer, Schedule
- b i) 1 mark: filters ScYear=2024
- b i) 1 mark: groups by lecturer and counts distinct courses
- b i) 1 mark: uses subquery to find maximum count
- b i) 1 mark: HAVING clause compares count to maximum
- b i) 1 mark: correct projection of LectName
- b ii) 1 mark: joins Student and Registration
- b ii) 1 mark: joins Course and filters CourseName='Database Engineering'
- b ii) 1 mark: joins Schedule and filters ScYear=2024
- b ii) 1 mark: joins Lecturer and filters LectName='Hamiz Radzi'
- b ii) 1 mark: correct join conditions on keys
- b ii) 1 mark: projects StuName
- b ii) 1 mark: uses DISTINCT to avoid duplicates
- b ii) 1 mark: correct RA expression equivalent to SQL

## QUESTION 2

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

| Benefit of a DBMS | Explanation |
|---|---|
| Single controlled shared store | Many users and applications access the same consistent data concurrently. |
| Integrity and security | The DBMS enforces integrity and security so data stays accurate and protected. |
| Reduced redundancy and inconsistency | Unlike file-based systems, data is shared rather than duplicated across files. |
| Backup and recovery | Business data can be restored after failure. |
| Management information | Managers receive timely, reliable information for decision making and reporting. |

*2 marks*

### Part b)

| DBMS function | What it provides |
|---|---|
| Data storage, retrieval and update | Stores data and provides facilities such as SQL to insert, update, delete and retrieve it. |
| Data security and authorisation | Controls who may access which data and what operations they may perform (users, passwords, privileges). |
| Data integrity enforcement | Enforces primary keys, foreign keys and domain/check constraints so data remains valid and consistent. |
| Concurrency control | Allows multiple users to access data simultaneously while preventing conflicting updates. |
| Backup and recovery | Provides facilities to back up data and restore it after failure. |
| Data dictionary / metadata management | Maintains descriptions of the data structures and constraints. |
| Transaction management | Ensures transactions are processed reliably (atomicity, consistency, isolation, durability). |

*4 marks*

### Part c)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| SUBSCRIBER | SubscriberID PK, SubscriberName, Address, Phone |
| PACKAGE | PackageID PK, PackageName, PackagePrice |
| SUBSCRIPTION | SubscriptionID PK, SubscriberID FK, PackageID FK, SubscriptionDate, Status {Active, Non-active} |
| CHANNEL | ChannelID PK, ChannelName, Genre {Entertainment, Sport} |
| PACKAGE_CHANNEL | PackageID PK/FK, ChannelID PK/FK |

### Relationships, cardinality and modality

| Relationship | Cardinality | Modality and rule |
|---|---|---|
| SUBSCRIBER — makes — SUBSCRIPTION | 1 : M | One subscriber makes one or more subscriptions; each subscription is made by exactly one subscriber. Subscription must belong to a subscriber. |
| PACKAGE — is for — SUBSCRIPTION | 1 : M | One package is taken in one or more subscriptions; each subscription is for exactly one package. |
| PACKAGE — contains — CHANNEL | M : N | One package contains one or more channels; one channel may be in one or more packages. Resolved by PACKAGE_CHANNEL. |

SUBSCRIPTION is the associative entity resolving the M:N "subscriber subscribes package" relationship; it records Status and SubscriptionID so old non-active subscriptions are retained while only one subscription per subscriber is Active at a time. Genre is an attribute of CHANNEL with domain {Entertainment, Sport}.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Subscription and package ERD
erDiagram
  SUBSCRIBER ||--o{ SUBSCRIPTION : "1..1 makes 0..N"
  PACKAGE ||--o{ SUBSCRIPTION : "1..1 is for 0..N"
  PACKAGE ||--|{ PACKAGE_CHANNEL : "1..1 contains 1..N"
  CHANNEL ||--o{ PACKAGE_CHANNEL : "0..N included in 1..1"
```

*14 marks*

**Marking points**

- 2 marks (a): correct explanation of the importance/role of a DBMS in a business environment (e.g. shared controlled data, integrity/security, reduced redundancy, decision support) — 1 mark for each valid point up to 2.
- 2 marks (b): first DBMS function correctly described — 2 marks.
- 2 marks (b): second DBMS function correctly described — 2 marks.
- 2 marks (c): correct identification of entities SUBSCRIBER, PACKAGE, SUBSCRIPTION, CHANNEL (and PACKAGE_CHANNEL) — 2 marks.
- 2 marks (c): correct primary keys on all entities — 2 marks.
- 2 marks (c): correct foreign keys in SUBSCRIPTION (SubscriberID, PackageID) and PACKAGE_CHANNEL (PackageID, ChannelID) — 2 marks.
- 2 marks (c): correct cardinality for subscriber–subscription and package–subscription (1:M through SUBSCRIPTION) — 2 marks.
- 2 marks (c): correct cardinality for package–channel (M:N resolved by PACKAGE_CHANNEL) — 2 marks.
- 2 marks (c): correct modality on the relationships (mandatory/optional as specified) — 2 marks.
- 2 marks (c): relationship names shown and Genre modelled correctly as an attribute of CHANNEL with domain {Entertainment, Sport} — 2 marks.

## QUESTION 3

Source: `ICT502-2023-FEB` · 20 marks · `model_unofficial`

### Part a)

| Recovery facility | Purpose |
|---|---|
| Backup / dump | Periodic copies of the database. |
| Log / journal | Transaction log recording before-images and after-images. |
| Checkpoint | Writes checkpoint records and forces log/buffers to disk. |
| Recovery manager / restart | Performs rollback and rollforward using the log (UNDO/REDO processing). |

*4 marks*

### Part b)

### i) Transaction recovery timeline

| Time | Event |
|---|---|
| t1 | T1 START |
| t2 | T2 START |
| t3 | T1 UPDATE Staff row 22: Name Lesley → Hanabi |
| t4 | T1 COMMIT |
| t5 | T3 START |
| t6 | T3 UPDATE Staff row 08: Name Kadita → Lolita |
| t7 | CHECKPOINT |
| t8 | T4 START |
| t9 | T1 DELETE Staff row 19 (Name Layla → NULL) |
| t11 | T3 COMMIT |
| t12 | T4 DELETE Staff row 88 (Name Esmeralda → NULL) |
| t13 | T4 COMMIT |
| t14 | CRASH |

```mermaid
%% caption: Recovery timeline with checkpoint at t7 and crash at t14
flowchart LR
  T1["T1: UPDATE 22, COMMIT t4, DELETE 19"] --> CP[Checkpoint t7]
  T2["T2: START t2 (never commits)"] --> CR[Crash t14]
  T3["T3: UPDATE 08, COMMIT t11"] --> CR
  T4["T4: DELETE 88, COMMIT t13"] --> CR
  CP --> CR
  classDef committed fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  classDef active fill:#FDECEA,stroke:#C53030,color:#742A2A
  classDef event fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  class T1,T3,T4 committed
  class T2 active
  class CP,CR event
```

Committed before the crash: T1 (t4), T3 (t11), T4 (t13). Active/uncommitted at the crash: T2 (started t2, never committed).

### ii) Immediate Update recovery

| Transaction | Status at crash | Recovery action |
|---|---|---|
| T1 | Committed; its DELETE at t9 is part of its committed work | No UNDO; REDO if the committed change is not yet on disk. |
| T2 | Active/uncommitted at crash, no updates | UNDO/rollback (nothing to undo); transaction aborted. |
| T3 | Committed at t11 | REDO update of row 08 (Kadita → Lolita) if not already on disk; no UNDO. |
| T4 | Committed at t13 | REDO delete of row 88 (Esmeralda → NULL); no UNDO. |

General rule: for every transaction with a COMMIT record, REDO using after-images; for every transaction without a COMMIT (T2), UNDO using before-images and roll back.

### iii) After recovery

| Row | Name | Reason |
|---|---|---|
| 22 | Hanabi | T1 committed; update kept. |
| 88 | NULL | T4 committed; delete kept. |

*12 marks*

### Part c)

| Aspect | Read consistency using undo data |
|---|---|
| Update | Aini changes Haslina's address in the database buffer; the old before-image is kept in undo segments. The new value is not committed or visible to other users until Aini commits. |
| Query | Atiqah queries Employees; the DBMS gives her a read-consistent snapshot as of the time her query/statement started. If it encounters a row changed by Aini's uncommitted transaction, it reconstructs the old address from undo data. |
| Result | Atiqah sees Haslina's old consistent address and does not wait for Aini; Aini does not wait for Atiqah. Readers do not block writers and writers do not block readers. |
| After commit | Only then will a new query by Atiqah see the new address. |

*4 marks*

**Marking points**

- 4 marks: part a — Four recovery facilities in a database: (1) Backup / dump facility (periodic copies of the database); (2) Log / journal facility (transaction log recording before-images and after-images); (3) Checkpoint facility (writes
- 12 marks: part b — i) Transaction recovery timeline (from the supplied table): t1 T1 START t2 T2 START t3 T1 UPDATE Staff row 22 Name: Lesley -> Hanabi t4 T1 COMMIT t5 T3 START t6 T3 UPDATE Staff row 08 Name: Kadita -> Lolita t7 CHECKPOINT
- 4 marks: part c — Read consistency is provided by the DBMS using multiversioning / undo data (Oracle-style read consistency).

## QUESTION 4

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

| Schema | Purpose |
|---|---|
| Fragmentation schema | Describes how each global relation is decomposed into fragments (horizontal, vertical or mixed) so the relation can be stored at different sites; defined by fragmentation rules and the reconstruction operator (union for horizontal, join for vertical). |
| Allocation schema | Describes the placement of each fragment on the sites of the distributed network: which fragment is stored at which site, and whether it is replicated (full/partial) or non-replicated (partitioned). |
| Difference | Fragmentation is about how data is split; allocation is about where each piece is stored. |

*4 marks*

### Part b)

Under local mapping transparency the DBA writes a single query against the global CLOTHING relation; the DDBMS resolves which fragment (CL1 at PERAK, CL2 at MELAKA, CL3 at SARAWAK) holds each row and performs the union/distributed execution automatically.

```sql
SELECT *
FROM CLOTHING
WHERE ManuDate >= DATE '2025-01-01'
  AND ManuDate <  DATE '2026-01-01';
```

Equivalently, `WHERE EXTRACT(YEAR FROM ManuDate) = 2025;`. The user does not name CL1/CL2/CL3 or the sites; the query is written as if CLOTHING were one local table.

*6 marks*

### Part c)

### i) Horizontal fragmentation

Primary horizontal fragmentation divides rows by a predicate on the Difficulty column, producing one fragment per difficulty value (High, Medium, Low). Each fragment keeps all columns and contains only heroes of that difficulty.

### ii) Fragments

```text
High   = σ Difficulty='High'(Heroes)
Medium = σ Difficulty='Medium'(Heroes)
Low    = σ Difficulty='Low'(Heroes)
Reconstruction: Heroes = High ∪ Medium ∪ Low
```

### iii) Another suitable horizontal-fragmentation column

**Role** (Assassin, Support, Fighter, Marksman, Mage, Tank), or equivalently Origin (Eastern/Western). Role is preferred because heroes are commonly accessed/managed by role.

### iv) Fragmented data excerpt

| Difficulty | HeroID | Hero | Role | Specialty | Origin |
|---|---|---|---|---|---|
| High | H01 | Gusion | Assassin | Burst Damage | Western |
| High | H05 | Beatrix | Marksman | Burst/Range | Western |
| High | H07 | Ling | Assassin | Mobility | Eastern |
| Medium | H03 | Aldous | Fighter | Late Game | Eastern |
| Medium | H06 | Esmeralda | Mage | Sustain | Eastern |
| Medium | H08 | Franco | Tank | Catch/CC | Western |
| Low | H02 | Estes | Support | Healing | Eastern |
| Low | H04 | Angela | Support | Guard/Heal | Western |

Sub-fragments by Role within each Difficulty fragment: High/Assassin (H01 Gusion, H07 Ling); High/Marksman (H05 Beatrix); Medium/Fighter (H03 Aldous); Medium/Mage (H06 Esmeralda); Medium/Tank (H08 Franco); Low/Support (H02 Estes, H04 Angela).

*10 marks*

**Marking points**

- 1 mark (a): correct definition of fragmentation schema (decomposition into horizontal/vertical/mixed fragments).
- 1 mark (a): correct definition of allocation schema (placement/replication of fragments on sites).
- 1 mark (a): states fragmentation = how data is split, allocation = where fragments are stored.
- 1 mark (a): mentions reconstruction/completeness or replication types.
- 1 mark (b): SELECT * FROM CLOTHING with correct table name.
- 1 mark (b): WHERE clause filters ManuDate for year 2025.
- 1 mark (b): correct date range or EXTRACT(YEAR FROM ManuDate)=2025.
- 1 mark (b): query written against the global relation only (no fragment/site names).
- 1 mark (b): explains local mapping transparency (DDBMS resolves fragments/sites).
- 1 mark (b): complete, runnable SQL syntax.
- 1 mark (c-i): identifies horizontal fragmentation.
- 1 mark (c-i): justifies using Difficulty as the fragmentation predicate.
- 1 mark (c-ii): correct σ predicate for High fragment.
- 1 mark (c-ii): correct σ predicates for Medium and Low fragments.
- 1 mark (c-ii): correct union reconstruction.
- 1 mark (c-iii): suggests a valid column (Role or Origin).
- 1 mark (c-iii): justifies suitability (low cardinality / frequently queried).
- 1 mark (c-iv): correct rows in High fragment.
- 1 mark (c-iv): correct rows in Medium and Low fragments.
- 1 mark (c-iv): shows combined (i)+(iii) sub-fragmentation correctly.

## QUESTION 5

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

| Disadvantage of the file-based approach | Explanation |
|---|---|
| Data redundancy and inconsistency | The same data is stored in many separate files, so it is duplicated and updates in one file are not reflected in others. |
| Program–data dependence and poor sharing | File structure is embedded in application programs, so changing the file format requires changing every program; data cannot easily be shared or queried across files, with no central control and weak integrity/security. |

*4 marks*

### Part b)

| Software category | Role |
|---|---|
| ETL tools | Extract, transform and load data from operational sources into the warehouse. |
| Warehouse DBMS / data-store management software | Holds and manages the integrated, time-variant data, plus a metadata repository. |
| Front-end/end-user access and analysis tools | Query, reporting, OLAP/data-cube and data-mining tools, together with data management, security and backup/recovery utilities. |

*3 marks*

### Part c)

### i) Fact and dimension tables

| Table | Type | Key / measure |
|---|---|---|
| MPJ_Fact | Fact | Measures Profit; foreign keys TimeKey, CityKey, FactoryKey, StaffKey |
| Dim_Time | Dimension | TimeKey, Year |
| Dim_City | Dimension | CityKey, City |
| Dim_Factory | Dimension | FactoryKey, Factory |
| Dim_Staff | Dimension | StaffKey, Staff |

### ii) Star schema

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: MPJ star schema
erDiagram
  Dim_Time ||--o{ MPJ_Fact : "1:N"
  Dim_City ||--o{ MPJ_Fact : "1:N"
  Dim_Factory ||--o{ MPJ_Fact : "1:N"
  Dim_Staff ||--o{ MPJ_Fact : "1:N"
```

Each dimension has a surrogate primary key; the fact table holds the four foreign keys plus the measure Profit.

### iii) Snowflake schema

Normalise the dimension tables into hierarchies:

| Original dimension | Snowflake split |
|---|---|
| Dim_Factory | Dim_Factory(FactoryKey, Factory, FactoryTypeKey) and Dim_FactoryType(FactoryTypeKey, FactoryType) |
| Dim_City | Dim_City(CityKey, City, StateKey) and Dim_State(StateKey, State) |

The fact table and its keys are unchanged; only the dimensions are normalised into related sub-dimension tables.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Snowflake extension of the MPJ dimensions
erDiagram
  MPJ_Fact }o--|| Dim_Factory : "FactoryKey"
  Dim_Factory }o--|| Dim_FactoryType : "FactoryTypeKey"
  MPJ_Fact }o--|| Dim_City : "CityKey"
  Dim_City }o--|| Dim_State : "StateKey"
```

*11 marks*

### Part d)

| Aspect | Explanation |
|---|---|
| Data cube advantage | A data cube is a pre-computed n-dimensional representation that stores aggregated values for every combination of dimension values, so OLAP queries (slice, dice, drill-down, roll-up, pivot) are answered very fast without joining fact and dimension tables each time. |
| Compared with star schema | The star schema is only a relational storage design; the cube materialises aggregates and presents data intuitively in multiple dimensions, giving better query performance and easier multidimensional analysis. |

*2 marks*

**Marking points**

- 1 mark: part (a) — first disadvantage of file-based approach stated (e.g. data redundancy/inconsistency).
- 1 mark: part (a) — first disadvantage explained.
- 1 mark: part (a) — second disadvantage stated (e.g. program-data dependence / limited sharing).
- 1 mark: part (a) — second disadvantage explained.
- 1 mark: part (b) — ETL / data extraction-transformation-loading software requirement.
- 1 mark: part (b) — warehouse DBMS / data-store (and metadata) management software requirement.
- 1 mark: part (b) — front-end query/reporting/OLAP/data-mining (and administration/security) software requirement.
- 1 mark: part (c)(i) — fact table correctly identified (MPJ_Fact with measure Profit).
- 1 mark: part (c)(i) — dimension tables correctly identified (Time/Year, City, Factory, Staff).
- 1 mark: part (c)(i) — measures/attributes correctly assigned to fact vs dimensions.
- 1 mark: part (c)(ii) — fact table drawn centrally with correct keys and Profit measure.
- 1 mark: part (c)(ii) — Time and City dimension tables drawn with keys and attributes.
- 1 mark: part (c)(ii) — Factory and Staff dimension tables drawn with keys and attributes.
- 1 mark: part (c)(ii) — correct primary keys on dimensions.
- 1 mark: part (c)(ii) — correct foreign keys in fact table linking to each dimension.
- 1 mark: part (c)(ii) — correct star topology (each dimension linked directly to fact table).
- 1 mark: part (c)(iii) — at least one dimension normalised into a sub-dimension table (e.g. Factory→FactoryType or City→State).
- 1 mark: part (c)(iii) — snowflake structure correct (sub-dimension linked to dimension, fact table unchanged).
- 1 mark: part (d) — data cube pre-aggregates/stores multidimensional data.
- 1 mark: part (d) — advantage explained (faster OLAP query performance / easier multidimensional analysis vs star schema joins).
