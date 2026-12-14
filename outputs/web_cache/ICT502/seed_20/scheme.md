# ICT502 — Seed 20 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

Four characteristics of a data warehouse: (1) Subject-oriented — organized around major subjects (e.g. sales, customers, products) rather than around applications. (2) Integrated — data from multiple heterogeneous sources is cleaned, transformed and made consistent (consistent naming, formats, codes). (3) Non-volatile — data is loaded and accessed but not updated in place; it is read-only for analysis, preserving history. (4) Time-variant — data is stored with a time dimension, holding historical snapshots over long periods to support trend analysis.

*4 marks*

### Part b)

A single corporate Enterprise Data Warehouse (EDW) at the centre, fed by the operational source systems, with three dependent departmental data marts hanging off the EDW (each mart holds only the subset relevant to its department).

ASCII illustration:

  [Operational / Source Systems]
              |  (extract, transform, load)
              v
  +-------------------------------+
  |   Enterprise Data Warehouse   |
  |   (central, historical +      |
  |    operational, corporate)    |
  +-------------------------------+
        |          |          |
        v          v          v
  +-----------+ +-------------+ +-------------+
  | Finance   | | Development | | Production  |
  | Data Mart | | Data Mart   | | Data Mart   |
  | profits,  | | innovations,| | output,     |
  | invest.,  | | R&D costs,  | | downtime,   |
  | forecasts | | project     | | supply      |
  |           | | success     | | chain       |
  +-----------+ +-------------+ +-------------+
        |             |               |
        v             v               v
   Finance users  Dev. analysts  Production users

Key points: one EDW at corporate level; three data marts (Finance, Development, Production) each connected to (dependent on) the EDW; each mart contains only its department's relevant data; users query their mart, not the EDW directly.

*4 marks*

### Part c)

i) The fact table is the CP World Sales fact table (Table 2.0), with SaleID as its identifier and Sales and Revenue as the measures; Product, Category, Location and Year are the dimension attributes. (There is a single fact table in this simplified star schema.)

ii) Data cube for sales of a product for each location in year 2025 — slice on Year = 2025, giving a 2-D cube (Product x Location) with Sales as the measure:

                 Kuala
  Product        Lumpur  Penang  Selangor  Johor  Sabah  Sarawak
  -------------- ------- ------- --------- ------ ------ -------
  Laptop            60      -        -       25     -       -
  Smartphone         -     45        -        -     -      30
  Desk Chair         -      -        -        -     -       -
  Notebook           -      -        -        -     40      -

  (Cells with '-' have no 2025 transaction in Table 2.0.)
  Supporting 2025 rows: S004 Smartphone/Selangor 35; S007 Notebook/Sabah 70; S009 Laptop/Johor 25; S010 Laptop/KL 60; S011 Smartphone/Penang 45; S013 Notebook/Sabah 40; S015 Smartphone/Sarawak 30.

iii) Dice the data for Sarawak — restrict the cube to Location = Sarawak, returning all products/categories/years for that location:

  SaleID Product     Category     Location  Year  Sales  Revenue
  S008   Notebook    Stationery   Sarawak   2024   30     4500
  S015   Smartphone  Electronics  Sarawak   2025   30     15000

  (Only these two rows in Table 2.0 have Location = Sarawak.)

*12 marks*

**Marking points**

- 1 mark (a): subject-oriented, with explanation
- 1 mark (a): integrated, with explanation
- 1 mark (a): non-volatile, with explanation
- 1 mark (a): time-variant, with explanation
- 1 mark (b): single corporate EDW shown at centre
- 1 mark (b): three departmental data marts (Finance, Development, Production) shown
- 1 mark (b): each mart connected to / fed by the EDW (dependent marts)
- 1 mark (b): each mart labelled with its department-specific data (profits/investments/forecasting; innovations/R&D/project success; output/downtime/supply chain)
- 2 marks (c i): correctly identifies the Sales fact table (1 mark) and its measures Sales and Revenue (1 mark)
- 8 marks (c ii): slice on Year = 2025 (2 marks); Product dimension axis (2 marks); Location dimension axis (2 marks); correct Sales measure values placed in cells (2 marks)
- 2 marks (c iii): dice on Location = Sarawak (1 mark) returning the correct Sarawak rows S008 and S015 (1 mark)

