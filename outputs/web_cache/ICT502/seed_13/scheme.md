# ICT502 — Seed 13 marking scheme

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

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

SQL:
SELECT *
FROM STUDENT
WHERE ST_REGISTERDATE <= ADD_MONTHS(SYSDATE, -24)
  AND ST_REGISTERDATE >= ADD_MONTHS(SYSDATE, -36);

Relational Algebra:
π_{ST_ID, ST_NAME, ST_PHONE, ST_REGISTERDATE, ST_ADDRESS}(
  σ_{ST_REGISTERDATE ≤ SYSDATE−24 months ∧ ST_REGISTERDATE ≥ SYSDATE−36 months}(STUDENT)
)

*6 marks*

### Part b)

SQL:
SELECT S.*
FROM STUDENT S
JOIN REPORT R ON S.ST_ID = R.ST_ID
JOIN SUBJECT J ON R.SUBJ_ID = J.SUBJ_ID
WHERE R.GRADE = 'A'
  AND J.SUBJ_NAME = 'Database Engineering'
  AND R.SEM_ID = '2018-JUN';

Relational Algebra:
π_{STUDENT.*}(
  σ_{GRADE='A' ∧ SUBJ_NAME='Database Engineering' ∧ SEM_ID='2018-JUN'}(
    STUDENT ⨝_{STUDENT.ST_ID=REPORT.ST_ID} REPORT ⨝_{REPORT.SUBJ_ID=SUBJECT.SUBJ_ID} SUBJECT
  )
)

*8 marks*

### Part c)

SQL:
SELECT SEM_ID, COUNT(DISTINCT ST_ID) AS NUM_REGISTERED_STUDENTS
FROM REPORT
GROUP BY SEM_ID
ORDER BY SEM_ID DESC;

Relational Algebra:
ℱ_{SEM_ID, COUNT(DISTINCT ST_ID) → NUM_REGISTERED_STUDENTS}(REPORT)
then sort by SEM_ID descending (τ_{SEM_ID DESC}).

*6 marks*

**Marking points**

- 1 mark (a): Correct identification that duration is measured from ST_REGISTERDATE to the current date.
- 1 mark (a): Correct lower bound condition ST_REGISTERDATE <= SYSDATE − 24 months (registered at least 2 years).
- 1 mark (a): Correct upper bound condition ST_REGISTERDATE >= SYSDATE − 36 months (registered at most 3 years).
- 1 mark (a): Both conditions combined with AND in a syntactically correct SQL SELECT.
- 1 mark (a): SELECT * (or all STUDENT attributes) to display all student details.
- 1 mark (a): Correct equivalent relational algebra selection/projection on STUDENT.
- 1 mark (b): STUDENT joined to REPORT on ST_ID.
- 1 mark (b): REPORT joined to SUBJECT on SUBJ_ID.
- 1 mark (b): Condition GRADE = 'A'.
- 1 mark (b): Condition SUBJ_NAME = 'Database Engineering'.
- 1 mark (b): Condition SEM_ID = '2018-JUN'.
- 1 mark (b): Projects all STUDENT details (S.* / all STUDENT attributes).
- 1 mark (b): Syntactically correct, runnable SQL overall.
- 1 mark (b): Correct equivalent relational algebra (joins + selection + projection).
- 1 mark (c): GROUP BY SEM_ID.
- 1 mark (c): COUNT of registered students (COUNT(ST_ID) or COUNT(DISTINCT ST_ID)).
- 1 mark (c): Correct SELECT list including SEM_ID and the count with an alias.
- 1 mark (c): ORDER BY SEM_ID DESC (latest semester first).
- 1 mark (c): Syntactically correct, runnable SQL overall.
- 1 mark (c): Correct equivalent relational algebra using grouping/aggregation ℱ and descending sort on SEM_ID.

## QUESTION 3

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

i) Recovery timeline (checkpoint at Time 7, crash at Time 12):

Time 1  T1 Start
Time 2  T1 Insert Staff row 20; T2 Start
Time 3  T2 Update Staff row 1 deptid 10->90
Time 4  T1 Commit; T3 Start
Time 5  T3 Update Staff row 5 salary 2000->3500
Time 6  T3 Commit
Time 7  *** CHECKPOINT *** (active at checkpoint: T2)
Time 8  T5 Start
Time 9  T5 Update Staff row 3 salary 3400->2100; T4 Start
Time 10 T4 Update Staff row 5 city Jasin->Tapah
Time 11 T4 Commit; T2 Update Staff row 34 deptid 20->10
Time 12 *** CRASH ***

After the crash the recovery manager examines the log from the checkpoint:
- Committed before/at checkpoint (T1, T3): no action needed.
- Committed after checkpoint (T4): REDO (its updates are re-applied).
- Active at crash, not committed (T2, T5): UNDO (their updates are rolled back).

ii) Immediate update: every update is written to the database as soon as it is made, so at the crash the database already holds T2's uncommitted values. Recovery UNDOes T2, restoring the old values:
- Row 1, deptid: value after crash = 10 (the old value; the 90 written at Time 3 is undone).
- Row 34, deptid: value after crash = 20 (the old value; the 10 written at Time 11 is undone).

