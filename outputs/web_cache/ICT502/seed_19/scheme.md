# ICT502 — Seed 19 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT PID, PNAME, PMANUFACTDATE, PEXPIRYDATE
FROM PRODUCTS
WHERE PEXPIRYDATE < PMANUFACTDATE + INTERVAL '1 year';
```

```text
RA:
π PID, PNAME, PMANUFACTDATE, PEXPIRYDATE
  (σ PEXPIRYDATE < PMANUFACTDATE + '1 year' (PRODUCTS))
```

*3 marks*

### Part b)

```sql
SELECT S.SNAME
FROM STAFFS S
WHERE S.SSEX = 'Male'
  AND NOT EXISTS (SELECT * FROM SALES SL WHERE SL.SID = S.SID);
```

```text
RA:
π SNAME (σ SSEX = 'Male' (STAFFS))
−
π SNAME (σ SSEX = 'Male' (STAFFS) ⋈ SALES)
```

*5 marks*

### Part c)

```sql
SELECT C.CNAME, COUNT(SL.SLID) AS ORDER_COUNT
FROM CUSTOMERS C
JOIN SALES SL ON SL.CID = C.CID
WHERE SL.SLDATE >= DATE '2023-01-01'
  AND SL.SLDATE < DATE '2024-01-01'
GROUP BY C.CID, C.CNAME;
```

```text
RA:
CNAME γ COUNT(SLID) (
  σ SLDATE ≥ '2023-01-01' ∧ SLDATE < '2024-01-01'
    (CUSTOMERS ⋈ SALES)
)
```

*5 marks*

### Part d)

```sql
SELECT S.SNAME, SUM(P.PPRICE * SP.SPQUANTITY) AS TOTAL_SALES
FROM STAFFS S
JOIN SALES SL ON SL.SID = S.SID
JOIN SALES_PRODUCTS SP ON SP.SLID = SL.SLID
JOIN PRODUCTS P ON P.PID = SP.PID
GROUP BY S.SID, S.SNAME;
```

```text
RA:
SNAME γ SUM(PPRICE × SPQUANTITY)
  (STAFFS ⋈ SALES ⋈ SALES_PRODUCTS ⋈ PRODUCTS)
