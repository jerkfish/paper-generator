# ICT502 — Seed 18 marking scheme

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

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

Asiah's transaction failed because of a system/process failure (a soft crash at the client/application level), not a media failure. The web browser hung and Asiah killed the process tree, so the transaction was aborted before it could commit. This is a system crash / process failure type of failure: the DBMS must undo the uncommitted transaction (rollback) and restart, but the database on disk is not damaged. It is not a transaction-local error (e.g. division by zero) nor a disk/media failure.

*3 marks*

### Part b)

i) Transaction 1.0 (non-serial schedule) — operations in the given order, with time slots:

| Time | T1 | T2 | T3 |
|------|----|----|----|
| t1 | | | W3(A) |
| t2 | | R2(B) | |
| t3 | | W2(C) | |
| t4 | R1(A) | | |
| t5 | | | W3(C) |
| t6 | W1(C) | | |

ii) Transaction 2.0 — serial schedule T2 → T3 → T1:

| Time | T1 | T2 | T3 |
|------|----|----|----|
| t1 | | R2(B) | |
| t2 | | W2(C) | |
| t3 | | | W3(A) |
| t4 | | | W3(C) |
| t5 | R1(A) | | |
| t6 | W1(C) | | |

iii) The non-serial schedule in (i) is NOT conflict-serializable, because it is not conflict-equivalent to the serial schedule T2→T3→T1 (nor to any serial order).

Conflict analysis of (i):
- A: W3(A) at t1 precedes R1(A) at t4 → conflict W3(A) → R1(A), giving T3 → T1.
- C: W2(C) at t3 precedes W3(C) at t5 → conflict W2(C) → W3(C), giving T2 → T3.
- C: W2(C) at t3 precedes W1(C) at t6 → conflict W2(C) → W1(C), giving T2 → T1.
- C: W3(C) at t5 precedes W1(C) at t6 → conflict W3(C) → W1(C), giving T3 → T1.

Precedence graph: T2 → T3, T2 → T1, T3 → T1. This graph is acyclic, so the schedule is conflict-serializable, and the equivalent serial order is T2 → T3 → T1 — exactly the order used in (ii). Therefore the two schedules are conflict-equivalent and Transaction 1.0 is serializable (its serial equivalent is Transaction 2.0).

(Note: the final value of C is the same in both schedules — the last write to C is W1(C) — and A is written by T3 then read by T1, consistent with T3 before T1.)

*13 marks*

### Part c)

i) The flow is: INSERT 200 DATA → SAVEPOINT A → READ ALL DATA → ERROR! → SAVEPOINT B → DELETE 50 DATA → LOCK 50 DATA. To bring back only the 50 deleted rows without disturbing the 200 inserted rows, roll back to SAVEPOINT B (the savepoint taken after the 200 inserts and before the delete):

ROLLBACK TO SAVEPOINT B;

(Equivalently, in the syntax of the DBMS: ROLLBACK TO B; or ROLLBACK TRANSACTION B;.) This undoes only the DELETE 50 DATA, restoring the 50 rows, while the 200 inserted rows (which are before SAVEPOINT B) remain intact.

ii) A full ROLLBACK undoes the entire transaction back to its start, i.e. it would also undo the INSERT of the 200 new rows that were inserted earlier and are wanted. It would therefore discard valid work and interfere with the 200 rows, which is exactly what must be avoided. Rolling back to SAVEPOINT B undoes only the delete, preserving the 200 inserts, so a full ROLLBACK is not desired.

*4 marks*

**Marking points**