iii) Justification: Under immediate update the buffer is flushed at each update, so uncommitted changes are physically in the database at failure time. T2 never committed (it was still active at the crash), so it is in the UNDO list. The recovery manager uses the before-images (Old values) in the log to roll T2 back: row 1 deptid is restored from 90 to 10 and row 34 deptid from 10 to 20. Hence both rows show their pre-transaction values after recovery.

*10 marks*

### Part b)

i) Transaction table for R1(A), W2(A), R3(B), W1(C), R4(C), W2(B), R3(A), W4(B), W3(C), W4(A):

Step | Transaction | Operation
1    | T1          | R(A)
2    | T2          | W(A)
3    | T3          | R(B)
4    | T1          | W(C)
5    | T4          | R(C)
6    | T2          | W(B)
7    | T3          | R(A)
8    | T4          | W(B)
9    | T3          | W(C)
10   | T4          | W(A)

ii) Precedence graph. Conflict edges (same data item, different transactions, at least one write, earlier operation first):
- A: R1(A) before W2(A) -> T1 -> T2; R1(A) before R3(A) -> T1 -> T3; R1(A) before W4(A) -> T1 -> T4; W2(A) before R3(A) -> T2 -> T3; W2(A) before W4(A) -> T2 -> T4; R3(A) before W4(A) -> T3 -> T4.
- B: R3(B) before W2(B) -> T3 -> T2; R3(B) before W4(B) -> T3 -> T4; W2(B) before W4(B) -> T2 -> T4.
- C: W1(C) before R4(C) -> T1 -> T4; W1(C) before W3(C) -> T1 -> T3.

ASCII precedence graph:

        T1
       / | \
      v  v  v
     T2  T3  T4
      \  ^  /
       v | v
        T3/T4

Edges: T1->T2, T1->T3, T1->T4, T2->T3, T2->T4, T3->T2, T3->T4.

Serializability: The graph contains a cycle T2 -> T3 -> T2 (from W2(A) before R3(A) and R3(B) before W2(B)), so the schedule is NOT conflict-serializable.

*10 marks*

**Marking points**

- a i) 1 mark: correct checkpoint position at Time 7 and crash at Time 12 on timeline
- a i) 1 mark: correct transaction states (T1, T3 committed before checkpoint; T4 committed after; T2, T5 active at crash)
- a i) 1 mark: correct REDO set (T4) and UNDO set (T2, T5)
- a i) 1 mark: timeline clearly shows recovery actions (redo/undo) after crash
- a ii) 1 mark: row 1 deptid = 10
- a ii) 1 mark: row 34 deptid = 20
- a ii) 1 mark: both values identified as old/before-image values
- a ii) 1 mark: correct values for both rows stated together
- a iii) 1 mark: explanation that immediate update writes uncommitted data to disk, so UNDO using before-images is required
- a iii) 1 mark: link to T2 being uncommitted at crash and restoration of old values
- b i) 1 mark: correct transaction table with all 10 operations assigned to correct transactions
- b i) 1 mark: table correctly ordered by step/time
- b ii) 1 mark: correct nodes T1, T2, T3, T4
- b ii) 1 mark: edge T1->T2
- b ii) 1 mark: edges T1->T3 and T1->T4
- b ii) 1 mark: edges T2->T3 and T2->T4
- b ii) 1 mark: edges T3->T2 and T3->T4
- b ii) 1 mark: correct graph drawn with all edges
- b ii) 1 mark: identification of cycle T2<->T3
- b ii) 1 mark: conclusion that schedule is not conflict-serializable

## QUESTION 4

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

The four blanks in Figure 1 (Query Processing) are: (i) Query (input to Query Decomposition); (ii) Query Optimisation (the stage that uses database statistics); (iii) Query Evaluation / Query Execution Plan (the optimised plan produced using statistics); (iv) Query Results (output of Runtime Query Execution).

*4 marks*

### Part b)

Two problems of a centralized database: (1) Single point of failure / poor reliability and availability — all data and processing sit on one site, so a crash or network loss makes the whole system unavailable and can lose data. (2) Bottleneck and poor scalability / high communication cost — all users and transactions contend for one server, so performance degrades as load and geographic spread grow, and remote users incur high communication delays and cost.

*4 marks*

### Part c)

i) Vertical fragmentation. The STAFF relation is split by columns (attributes) into a personal fragment and a work fragment, both sharing the key STAFFID so the original relation can be reconstructed by a join.

ii) Personal fragment: π(STAFFID, STAFFNAME, STAFFADDRESS, STAFFPHONE, STAFFEMAIL)(STAFF). Work fragment: π(STAFFID, STAFFSALARY, STAFFROLE, STAFFDEPT)(STAFF).

iii) Horizontal fragmentation (range/derived horizontal fragmentation on SALESDATE). The SALES relation is split by rows into three fragments according to the year ranges 2011–2015, 2016–2020 and 2021–2025.

