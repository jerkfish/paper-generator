# ICT502 — Seed 1 marking scheme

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

Source: `ICT502-2023-FEB` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT *
FROM LOCATIONS l, DEPARTMENTS d, EMPLOYEES e
WHERE l.location_id = d.location_id
  AND d.department_id = e.department_id
  AND l.city = 'Jasin'
  AND d.department_name LIKE '%ng'
  AND e.job_id LIKE '%REP%';
```

The query tree joins LOCATIONS (l), DEPARTMENTS (d) and EMPLOYEES (e) on l.location_id = d.location_id and d.department_id = e.department_id. The selection predicates are city = 'Jasin' (LOCATIONS), department_name LIKE '%ng' (DEPARTMENTS) and job_id LIKE '%REP%' (EMPLOYEES). Combine the joins and selections into one SELECT with a WHERE clause, using SELECT * because the tree projects all attributes.

*4 marks*

### Part b)

A centralized database stores, maintains and manages all data at one central location (one server/site). Client machines run the application and presentation processes and send requests over the network; the server executes the DBMS and data-management processes and returns results. There is no distribution of data across sites, so the server is a single point of control, administration and backup, and all users access the same single copy of the data.

```mermaid
%% caption: Centralized database architecture
flowchart LR
  C1[Clients] --> S[Central database server]
  C2[Clients] --> S
  S --> DB[(Single database copy)]
  classDef client fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef server fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef store fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class C1,C2 client
  class S server
  class DB store
```

*4 marks*

### Part c)

| Rule | Requirement | Horizontal fragmentation | Vertical fragmentation |
|---|---|---|---|
| Completeness | Every data item in the global relation must appear in at least one fragment. | The union of fragment predicates must cover all tuples. | Every attribute must appear in some fragment. |
| Reconstruction | The original relation must be reconstructible from the fragments. | The union of fragments must give back the original relation. | The natural join of fragments (with the primary key included) must give back the original relation. |
| Disjointness (acceptable extra rule) | Horizontal fragments must not overlap, so tuples are not duplicated. | Fragment predicates must be mutually exclusive. | Not applicable in the same way; vertical fragments share only the key. |

*4 marks*

### Part d)

### i) Fragmentation type per table

| Table | Fragmentation | Predicate or derivation |
|---|---|---|
| MOVIE | Horizontal | Fragment by genreid, one fragment per genre value. |
| MOV_PROD | Horizontal (derived/semi-join) | Fragment on movid belonging to movies of a given genre. |
| PRODUCER | Horizontal (derived) | Fragment via MOV_PROD/movid to producers of movies of a given genre. |
| GENRE | Horizontal | One fragment per genreid, or keep whole as a small reference table. |
| CUSTOMER, STAFF, RENT | None | Not divided by genre; remain whole/centralized. |

### ii) Relational algebra

```text
MOVIE_g      = σ_{genreid = g}(MOVIE)
MOV_PROD_g   = MOV_PROD ⋉ (π_{movid}(σ_{genreid = g}(MOVIE)))
PRODUCER_g   = PRODUCER ⋉ (π_{prodid}(MOV_PROD ⋉ π_{movid}(σ_{genreid = g}(MOVIE))))
GENRE_g      = σ_{genreid = g}(GENRE)

Reconstruction:
MOVIE     = ∪_g MOVIE_g
GENRE     = ∪_g GENRE_g
MOV_PROD  = ∪_g MOV_PROD_g
PRODUCER  = ∪_g PRODUCER_g
```

*8 marks*

**Marking points**

- 1 mark (a): correct FROM clause joining LOCATIONS l, DEPARTMENTS d, EMPLOYEES e
- 1 mark (a): correct join conditions l.location_id = d.location_id AND d.department_id = e.department_id
- 1 mark (a): correct selection predicates city = 'Jasin', department_name LIKE '%ng', job_id LIKE '%REP%'
- 1 mark (a): syntactically correct complete SQL statement
- 1 mark (b): definition of centralized database (single central site/server, one copy of data)
- 1 mark (b): client-server process split (client presentation/application, server DBMS/data management)
- 1 mark (b): all users access the same central database over the network
- 1 mark (b): implication such as single point of control/administration or no distribution/replication
- 1 mark (c): completeness rule explained
- 1 mark (c): completeness rule applied to fragmentation (all tuples/attributes covered)
- 1 mark (c): reconstruction rule explained
- 1 mark (c): reconstruction rule applied (union for horizontal, join for vertical)
- 1 mark (d i): MOVIE horizontally fragmented by genreid
- 1 mark (d i): MOV_PROD horizontally/derived fragmented by genre
- 1 mark (d i): PRODUCER horizontally/derived fragmented by genre
- 1 mark (d i): GENRE fragmented by genreid and/or CUSTOMER, STAFF, RENT not fragmented
- 1 mark (d ii): MOVIE fragment expressed as σ_{genreid=g}(MOVIE)
- 1 mark (d ii): GENRE fragment expressed as σ_{genreid=g}(GENRE)
- 1 mark (d ii): MOV_PROD derived fragment using semi-join with movie ids of the genre
- 1 mark (d ii): PRODUCER derived fragment using semi-join through MOV_PROD/movid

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