- 1 mark (a): Identifies the failure as a system/process (soft) failure caused by the hung browser and termination of the process tree.
- 1 mark (a): Explains that the transaction did not commit and must be rolled back/undone by the recovery manager.
- 1 mark (a): Distinguishes it from transaction-local error and media/disk failure (database on disk is intact).
- 1 mark (b)(i): Correct transaction table with T1, T2, T3 columns and the six operations in the given order.
- 1 mark (b)(i): Correct time ordering/placement of W3(A), R2(B), W2(C), R1(A), W3(C), W1(C).
- 1 mark (b)(ii): Correct serial order T2→T3→T1 with T2 operations first (R2(B), W2(C)).
- 1 mark (b)(ii): Correct placement of T3 (W3(A), W3(C)) then T1 (R1(A), W1(C)).
- 1 mark (b)(iii): Identifies the conflicting operations on A and C (read–write and write–write conflicts).
- 1 mark (b)(iii): Derives the precedence relationships T2→T3, T2→T1, T3→T1.
- 1 mark (b)(iii): Draws/states the precedence graph and shows it is acyclic.
- 1 mark (b)(iii): Concludes the schedule is conflict-serializable.
- 1 mark (b)(iii): States the equivalent serial schedule is T2→T3→T1, matching Transaction 2.0.
- 1 mark (b)(iii): Explains conflict-equivalence between Transaction 1.0 and Transaction 2.0.
- 1 mark (b)(iii): Notes final values of A and C are consistent between the two schedules.
- 1 mark (b)(iii): Clear, correct reasoning/justification throughout.
- 1 mark (b)(iii): Correct conclusion that the transactions are viewed as serializable.
- 1 mark (c)(i): Correct SQL: ROLLBACK TO SAVEPOINT B; (or equivalent ROLLBACK TO B;).
- 1 mark (c)(i): Justifies that this restores the 50 deleted rows while keeping the 200 inserted rows.
- 1 mark (c)(ii): Explains full ROLLBACK undoes the whole transaction including the 200 inserts.
- 1 mark (c)(ii): Explains that this would lose valid data / interfere with the 200 rows, hence not desired.

## QUESTION 4

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

SELECT d.department_name
FROM departments d
JOIN locations l ON d.location_id = l.location_id
JOIN countries c ON l.country_id = c.country_id
WHERE d.department_name LIKE '%ng'
  AND l.city = 'Jasin'
  AND c.country_name = 'Malaysia';

*4 marks*

### Part b)

A centralized database is a database in which the complete database (all data and the DBMS) is stored, managed and processed at a single central location/site (one server or one data centre). All users and application programs at remote or local sites connect to that single central site to store, retrieve and update data; there is no distribution of the data across multiple sites. Advantages include simpler design and administration, easier enforcement of consistency, integrity and security, and simpler backup/recovery, because there is only one copy of the data to control. Disadvantages include a single point of failure, heavy communication/network load and poor response time for distant users, and limited scalability.

*4 marks*

### Part c)

i) Horizontal fragmentation (also called sharding) can be applied to the drama genre. The Drama relation is split into four fragments by rows, one fragment per genre value: Musical, Comedy, Opera and Tragedy. Each fragment contains all attributes but only the tuples whose dramaGenre equals that value. Because the four genre values are disjoint and together cover all tuples, the fragmentation is complete, disjoint and reconstructable by union.

ii) Let DRAMA(dramaID, dramaName, dramaYear, dramaGenre, dramaOrigin).
Musical = σ dramaGenre = 'Musical' (DRAMA)
Comedy = σ dramaGenre = 'Comedy' (DRAMA)
Opera = σ dramaGenre = 'Opera' (DRAMA)
Tragedy = σ dramaGenre = 'Tragedy' (DRAMA)
Reconstruction: DRAMA = Musical ∪ Comedy ∪ Opera ∪ Tragedy.

iii) The other attribute that can be fragmentized is dramaOrigin (the country of origin). Since the dramas currently come from 10 different countries, horizontal fragmentation by dramaOrigin can be used, giving one fragment per country (e.g. Malaysia, Korea, Indonesia, ...). This is again horizontal fragmentation, but on the dramaOrigin attribute instead of dramaGenre. (Vertical fragmentation by columns, e.g. separating dramaID/dramaName from dramaYear/dramaGenre/dramaOrigin, is also possible but the natural second choice here is dramaOrigin.)