## QUESTION 2

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

CREATE TABLE TOURNAMENT (
  TourID NUMBER(10) PRIMARY KEY,
  TourName VARCHAR2(20) NOT NULL,
  TourStartDate DATE,
  TourEndDate DATE,
  TourPrizePool NUMBER(10),
  CONSTRAINT chk_tour_dates CHECK (TourEndDate >= TourStartDate),
  CONSTRAINT chk_tour_prize CHECK (TourPrizePool >= 10000)
);

*5 marks*

### Part b)

i) SQL:
SELECT m.MatchID, t.TourName, p1.PlyName AS "Name Player 1", p2.PlyName AS "Name Player 2", w.PlyName AS "Winner"
FROM MATCH m
JOIN TOURNAMENT t ON m.TourID = t.TourID
JOIN PLAYERS p1 ON m.Player1 = p1.PlyID
JOIN PLAYERS p2 ON m.Player2 = p2.PlyID
JOIN PLAYERS w ON m.WinnerPlayer = w.PlyID
WHERE w.PlyHand = 'Right-handed';

Relational Algebra:
π MatchID, TourName, PlyName1, PlyName2, WinnerName (
  σ WinnerHand = 'Right-handed' (
    MATCH ⋈ TourID=TourID TOURNAMENT
          ⋈ Player1=PlyID (ρ PlyID→P1ID, PlyName→PlyName1, PlyHand→P1Hand PLAYERS)
          ⋈ Player2=PlyID (ρ PlyID→P2ID, PlyName→PlyName2, PlyHand→P2Hand PLAYERS)
          ⋈ WinnerPlayer=PlyID (ρ PlyID→WID, PlyName→WinnerName, PlyHand→WinnerHand PLAYERS)
  )
)

ii) SQL:
SELECT COUNT(*) AS "Number of Players"
FROM PLAYERS p
JOIN COACH c ON p.CoachID = c.CoachID
WHERE MONTHS_BETWEEN(SYSDATE, p.PlyDOB) / 12 < 20
  AND c.CoachExpertise IS NULL;

Relational Algebra:
ℱ COUNT(PlyID) (
  σ (Age < 20) ∧ (CoachExpertise = NULL) (
    PLAYERS ⋈ CoachID=CoachID COACH
  )
)

*15 marks*

**Marking points**

- 5 marks: part a — CREATE TABLE TOURNAMENT ( TourID NUMBER(10) PRIMARY KEY, TourName VARCHAR2(20) NOT NULL, TourStartDate DATE, TourEndDate DATE, TourPrizePool NUMBER(10), CONSTRAINT chk_tour_dates CHECK (TourEndDate >= TourStartDate), CON
- 15 marks: part b — i) SQL: SELECT m.MatchID, t.TourName, p1.PlyName AS "Name Player 1", p2.PlyName AS "Name Player 2", w.PlyName AS "Winner" FROM MATCH m JOIN TOURNAMENT t ON m.TourID = t.TourID JOIN PLAYERS p1 ON m.Player1 = p1.PlyID JOIN

## QUESTION 3

Source: `ICT502-2018-DEC` · 20 marks · `model_unofficial`

### Part a)

Two outcomes of a database transaction are: (1) COMMIT — the transaction completes successfully; all its changes are made permanent (durable) in the database and its locks are released. (2) ROLLBACK/ABORT — the transaction fails or is cancelled; all changes made by the transaction are undone so the database is restored to the state before the transaction started, and its locks are released.

*4 marks*

### Part b)

Three problems that may occur without concurrency control: (1) Lost update — two transactions read the same data and one overwrites the other's update. (2) Uncommitted dependency (dirty read) — a transaction reads data written by another transaction that has not yet committed (and may roll back). (3) Inconsistent analysis (unrepeatable read) — a transaction reads the same data twice and gets different values because another transaction changed it in between.

*3 marks*

### Part c)

i) Transaction table for Schedule 1.0 (time runs left to right; each column is one operation in the given order):

| Time | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|------|---|---|---|---|---|---|---|---|---|----|----|----|
| T1   | R(X) |  | R(Y) | W(X) |  |  |  |  |  | R(A) |  |  |
| T2   |  | R(X) |  |  | R(Y) |  |  |  |  |  | W(Z) |  |
| T3   |  |  |  |  |  | R(Y) |  | R(A) |  |  |  | W(X) |
| T4   |  |  |  |  |  |  | W(A) |  | R(Z) |  |  |  |

