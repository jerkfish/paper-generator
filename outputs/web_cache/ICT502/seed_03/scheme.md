# ICT502 — Seed 3 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

```sql
CREATE TABLE ACTING (
  ACTID NUMBER(5) PRIMARY KEY,
  ACTSTARTDATE DATE,
  ACTENDDATE DATE,
  ACTPAYMENT NUMBER(10) CHECK (ACTPAYMENT > 1000),
  ACTCHARACTER VARCHAR2(20) NOT NULL,
  ACTROLE VARCHAR2(20) NOT NULL,
  ACTORID NUMBER(10) REFERENCES ACTOR(ACTORID),
  DRAMAID NUMBER(10) REFERENCES DRAMA(DRAMAID)
);
```

*6 marks*

### Part b)

i) Actors aged 35 whose mentor's name contains "ng":

```sql
SELECT A.ACTORNAME AS ACTOR_NAME, M.ACTORNAME AS MENTOR_NAME
FROM ACTOR A
JOIN ACTOR M ON A.MENTORID = M.ACTORID
WHERE MONTHS_BETWEEN(SYSDATE, M.ACTORDOB) / 12 = 35
  AND M.ACTORNAME LIKE '%ng%';
```

```text
RA:
π A.ACTORNAME, M.ACTORNAME (
  σ (A.MENTORID = M.ACTORID) ∧ (age(M.ACTORDOB)=35)
    ∧ (M.ACTORNAME LIKE '%ng%') (ρ_A(ACTOR) × ρ_M(ACTOR))
)
```

ii) Actors paid more than every payment made to Yang Zi:

```sql
SELECT A.ACTORNAME, D.DRAMANAME, AC.ACTPAYMENT
FROM ACTING AC
JOIN ACTOR A ON AC.ACTORID = A.ACTORID
JOIN DRAMA D ON AC.DRAMAID = D.DRAMAID
WHERE AC.ACTPAYMENT > ALL (
  SELECT AC2.ACTPAYMENT
  FROM ACTING AC2
  JOIN ACTOR A2 ON AC2.ACTORID = A2.ACTORID
  WHERE A2.ACTORNAME = 'Yang Zi'
);
```

```text
RA:
π ACTORNAME, DRAMANAME, ACTPAYMENT (
  σ ACTPAYMENT > (max payment of Yang Zi)
    (ACTOR ⨝ ACTING ⨝ DRAMA)
)

where max payment of Yang Zi =
  max(π ACTPAYMENT (σ ACTORNAME='Yang Zi' (ACTOR ⨝ ACTING)))
```

*14 marks*

**Marking points**

