# ICT502 — Seed 19 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

SQL:
SELECT PID, PNAME, PMANUFACTDATE, PEXPIRYDATE
FROM PRODUCTS
WHERE PEXPIRYDATE < PMANUFACTDATE + INTERVAL '1 year';

Relational algebra:
π PID, PNAME, PMANUFACTDATE, PEXPIRYDATE (σ PEXPIRYDATE < PMANUFACTDATE + '1 year' (PRODUCTS))

*3 marks*

### Part b)

SQL:
SELECT S.SNAME
FROM STAFFS S
WHERE S.SSEX = 'Male'
  AND NOT EXISTS (SELECT * FROM SALES SL WHERE SL.SID = S.SID);

Relational algebra:
π SNAME (σ SSEX = 'Male' (STAFFS)) − π SNAME (σ SSEX = 'Male' (STAFFS) ⋈ SALES)

*5 marks*

### Part c)

SQL:
SELECT C.CNAME, COUNT(SL.SLID) AS ORDER_COUNT
FROM CUSTOMERS C
JOIN SALES SL ON SL.CID = C.CID
WHERE SL.SLDATE >= DATE '2023-01-01'
  AND SL.SLDATE < DATE '2024-01-01'
GROUP BY C.CID, C.CNAME;

Relational algebra (using aggregation γ):
CNAME γ COUNT(SLID) (σ SLDATE ≥ '2023-01-01' ∧ SLDATE < '2024-01-01' (CUSTOMERS ⋈ SALES))

*5 marks*

### Part d)

SQL:
SELECT S.SNAME, SUM(P.PPRICE * SP.SPQUANTITY) AS TOTAL_SALES
FROM STAFFS S
JOIN SALES SL ON SL.SID = S.SID
JOIN SALES_PRODUCTS SP ON SP.SLID = SL.SLID
JOIN PRODUCTS P ON P.PID = SP.PID
GROUP BY S.SID, S.SNAME;

Relational algebra (using aggregation γ):
SNAME γ SUM(PPRICE × SPQUANTITY) (STAFFS ⋈ SALES ⋈ SALES_PRODUCTS ⋈ PRODUCTS)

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

## QUESTION 3

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

i) Serial execution T1, T3, T2 starting from initial balance X = 200:

T1: Read X (200); X = X - 50 = 150; Write X (150); Commit. Balance = 150.
T3: Read X (150); X = X + 100 = 250; Write X (250); Commit. Balance = 250.
T2: Read X (250); X = X * 2 = 500; Write X (500); Commit. Balance = 500.

New balance of X = 500.

ii) The balance in Schedule 1.0 is 400, whereas the serial result is 500, so they differ. The problem is the lost update problem (a concurrency anomaly caused by uncontrolled interleaving; T2 reads X before T1's update is committed and overwrites T1's update). Solution: enforce serializability using concurrency control, e.g. two-phase locking (2PL) — each transaction must acquire a shared lock before reading X and an exclusive lock before writing X, holding locks until commit (or use timestamp ordering / optimistic concurrency control).

iii) Rewritten schedule using two-phase locking (S = shared lock, X = exclusive lock):

Time | T1 | T2 | T3 | Balance X
1 | Start | | | 200
2 | S-lock(X); Read X (200) | Start | | 200
3 | | | Start; S-lock(X) waits (T1 holds lock) | 200
4 | X = X - 50 = 150; upgrade to X-lock(X); Write X | | waits | 150
5 | Commit; release locks | | acquires S-lock(X); Read X (150) | 150
6 | | S-lock(X) waits | X = X + 100 = 250; upgrade to X-lock; Write X | 250
7 | | waits | Commit; release locks | 250
8 | | acquires S-lock(X); Read X (250) | | 250
9 | | X = X * 2 = 500; upgrade to X-lock; Write X | | 500
10 | | Commit; release locks | | 500

Final balance = 500, matching the serial result; no lost update occurs.

*12 marks*

### Part b)

Completed Table 1 (based on Figure 1 timeline: T1 starts before checkpoint and finishes before failure; T2 starts before checkpoint and finishes before failure; T3 ends before checkpoint; T4 starts after checkpoint and finishes before failure; T5 starts before checkpoint and does not finish):