```

*7 marks*

**Marking points**

- a) 1 mark: correct predicate comparing PEXPIRYDATE with PMANUFACTDATE + 1 year (or equivalent date arithmetic)
- a) 1 mark: correct FROM PRODUCTS and selection of product attributes
- a) 1 mark: correct relational algebra (σ then π) equivalent to the SQL
- b) 1 mark: filter SSEX = 'Male' on STAFFS
- b) 1 mark: correct join/anti-join between STAFFS and SALES on SID
- b) 1 mark: correctly excludes staffs that have sales (NOT EXISTS / NOT IN / set difference)
- b) 1 mark: projects only SNAME
- b) 1 mark: correct relational algebra set-difference expression
- c) 1 mark: join CUSTOMERS to SALES on CID
- c) 1 mark: correct 2023 date restriction on SLDATE
- c) 1 mark: GROUP BY customer and COUNT of orders
- c) 1 mark: projects CNAME with the count
- c) 1 mark: correct relational algebra with grouping/aggregation
- d) 1 mark: join STAFFS to SALES on SID
- d) 1 mark: join SALES to SALES_PRODUCTS on SLID
- d) 1 mark: join SALES_PRODUCTS to PRODUCTS on PID
- d) 1 mark: computes line value PPRICE × SPQUANTITY
- d) 1 mark: SUM aggregation grouped per staff
- d) 1 mark: projects SNAME with total sales
- d) 1 mark: correct relational algebra with joins and aggregation

## QUESTION 2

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

## QUESTION 3

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

### i) Serial execution T1, T3, T2 from X = 200

| Step | Transaction | Operation | Balance X |
|---:|---|---|---:|
| 1 | T1 | Read X (200); X = X − 50 = 150; Write X; Commit | 150 |
| 2 | T3 | Read X (150); X = X + 100 = 250; Write X; Commit | 250 |
| 3 | T2 | Read X (250); X = X × 2 = 500; Write X; Commit | 500 |

New balance of X = **500**.

```mermaid
%% caption: Serial order T1 then T3 then T2
flowchart LR
  T1["T1: X = 150"] --> T3["T3: X = 250"] --> T2["T2: X = 500"]
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  class T1,T3,T2 txn
```

### ii) Lost update

| Aspect | Detail |
|---|---|
| Problem | Schedule 1.0 gives X = 400 instead of the serial result 500. |
| Cause | Lost update — T2 reads X before T1's update is committed and overwrites T1's update. |
| Solution | Enforce serializability with concurrency control, for example strict two-phase locking (2PL), timestamp ordering or optimistic concurrency control. |

### iii) Rewritten schedule using 2PL

| Time | T1 | T2 | T3 | Balance X |
|---:|---|---|---|---:|
| 1 | Start |  |  | 200 |
| 2 | S-lock(X); Read X (200) | Start |  | 200 |
| 3 |  |  | Start; S-lock(X) waits (T1 holds lock) | 200 |
| 4 | X = X − 50 = 150; upgrade to X-lock(X); Write X |  | waits | 150 |
| 5 | Commit; release locks |  | acquires S-lock(X); Read X (150) | 150 |
| 6 |  | S-lock(X) waits | X = X + 100 = 250; upgrade to X-lock; Write X | 250 |
| 7 |  | waits | Commit; release locks | 250 |
| 8 |  | acquires S-lock(X); Read X (250) |  | 250 |
| 9 |  | X = X × 2 = 500; upgrade to X-lock; Write X |  | 500 |
| 10 |  | Commit; release locks |  | 500 |

Final balance = **500**, matching the serial result; no lost update occurs.

*12 marks*

### Part b)

| Transaction | Situation | Immediate Update | Deferred Update |
|---|---|---|---|
| T1 | Starts before checkpoint, finished before failure | Do nothing | Do nothing |
| T2 | Starts before checkpoint, finished before failure | Do nothing | Do nothing |
| T3 | Ends before checkpoint | Do nothing | Do nothing |
| T4 | Starts after checkpoint, finished before failure | Do nothing | Do nothing |
| T5 | Starts before checkpoint, did not finish | Undo (rollback) T5 using before-images | Do nothing (T5 never committed, so no redo needed) |

Missing cells: (i) starts before checkpoint, finished before failure; (ii) starts after checkpoint, finished before failure; (iii)–(v) do nothing; (vi) undo (rollback) T5; (vii)–(viii) do nothing.

*8 marks*

**Marking points**

- a i) 1 mark: correct serial order T1 then T3 then T2 applied to initial balance 200
- a i) 1 mark: T1 computes 200 - 50 = 150 and commits
- a i) 1 mark: T3 computes 150 + 100 = 250 and commits
- a i) 1 mark: T2 computes 250 * 2 = 500 and commits; final balance 500
- a ii) 1 mark: identifies that Schedule 1.0 balance (400) differs from serial balance (500)
- a ii) 1 mark: names the problem as lost update
- a ii) 1 mark: suggests a valid solution (e.g. two-phase locking / serializable concurrency control)
- a iii) 1 mark: uses locking (or equivalent) consistently in rewritten schedule
- a iii) 1 mark: T1 acquires lock, reads/writes X, commits and releases before T3 proceeds
- a iii) 1 mark: T3 waits for T1, then reads/writes X and commits
- a iii) 1 mark: T2 waits for T3, then reads/writes X and commits
- a iii) 1 mark: final balance in rewritten schedule is 500 and schedule is serializable
- b 1 mark: T1 situation = starts before checkpoint, finished before failure
- b 1 mark: T1 immediate update = Do nothing
- b 1 mark: T1 deferred update = Do nothing
- b 1 mark: T2 situation = starts before checkpoint, finished before failure (immediate update Do nothing)
- b 1 mark: T4 situation = starts after checkpoint, finished before failure
- b 1 mark: T4 immediate update = Do nothing
- b 1 mark: T4 deferred update = Do nothing
- b 1 mark: T5 immediate update = Undo/rollback T5 (deferred update Do nothing)

## QUESTION 4

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

The query decomposition stage of a distributed query processor consists of four successive steps:

| Step | Stage | Purpose |
|---:|---|---|
| (i) | Analysis | Lexical/syntactic and semantic analysis of the query, producing a query tree. |
| (ii) | Normalization | Rewrite the query into a normalized form, e.g. conjunctive normal form and eliminate redundant predicates. |
| (iii) | Simplification | Detect and remove redundant/contradictory predicates and simplify the query tree. |
| (iv) | Restructuring | Rewrite the query tree into an equivalent but more efficient form, e.g. push selections/projections down, convert to relational algebra. |

```mermaid
%% caption: Distributed query decomposition
flowchart LR
  Q[Query] --> A[Analysis]
  A --> N[Normalization]
  N --> S[Simplification]
  S --> R[Restructuring]
  R --> E[Optimized plan]
  classDef input fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef stage fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef output fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class Q input
  class A,N,S,R stage
  class E output
