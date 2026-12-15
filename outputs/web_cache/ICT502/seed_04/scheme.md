# ICT502 — Seed 4 marking scheme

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

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| INDUSTRY | IndustryID PK, IndustryName |
| COMPANY | CompanyID PK, CompanyName, CompanyAddress, IndustryID FK |
| MEDICAL_COMPANY | CompanyID PK/FK, MedicalLicenseNo, RegulatoryApprovalBody |
| CONTACT_PERSON | ContactPersonID PK, CPName, CPEmail, CPPhone, Position, CompanyID FK |
| STUDENT | StudentID PK, StudentName, StudentEmail, StudentPhone, Programme, YearOfStudy |
| INTERNSHIP | InternshipID PK, StartDate, EndDate, Duration, Status, StudentID FK, CompanyID FK, ContactPersonID FK, LecturerID FK |
| LECTURER | LecturerID PK, LecturerName, LecturerEmail, Department |
| BACKUP | LecturerID PK/FK, BackupLecturerID PK/FK |

### Relationships

| Relationship | Cardinality | Modality and rule |
|---|---|---|
| STUDENT — has — INTERNSHIP | 1 : M | One student must have one or more internships; each internship belongs to exactly one student. |
| COMPANY — offers — INTERNSHIP | 1 : M | A company may offer many internships; each internship is with exactly one company (company optional, internship mandatory). |
| CONTACT_PERSON — supervises — INTERNSHIP | 1 : M | A contact person may supervise many internships; each internship has exactly one contact person. |
| COMPANY — employs — CONTACT_PERSON | 1 : M | A company has one or more contact persons; each contact person works for exactly one company. |
| LECTURER — monitors — INTERNSHIP | 1 : M | Each internship is monitored or rejected by exactly one lecturer; a lecturer may monitor many internships. |
| LECTURER — backup for — LECTURER | 1 : M (recursive) | Each lecturer has exactly one backup lecturer; a lecturer may be backup to one or more other lecturers. |
| INDUSTRY — classifies — COMPANY | 1 : M | Each company belongs to exactly one industry; an industry may contain many companies. |
| COMPANY — is a — MEDICAL_COMPANY | 1 : 0..1 | Optional, disjoint subtype: a company may be a medical company; every medical company is a company. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: SIMS ERD — entity relationships with cardinality and modality
erDiagram
  INDUSTRY ||--o{ COMPANY : "1..1 classifies 0..N"
  COMPANY ||--o{ CONTACT_PERSON : "1..1 employs 0..N"
  COMPANY ||--o{ INTERNSHIP : "1..1 offers 0..N"
  STUDENT ||--|{ INTERNSHIP : "1..1 has 1..N"
  CONTACT_PERSON ||--o{ INTERNSHIP : "1..1 supervises 0..N"
  LECTURER ||--o{ INTERNSHIP : "1..1 monitors 0..N"
  LECTURER ||--|| BACKUP : "1..1 has one backup"
  LECTURER ||--o{ BACKUP : "0..N is backup for"
  COMPANY ||--o| MEDICAL_COMPANY : "ISA optional"
```

*16 marks*

### Part b)

### General constraints

| Constraint | Type | Rule | Enforcement in the schema |
|---|---|---|---|
| Medical-company participation | Conditional participation | A COMPANY row may exist without medical details, but if the company is medical, its license number and regulatory body are mandatory. | MEDICAL_COMPANY shares CompanyID as PK/FK with COMPANY; the subtype row is optional. |
| Lecturer backup | Recursive mandatory participation | Every lecturer must have exactly one backup lecturer and must also act as backup for at least one other lecturer. | BackupLecturerID FK in LECTURER references LecturerID; a uniqueness/participation check enforces one backup per lecturer. |

*4 marks*

**Marking points**

- 1 mark: Correct identification of STUDENT entity with PK and attributes
- 1 mark: Correct identification of LECTURER entity with PK and attributes
- 1 mark: Correct identification of COMPANY entity with PK and attributes
- 1 mark: Correct identification of CONTACT_PERSON entity with PK and attributes
- 1 mark: Correct identification of INTERNSHIP entity with PK, StartDate, EndDate, Duration
- 1 mark: Correct identification of INDUSTRY entity/attribute and relationship to COMPANY
- 1 mark: Correct modelling of MEDICAL_COMPANY subtype with MedicalLicenseNo and RegulatoryApprovalBody
- 1 mark: STUDENT–INTERNSHIP relationship with correct cardinality (1:M) and mandatory modality on student side
- 1 mark: COMPANY–INTERNSHIP relationship with correct cardinality and modality
- 1 mark: CONTACT_PERSON–INTERNSHIP relationship with correct cardinality (1:M) and modality
- 1 mark: CONTACT_PERSON–COMPANY relationship with correct cardinality and modality
- 1 mark: LECTURER–INTERNSHIP monitoring relationship with correct cardinality (1:M) and modality
- 1 mark: Recursive LECTURER backup relationship with correct cardinality and mandatory modality
- 1 mark: Correct use of primary keys and foreign keys throughout
- 1 mark: Clear, complete ERD diagram with all entities, attributes, relationships, cardinalities and modalities
- 1 mark: Appropriate additional assumed attributes included
- 2 marks: First valid general constraint explained correctly with reference to ERD (e.g., medical-company conditional attributes)
- 2 marks: Second valid general constraint explained correctly with reference to ERD (e.g., recursive backup lecturer constraint)

## QUESTION 3

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

A transaction can end in one of two outcomes.

| Outcome | Meaning | Effect |
|---|---|---|
| COMMIT (successful) | All operations complete successfully. | Changes are permanently made durable; their effects survive any later failure. |
| ABORT / ROLLBACK (unsuccessful) | The transaction fails, for example due to an error, constraint violation, deadlock-victim choice, or a user/system rollback. | All changes are undone and the database is restored to the state before the transaction started; the transaction may later be restarted. |

*4 marks*

### Part b)

### i) Precedence graph edges

Nodes are T1, T2 and T3. For each data item, conflicting operations (R/W, W/W from different transactions) are ordered and an edge is drawn from the earlier transaction to the later one.

| Item | Conflicting operations | Edge |
|---|---|---|
| A | R1(A) before W2(A) | T1 → T2 |
| B | R2(B), W2(B) before W3(B) | T2 → T3 |
| C | R1(C) before W3(C) before W2(C) | T1 → T3 and T3 → T2 |
| D | Only T2 accesses D (R2(D), W2(D)) | No edge |

Edges: T1→T2, T2→T3, T1→T3, T3→T2.

```mermaid
%% caption: Precedence graph with a T2–T3 cycle
flowchart LR
  T1([T1]) --> T2([T2])
  T1 --> T3([T3])
  T2 --> T3
  T3 --> T2
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  classDef cycle fill:#FDECEA,stroke:#C53030,stroke-width:2px,color:#742A2A
  class T1 txn
  class T2,T3 cycle
```

### ii) Serializability

The schedule is **NOT serializable** (not conflict-serializable). The precedence graph contains a cycle: T2 → T3 (from item B) and T3 → T2 (from item C). A schedule is conflict-serializable if and only if its precedence graph is acyclic; since there is a cycle, no equivalent serial order of T1, T2, T3 exists. The schedule is not desirable because the final database state may not correspond to any serial execution and can be inconsistent; it must be rejected (or the transactions rolled back/restarted under a proper concurrency-control protocol).

### iii) Two-phase locking

| Phase | Rule |
|---|---|
| Growing phase | Every transaction acquires a shared lock (S-lock) before reading an item and an exclusive lock (X-lock) before writing; locks are only acquired. |
| Shrinking phase | Locks are only released; no lock may be acquired after the first lock is released. |
| Strict 2PL | All exclusive locks are held until commit/abort, guaranteeing recoverability and avoiding cascading rollback. |

This ensures conflicting operations are ordered by locks so the transactions do not interfere with one another.

*12 marks*

### Part c)

Both wait-die and wound-wait are deadlock-prevention schemes based on transaction timestamps (older transaction = smaller timestamp).

| Aspect | Wait-die (non-preemptive) | Wound-wait (preemptive) |
|---|---|---|
| Requester older than holder | Waits. | Wounds the holder: the younger holder is aborted and the older requester proceeds. |
| Requester younger than holder | Is aborted (dies) and restarted later with its original timestamp. | Waits. |
| Effect | Older transactions wait; younger ones die. | Older transactions preempt younger ones; younger ones wait. |
| Cost | More aborts/restarts of young transactions. | Fewer restarts of old transactions, but younger holders may be aborted. |

*4 marks*

**Marking points**

- 1 mark: part (a) — states the COMMIT/successful outcome and that changes become permanent/durable.
- 1 mark: part (a) — explains that on commit all operations complete and effects survive failure.
- 1 mark: part (a) — states the ABORT/ROLLBACK outcome and that changes are undone.
- 1 mark: part (a) — explains rollback restores the previous consistent state (transaction may be restarted).
- 1 mark: part (b)(i) — correct nodes T1, T2, T3 in the precedence graph.
- 1 mark: part (b)(i) — edge T1 -> T2 from item A (R1(A) before W2(A)).
- 1 mark: part (b)(i) — edge T2 -> T3 from item B (W2(B) before W3(B)).
- 1 mark: part (b)(i) — edges T1 -> T3 and T3 -> T2 from item C (R1(C) < W3(C) < W2(C)).
- 1 mark: part (b)(i) — correctly notes item D gives no edge (only T2 accesses D).
- 1 mark: part (b)(i) — graph drawn clearly/legibly with all edges shown.
- 1 mark: part (b)(ii) — states the schedule is NOT serializable.
- 1 mark: part (b)(ii) — identifies the cycle T2 -> T3 -> T2 (or T1->T2->T3->T2) in the graph.
- 1 mark: part (b)(ii) — justifies using the rule: cyclic precedence graph => not conflict-serializable.
- 1 mark: part (b)(ii) — concludes the schedule is not desirable (may give inconsistent state; must be rejected/rolled back).
- 1 mark: part (b)(iii) — names two-phase locking (2PL) / strict 2PL.
- 1 mark: part (b)(iii) — describes S-lock before read, X-lock before write, growing then shrinking phase (locks held until commit for strict 2PL).
- 1 mark: part (c) — defines wait-die: older requester waits, younger requester aborts (dies).
- 1 mark: part (c) — defines wound-wait: older requester wounds/aborts younger holder, younger requester waits.
- 1 mark: part (c) — states both use timestamps (older = smaller timestamp).
- 1 mark: part (c) — contrasts the two (who waits vs who is aborted/preempted; effect on restarts).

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