Transaction | Situation | Immediate Update | Deferred Update
T1 | Starts before checkpoint, finished before failure | Do nothing | Do nothing
T2 | Starts before checkpoint, finished before failure | Do nothing | Do nothing
T3 | Ends before checkpoint | Do nothing | Do nothing
T4 | Starts after checkpoint, finished before failure | Do nothing | Do nothing
T5 | Starts before checkpoint, did not finish | Undo (rollback) T5 using before-images | Do nothing (T5 never committed, so no redo needed)

So the missing cells are:
(i) Starts before checkpoint, finished before failure
(ii) Starts after checkpoint, finished before failure
(iii) Do nothing
(iv) Do nothing
(v) Do nothing
(vi) Undo (rollback) T5
(vii) Do nothing
(viii) Do nothing

*8 marks*

**Marking points**

- a i) 1 mark: correct serial order T1 then T3 then T2 applied to initial balance 200
- a i) 1 mark: T1 computes 200 - 50 = 150 and commits
- a i) 1 mark: T3 computes 150 + 100 = 250 and commits
- a i) 1 mark: T2 computes 250 * 2 = 500 and commits; final balance 500
- a ii) 1 mark: identifies that Schedule 1.0 balance (400) differs from serial balance (500)
- a ii) 1 mark: names the problem as lost update
- a ii) 1 mark: suggests a valid solution (e.g. two-phase locking / serializable concurrency control)
- a iii) 1 mark: uses locking (or equivalent) consistently in rewritten schedule
- a iii) 1 mark: T1 acquires lock, reads/writes X, commits and releases before T3 proceeds
- a iii) 1 mark: T3 waits for T1, then reads/writes X and commits
- a iii) 1 mark: T2 waits for T3, then reads/writes X and commits
- a iii) 1 mark: final balance in rewritten schedule is 500 and schedule is serializable
- b 1 mark: T1 situation = starts before checkpoint, finished before failure
- b 1 mark: T1 immediate update = Do nothing
- b 1 mark: T1 deferred update = Do nothing
- b 1 mark: T2 situation = starts before checkpoint, finished before failure (immediate update Do nothing)
- b 1 mark: T4 situation = starts after checkpoint, finished before failure
- b 1 mark: T4 immediate update = Do nothing
- b 1 mark: T4 deferred update = Do nothing
- b 1 mark: T5 immediate update = Undo/rollback T5 (deferred update Do nothing)

## QUESTION 4

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

The query decomposition stage of a distributed query processor consists of four successive steps: (i) Analysis (lexical/syntactic analysis and semantic analysis of the query, producing a query tree), (ii) Normalization (rewriting the query into a normalized form, e.g. converting to conjunctive normal form and eliminating redundant predicates), (iii) Simplification (detecting and removing redundant/contradictory predicates and simplifying the query tree), and (iv) Restructuring (rewriting the query tree into an equivalent but more efficient form, e.g. pushing selections/projections down, converting to relational algebra). So the figure is completed as: (i) Analysis, (ii) Normalization, (iii) Simplification, (iv) Restructuring.

*4 marks*

### Part b)

Shared nothing is a parallel DBMS architecture in which each processing node (processor) has its own private memory and its own private disk; nodes do not share memory or disk. Nodes communicate only by exchanging messages over an interconnection network. Each node runs its own copy of the DBMS and owns a disjoint portion (fragment) of the database; data is partitioned across nodes. Because there is no contention for shared memory or shared disk, the architecture scales well (near-linear speedup and scaleup) and is the basis of most modern parallel/distributed DBMSs. The trade-off is that query processing requires data redistribution and message passing, and the partitioning/placement of data is critical. ASCII illustration:

  +--------+   +--------+   +--------+
  | CPU1   |   | CPU2   |   | CPU3   |
  | MEM1   |   | MEM2   |   | MEM3   |
  | DISK1  |   | DISK2  |   | DISK3  |
  +---+----+   +---+----+   +---+----+
      |            |            |
      +----- interconnection network -----+

Each node: private CPU + private memory + private disk; only messages cross the network.

*4 marks*

### Part c)

In the reference architecture of a DDBMS, the Global Conceptual Schema (GCS) is the single, integrated, logical description of the entire distributed database — it is the union/integration of all local conceptual schemas and is defined once by the DDBMS administrator. It provides location and fragmentation transparency: users/applications see one global schema, and the GCS is mapped down through fragmentation and allocation schemas to the local conceptual schemas. In a federated multi-database system (FMDBS), there is no single global conceptual schema imposed on all participants; each component database retains its own local schema and autonomy. Instead, a federated schema (or a set of export/import schemas) is constructed by integrating only the portions of the local schemas that the participating databases agree to share. Thus the GCS in a DDBMS is global, centrally defined and covers the whole database, whereas in an FMDBS the equivalent schema is a partial, negotiated integration of autonomous local schemas, and local schemas may differ and evolve independently.

