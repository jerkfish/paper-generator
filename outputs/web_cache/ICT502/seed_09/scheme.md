# ICT502 — Seed 9 marking scheme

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

## QUESTION 3

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

| Transaction | Update mode | Recovery action | Reason |
|---|---|---|---|
| T1 | Immediate | Rollback (undo) | Started before the checkpoint and finished before the failure, but its updates were written to the database before commit, so they must be undone. |
| T1 | Deferred | Do nothing | It committed before the checkpoint, so its updates are already permanently in the database. |
| T3 | Immediate | Rollback (undo) | It started before the checkpoint and was still active at the crash, so its uncommitted updates must be undone. |
| T3 | Deferred | Do nothing | Under deferred update no updates were written before commit, so there is nothing to undo. |
| T4 | Immediate | Rollback (undo) | It started after the checkpoint and was active at the crash, so its uncommitted updates must be undone. |
| T4 | Deferred | Do nothing | No updates were written before commit, so there is nothing to undo. |

*6 marks*

### Part b)

### i) Values displayed by Transaction 3

| Read | Value | Why |
|---|---:|---|
| X | 300 | T3 reads X after T1 wrote X = 300. |
| Y | 90 | T3 reads Y after T2 wrote Y = 90 but before T1's later update Y = 290. |
| Z | 400 | T3 reads Z after T1 wrote Z = 400. |

### ii) Concurrency problem

| Aspect | Detail |
|---|---|
| Problem | Lost update (write–write conflict). |
| Interleaving | T1 reads Y = 100 and computes 100 − 10 = 90, writes Y = 90 and unlocks Y. T2 reads Y = 90, computes 90 + 200 = 290 and writes Y = 290. T3 reads Y = 90 before T1's later update to Y = 290 is applied. |
| Why it is wrong | T3 displays a value that is not consistent with the final committed state; it sees a mixture of old and new values (X = 300, Y = 90, Z = 400), an inconsistent read. |
| Serializability | The interleaving is not serializable — it is equivalent to neither T1→T2→T3 nor any other serial order. |
| Root cause | Locks are released before the transaction commits, so other transactions can read and overwrite uncommitted data. |

### iii) Strict 2PL schedule

| Time | Transaction 1 | Transaction 2 | Transaction 3 |
|---:|---|---|---|
| 1 | Write-lock X; read X; X = X + 100; write X | — | — |
| 2 | Write-lock Y; read Y; Y = Y − 10; write Y | — | — |
| 3 | Write-lock Z; read Z; Z = Z × 2; write Z | — | — |
| 4 | Commit; unlock X, Y, Z | — | — |
| 5 | — | Write-lock Y; read Y; Y = Y + 200; write Y | — |
| 6 | — | Commit; unlock Y | — |
| 7 | — | — | Read-lock X; read X; display X |
| 8 | — | — | Read-lock Y; read Y; display Y |
| 9 | — | — | Read-lock Z; read Z; display Z |
| 10 | — | — | Commit; unlock X, Y, Z |

Final display: **X = 300, Y = 290, Z = 400**. T3 reads X and Z after T1 commits and Y after T2 commits, so the schedule is serializable.

*14 marks*

**Marking points**

- 1 mark: (i) Transaction 1 immediate update = Rollback/Undo
- 1 mark: (ii) Transaction 1 deferred update = Do nothing
- 1 mark: (iii) Transaction 3 immediate update = Rollback/Undo
- 1 mark: (iv) Transaction 3 deferred update = Do nothing
- 1 mark: (v) Transaction 4 immediate update = Rollback/Undo
- 1 mark: (vi) Transaction 4 deferred update = Do nothing
- 3 marks: b(i) X = 300, Y = 90, Z = 400 (1 mark per correct value)
- 3 marks: b(ii) explanation of lost update / inconsistent read / non-serializable schedule and premature unlock (1 mark for identifying lost update, 1 mark for inconsistent read by T3, 1 mark for explaining cause: locks released before commit)
- 8 marks: b(iii) correct 2PL schedule with growing/shrinking phases, locks acquired before use, released only after commit, and T3 reads X = 300, Y = 290, Z = 400 (2 marks for correct lock acquisition order, 2 marks for correct commit/unlock placement, 2 marks for T3 reading after T1 and T2 commit, 2 marks for final displayed values)

## QUESTION 4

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

## QUESTION 5

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

Query decomposition has four main stages; any three are acceptable.