ii) Precedence graph and serializability:

Conflicting operations (same data item, at least one write, different transactions), in schedule order:
- X: R1(X) before W1(X) (same transaction, ignored); R2(X) before W1(X) → T2 → T1; R2(X) before W3(X) → T2 → T3; W1(X) before W3(X) → T1 → T3.
- Y: R1(Y) before R2(Y) (read-read, no conflict); R1(Y) before R3(Y) (read-read, no conflict); R2(Y) before R3(Y) (read-read, no conflict).
- A: W4(A) before R3(A) → T4 → T3; W4(A) before R1(A) → T4 → T1.
- Z: R4(Z) before W2(Z) → T4 → T2.

Edges: T2→T1, T2→T3, T1→T3, T4→T3, T4→T1, T4→T2.

ASCII precedence graph:

        T4
       / | \
      v  v  v
     T1  T2  T3
      \  /   ^
       v v   /
        T3--/

(more precisely: T4→T1, T4→T2, T4→T3, T2→T1, T2→T3, T1→T3)

There is no cycle in this graph (T4 is a source; T3 is a sink; order T4, T2, T1, T3 is a topological order). Therefore Schedule 1.0 is conflict-serializable, and it is equivalent to the serial schedule T4, T2, T1, T3.

*9 marks*

### Part d)

Two tools/facilities needed for recovery and how recovery is done:
1) Backup (database backup facility, e.g. RMAN/export dump): a previous consistent copy of the database or affected data files is restored, replacing the corrupted block/file.
2) Transaction log / redo log and undo (archive log) facility: after restoring the backup, the redo log is applied (roll forward) to redo committed transactions and the undo information is used to roll back uncommitted transactions, bringing the database to a consistent state.
(Alternatively: DBCC/DBMS recovery utilities or the flashback facility can be used to recover the corrupted block.)

*4 marks*

**Marking points**

- 1 mark: part (a) — correct explanation of COMMIT outcome (changes made permanent/durable).
- 1 mark: part (a) — correct explanation of ROLLBACK/ABORT outcome (changes undone, database restored).
- 2 marks: part (a) — clarity/completeness of the two explanations (1 mark each).
- 1 mark: part (b) — lost update identified.
- 1 mark: part (b) — uncommitted dependency/dirty read identified.
- 1 mark: part (b) — inconsistent analysis/unrepeatable read identified.
- 2 marks: part (c)(i) — correct transaction table with T1–T4 rows and operations placed in correct time order.
- 2 marks: part (c)(ii) — correct identification of conflicting operations.
- 2 marks: part (c)(ii) — correct precedence graph edges (T2→T1, T2→T3, T1→T3, T4→T3, T4→T1, T4→T2).
- 2 marks: part (c)(ii) — correct drawing of the precedence graph.
- 1 mark: part (c)(ii) — correct conclusion on serializability (no cycle → serializable) with equivalent serial order.
- 1 mark: part (d) — one correct tool/facility named (backup or log).
- 1 mark: part (d) — second correct tool/facility named.
- 2 marks: part (d) — correct explanation of how recovery is done using the tools (restore backup + apply redo/undo logs).

## QUESTION 4

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

A centralized database: one central database (and DBMS) stored at a single node/site of the network; all other nodes (terminals/clients) have no database of their own and send all requests over the communication network to that central node, which processes them and returns the results.

ASCII concept diagram:

   +-----------+   +-----------+   +-----------+
   | Terminal1 |   | Terminal2 |   | Terminal3 |   (clients / user nodes)
   +-----+-----+   +-----+-----+   +-----+-----+
         |               |               |
         +---------------+---------------+
                         |  communication network
                         |
                 +-------+--------+
                 |  CENTRAL NODE  |
                 |  +----------+  |
                 |  |   DBMS   |  |
                 |  +----------+  |
                 |  | DATABASE |  |
                 |  +----------+  |
                 +----------------+

Key features to show: single database copy, single controlling DBMS, all data/processing at the central node, remote nodes only request/display data.

*3 marks*

### Part b)

Homogeneous DDBMS: all sites run the same DBMS product (same vendor/version) and use the same data model, schema and query language; communication and integration are simple because every node 'speaks the same language'. Example: every site runs the same Oracle/MySQL release.