*4 marks*

### Part d)

i) Horizontal fragmentation of HOUSES by HOUSEPRICE into three fragments:

  HOUSES1 = σ(HOUSEPRICE ≥ 1000000)(HOUSES)
  HOUSES2 = σ(HOUSEPRICE ≥ 500000 ∧ HOUSEPRICE < 1000000)(HOUSES)
  HOUSES3 = σ(HOUSEPRICE < 500000)(HOUSES)

(Reconstruction: HOUSES = HOUSES1 ∪ HOUSES2 ∪ HOUSES3; the fragments are disjoint and complete.)

ii) Number of customers who bought houses priced RM1,000,000 and above:

  T1 = HOUSES1 ⋈ HOUSES.HOUSEID = SALES.HOUSEID SALES
  T2 = π(CUSTID)(T1)
  Result = ℱ COUNT(CUSTID)(T2)   [i.e. γ COUNT(CUSTID)(T2)]

Equivalently: Result = COUNT(π(CUSTID)(σ(HOUSEPRICE ≥ 1000000)(HOUSES) ⋈ SALES)).

Example data of the fragment HOUSES1 (illustrative values):

  HOUSEID | HOUSETYPE      | HOUSEAREA | HOUSEPRICE
  H001    | Studio Apartment | 650      | 1200000
  H002    | Studio Apartment | 700      | 1500000
  H003    | Penthouse        | 1200     | 2000000

Joining HOUSES1 with SALES on HOUSEID and projecting CUSTID gives the set of customers who bought houses ≥ RM1,000,000; counting that set gives the required number.

*8 marks*

**Marking points**

- 1 mark (a): Analysis stage identified (lexical/syntactic + semantic analysis).
- 1 mark (a): Normalization stage identified.
- 1 mark (a): Simplification stage identified.
- 1 mark (a): Restructuring stage identified.
- 1 mark (b): Definition — each node has private memory and private disk, no sharing.
- 1 mark (b): Communication only via interconnection network/messages; data partitioned across nodes.
- 1 mark (b): Advantages — scalability, near-linear speedup/scaleup, no contention.
- 1 mark (b): Disadvantages/trade-offs — message overhead, redistribution, partitioning critical (or correct diagram).
- 1 mark (c): DDBMS GCS is a single global integrated schema covering the whole database, centrally defined.
- 1 mark (c): DDBMS GCS provides transparency and maps to local conceptual schemas via fragmentation/allocation.
- 1 mark (c): FMDBS has no single global schema; local schemas and autonomy preserved.
- 1 mark (c): FMDBS uses a federated/export-import schema integrating only shared portions.
- 1 mark (d-i): Correct predicate for ≥ RM1,000,000 fragment.
- 1 mark (d-i): Correct predicate for ≥ RM500,000 and < RM1,000,000 fragment.
- 1 mark (d-i): Correct predicate for < RM500,000 fragment.
- 1 mark (d-i): Correct relational algebra σ notation for all three fragments (disjoint/complete).
- 1 mark (d-ii): Correct selection of HOUSES1 (σ HOUSEPRICE ≥ 1000000).
- 1 mark (d-ii): Correct join with SALES on HOUSEID.
- 1 mark (d-ii): Correct projection of CUSTID and COUNT aggregate.
- 1 mark (d-ii): Correct example data of the fragment shown.

## QUESTION 5

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

Two components of the database environment: (1) The DBMS (Database Management System) — the software that creates, processes and administers the database, providing data definition (DDL), data manipulation (DML), security, concurrency control, backup and recovery. (2) The database itself plus its users/application programs — the stored, integrated and shared collection of data together with the people who use it (end users, application programmers, DBA) and the application programs that access it. (Other acceptable components: data, procedures, hardware, people, DBA.)

*4 marks*

### Part b)

The 'E' in ETL stands for Extract. Extraction is the process of reading/collecting the relevant data from the source systems (operational databases, flat files, legacy systems, external sources) and pulling it into the data warehouse staging area. During extraction the data is identified, selected and copied from the sources, and basic checks are made (e.g. source identification, format, completeness) so that it can be passed on to the Transform and Load stages. It is important because the warehouse must gather data from many heterogeneous sources before it can be cleaned and integrated.