iv) F1 = σ(SALESDATE ≥ '2011-01-01' ∧ SALESDATE ≤ '2015-12-31')(SALES)
F2 = σ(SALESDATE ≥ '2016-01-01' ∧ SALESDATE ≤ '2020-12-31')(SALES)
F3 = σ(SALESDATE ≥ '2021-01-01' ∧ SALESDATE ≤ '2025-12-31')(SALES)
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

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part )

ERD (entities, attributes, relationships with cardinality/modality):

ENTITIES
1. SWIMMER (SwimmerID PK, Name, DateOfBirth, Gender)
2. COMPETITION (CompetitionID PK, CompetitionName, StartDate, EndDate)
3. EVENT (EventID PK, EventName, Stroke, Distance, Gender)
4. ROUND (RoundID PK, RoundType {Heats/Semi-finals/Finals})
5. VENUE (VenueID PK, VenueName, Location, OwnershipType {Government/Private}, GovernmentAgencyName [nullable — only when government-owned])
6. RESULT (ResultID PK, Time, Ranking) — associative entity resolving Swimmer–Event–Round participation.

RELATIONSHIPS
R1 COMPETITION —(1)— contains —(M)— EVENT
   One competition consists of one or more events; each event belongs to exactly one competition.
   Cardinality: 1:M (Competition:Event). Modality: Competition optional (0) toward Event? No — a competition must have events: Event side mandatory (1); Event must belong to a competition: Competition side mandatory (1).
   Notation: COMPETITION |—< contains >—| EVENT  (1..M on Event side, 1..1 on Competition side).

R2 SWIMMER —(M)— participates in —(M)— EVENT, resolved by RESULT
   A swimmer may participate in many events; an event has many swimmers. M:N, resolved through RESULT.
   SWIMMER 1 —< RESULT >— 1 EVENT. Swimmer side: a result must have exactly one swimmer (mandatory 1); a swimmer may have zero or many results (optional 0..M). Event side: a result must reference exactly one event (mandatory 1); an event has one or more results (mandatory 1..M).

R3 ROUND —(1)— is recorded in —(M)— RESULT
   Each result is recorded for exactly one round (heats/semi-final/final); a round has many results.
   RESULT mandatory (1) toward ROUND; ROUND optional (0..M) toward RESULT.

R4 SWIMMER —(1)— is paired with —(1)— SWIMMER (training buddy, recursive/unary)
   Each swimmer is paired with exactly one other swimmer who is also a swimmer; a swimmer may be buddy to at most one swimmer.
   Cardinality 1:1 recursive. Modality: optional (0..1) on both ends (a swimmer may not yet have a buddy). Implemented as BuddyID FK in SWIMMER referencing SwimmerID.

R5 COMPETITION —(M)— is held at —(1)— VENUE
   A competition is held at exactly one venue; a venue may host zero or many competitions.
   COMPETITION mandatory (1) toward VENUE; VENUE optional (0..M) toward COMPETITION.

ASCII DIAGRAM

  SWIMMER (SwimmerID, Name, DOB, Gender, BuddyID FK)
     | 1            \ 1 (recursive buddy: 0..1 — 0..1)
     |               \
     | 0..M           SWIMMER (buddy)
     |
  RESULT (ResultID, Time, Ranking, SwimmerID FK, EventID FK, RoundID FK)
     | 1..M                    | 1..M
     |                         |
  EVENT (EventID, ...)     ROUND (RoundID, RoundType)
     | M
     |
     | 1
  COMPETITION (CompetitionID, ...)
     | M
     |
     | 1
  VENUE (VenueID, VenueName, Location, OwnershipType, GovernmentAgencyName)

Cardinality/modality summary:
- COMPETITION 1..1 —— 1..M EVENT
- SWIMMER 0..M —— 1..1 RESULT —— 1..M EVENT
- ROUND 0..M —— 1..1 RESULT
- SWIMMER 0..1 —— 0..1 SWIMMER (buddy)
- VENUE 0..M —— 1..1 COMPETITION

Note on venue: GovernmentAgencyName is a nullable attribute of VENUE, populated only when OwnershipType = 'Government' (a conditional/optional attribute).

*20 marks*

**Marking points**

- 2 marks: SWIMMER entity with PK and attributes Name, DateOfBirth, Gender
- 2 marks: COMPETITION and EVENT entities correctly identified with PKs
- 2 marks: 1:M relationship COMPETITION–EVENT with correct cardinality and modality
- 3 marks: RESULT associative entity resolving M:N SWIMMER–EVENT, carrying Time and Ranking, with correct cardinality/modality
- 2 marks: ROUND entity linked to RESULT with correct cardinality/modality
- 2 marks: recursive 1:1 training-buddy relationship on SWIMMER with correct cardinality/modality
- 2 marks: VENUE entity with 1:M relationship to COMPETITION and correct cardinality/modality
- 2 marks: conditional attribute GovernmentAgencyName on VENUE for government-owned venues
- 2 marks: overall ERD clarity — all entities, keys, relationships, cardinality and modality shown consistently
- 1 mark: reasonable assumptions for unspecified data stated