```

*4 marks*

### Part b)

Shared nothing is a parallel DBMS architecture in which each processing node has its own private memory and private disk; nodes do not share memory or disk. Nodes communicate only by exchanging messages over an interconnection network. Each node runs its own DBMS and owns a disjoint portion (fragment) of the database; data is partitioned across nodes. With no contention for shared memory or disk, the architecture scales well (near-linear speedup and scaleup). The trade-off is that query processing requires data redistribution and message passing, and partitioning/placement is critical.

```mermaid
%% caption: Shared-nothing parallel DBMS architecture
flowchart TB
  N1["Node 1<br/>CPU1 · MEM1 · DISK1<br/>fragment 1"] --- NET((Interconnection network))
  N2["Node 2<br/>CPU2 · MEM2 · DISK2<br/>fragment 2"] --- NET
  N3["Node 3<br/>CPU3 · MEM3 · DISK3<br/>fragment 3"] --- NET
  classDef node fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef net fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  class N1,N2,N3 node
  class NET net
```

Each node has a private CPU, private memory and private disk; only messages cross the network.

*4 marks*

### Part c)

| Aspect | DDBMS Global Conceptual Schema | FMDBS |
|---|---|---|
| Definition | Single, integrated logical description of the entire distributed database; the union/integration of all local conceptual schemas, defined once by the DDBMS administrator. | Each component database retains its own local schema and autonomy; no single global schema is imposed on all participants. |
| Integration | GCS is mapped down through fragmentation and allocation schemas to local conceptual schemas and provides location/fragmentation transparency. | A federated schema (or export/import schemas) is constructed by integrating only the portions of local schemas that participants agree to share. |
| Scope and change | Global, centrally defined, covers the whole database. | Partial, negotiated integration of autonomous local schemas; local schemas may differ and evolve independently. |

*4 marks*

### Part d)

### i) Horizontal fragmentation of HOUSES by HOUSEPRICE

| Fragment | Predicate |
|---|---|
| HOUSES1 | σ(HOUSEPRICE ≥ 1000000)(HOUSES) |
| HOUSES2 | σ(HOUSEPRICE ≥ 500000 ∧ HOUSEPRICE < 1000000)(HOUSES) |
| HOUSES3 | σ(HOUSEPRICE < 500000)(HOUSES) |

Reconstruction: HOUSES = HOUSES1 ∪ HOUSES2 ∪ HOUSES3; the fragments are disjoint and complete.

### ii) Number of customers who bought houses priced RM1,000,000 and above

```text
T1     = HOUSES1 ⋈ HOUSES.HOUSEID = SALES.HOUSEID SALES
T2     = π(CUSTID)(T1)
Result = ℱ COUNT(CUSTID)(T2)   [γ COUNT(CUSTID)(T2)]
```

Equivalently: `COUNT(π(CUSTID)(σ(HOUSEPRICE ≥ 1000000)(HOUSES) ⋈ SALES))`.

| HOUSEID | HOUSETYPE | HOUSEAREA | HOUSEPRICE |
|---|---|---:|---:|
| H001 | Studio Apartment | 650 | 1200000 |
| H002 | Studio Apartment | 700 | 1500000 |
| H003 | Penthouse | 1200 | 2000000 |

Joining HOUSES1 with SALES on HOUSEID and projecting CUSTID gives the set of customers who bought houses ≥ RM1,000,000; counting that set gives the required number.

*8 marks*

**Marking points**

- 1 mark (a): Analysis stage identified (lexical/syntactic + semantic analysis).
- 1 mark (a): Normalization stage identified.
- 1 mark (a): Simplification stage identified.
- 1 mark (a): Restructuring stage identified.
- 1 mark (b): Definition — each node has private memory and private disk, no sharing.
- 1 mark (b): Communication only via interconnection network/messages; data partitioned across nodes.
- 1 mark (b): Advantages — scalability, near-linear speedup/scaleup, no contention.
- 1 mark (b): Disadvantages/trade-offs — message overhead, redistribution, partitioning critical (or correct diagram).
- 1 mark (c): DDBMS GCS is a single global integrated schema covering the whole database, centrally defined.
- 1 mark (c): DDBMS GCS provides transparency and maps to local conceptual schemas via fragmentation/allocation.
- 1 mark (c): FMDBS has no single global schema; local schemas and autonomy preserved.
- 1 mark (c): FMDBS uses a federated/export-import schema integrating only shared portions.
- 1 mark (d-i): Correct predicate for ≥ RM1,000,000 fragment.
- 1 mark (d-i): Correct predicate for ≥ RM500,000 and < RM1,000,000 fragment.
- 1 mark (d-i): Correct predicate for < RM500,000 fragment.
- 1 mark (d-i): Correct relational algebra σ notation for all three fragments (disjoint/complete).
- 1 mark (d-ii): Correct selection of HOUSES1 (σ HOUSEPRICE ≥ 1000000).
- 1 mark (d-ii): Correct join with SALES on HOUSEID.
- 1 mark (d-ii): Correct projection of CUSTID and COUNT aggregate.
- 1 mark (d-ii): Correct example data of the fragment shown.

## QUESTION 5

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

| Component | Description |
|---|---|
| DBMS | Software that creates, processes and administers the database: DDL, DML, security, concurrency control, backup and recovery. |
| Database, users and applications | The stored, integrated, shared collection of data together with the people who use it (end users, application programmers, DBA) and the application programs that access it. |

Other acceptable components: data, procedures, hardware, people, DBA.

*4 marks*

### Part b)

| Aspect | Extract (E in ETL) |
|---|---|
| Definition | Reading/collecting relevant data from source systems (operational databases, flat files, legacy systems, external sources) and pulling it into the data warehouse staging area. |
| What happens | Data is identified, selected and copied from the sources; basic checks are made (source identification, format, completeness). |
| Why important | The warehouse must gather data from many heterogeneous sources before it can be cleaned, integrated and loaded. |

*3 marks*

### Part c)

### i) Suitable model

A **star schema** (ROLAP star model) is most suitable. The schema has clear transactional/event tables (SALES and DELIVERY) recording measures (SALESQUANTITY, DELQUANTITY) surrounded by descriptive dimension tables (BRANCH, PRODUCT, STATE, DATE). A star schema places one central fact table linked by foreign keys to denormalized dimension tables, giving simple joins, fast query performance and easy summarization for OLAP. A snowflake is also acceptable if STATE is kept as a separate dimension linked to BRANCH, but the star is simpler and preferred.

### ii) Star schema for Flipper Holdings

| Table | Type | Key | Measures / attributes |
|---|---|---|---|
| FACT_SALES | Fact | SALESID PK | SALESQUANTITY; FKs BRID, PRID, SID, SALESDATE |
| FACT_DELIVERY | Fact | DELID PK | DELQUANTITY; FKs BRID, PRID, SID, DELDATE |
| DIM_BRANCH | Dimension | BRID PK | BRNAME, BRADDRESS, BRPHONE, BREMAIL, SID |
| DIM_PRODUCT | Dimension | PRID PK | PRNAME, PRPRICE, PRMANUFACTUREDDATE, PREXPIRYDATE |
| DIM_STATE | Dimension | SID PK | SNAME, COUNTRY |
| DIM_DATE | Dimension | DATEKEY PK | day, month, year (derived from SALESDATE/DELDATE) |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Flipper Holdings star schema
erDiagram
  DIM_BRANCH ||--o{ FACT_SALES : "1:N"
  DIM_PRODUCT ||--o{ FACT_SALES : "1:N"
  DIM_STATE ||--o{ FACT_SALES : "1:N"
  DIM_DATE ||--o{ FACT_SALES : "1:N"
  DIM_BRANCH ||--o{ FACT_DELIVERY : "1:N"
  DIM_PRODUCT ||--o{ FACT_DELIVERY : "1:N"
  DIM_STATE ||--o{ FACT_DELIVERY : "1:N"
  DIM_DATE ||--o{ FACT_DELIVERY : "1:N"
```