Heterogeneous DDBMS: sites run different DBMS products (different vendors, different data models, different query languages); the system needs extra translation/middleware (gateways, wrappers, multi-database query processor) to let the different local DBMSs interoperate, so design, query processing and transaction management are more complex and less efficient.

Summary table:
| Aspect | Homogeneous | Heterogeneous |
|---|---|---|
| DBMS at each site | Same DBMS product/version | Different DBMS products |
| Data model / language | Same | May differ |
| Complexity | Lower | Higher (needs translation layer) |
| Integration/communication | Easy, direct | Difficult, via gateways/middleware |
| Performance/overhead | Better | Extra overhead from translation |

*4 marks*

### Part c)

Any THREE of the DDBMS transparencies:
1. Fragmentation transparency – the user is unaware that a relation has been horizontally/vertically fragmented.
2. Replication transparency – the user is unaware that copies of data are stored at several sites.
3. Location (distribution) transparency – the user does not need to know at which site the data is stored.
4. Network transparency – the user is unaware of the communication network details.
5. DBMS (heterogeneity) transparency – the user is unaware of the different DBMSs used at the sites.
6. Performance/transaction transparency – the user is unaware of how queries/transactions are executed and kept consistent across sites.

*3 marks*

### Part d)

i) Horizontal fragmentation (horizontal partitioning) of PRODUCT, defined by the predicate on PROD_TYPE. Each fragment holds all columns but only the rows of one product type:
PRODUCT_H = σ(PROD_TYPE='Healthcare')(PRODUCT)
PRODUCT_F = σ(PROD_TYPE='Food')(PRODUCT)
PRODUCT_E = σ(PROD_TYPE='Electronic')(PRODUCT)
(These fragments are complete and disjoint, so the original relation can be reconstructed by union.)

ii) Relational algebra for the horizontal fragmentation of PRODUCT:
PRODUCT_H = σ PROD_TYPE = 'Healthcare' (PRODUCT)
PRODUCT_F = σ PROD_TYPE = 'Food' (PRODUCT)
PRODUCT_E = σ PROD_TYPE = 'Electronic' (PRODUCT)
Reconstruction: PRODUCT = PRODUCT_H ∪ PRODUCT_F ∪ PRODUCT_E

iii) BOOK_PROD cannot be fragmented on PROD_TYPE directly (it has no PROD_TYPE column), so it is derived horizontal fragmentation (semi-join): each BOOK_PROD fragment is the set of BOOK_PROD tuples whose PROD_ID belongs to the corresponding PRODUCT fragment:
BOOK_PROD_H = BOOK_PROD ⋉ PRODUCT_H
BOOK_PROD_F = BOOK_PROD ⋉ PRODUCT_F
BOOK_PROD_E = BOOK_PROD ⋉ PRODUCT_E
(equivalently BOOK_PROD ⋉ (σ PROD_TYPE='Healthcare'(PRODUCT)), etc.)

iv) For each product type, join the BOOK_PROD fragment with its PRODUCT fragment, group by product, compute SUM(QUANTITY × PRICE) as the order price, and keep groups with sum < 5000. Using the printed operator notation (γ for grouping/aggregation):

Healthcare:
γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE)→TOTAL ( BOOK_PROD_H ⋈ PRODUCT_H )
  then σ TOTAL < 5000 of that result, i.e.
σ TOTAL < 5000 ( γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE)→TOTAL ( BOOK_PROD_H ⋈ PRODUCT_H ) )

Food:
σ TOTAL < 5000 ( γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE)→TOTAL ( BOOK_PROD_F ⋈ PRODUCT_F ) )

Electronic:
σ TOTAL < 5000 ( γ PROD_ID, PROD_NAME; SUM(QUANTITY*PRICE)→TOTAL ( BOOK_PROD_E ⋈ PRODUCT_E ) )

(If the sum is required per booking rather than per product, group by B_ID instead of PROD_ID; the structure of the expression is unchanged.)

*10 marks*

**Marking points**