- 6 marks: part a — CREATE TABLE ACTING ( ACTID NUMBER(5) PRIMARY KEY, ACTSTARTDATE DATE, ACTENDDATE DATE, ACTPAYMENT NUMBER(10) CHECK (ACTPAYMENT > 1000), ACTCHARACTER VARCHAR2(20) NOT NULL, ACTROLE VARCHAR2(20) NOT NULL, ACTORID NUMBER(10
- 14 marks: part b — i) SQL: SELECT A.ACTORNAME AS ACTOR_NAME, M.ACTORNAME AS MENTOR_NAME FROM ACTOR A JOIN ACTOR M ON A.MENTORID = M.ACTORID WHERE MONTHS_BETWEEN(SYSDATE, M.ACTORDOB)/12 = 35 AND M.ACTORNAME LIKE '%ng%'; Relational Algebra:

## QUESTION 2

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| PATIENT | PatientID PK, Name, DOB, Gender, BloodGroup, ContactNo |
| ADMISSION | AdmissionID PK, AdmissionDate, DischargeDate, PatientID FK, WardID FK, BedID FK, DoctorID FK |
| WARD | WardID PK, WardName, Capacity |
| ICU_WARD | WardID PK/FK, EquipmentDescription, VentilatorCount, ICULevel |
| BED | BedID PK, WardID FK, BedNo (unique within ward) |
| DOCTOR | DoctorID PK, Name, Specialization, DoctorRank |
| TREATMENT_SESSION | SessionID PK, SessionDate, Notes, AdmissionID FK, DoctorID FK |
| SUPERVISION | SupervisionID PK, JuniorDoctorID FK, SeniorDoctorID FK, StartDate, EndDate, Notes |

### Relationships, cardinality and modality

| Relationship | Cardinality | Modality and rule |
|---|---|---|
| PATIENT — admitted through — ADMISSION | 1 : M | One patient has zero or many admissions; each admission belongs to exactly one patient. |
| WARD — has — ADMISSION | 1 : M | One ward has zero or many admissions; each admission is linked to exactly one ward. |
| WARD — contains — BED | 1 : M | One ward contains one or many beds; each bed belongs to exactly one ward. |
| BED — occupied in — ADMISSION | 1 : 0..1 | One bed is used by zero or one admission at a time; each admission occupies exactly one bed. |
| WARD — is a — ICU_WARD | 1 : 0..1 | A ward may be zero or one ICU; an ICU is exactly one ward (optional subtype). |
| DOCTOR — main doctor for — ADMISSION | 1 : M | One doctor is main doctor for zero or many admissions; each admission has exactly one main doctor. |
| ADMISSION — includes — TREATMENT_SESSION | 1 : M | One admission includes one or many sessions; each session belongs to exactly one admission. |
| DOCTOR — conducts — TREATMENT_SESSION | 1 : M | One doctor conducts zero or many sessions; each session is conducted by exactly one doctor. |
| DOCTOR (Senior) — supervises — DOCTOR (Junior) via SUPERVISION | 1 : M | One senior supervises zero or many juniors; each junior is supervised by exactly one senior. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Jasin Medical Centre ERD — relationships and cardinalities
erDiagram
  PATIENT ||--o{ ADMISSION : "1..1 has 0..N"
  WARD ||--o{ ADMISSION : "1..1 receives 0..N"
  WARD ||--o{ BED : "1..1 contains 1..N"
  BED ||--o| ADMISSION : "0..1 occupied by 1..1"
  ADMISSION ||--|{ TREATMENT_SESSION : "1..1 has 1..N"
  DOCTOR ||--o{ ADMISSION : "1..1 primary for 0..N"
  DOCTOR ||--o{ TREATMENT_SESSION : "1..1 attends 0..N"
  DOCTOR ||--o{ SUPERVISION : "senior supervises 0..N"
  DOCTOR ||--|{ SUPERVISION : "junior guided by 1..N"
  WARD ||--o| ICU_WARD : "ISA optional"
```

*18 marks*

### Part b)

### Patient Admission and Treatment Summary Report

| Report section | Fields | Source table(s) |
|---|---|---|
| Admission | Patient Name, Admission Date, Discharge Date, Ward Name, Bed No, Main Doctor Name | PATIENT, ADMISSION, WARD, BED, DOCTOR (main doctor) |
| Treatment | Count/list of treatment sessions, conducting doctor's name and specialization | TREATMENT_SESSION, DOCTOR (session doctor) |

The report is generated by joining PATIENT, ADMISSION, WARD, BED, DOCTOR (main doctor), TREATMENT_SESSION and DOCTOR (session doctor).

```mermaid
%% caption: Join path for the admission and treatment summary report
flowchart LR
  P[PATIENT] --> A[ADMISSION]
  W[WARD] --> A
  B[BED] --> A
  DM[DOCTOR main] --> A
  A --> TS[TREATMENT_SESSION]
  DS[DOCTOR session] --> TS
  classDef entity fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef fact fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  class P,W,B,DM,DS entity
  class A,TS fact
```

*2 marks*

**Marking points**

- 1 mark: Correct identification of PATIENT entity with attributes (PatientID, Name, DOB, Gender, BloodGroup, ContactNo) and PK.
- 1 mark: Correct identification of WARD entity with attributes (WardID, WardName, Capacity) and PK.
- 1 mark: Correct modelling of ICU as a subtype/specialization of WARD with EquipmentDescription, NoOfVentilators, ICULevel.
- 1 mark: Correct identification of BED as a weak entity of WARD with BedNo unique within ward (composite PK WardID+BedNo).
- 1 mark: Correct identification of DOCTOR entity with attributes (DoctorID, Name, Specialization) and PK.
- 1 mark: Correct identification of ADMISSION entity with AdmissionDate, DischargeDate and PK.
- 1 mark: Correct identification of TREATMENT_SESSION entity with attributes and PK.
- 1 mark: Correct identification of SUPERVISION relationship/entity documenting junior-senior supervision.
- 1 mark: PATIENT–ADMISSION relationship with correct cardinality (1:0..*) and modality.
- 1 mark: WARD–ADMISSION relationship with correct cardinality (1:0..*) and modality (each admission linked to exactly one ward).
- 1 mark: WARD–BED relationship with correct cardinality (1:1..*) and modality.
- 1 mark: ADMISSION–BED relationship showing one bed per admission with correct cardinality/modality.
- 1 mark: ADMISSION–DOCTOR (main doctor) relationship with correct cardinality (1:0..*) and modality (each admission has exactly one main doctor).
- 1 mark: ADMISSION–TREATMENT_SESSION relationship with correct cardinality (1:1..*) and modality.
- 1 mark: DOCTOR–TREATMENT_SESSION relationship showing session doctor may differ from main doctor, with correct cardinality/modality.
- 1 mark: DOCTOR–SUPERVISION recursive relationship with correct cardinality (senior 1:0..*, junior 1:1) and modality.
- 1 mark: All entities have primary keys and all relationships show cardinality and modality clearly.
- 1 mark: ERD is complete, consistent and readable (no missing relationships, correct notation).
- 1 mark: Report in (b) is valid and can be generated from the ERD (e.g., Patient Admission and Treatment Summary).
- 1 mark: Report clearly identifies the entities/attributes used and the output columns.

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

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT e.first_name || ' ' || e.last_name AS full_name,
       d.department_name,
       l.city
FROM employees e
JOIN departments d ON e.department_id = d.department_id
JOIN locations l ON d.location_id = l.location_id
WHERE (e.last_name LIKE '%n' OR e.last_name LIKE '%g')
  AND d.department_name = 'Sales'
  AND l.postal_code = 'OX9 9ZB';
```

*4 marks*

### Part b)

| Type | Definition | Integration |
|---|---|---|
| Homogeneous DDBMS | All sites run the same DBMS product and schema. | Integration is straightforward. |
| Heterogeneous DDBMS | Sites run different DBMS products/schemas. | Requires gateways or middleware to translate between them. |

*4 marks*

### Part c)

### i) Staff fragmentation

Horizontal fragmentation (primary horizontal fragmentation) of Staff by BranchID — each branch (Malaysia, Scotland, Brazil) gets the rows of staff belonging to it.

### ii) Staff fragments

| Fragment | Predicate |
|---|---|
| Staff1 | σ(BranchID = 1)(Staff) |
| Staff2 | σ(BranchID = 2)(Staff) |
| Staff3 | σ(BranchID = 3)(Staff) |

Reconstruction: Staff = Staff1 ∪ Staff2 ∪ Staff3.

### iii) Enrollment fragmentation

Derived horizontal fragmentation of Enrollment — Enrollment is fragmented according to the fragmentation of Staff, i.e. each Enrollment row goes to the site holding the Staff row it references (via StaffID).

### iv) Enrollment fragments

| Fragment | Relational algebra |
|---|---|
| Enrollment1 | Enrollment ⋉ Staff1 |
| Enrollment2 | Enrollment ⋉ Staff2 |
| Enrollment3 | Enrollment ⋉ Staff3 |

Here ⋉ is the semijoin on StaffID. Reconstruction: Enrollment = Enrollment1 ∪ Enrollment2 ∪ Enrollment3.

*10 marks*

### Part d)

| Rule | Requirement | Consequence |
|---|---|---|
| Completeness | Every item of the global relation must appear in at least one fragment. | No data is lost; the union of all fragments reconstructs the original relation. |

*2 marks*

**Marking points**

- 1 mark: correct SELECT list with full name concatenation (first_name || ' ' || last_name) and aliased full_name
- 1 mark: correct joins employees–departments–locations on department_id and location_id
- 1 mark: correct WHERE with OR group (last_name LIKE '%n' OR last_name LIKE '%g')
- 1 mark: correct AND conditions department_name = 'Sales' and postal_code = 'OX9 9ZB'
- 2 marks: homogeneous DDBMS described (same DBMS/schema at all sites)
- 2 marks: heterogeneous DDBMS described (different DBMS/schemas, gateways/middleware)
- 2 marks: c(i) horizontal fragmentation identified and justified by BranchID
- 3 marks: c(ii) correct selection σ on BranchID for each branch (1 mark each, up to 3)
- 2 marks: c(iii) derived horizontal fragmentation of Enrollment via Staff identified and explained
- 3 marks: c(iv) correct semijoin of Enrollment with each Staff fragment on StaffID (1 mark each, up to 3)
- 2 marks: d completeness (or reconstruction/disjointness) correctly described

## QUESTION 5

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