Each dimension row relates to many fact rows (1:M from dimension to fact); each fact row relates to exactly one row in each dimension (M:1).

*9 marks*

### Part d)

| Aspect | Market basket analysis |
|---|---|
| Technique | Association rule mining on millions of customer transaction records (items bought together on each receipt). |
| Example rule | Customers who buy bread and butter also buy milk 70% of the time. |
| Use | Product placement, cross-selling/promotions, store layout and targeted coupons to increase sales. |
| Why data mining | Automatically finds hidden associations in large volumes of data that would not be obvious manually. |

*4 marks*

**Marking points**

- 1 mark: correct identification/explanation of first database environment component (e.g. DBMS).
- 1 mark: role/function of first component explained.
- 1 mark: correct identification/explanation of second component (e.g. data/users/application programs).
- 1 mark: role/function of second component explained.
- 1 mark: E identified as Extract.
- 1 mark: extraction reads/collects data from source systems into staging area.
- 1 mark: purpose/importance of extraction (prepare heterogeneous source data for transform/load).
- 1 mark (c i): star schema (or acceptable snowflake) suggested.
- 1 mark (c i): justification — fact tables SALES/DELIVERY with measures surrounded by dimensions.
- 1 mark (c i): justification — simple joins/fast OLAP query performance.
- 1 mark (c ii): fact table(s) correctly identified with measures and foreign keys.
- 1 mark (c ii): BRANCH dimension with correct attributes/key.
- 1 mark (c ii): PRODUCT dimension with correct attributes/key.
- 1 mark (c ii): STATE dimension with correct attributes/key.
- 1 mark (c ii): DATE dimension included.
- 1 mark (c ii): correct 1:M cardinalities/relationships drawn between dimensions and facts.
- 1 mark (d): data mining application named with industry.
- 1 mark (d): concrete example of the mined pattern/rule.
- 1 mark (d): explanation of how the result is used.
- 1 mark (d): benefit/justification that it is data mining (hidden patterns in large data).