- a) 1 mark: single central node drawn containing the database (and DBMS).
- a) 1 mark: multiple client/terminal nodes connected to the central node via a communication network.
- a) 1 mark: correct labelling showing all data/processing at the central site (no local data at clients).
- b) 1 mark: correct definition of homogeneous DDBMS (same DBMS/data model at all sites).
- b) 1 mark: correct definition of heterogeneous DDBMS (different DBMS/data models at sites).
- b) 1 mark: at least two valid points of difference (e.g. complexity, need for translation/middleware).
- b) 1 mark: clear, correct comparison (table or paired statements) covering integration/performance.
- c) 1 mark: fragmentation transparency correctly named/explained.
- c) 1 mark: replication transparency correctly named/explained.
- c) 1 mark: location (or network/DBMS/transaction) transparency correctly named/explained.
- d i) 1 mark: identifies horizontal fragmentation.
- d i) 1 mark: justifies by the PROD_TYPE predicate (rows split by product type).
- d ii) 1 mark: correct selection operator σ used.
- d ii) 1 mark: correct predicate PROD_TYPE = 'Healthcare'/'Food'/'Electronic' for each fragment.
- d ii) 1 mark: all three fragments shown (and/or union reconstruction) correctly.
- d iii) 1 mark: identifies derived horizontal fragmentation.
- d iii) 1 mark: correct semi-join with the PRODUCT fragments (BOOK_PROD ⋉ PRODUCT_x).
- d iv) 1 mark: correct join of BOOK_PROD fragment with matching PRODUCT fragment for each type.
- d iv) 1 mark: correct aggregation SUM(QUANTITY*PRICE) grouped per product.
- d iv) 1 mark: correct selection σ TOTAL < 5000 applied to the aggregated result for each type.

## QUESTION 5

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

ERD (entities, attributes, relationships, cardinalities, modalities):

Entities and attributes (PK underlined with *, FK marked):
1. STAFF (StaffID*, StaffName, StaffEmail, StaffPhone, Department, Position)
2. COURSE (CourseID*, CourseTitle, CourseType {Technical, Non-Technical}, DurationHours, CourseFee)
3. TRAINING_APPLICATION (ApplicationID*, ApplicationDate, ApprovalStatus {Approved, Rejected, Pending}, ApprovalDate, Remarks; FK StaffID, CourseID, ManagerID)
4. EXTERNAL_COMPANY (CompanyID*, CompanyName, CompanyAddress, ContactPerson, ContactPhone)

Relationships:
- APPLIES (STAFF — TRAINING_APPLICATION): binary 1:N. One staff can make many applications; each application is made by exactly one staff. Staff side: cardinality 1, modality partial (a staff may have zero applications). Application side: cardinality N, modality total (every application must belong to a staff).
- FOR (TRAINING_APPLICATION — COURSE): binary M:N resolved through the application entity; effectively one course can appear in many applications and each application is for exactly one course. Course side: cardinality 1, modality partial (a course may have no applications yet). Application side: cardinality N, modality total.
- APPROVES (STAFF as Manager — TRAINING_APPLICATION): binary 1:N. One manager (who is a staff) can approve/reject many applications; each application is approved/rejected by exactly one manager. Manager side: cardinality 1, modality partial (a staff member who is not a manager approves none). Application side: cardinality N, modality total.
- MANAGES (STAFF as Manager — STAFF as Subordinate): unary 1:N. One manager supervises many staff; each staff has exactly one manager. Manager side: cardinality 1, modality partial (top manager has no manager). Subordinate side: cardinality N, modality total.
- COOPERATES_WITH (COURSE — EXTERNAL_COMPANY): binary 1:N for technical courses only. One external company can cooperate on many technical courses; each technical course is linked to exactly one external company. Company side: cardinality 1, modality partial (a company may have no course yet). Course side: cardinality N, modality partial overall because non-technical courses have no company (total only within the Technical subtype).

Supertype/subtype:
- COURSE is a supertype with subtypes TECHNICAL_COURSE and NON_TECHNICAL_COURSE (disjoint, total specialization). TECHNICAL_COURSE inherits CourseID and has relationship COOPERATES_WITH to EXTERNAL_COMPANY. NON_TECHNICAL_COURSE has no extra relationship.

ASCII diagram:

STAFF (StaffID*, StaffName, ...)
  |1            |1 (manager)
  |             |
  |N            |N
TRAINING_APPLICATION (ApplicationID*, ApplicationDate, ApprovalStatus, ...)
  |N
  |
  |1
