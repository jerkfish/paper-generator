# ICT502 — Seed 12 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

Simplicity criteria in producing an optimal data model mean that the model should be as easy to understand and as uncomplicated as possible while still meeting all requirements. The model should: (1) contain only the entities, attributes and relationships that are actually needed — no redundant or derived data and no unnecessary entities; (2) use clear, meaningful and consistent names for entities, attributes and relationships; (3) avoid unnecessary complexity such as over-use of supertypes/subtypes, recursive relationships or many-to-many relationships where a simpler structure suffices; (4) be easy for users, designers and developers to read and communicate, so that it can be validated with the client and later implemented without ambiguity. In short, the simplest model that fully satisfies the requirements is preferred.

*2 marks*

### Part b)

Entities, attributes and keys:

1. PATIENT (PatientIC [PK], FullName, PhoneNo, Address, Occupation)
2. STAFF (StaffID [PK], StaffName, StaffPhone, StaffAddress)
3. DOCTOR — subtype of STAFF (StaffID [PK/FK to STAFF], LicenseNo, Expertise)
4. TREATMENT (TreatmentID [PK], TreatmentDate, ConditionDescription, PatientIC [FK to PATIENT], DoctorStaffID [FK to DOCTOR], RegisteredByStaffID [FK to STAFF])
5. MEDICINE (MedicineID [PK], MedicineName, MedicineType, Dosage)
6. PRESCRIPTION — associative entity resolving the M:N between TREATMENT and MEDICINE (TreatmentID [PK/FK to TREATMENT], MedicineID [PK/FK to MEDICINE], Quantity, Instructions)

Relationships, cardinality and modality:

- PATIENT (1) —— receives —— (0..N) TREATMENT: one patient can have zero, one or many treatments; each treatment belongs to exactly one patient. Modality: PATIENT optional (0) on the TREATMENT side; TREATMENT mandatory (1) on the PATIENT side.
- DOCTOR (1) —— treats —— (0..N) TREATMENT: one doctor treats zero or many treatments; each treatment is treated by exactly one doctor. Modality: optional (0) on the TREATMENT side; mandatory (1) on the DOCTOR side.
- STAFF (1) —— registers —— (0..N) TREATMENT: one staff member registers zero or many treatments; each treatment is registered by exactly one staff member. Modality: optional (0) on the TREATMENT side; mandatory (1) on the STAFF side.
- TREATMENT (1) —— includes —— (1..N) PRESCRIPTION: each treatment has one or many prescribed medicines; each prescription line belongs to exactly one treatment. Modality: mandatory (1) on the PRESCRIPTION side; mandatory (1) on the TREATMENT side.
- MEDICINE (1) —— appears in —— (0..N) PRESCRIPTION: one medicine can be prescribed in zero or many prescriptions (to the same or different patients); each prescription line refers to exactly one medicine. Modality: optional (0) on the PRESCRIPTION side; mandatory (1) on the MEDICINE side.
- STAFF/DOCTOR supertype–subtype: every DOCTOR is a STAFF member (mandatory, exclusive subtype); a STAFF member may or may not be a DOCTOR (optional).

ASCII ERD:

  PATIENT (PatientIC PK, FullName, PhoneNo, Address, Occupation)
     | 1
     | receives
     | 0..N
  TREATMENT (TreatmentID PK, TreatmentDate, ConditionDescription,
             PatientIC FK, DoctorStaffID FK, RegisteredByStaffID FK)
     | 1                 | 1                         | 1
     | includes          | treated by                | registered by
     | 1..N              | 1                         | 1
  PRESCRIPTION      DOCTOR (StaffID PK/FK, LicenseNo, Expertise)
  (TreatmentID PK/FK,     | 1
   MedicineID PK/FK,      | is a (subtype)
   Quantity,              | 1
   Instructions)      STAFF (StaffID PK, StaffName, StaffPhone, StaffAddress)
     | 0..N
     | refers to
     | 1
  MEDICINE (MedicineID PK, MedicineName, MedicineType, Dosage)

Note: the M:N between TREATMENT and MEDICINE is resolved by the associative entity PRESCRIPTION, which carries the prescription attributes (Quantity, Instructions).

*14 marks*

### Part c)

Two reports that can be generated from the ERD:

1. Patient Treatment History Report — for a selected patient (or all patients), list each treatment date, the treating doctor's name and license number, the staff member who registered the treatment, and the long description of the patient's condition. This uses PATIENT, TREATMENT, DOCTOR and STAFF. Purpose: to give doctors a complete clinical history of a patient at each visit.

2. Medicine Prescription Report — for a selected period (or per doctor/patient), list each medicine prescribed, the quantity and instructions, the patient who received it, the prescribing doctor and the treatment date. This uses MEDICINE, PRESCRIPTION, TREATMENT, PATIENT and DOCTOR. Purpose: to monitor medicine usage, stock planning and to check what was prescribed to whom.