iv) Example data if the dramaOrigin fragment is realized (using the rows supplied in Table 1):
Malaysia fragment:
101 | 8 Hari Berpuasa | 2023 | Musical | Malaysia
104 | Dia Menantu Hantu | 2022 | Comedy | Malaysia
106 | Jangan Marah Cinta | 2022 | Tragedy | Malaysia
Korea fragment:
102 | Pujaan Hati Mama | 2022 | Comedy | Korea
103 | Lelaki Kiriman J&T | 2022 | Opera | Korea
Indonesia fragment:
105 | Tarik Aku ke Jannah | 2023 | Opera | Indonesia
107 | Curi Curi Keropok | 2023 | Opera | Indonesia
(The remaining countries would each have their own fragment in the same way.)

*12 marks*

**Marking points**

- a) 1 mark: correct FROM with Departments, Locations, Countries (or equivalent aliases).
- a) 1 mark: correct join conditions d.location_id = l.location_id AND l.country_id = c.country_id.
- a) 1 mark: correct selection predicates department_name LIKE '%ng', city = 'Jasin', country_name = 'Malaysia'.
- a) 1 mark: correct projection of department_name only.
- b) 1 mark: definition — whole database stored/managed at a single central site.
- b) 1 mark: all users/applications access the one central site; no distribution/fragmentation/replication.
- b) 1 mark: at least one valid advantage (e.g. simple administration, easy consistency/integrity/security, simpler backup/recovery).
- b) 1 mark: at least one valid disadvantage (e.g. single point of failure, bottleneck, slow remote access, poor scalability).
- c i) 1 mark: identifies horizontal fragmentation.
- c i) 1 mark: explains splitting rows by dramaGenre into Musical, Comedy, Opera, Tragedy fragments (complete, disjoint, reconstructable).
- c ii) 1 mark: correct σ dramaGenre = 'Musical' (DRAMA).
- c ii) 1 mark: correct σ dramaGenre = 'Comedy' (DRAMA).
- c ii) 1 mark: correct σ dramaGenre = 'Opera' (DRAMA) and σ dramaGenre = 'Tragedy' (DRAMA).
- c ii) 1 mark: correct reconstruction by union of the four fragments.
- c iii) 1 mark: identifies dramaOrigin as the other attribute.
- c iii) 1 mark: explains horizontal fragmentation by country/origin.
- c iii) 1 mark: links to the 10 countries giving 10 fragments.
- c iii) 1 mark: mentions vertical fragmentation as an alternative (or justifies why origin is the natural choice).
- c iv) 1 mark: shows correct rows grouped into at least two origin fragments (e.g. Malaysia and Korea/Indonesia).
- c iv) 1 mark: all supplied rows placed in the correct origin fragment with all attributes.

## QUESTION 5

Source: `ICT502-2018-DEC` · 20 marks · `model_unofficial`

### Part a)

i) The company is using the file-based (file-processing / decentralized) database approach: each of the four departments (HR, Finance, IT, Infrastructure) keeps its own separate database, and there is no single shared corporate database. Data about the same real-world object (e.g. employee Faris) is stored redundantly — Faris's details are entered once in HR's database and again in Finance's database — so the data is duplicated and the databases are isolated from one another.

ii) Two limitations of this file-based approach:
1. Data redundancy and inconsistency — the same employee data (Faris) is stored in both HR and Finance databases; if Faris's details change in one department and not the other, the copies become inconsistent.
2. Data isolation / lack of sharing and difficult access — each department's data is locked in its own separate database, so there is no integrated, company-wide view; combining data across departments (e.g. HR + Finance) requires ad-hoc programs and is slow and error-prone. (Other acceptable limitations: program-data dependence, integrity problems, concurrent-access/security problems.)

*6 marks*

### Part b)