COURSE (CourseID*, CourseTitle, CourseType, DurationHours)
  |
  +-- TECHNICAL_COURSE --N-- COOPERATES_WITH --1-- EXTERNAL_COMPANY (CompanyID*, CompanyName, ...)
  +-- NON_TECHNICAL_COURSE

Unary MANAGES: STAFF (manager 1) ---- manages ---- (N subordinate) STAFF

Legend: 1 = one, N = many; total participation shown by double line in a full diagram (application side of APPLIES, FOR, APPROVES and subordinate side of MANAGES are total; staff/manager/course/company sides are partial).

*12 marks*

### Part b)

Example aggregated report for the manager: a Training Application Summary report that, for each course (or for each staff member the manager supervises), shows the total number of training applications, the number approved, the number rejected and the number still pending, together with the total training hours requested. For example: 'For each course, list CourseID, CourseTitle, COUNT(ApplicationID) AS TotalApplications, SUM(CASE WHEN ApprovalStatus='Approved' THEN 1 ELSE 0 END) AS Approved, SUM(CASE WHEN ApprovalStatus='Rejected' THEN 1 ELSE 0 END) AS Rejected, SUM(CASE WHEN ApprovalStatus='Pending' THEN 1 ELSE 0 END) AS Pending, and SUM(DurationHours) AS TotalHours.' This is an aggregated (GROUP BY) report that helps the manager monitor training progress against the 40-hour annual requirement.

*2 marks*

### Part c)

Chosen binary relationship: APPLIES between STAFF and TRAINING_APPLICATION.

Cardinality: 1:N (one-to-many). One STAFF member can submit many TRAINING_APPLICATION records, but each TRAINING_APPLICATION is submitted by exactly one STAFF member.

Participation (modality):
- STAFF side: partial participation. A staff member may exist in the database without having submitted any training application (e.g., a newly hired staff member).
- TRAINING_APPLICATION side: total participation. Every training application must be linked to exactly one staff member; an application cannot exist without an applicant.

In ERD notation: the STAFF entity is connected to APPLIES with cardinality 1 and a single line (partial); the TRAINING_APPLICATION entity is connected with cardinality N and a double line (total).

*6 marks*

**Marking points**

- 1 mark: Correct identification of STAFF entity with suitable attributes and primary key.
- 1 mark: Correct identification of COURSE entity with suitable attributes and primary key.
- 1 mark: Correct identification of TRAINING_APPLICATION entity (associative entity resolving M:N between staff and course) with suitable attributes and primary key.
- 1 mark: Correct identification of EXTERNAL_COMPANY entity with suitable attributes and primary key.
- 1 mark: Correct supertype/subtype representation of COURSE into TECHNICAL_COURSE and NON_TECHNICAL_COURSE (disjoint, total).
- 1 mark: APPLIES relationship between STAFF and TRAINING_APPLICATION with correct 1:N cardinality.
- 1 mark: Correct participation/modality shown for APPLIES (staff partial, application total).
- 1 mark: APPROVES relationship between STAFF (manager) and TRAINING_APPLICATION with correct 1:N cardinality and participation.
- 1 mark: Unary MANAGES relationship on STAFF (manager–subordinate) with correct 1:N cardinality and participation.
- 1 mark: COOPERATES_WITH relationship between TECHNICAL_COURSE and EXTERNAL_COMPANY with correct cardinality and participation.
- 1 mark: All relationships labelled and cardinalities/modalities clearly indicated on the diagram.
- 1 mark: Overall diagram clarity, correct use of ERD notation (entities, attributes, keys, relationships, cardinality, modality).
- 1 mark (b): Identification of a valid aggregated report (e.g., counts of approved/rejected/pending applications per course or per staff).
- 1 mark (b): Clear description of the aggregated columns/measures (COUNT, SUM of hours, GROUP BY).
- 1 mark (c): Correct choice of one binary relationship from the ERD.
- 1 mark (c): Correct statement of cardinality (e.g., 1:N) for the chosen relationship.
- 1 mark (c): Correct explanation of cardinality meaning in business terms.
- 1 mark (c): Correct statement of participation/modality on one side (partial or total).
- 1 mark (c): Correct statement of participation/modality on the other side.
- 1 mark (c): Consistent use of ERD notation (single/double line) matching the stated participation.