*3 marks*

### Part c)

i) A STAR SCHEMA (relational OLAP / ROLAP star model) is the most suitable model. Justification: the schema has clear transactional/event tables (SALES and DELIVERY) that record measures (SALESQUANTITY, DELQUANTITY) and are surrounded by descriptive dimension tables (BRANCH, PRODUCT, STATE, and date). A star schema places one central fact table linked by foreign keys to denormalized dimension tables, giving simple joins, fast query performance and easy summarization/aggregation for OLAP — exactly what Flipper Holdings needs to analyse sales and deliveries by branch, product, state and time. (A snowflake is also acceptable if STATE is kept as a separate dimension linked to BRANCH, but the star is simpler and preferred.)

ii) Star schema (ROLAP) for Flipper Holdings:

                 DIM_STATE
              (SID, SNAME, COUNTRY)
                     | 1
                     |
                     | M
   DIM_BRANCH ----< FACT_SALES >---- DIM_PRODUCT
(BRID, BRNAME,     (SALESID, BRID,     (PRID, PRNAME,
 BRADDRESS,        PRID, SID,          PRPRICE,
 BRPHONE,          SALESQUANTITY,      PRMANUFACTUREDDATE,
 BREMAIL, SID)     SALESDATE)          PREXPIRYDATE)
                          |
                          |
                    DIM_DATE
              (DATEKEY, DAY, MONTH, YEAR)

   DIM_BRANCH ----< FACT_DELIVERY >---- DIM_PRODUCT
                    (DELID, BRID, PRID,
                     SID, DELDATE,
                     DELQUANTITY)
                          |
                    DIM_DATE (DELDATE)

Description of the model:
- FACT_SALES: grain = one sales line; measures SALESQUANTITY; foreign keys BRID, PRID, SID, SALESDATE (date key).
- FACT_DELIVERY: grain = one delivery line; measures DELQUANTITY; foreign keys BRID, PRID, SID, DELDATE (date key).
- DIM_BRANCH (BRID): BRNAME, BRADDRESS, BRPHONE, BREMAIL, SID.
- DIM_PRODUCT (PRID): PRNAME, PRPRICE, PRMANUFACTUREDDATE, PREXPIRYDATE.
- DIM_STATE (SID): SNAME, COUNTRY.
- DIM_DATE (DATEKEY): day, month, year (derived from SALESDATE/DELDATE).
Cardinality: each dimension row relates to many fact rows (1:M from dimension to fact); each fact row relates to exactly one row in each dimension (M:1).

*9 marks*

### Part d)

Data mining application — Market basket analysis in retail. Example: a supermarket chain analyses millions of customer transaction records (items bought together on each receipt) using association rule mining. It discovers rules such as 'customers who buy bread and butter also buy milk 70% of the time'. The retailer uses these rules for product placement (put related items together), cross-selling/promotions, store layout and targeted coupons, increasing sales. This is a genuine data mining application because it automatically finds hidden patterns (associations) in large volumes of data that would not be obvious manually.

*4 marks*

**Marking points**

- 1 mark: correct identification/explanation of first database environment component (e.g. DBMS).
- 1 mark: role/function of first component explained.
- 1 mark: correct identification/explanation of second component (e.g. data/users/application programs).
- 1 mark: role/function of second component explained.
- 1 mark: E identified as Extract.
- 1 mark: extraction reads/collects data from source systems into staging area.
- 1 mark: purpose/importance of extraction (prepare heterogeneous source data for transform/load).
- 1 mark (c i): star schema (or acceptable snowflake) suggested.
- 1 mark (c i): justification — fact tables SALES/DELIVERY with measures surrounded by dimensions.
- 1 mark (c i): justification — simple joins/fast OLAP query performance.
- 1 mark (c ii): fact table(s) correctly identified with measures and foreign keys.
- 1 mark (c ii): BRANCH dimension with correct attributes/key.
- 1 mark (c ii): PRODUCT dimension with correct attributes/key.
- 1 mark (c ii): STATE dimension with correct attributes/key.
- 1 mark (c ii): DATE dimension included.
- 1 mark (c ii): correct 1:M cardinalities/relationships drawn between dimensions and facts.
- 1 mark (d): data mining application named with industry.
- 1 mark (d): concrete example of the mined pattern/rule.
- 1 mark (d): explanation of how the result is used.
- 1 mark (d): benefit/justification that it is data mining (hidden patterns in large data).