| Stage | Purpose | Example action |
|---|---|---|
| Normalization | Convert the query into a normalized form so it is a conjunction of simple predicates. | Rewrite a predicate-calculus expression into conjunctive normal form. |
| Analysis | Semantically analyse the normalized query and reject incorrect or ill-formed queries. | Check attribute and relation names against the catalog, check type compatibility, resolve views. |
| Simplification | Remove redundant predicates and apply logical rewriting rules. | Use idempotence and contradiction elimination to produce a simpler equivalent query. |
| Restructuring | Convert the query into a relational-algebra form that can be optimized and executed. | Replace views, push selections and projections, flatten subqueries. |

```mermaid
%% caption: Query decomposition stages
flowchart LR
  Q[Query] --> N[Normalization]
  N --> A[Analysis]
  A --> S[Simplification]
  S --> R[Restructuring]
  R --> P[Optimized relational algebra]
  classDef input fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef stage fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef output fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class Q input
  class N,A,S,R stage
  class P output
```

*6 marks*

### Part b)

| Aspect | OLTP | OLAP |
|---|---|---|
| Purpose | Day-to-day operational transaction processing. | Decision support and analysis. |
| Workload | Many short, simple, frequent read/write transactions. | Fewer, long, complex read-only queries. |
| Data | Current, detailed, highly normalized data. | Large volumes of historical, summarized, denormalized (dimensional) data. |
| Focus | Fast response time and data integrity/concurrency control. | Aggregating and analysing data for trends and reporting. |

*4 marks*

### Part c)

| Benefit | Explanation |
|---|---|
| Discover trends and patterns | Analytics turns summarized historical data into useful information that is hard to see in raw operational data. |
| Compare performance | Managers can compare results over time (for example, which products sell best). |
| Forecast and plan | Historical patterns support forecasting and evidence-based decisions. |
| Identify problems and opportunities | Analytics exposes issues and opportunities that are not visible from day-to-day transaction data. |

*2 marks*

### Part d)

### i) ROLAP model

The suitable ROLAP model is a star schema built on the relational schema. The central fact table is **SALES**, containing the measure SALESQUANTITY (and a count of SALESID) together with foreign keys to the dimensions. The dimensions are **PRODUCT** (key PRODID), **STAFF** (key STAFFID) and a **DATE** dimension derived from SALESDATE (for example DATEKEY with day, month and year).

Because the schema also contains STOCK_ORDER and VENDOR, a snowflake extension can be used: **STOCK_ORDER** is a second fact table (measure STOCKQUANTITY) linked to PRODUCT, STAFF, VENDOR and a date dimension, with VENDOR as a dimension. ROLAP is appropriate because the data is already held in relational tables and is very large (20 years of retail data), so the star/snowflake schema can be queried directly with SQL.

| Table | Type | Key | Measures / attributes |
|---|---|---|---|
| SALES | Fact | SALESID PK | SALESQUANTITY; FKs PRODID, STAFFID, DATEKEY |
| STOCK_ORDER | Fact | ORDERID PK | STOCKQUANTITY; FKs PRODID, STAFFID, VENDORID, DATEKEY |
| PRODUCT | Dimension | PRODID PK | PRODNAME, PRODRATING, PRODEXPIRYDATE |
| STAFF | Dimension | STAFFID PK | STAFFNAME, STAFFADD, STAFFPHONE |
| VENDOR | Dimension | VENDORID PK | VENDORNAME, VENDORADD, VENDORPHONE |
| DATE | Dimension | DATEKEY PK | DAY, MONTH, YEAR (derived from SALESDATE/ORDERDATE) |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: ROLAP star/snowflake schema for the retail warehouse
erDiagram
  PRODUCT ||--o{ SALES : "1:N"
  STAFF ||--o{ SALES : "1:N"
  DATE ||--o{ SALES : "1:N"
  PRODUCT ||--o{ STOCK_ORDER : "1:N"
  STAFF ||--o{ STOCK_ORDER : "1:N"
  VENDOR ||--o{ STOCK_ORDER : "1:N"
  DATE ||--o{ STOCK_ORDER : "1:N"
```

### ii) Cardinalities

Each dimension row relates to many fact rows (1:N from dimension to fact); each fact row relates to exactly one row of each of its dimensions.

*8 marks*

**Marking points**

- 6 marks: part a — Query decomposition has four main stages; any THREE of the following are acceptable: (1) Normalization — convert the query (typically a predicate calculus expression) into a normalized form, e.g.
- 4 marks: part b — OLTP (Online Transaction Processing) supports day-to-day operational transactions: it is characterised by many short, simple, frequent read/write transactions on current, detailed, highly normalized data, with a focus on
- 2 marks: part c — Data analytics is important because the data warehouse stores large volumes of summarized, historical data; analytics turns this summarized data into useful information — it allows managers to discover trends and pattern
- 8 marks: part d — i) The suitable ROLAP model is a star schema (a dimensional model) built on the relational schema.
