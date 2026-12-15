# ICT502 — Seed 7 marking scheme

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

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

```sql
-- i)
ALTER TABLE REVIEW
  ADD CONSTRAINT fk_review_reviewer
  FOREIGN KEY (ReviewerID) REFERENCES REVIEWER(ReviewerID)
  ON DELETE SET NULL;

-- ii)
UPDATE PAPER
SET ReviewStatus = 'Accepted'
WHERE PaperID = 'P22';
```

*4 marks*

### Part b)

### i) Reviewers with more than three reviews

```sql
SELECT r.ReviewerName
FROM REVIEWER r
JOIN REVIEW rev ON r.ReviewerID = rev.ReviewerID
GROUP BY r.ReviewerID, r.ReviewerName
HAVING COUNT(rev.PaperID) > 3;
```

```text
RA:
π ReviewerName (
  REVIEWER ⋈ (
    ReviewerID γ COUNT(PaperID) AS cnt (REVIEW)
  )
) where cnt > 3
```

### ii) Total review score for paper P25

```sql
SELECT p.Title, c.ConfName, SUM(r.Score) AS TotalScore
FROM PAPER p
JOIN CONFERENCE c ON p.ConfID = c.ConfID
JOIN REVIEW r ON p.PaperID = r.PaperID
WHERE p.PaperID = 'P25'
GROUP BY p.PaperID, p.Title, c.ConfName;
```

```text
RA:
π Title, ConfName, TotalScore (
  (PAPER ⋈ CONFERENCE ⋈ (
    PaperID γ SUM(Score) AS TotalScore (REVIEW)
  )) where PaperID = 'P25'
)
```

### iii) Reviewer with the highest score

```sql
SELECT p.Title, rv.ReviewerName, r.Score
FROM REVIEW r
JOIN PAPER p ON r.PaperID = p.PaperID
JOIN REVIEWER rv ON r.ReviewerID = rv.ReviewerID
WHERE r.Score = (SELECT MAX(Score) FROM REVIEW);
```

```text
RA:
π Title, ReviewerName, Score (
  PAPER ⋈ REVIEW ⋈ REVIEWER ⋈ (
    Score γ MAX(Score) AS MaxScore (REVIEW)
  )
) where Score = MaxScore
```

*16 marks*

**Marking points**

- a i) 1 mark: correct ALTER TABLE REVIEW ADD CONSTRAINT ... FOREIGN KEY (ReviewerID) REFERENCES REVIEWER(ReviewerID) syntax
- a i) 1 mark: correct ON DELETE SET NULL clause
- a ii) 1 mark: correct UPDATE PAPER SET ReviewStatus = 'Accepted'
- a ii) 1 mark: correct WHERE PaperID = 'P22' condition
- b i) 1 mark: correct join of REVIEWER and REVIEW on ReviewerID
- b i) 1 mark: correct GROUP BY on reviewer
- b i) 1 mark: correct HAVING COUNT(...) > 3
- b i) 1 mark: correct projection of ReviewerName (or correct equivalent RA)
- b ii) 1 mark: correct join PAPER–CONFERENCE on ConfID
- b ii) 1 mark: correct join PAPER–REVIEW on PaperID
- b ii) 1 mark: correct WHERE PaperID = 'P25'
- b ii) 1 mark: correct SUM(Score) aggregate with GROUP BY
- b ii) 1 mark: correct selection of Title and ConfName in output
- b ii) 1 mark: correct equivalent relational algebra expression
- b iii) 1 mark: correct subquery/aggregate to find MAX(Score)
- b iii) 1 mark: correct join of REVIEW, PAPER and REVIEWER
- b iii) 1 mark: correct WHERE Score = (SELECT MAX(Score) FROM REVIEW)
- b iii) 1 mark: correct projection of Title, ReviewerName, Score
- b iii) 1 mark: correct equivalent relational algebra expression
- b iii) 1 mark: query returns all rows tied at the maximum score (no arbitrary LIMIT 1)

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