Data mining is the process of automatically discovering hidden, previously unknown and potentially useful patterns, correlations, trends and rules from large volumes of data (e.g. in a data warehouse). It is important because it turns raw stored data into actionable knowledge that supports decision making — for example identifying customer buying patterns, predicting trends, segmenting customers, detecting fraud and helping management plan strategy (such as the CEO's coffee-sales planning).

*2 marks*

### Part c)

A data mart is a small, subject-oriented subset of a data warehouse, built for the specific needs of a particular department, business unit or group of users (e.g. a Sales data mart, a Finance data mart, or a Marketing data mart). It contains only the data relevant to that group, so it is smaller, cheaper and faster to build and query than the full enterprise data warehouse. Example: Desa Coffee Sdn. Bhd. could have a 'Coffee Sales data mart' containing only the sales facts (year, coffee type, customer, amount, staff) needed by the sales/marketing department for its reporting, while the HR department uses a separate HR data mart; both are fed from the corporate data warehouse.

*4 marks*

### Part d)

i) Data cube for amount of coffee sales by customer in 2018 (only YEAR = 2018 rows are used).

2018 rows from Table 1.0:
Arabica – Moonbucks – 250 (Siti)
Robusta – Beanny – 360 (Aiman)
Liberica – Moonbucks – 720 (Haqiem)
Robusta – Beanny – 650 (Haqiem)
Excelsa – DoiChong – 370 (Siti)
Arabica – Moonbucks – 900 (Aiman)
Excelsa – Moonbucks – 580 (Fara)
Liberica – DoiChong – 730 (Fara)
Arabica – Beanny – 820 (Eza)
Liberica – DoiChong – 600 (Siti)

Aggregated by COFFEE × CUSTOMER (2018):

                 Moonbucks   Beanny   DoiChong   TOTAL
Arabica             1150      820        0        1970
Robusta                0      1010        0        1010
Liberica             720        0      1330        2050
Excelsa              580        0       370         950
TOTAL               2450     1830      1700        5980

ASCII data cube (axes: Coffee, Customer; cell = 2018 amount):

            Customer →
Coffee ↓     Moonbucks  Beanny  DoiChong
Arabica        1150      820       0
Robusta           0     1010       0
Liberica        720        0    1330
Excelsa         580        0     370

ii) Dice for customer = "Moonbucks" (2018):

Coffee      Customer    Amount
Arabica     Moonbucks    1150   (250 + 900)
Liberica    Moonbucks     720
Excelsa     Moonbucks     580
TOTAL                    2450

(The dice is the Moonbucks slice of the cube: Arabica 1150, Liberica 720, Excelsa 580, Robusta 0; total 2450.)

*8 marks*

**Marking points**

- a i) 1 mark: identifies the approach as file-based / decentralized / separate databases per department (not a shared DBMS).
- a i) 1 mark: explains that the same data (e.g. Faris) is stored separately/redundantly in each department's own database.
- a ii) 2 marks: limitation 1 — data redundancy/inconsistency, with explanation (same employee data duplicated in HR and Finance; updates may disagree).
- a ii) 2 marks: limitation 2 — data isolation / no integrated company-wide view / difficult to share and combine data across departments (or another valid limitation such as program-data dependence or integrity problems), with explanation.
- b) 1 mark: defines data mining (discovering hidden/unknown/useful patterns from large data).
- b) 1 mark: states importance — supports decision making / prediction / trend analysis / converts data into knowledge.
- c) 1 mark: defines data mart as a subject-oriented subset of a data warehouse for a specific department/user group.
- c) 1 mark: states it is smaller/focused/cheaper/faster than the full warehouse.
- c) 2 marks: gives a clear relevant example (e.g. a Sales/Coffee Sales data mart for Desa Coffee containing only sales facts for the sales department).
- d i) 2 marks: correctly filters to YEAR = 2018 and identifies the dimensions (Coffee, Customer) and measure (Amount).
- d i) 2 marks: correctly aggregates 2018 amounts per Coffee × Customer cell (Arabica-Moonbucks 1150, Robusta-Beanny 1010, Liberica-Moonbucks 720, Excelsa-DoiChong 370, Excelsa-Moonbucks 580, Liberica-DoiChong 1330, Arabica-Beanny 820).
- d i) 2 marks: draws a correctly labelled data cube (axes Coffee and Customer, cells = amounts, with totals).
- d ii) 1 mark: correctly selects the Moonbucks slice (Arabica 1150, Liberica 720, Excelsa 580, Robusta 0).
- d ii) 1 mark: presents the diced result clearly (with total 2450).
