# ICT502 — Seed 2 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

| Problem | Meaning | Effect |
|---|---|---|
| Data redundancy and inconsistency | The same data is stored in many separate files, so it is duplicated and copies can disagree. | Updates must be repeated everywhere; missed copies become inconsistent. |
| Data isolation / difficulty of sharing | Data is scattered across files in different formats. | New programs are hard to write and combined access is difficult. |
| Program–data dependence | The file structure is embedded in the programs. | Changing the file format requires changing all programs that use it. |
| Integrity, concurrency and security problems | Constraints are hard to enforce, simultaneous access and crash recovery are weak, and access control is coarse. | Poor data integrity and weak protection under concurrent or failure conditions. |

*4 marks*

### Part b)

### i) Fact and dimension tables

| Table | Type | Key / measure |
|---|---|---|
| Sales | Fact | Measure Quantity; foreign keys Year, Staff, Food, Branch |
| Year | Dimension | Year |
| Staff | Dimension | Staff |
| Food | Dimension | Food |
| Branch | Dimension | Branch |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Star schema for food sales by year, staff, food and branch
erDiagram
  YEAR ||--o{ SALES : "1:N"
  STAFF ||--o{ SALES : "1:N"
  FOOD ||--o{ SALES : "1:N"
  BRANCH ||--o{ SALES : "1:N"
```

### ii) Data cube for 2024 quantity per branch and food

| Branch | Rice | Noodle | Bread |
|---|---:|---:|---:|
| Shah Alam | 100, 60 | — | — |
| Kuala Terengganu | — | 120 | — |
| Jasin | — | 40, 60 | 70 |
| Tapah | — | 90 | — |

Each cell is the total 2024 QUANTITY for that branch–food pair. Duplicate rows appear as comma-separated values: Shah Alam Rice has 100 and 60; Jasin Noodle has 40 and 60.

### iii) Data dice for Jasin

| Branch | Food | Quantity |
|---|---|---:|
| Jasin | Noodle | 40 |
| Jasin | Bread | 70 |
| Jasin | Noodle | 60 |

The dice is the cube sliced on Branch = 'Jasin', giving the 2024 sub-cube for that branch (Lily–Noodle 40, Ali–Bread 70, Amin–Noodle 60).

*10 marks*

### Part c)

| Stage | What happens |
|---|---|
| Extract | Pull data from operational source systems (Else Mart sales files/databases and branch systems) and external sources; data may be full or incremental. |
| Transform | Clean and convert: remove duplicates, fix missing or invalid values, standardise and integrate codes/units/names, derive and aggregate measures, apply business-rule validation, reconcile and stage the data. |
| Load | Populate the warehouse fact and dimension tables, refresh data marts, build indexes and summaries, then validate the loaded data. |

```mermaid
%% caption: ETL process for the data warehouse
flowchart LR
  S[Operational sources] --> E[Extract]
  E --> ST[Staging area]
  ST --> T[Transform: clean, integrate, aggregate]
  T --> L[Load]
  L --> DW[(Data warehouse)]
  L --> DM[(Data marts)]
  classDef source fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef process fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef store fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class S source
  class E,ST,T,L process
  class DW,DM store
```

Metadata and quality checks run throughout; scheduling and monitoring of the ETL jobs are optional additions.

*6 marks*

**Marking points**

- 1 mark: any one correct FBS problem (e.g. data redundancy/inconsistency)
- 1 mark: a second distinct correct FBS problem (e.g. data isolation)
- 1 mark: a third distinct correct FBS problem (e.g. program-data dependence)
- 1 mark: a fourth distinct correct FBS problem (e.g. integrity/concurrency/security weakness)
- 1 mark: fact table correctly identified (Sales with Quantity measure)
- 1 mark: dimension tables correctly identified (Year, Staff, Food, Branch)
- 2 marks: data cube axes correctly set (Branch × Food, Year = 2024)
- 2 marks: 2024 quantities correctly placed in the cube cells
- 2 marks: cube clearly drawn/illustrated with labels
- 1 mark: dice correctly selects Branch = Jasin
- 1 mark: Jasin 2024 quantities correctly shown (Noodle 40, Bread 70, Noodle 60)
- 2 marks: Extract stage correctly described
- 2 marks: Transform stage correctly described (cleaning/integration/aggregation)
- 2 marks: Load stage correctly described (populate warehouse/marts)

## QUESTION 2

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

| Query error | Definition | Example symptom |
|---|---|---|
| Type incorrect | The query is syntactically valid but uses an attribute or relation name that does not exist in the schema, or uses it in a way that violates the types/arity of the schema. | It cannot be evaluated against the database. |
| Semantically incorrect | The query is type correct (all names exist and types match) but its meaning is wrong. | It can never produce a meaningful or consistent answer, for example a contradiction or a violation of an integrity constraint implied by the schema. |

*4 marks*

### Part b)

| Strategy | Placement | Advantage | Disadvantage |
|---|---|---|---|
| Centralized allocation | All data, or all copies of each fragment, is stored at one central site. | Simple to manage and control. | Creates a bottleneck and poor locality. |
| Partitioned (fragmented) allocation | Each fragment is stored at exactly one site, chosen to maximise local processing. | No replication; reads are local. | A failed site makes its fragment unavailable. |
| Replicated allocation (acceptable alternative) | Full or partial copies are kept at multiple sites. | Availability and read performance. | Update coordination cost. |

*4 marks*

### Part c)

### i) CUSTOMER fragmentation

Horizontal fragmentation (primary horizontal fragmentation) of CUSTOMER by the predicate on RNo/CState — each region gets the rows of customers belonging to it.

### ii) CUSTOMER fragments

| Fragment | Predicate |
|---|---|
| CUSTOMER_North | σ_{RNo=1}(CUSTOMER) |
| CUSTOMER_South | σ_{RNo=2}(CUSTOMER) |
| CUSTOMER_East | σ_{RNo=3}(CUSTOMER) |
| CUSTOMER_West | σ_{RNo=4}(CUSTOMER) |

Reconstruction: CUSTOMER = CUSTOMER_North ∪ CUSTOMER_South ∪ CUSTOMER_East ∪ CUSTOMER_West. Equivalently use σ_{CState='North'} etc. if CState holds the region name.

### iii) ORDER fragmentation

Derived horizontal fragmentation of ORDER — ORDER is fragmented by the region of the customer who placed the order, i.e. by a semi-join with CUSTOMER on CNo.

### iv) West and North ORDER fragments

| Fragment | Relational algebra |
|---|---|
| ORDER_West | ORDER ⋉_{ORDER.CNo = CUSTOMER.CNo} (σ_{RNo=4}(CUSTOMER)) |
| ORDER_North | ORDER ⋉_{ORDER.CNo = CUSTOMER.CNo} (σ_{RNo=1}(CUSTOMER)) |

Equivalently: π_{ORDER attributes}(ORDER ⨝_{CNo} σ_{RNo=4}(CUSTOMER)), and similarly for RNo=1.

### v) REGION treatment

REGION is a small reference/lookup table with only four rows (1-North, 2-South, 3-East, 4-West). It should **not** be fragmented. The suitable treatment is full replication (or keeping it centralized) at every site, because every site needs the whole region list to resolve RNo and the table is tiny, so replication costs almost nothing and gives local reads and availability.

*12 marks*

**Marking points**

- 1 mark (a): correct definition of type incorrect (attribute/relation not in schema or type/arity mismatch).
- 1 mark (a): correct definition of semantically incorrect (type correct but meaningless/contradictory/violates schema semantics).
- 1 mark (a): valid example of a type-incorrect query.
- 1 mark (a): valid example of a semantically incorrect query (or clear contrast between the two).
- 1 mark (b): correct explanation of centralized allocation with an advantage/disadvantage.
- 1 mark (b): correct explanation of partitioned allocation with an advantage/disadvantage.
- 1 mark (b): correct explanation of a second strategy (partitioned or replicated) with an advantage/disadvantage.
- 1 mark (b): clear comparison/contrast between the two chosen strategies.
- 1 mark (c i): identifies horizontal fragmentation.
- 1 mark (c i): states it is primary horizontal fragmentation on region (RNo/CState).
- 1 mark (c ii): correct selection σ on region for each fragment.
- 1 mark (c ii): correct predicates for all four regions (RNo=1,2,3,4 or CState names).
- 1 mark (c ii): correct relational algebra notation (σ, union/reconstruction).
- 1 mark (c ii): shows reconstruction CUSTOMER = union of fragments (completeness).
- 1 mark (c iii): identifies derived horizontal fragmentation.
- 1 mark (c iii): explains it is derived via CNo → CUSTOMER.RNo.
- 1 mark (c iv): correct semijoin/join of ORDER with σ_{RNo=4}(CUSTOMER) for West.
- 1 mark (c iv): correct semijoin/join of ORDER with σ_{RNo=1}(CUSTOMER) for North.
- 1 mark (c v): states REGION should not be fragmented (replicate or centralize).
- 1 mark (c v): justifies with reason (small table, needed by all sites, read-mostly).

## QUESTION 3

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

| Facility | Purpose | What it records or provides |
|---|---|---|
| Backup (dump) | Periodic copy of the database kept on offline/secure storage. | The base from which recovery starts. |
| Transaction log / journal | Append-only record of every transaction's start, reads, writes (before- and after-images), and commit/abort. | Used to redo committed work and undo uncommitted work. |
| Checkpoint facility | Periodically forces log records and modified buffers to disk and records a checkpoint. | Limits how far back recovery must scan and which transactions must be redone/undone. |

An equally acceptable answer is a recovery manager with UNDO/REDO procedures, and the DBMS restart/recovery subsystem that applies them.

*6 marks*

### Part b)

### i) Final value of X

| Variable | Value in the schedule | Correct value |
|---|---:|---:|
| X | 100 | 120 |

No — the final value is not correct. The schedule leaves X = 100, but the correct value is X = 120.

### ii) The problem

| Aspect | Detail |
|---|---|
| Problem | Lost update (write–write conflict). |
| Cause | Transaction 2 reads X before Transaction 1's update is committed, and Transaction 1's Write X (X = 220) is overwritten by Transaction 2's Write X (X = 100). |
| Consequence | Transaction 1's update is lost; the schedule is not serializable (equivalent to neither T1→T2 nor T2→T1) and violates isolation. |

### iii) Ideal solution

Use concurrency control by locking with two-phase locking (2PL):

| Rule | Effect |
|---|---|
| T1 obtains an exclusive lock (X-lock) on X before writing and holds it until commit. | T2 cannot read or write X while T1 holds the lock. |
| T2 requests a shared lock (S-lock) to read X and an X-lock to write X, and waits until T1 releases its lock at commit. | The schedule becomes serializable (equivalent to T1 then T2) and the lost update is prevented. |

An equivalent answer is to make the schedule serial: run T1 completely, then T2.

### iv) Rewritten schedule using 2PL

| Time | Transaction 1 | Transaction 2 |
|---:|---|---|
| 1 | Start | — |
| 2 | X-lock(X) | — |
| 3 | Read X | — |
| 4 | X = X + 20 (= 220) | — |
| 5 | Write X | — |
| 6 | Commit / Unlock(X) | — |
| 7 | — | Start |
| 8 | — | S-lock(X) (or X-lock(X)) |
| 9 | — | Read X (= 220) |
| 10 | — | X = X − 100 (= 120) |
| 11 | — | Write X |
| 12 | — | Commit / Unlock(X) |

Final value: **X = 120**.

```mermaid
%% caption: Serial T1-then-T2 execution under 2PL
flowchart LR
  T1["T1: lock X<br/>X = 220<br/>commit"] --> T2["T2: lock X<br/>X = 120<br/>commit"]
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  class T1,T2 txn
```

*14 marks*

**Marking points**

- 1 mark: backup/dump facility explained
- 1 mark: transaction log/journal (before- and after-images) explained
- 1 mark: checkpoint facility explained
- 1 mark: recovery manager / UNDO-REDO procedures explained
- 1 mark: purpose of each facility linked to restoring the damaged database
- 1 mark: overall coherence of the three facilities (any three distinct facilities)
- b i) 1 mark: states the value is incorrect
- b i) 1 mark: shows correct computation 200 + 20 - 100
- b i) 1 mark: correct value X = 120
- b ii) 1 mark: identifies lost update / write–write conflict
- b ii) 1 mark: explains T2 overwrites T1's update / schedule not serializable
- b iii) 1 mark: names two-phase locking (or serial execution)
- b iii) 1 mark: explains locks held until commit / T2 waits for T1
- b iv) 1 mark: T1 starts and obtains lock on X
- b iv) 1 mark: T1 reads X = 200
- b iv) 1 mark: T1 computes and writes X = 220
- b iv) 1 mark: T1 commits and releases lock
- b iv) 1 mark: T2 starts after T1 commit, obtains lock, reads X = 220
- b iv) 1 mark: T2 computes and writes X = 120
- b iv) 1 mark: T2 commits; final X = 120 shown

## QUESTION 4

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

| Transformation rule | Description |
|---|---|
| Selection push-down (cascade of selection) | A selection applied to a join or union can be moved down so it is applied to the individual base relations before the join/union, reducing the size of intermediate results. |
| Join/selection commutation and combining unary operations | Selections and projections can be commuted with joins (for example, a selection over a join can be pushed to one operand), and consecutive selections/projections can be combined. |

Other acceptable rules: replacing a selection with a Cartesian product by a join, distributing selection over union, and eliminating redundant operations.

*4 marks*

### Part b)

| Aspect | DDBMS — Global Conceptual Schema (GCS) | FMDBS — federated schema |
|---|---|---|
| Ownership | A single, integrated, logically unified schema defined once by the DBA. | No single global schema owned by one authority. |
| Local schemas | Every local conceptual schema is a subset/derivation of the GCS (top-down: GCS → fragmentation → allocation → local schemas). | Each participating database keeps its own autonomous local schema; the global schema is a federated/virtual schema built by integrating exported schemas. |
| Stability | Defined centrally and changes through the global design process. | Often partial, may be defined per federation/user, and local schemas can change independently. |

*4 marks*

### Part c)

| Strategy | Description |
|---|---|
| Horizontal fragmentation | Primary horizontal fragmentation: rows are divided by a predicate. |
| Vertical fragmentation | Columns are divided into fragments, with the primary key repeated. |
| Mixed/hybrid fragmentation | Horizontal then vertical (or vertical then horizontal). |
| Derived horizontal fragmentation | Fragmentation derived from another relation's fragmentation. |
| No fragmentation | The complete/centralized relation is stored whole at one site. |

*5 marks*

### Part d)

Let STAFF(STAFFID, NAME, STATE, SALARY, COMMISSION_PCT). Full salary = SALARY + SALARY × COMMISSION_PCT.

```text
INCOME = π_{STAFFID, NAME, STATE, SALARY, COMMISSION_PCT,
           (SALARY + SALARY * COMMISSION_PCT) AS FULL_SALARY}(STAFF)
```

### i) Fragments of the income indicator

| Fragment | Predicate |
|---|---|
| LOW | σ_{FULL_SALARY < 10000}(INCOME) |
| AVERAGE | σ_{FULL_SALARY ≥ 10000 ∧ FULL_SALARY ≤ 20000}(INCOME) |
| HIGH | σ_{FULL_SALARY > 20000}(INCOME) |

### ii) Personal information of high-income staff

```text
π_{STAFFID, NAME, STATE}(σ_{FULL_SALARY > 20000}(INCOME))
```

Equivalently: π_{STAFFID, NAME, STATE}(HIGH).

*7 marks*

**Marking points**

- 4 marks: part a — Two transformation rules used in query normalization/optimization: (1) Selection push-down (cascade of selection / 'push selections down the tree'): a selection applied to a join or to a union can be moved down so that i
- 4 marks: part b — In DDBMS the Global Conceptual Schema (GCS) is a single, integrated, logically unified schema that describes the whole distributed database; it is defined once by the DBA and every local conceptual schema is a subset/der
- 5 marks: part c — Five fragmentation strategies: (1) Horizontal fragmentation (primary horizontal).
- 7 marks: part d — Let STAFF(STAFFID, NAME, STATE, SALARY, COMMISSION_PCT).

## QUESTION 5

Source: `ICT502-2018-DEC` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT E.FIRST_NAME || ' ' || E.LAST_NAME AS NAME
FROM EMPLOYEES E, DEPARTMENTS D, LOCATIONS L
WHERE E.DEPARTMENT_ID = D.DEPARTMENT_ID
  AND D.LOCATION_ID = L.LOCATION_ID
  AND L.CITY = 'Oxford';
```

*4 marks*

### Part b)

A connection trap is a structural error in an ER model that makes it impossible to answer some queries correctly.

| Trap | Cause | Example | Fix |
|---|---|---|---|
| Fan trap | One entity has one-to-many relationships with two or more other entities, so the path between the two "many" entities is ambiguous. | A DEPARTMENT has many EMPLOYEES and many PROJECTS; joining EMPLOYEES to PROJECTS through DEPARTMENT produces a Cartesian product — every employee paired with every project of the department. | Restructure the model, for example add the missing relationship between EMPLOYEE and PROJECT (or an associative entity) so the correct association is recorded explicitly. |

```mermaid
%% caption: Fan trap between EMPLOYEE and PROJECT through DEPARTMENT
flowchart LR
  D[DEPARTMENT] -->|1:N| E[EMPLOYEE]
  D -->|1:N| P[PROJECT]
  E -.->|ambiguous Cartesian product| P
  classDef entity fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef trap fill:#FDECEA,stroke:#C53030,color:#742A2A
  class D,E,P entity
  class E,P trap
```

*2 marks*

### Part c)

### Entities, attributes and keys

| Entity | Attributes and keys |
|---|---|
| CUSTOMER | CustomerID PK, FullName, Email, Phone |
| EVENT | EventID PK, EventType (discriminator: Birthday or Convocation), EventDate, EventTime, Venue, EventName |
| BIRTHDAY | EventID PK/FK, BirthdayPersonName, Age |
| CONVOCATION | EventID PK/FK, GraduateName, Degree, University |
| STAFF | StaffID PK, StaffName, StaffEmail, StaffPhone, Role |
| BOOKING | BookingID PK, BookingDate, BookingStatus, CustomerID FK, EventID FK, RecordedByStaffID FK, PhotographerStaffID FK |

### Relationships and multiplicity

| Relationship | Cardinality | Rule |
|---|---|---|
| CUSTOMER — makes — BOOKING | 1 : M | One customer can make many bookings; each booking belongs to exactly one customer. The "one event at a time" rule is enforced by each BOOKING row referencing exactly one EVENT. |
| EVENT — booked in — BOOKING | 1 : M | One event can appear in many bookings; each booking is for exactly one event. |
| STAFF — records — BOOKING | 1 : M | One designated staff member records many bookings; each booking is recorded by exactly one staff member. |
| STAFF (photographer) — assigned to — BOOKING | 1 : M | One photographer can be assigned to many bookings; each booking has exactly one assigned photographer. |
| EVENT — specialised into — BIRTHDAY, CONVOCATION | 1 : 1 | Total, disjoint specialisation; each subclass shares the EVENT primary key as both PK and FK. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Intervention Photography ERD
erDiagram
  CUSTOMER ||--o{ BOOKING : "1..1 places 0..N"
  EVENT ||--o{ BOOKING : "1..1 booked in 0..N"
  STAFF ||--o{ BOOKING : "1..1 records 0..N"
  PHOTOGRAPHER ||--o{ BOOKING : "1..1 assigned 0..N"
  EVENT ||--o| BIRTHDAY : "ISA"
  EVENT ||--o| CONVOCATION : "ISA"
  STAFF ||--o| PHOTOGRAPHER : "ISA staff photographer"
```

*14 marks*

**Marking points**

- 4 marks: part a — SELECT E.FIRST_NAME || ' ' || E.LAST_NAME AS NAME FROM EMPLOYEES E, DEPARTMENTS D, LOCATIONS L WHERE E.DEPARTMENT_ID = D.DEPARTMENT_ID AND D.LOCATION_ID = L.LOCATION_ID AND L.CITY = 'Oxford';
- 2 marks: part b — A connection trap is a structural error in an ER model that makes it impossible to answer some queries correctly.
- 14 marks: part c — Entities, attributes and keys: CUSTOMER (CustomerID PK, FullName, Email, Phone) EVENT (EventID PK, EventType, EventDate, EventTime, Venue, EventName) - EventType is the discriminator: 'Birthday' or 'Convocation'.
