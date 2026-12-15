# ICT502 — Seed 8 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2023-FEB` · 20 marks · `model_unofficial`

### Part a)

Data dependency in a file-based approach means that data stored in one file depends on (is tied to) data in another file, so the same fact is duplicated across files and a change in one place must be repeated everywhere.

| Aspect | Example |
|---|---|
| Dependency | A sales order file stores the customer's name and address together with each order; the customer address depends on the customer but is repeated in every order record. |
| Update anomaly | If the customer moves house, the address must be updated in every order record. If one record is missed, the files become inconsistent. |
| Root cause | The address is only correct because of redundant copies rather than because of a single controlled source. |

*4 marks*

### Part b)

| Aspect | Typical frequent end-user |
|---|---|
| Role | Business analyst / marketing or sales manager at head office. |
| Activity | Runs reports and queries regularly (for example daily or weekly) rather than doing day-to-day transaction entry. |
| Example analysis | Compares total sales of each product by branch and by month for the first half of the year (slice-and-dice / roll-up), then drills down to monthly trends to decide on promotions and stock levels. |

*3 marks*

### Part c)

### i) Fact and dimension tables

| Table | Type | Key / measure |
|---|---|---|
| SALES | Fact | Measure QUANTITY; foreign keys to PRODUCT, MONTH and BRANCH |
| PRODUCT | Dimension | Product name (key) |
| MONTH | Dimension | Month (key) |
| BRANCH | Dimension | Branch (key) |

### ii) Data cube for Jasin (product × month)

| Product | Jan | Feb | Mar | Apr | May | Jun |
|---|---:|---:|---:|---:|---:|---:|
| Macadamia | 0 | 55 | 0 | 0 | 70 | 0 |
| Hazelnut | 0 | 69 | 0 | 0 | 0 | 20 |
| Peas | 0 | 0 | 175 | 100 | 0 | 0 |

Each cell is the total QUANTITY for that product in that month at the Jasin branch; 0 means no sales recorded in Table 1.0.

### iii) Dicing on PRODUCT = 'Peas'

| Product | Jan | Feb | Mar | Apr | May | Jun |
|---|---:|---:|---:|---:|---:|---:|
| Peas | 0 | 0 | 175 | 100 | 0 | 0 |

Peas at Jasin sold 175 in March and 100 in April, and nothing in the other four months.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Star schema for SALES by product, month and branch
erDiagram
  PRODUCT ||--o{ SALES : "1:N"
  MONTH ||--o{ SALES : "1:N"
  BRANCH ||--o{ SALES : "1:N"
```

*11 marks*

### Part d)

| Quality dimension | Risk without management | Control during ETL |
|---|---|---|
| Accuracy | Inaccurate values are loaded and used for decisions. | Validation and business-rule checks. |
| Completeness | Missing values make reports unreliable. | Required-field and null checks. |
| Consistency | Conflicting values from different sources disagree. | Standardisation and integration rules. |
| Duplication / currency | Duplicate or outdated records distort analysis. | De-duplication and freshness checks. |

Data quality management ensures the warehouse data is accurate, complete, consistent and trustworthy, so the analyses and reports produced for headquarters are reliable and lead to correct business decisions.

*2 marks*

**Marking points**

- 1 mark (a): correct definition/explanation of data dependency in a file-based approach
- 1 mark (a): appropriate example (e.g. customer address repeated in order file)
- 1 mark (a): explanation of the consequence (redundancy / update anomaly / inconsistency)
- 1 mark (a): coherent link between example and dependency
- 1 mark (b): correct identification of a frequent data warehouse end-user (e.g. business/sales analyst or manager)
- 1 mark (b): justification of why this end-user uses the warehouse frequently (decision support, reporting)
- 1 mark (b): valid example of the type of analysis needed (e.g. product sales by branch/month, OLAP roll-up/drill-down)
- 1 mark (c i): correct fact table SALES with measure QUANTITY
- 1 mark (c i): correct dimension tables PRODUCT, MONTH, BRANCH
- 1 mark (c i): correct structure/keys linking fact to dimensions
- 2 marks (c ii): correct filtering to Jasin branch and correct aggregation of quantities per product per month
- 2 marks (c ii): correct product × month cube layout with all three products and six months
- 2 marks (c ii): correct cell values (Macadamia Feb 55, May 70; Hazelnut Feb 69, Jun 20; Peas Mar 205, Apr 100; others 0)
- 1 mark (c iii): correct dice operation selecting PRODUCT = 'Peas'
- 1 mark (c iii): correct resulting slice values (Mar 205, Apr 100, others 0)
- 1 mark (d): need for data quality due to integration of multiple sources / risk of poor data
- 1 mark (d): benefit — accurate, consistent, trustworthy data for reliable analysis and decisions

## QUESTION 2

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