*4 marks*

**Marking points**

- 1 mark (a): explains that simplicity means the model is easy to understand/communicate and contains only necessary entities, attributes and relationships (no redundancy).
- 1 mark (a): explains avoidance of unnecessary complexity / clear naming / simplest model that meets requirements.
- 2 marks (b): correctly identifies PATIENT entity with PatientIC as PK and the required attributes (name, phone, address, occupation).
- 2 marks (b): correctly models STAFF and DOCTOR as a supertype/subtype (or separate entities with appropriate key), with LicenseNo and Expertise on DOCTOR.
- 2 marks (b): correctly models TREATMENT with its own PK, TreatmentDate and long ConditionDescription.
- 2 marks (b): correctly models the M:N relationship between TREATMENT and MEDICINE, resolved by an associative entity (PRESCRIPTION) with appropriate attributes.
- 2 marks (b): correctly links TREATMENT to PATIENT, DOCTOR and STAFF (registered by) with correct foreign keys.
- 2 marks (b): correct cardinalities shown on all relationships (1:0..N etc.).
- 2 marks (b): correct modalities shown on all relationships (mandatory/optional as appropriate).
- 2 marks (c): describes one valid report with its data sources and purpose.
- 2 marks (c): describes a second, different valid report with its data sources and purpose.

## QUESTION 2

Source: `ICT502-2023-FEB` · 20 marks · `model_unofficial`

### Part a)

i) SELECT * FROM STUDENT WHERE stcitycode = 'Kuala Lumpur' FOR UPDATE;

ii) UPDATE STUDENT SET stcitycode = 'WPKL' WHERE stcitycode = 'Kuala Lumpur';

iii) COMMIT;

*5 marks*

### Part b)

i) Relational algebra:

  T1 <- LECTURER ⋈ SUBJECT
  T2 <- lecid, lecname γ COUNT(subcode) AS numsub (T1)
  Result <- σ numsub > 2 (T2)

(equivalently: π lecname, numsub ( σ numsub>2 ( lecid, lecname γ COUNT(subcode)→numsub (LECTURER ⋈ lecid=lecid SUBJECT) ) ) )

SQL:

  SELECT L.lecname, COUNT(S.subcode) AS numsub
  FROM LECTURER L JOIN SUBJECT S ON L.lecid = S.lecid
  GROUP BY L.lecid, L.lecname
  HAVING COUNT(S.subcode) > 2;

ii) Relational algebra:

  T1 <- σ stname = 'Siti Nurhaliza' (STUDENT)
  T2 <- T1 ⋈ EXAM
  T3 <- σ examdate >= '01-JAN-2020' AND examdate <= '31-JAN-2020' (T2)
  Result <- π subcode (T3)

SQL:

  SELECT DISTINCT E.subcode
  FROM STUDENT S JOIN EXAM E ON S.stid = E.stid
  WHERE S.stname = 'Siti Nurhaliza'
    AND E.examdate BETWEEN '01-JAN-2020' AND '31-JAN-2020';

Expected output (format of Table 2.0):

  SUBJECT CODE
  ITS571
  ITS570
  ITS544
  ITS520

*15 marks*

**Marking points**

- a i) 1 mark: correct SELECT from STUDENT with WHERE stcitycode = 'Kuala Lumpur'
- a i) 1 mark: correct locking clause FOR UPDATE
- a ii) 1 mark: correct UPDATE STUDENT SET stcitycode = 'WPKL'
- a ii) 1 mark: correct WHERE stcitycode = 'Kuala Lumpur' restricting the rows
- a iii) 1 mark: COMMIT statement to make the change permanent
- b i) 1 mark: correct join of LECTURER and SUBJECT on lecid
- b i) 1 mark: correct grouping by lecturer (lecid/lecname)
- b i) 1 mark: COUNT(subcode) used to count subjects per lecturer
- b i) 1 mark: HAVING COUNT(subcode) > 2 (more than two subjects)
- b i) 1 mark: projection of lecname and the count in the relational algebra expression
- b i) 1 mark: correct relational algebra join/group/select sequence
- b i) 1 mark: correct and complete SQL syntax
- b ii) 1 mark: selection of student by stname = 'Siti Nurhaliza'
- b ii) 1 mark: correct join of STUDENT and EXAM on stid
- b ii) 1 mark: correct date restriction for January 2020 using DD-MON-YYYY format
- b ii) 1 mark: projection of subcode only (correct output columns)
- b ii) 1 mark: correct relational algebra selection on stname
- b ii) 1 mark: correct relational algebra join with EXAM
- b ii) 1 mark: correct relational algebra date selection and projection of subcode
- b ii) 1 mark: correct and complete SQL syntax producing the Table 2.0 format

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
