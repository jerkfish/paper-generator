# ICT502 — Seed 11 marking scheme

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

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

| Facility | Purpose | What it records or provides |
|---|---|---|
| Backup (dump) | Periodic copy of the database kept on offline/secure storage. | The base from which recovery starts. |
| Transaction log / journal | Append-only record of every transaction's start, reads, writes (before- and after-images), and commit/abort. | Used to redo committed work and undo uncommitted work. |
| Checkpoint facility | Periodically forces log records and modified buffers to disk and records a checkpoint. | Limits how far back recovery must scan and which transactions must be redone/undone. |

An equally acceptable answer is a recovery manager with UNDO/REDO procedures, and the DBMS restart/recovery subsystem that applies them.

*6 marks*

### Part b)

### i) Final value of X

| Variable | Value in the schedule | Correct value |
|---|---:|---:|
| X | 100 | 120 |

No — the final value is not correct. The schedule leaves X = 100, but the correct value is X = 120.

### ii) The problem

| Aspect | Detail |
|---|---|
| Problem | Lost update (write–write conflict). |
| Cause | Transaction 2 reads X before Transaction 1's update is committed, and Transaction 1's Write X (X = 220) is overwritten by Transaction 2's Write X (X = 100). |
| Consequence | Transaction 1's update is lost; the schedule is not serializable (equivalent to neither T1→T2 nor T2→T1) and violates isolation. |

### iii) Ideal solution

Use concurrency control by locking with two-phase locking (2PL):

| Rule | Effect |
|---|---|
| T1 obtains an exclusive lock (X-lock) on X before writing and holds it until commit. | T2 cannot read or write X while T1 holds the lock. |
| T2 requests a shared lock (S-lock) to read X and an X-lock to write X, and waits until T1 releases its lock at commit. | The schedule becomes serializable (equivalent to T1 then T2) and the lost update is prevented. |

An equivalent answer is to make the schedule serial: run T1 completely, then T2.

### iv) Rewritten schedule using 2PL

| Time | Transaction 1 | Transaction 2 |
|---:|---|---|
| 1 | Start | — |
| 2 | X-lock(X) | — |
| 3 | Read X | — |
| 4 | X = X + 20 (= 220) | — |
| 5 | Write X | — |
| 6 | Commit / Unlock(X) | — |
| 7 | — | Start |
| 8 | — | S-lock(X) (or X-lock(X)) |
| 9 | — | Read X (= 220) |
| 10 | — | X = X − 100 (= 120) |
| 11 | — | Write X |
| 12 | — | Commit / Unlock(X) |

Final value: **X = 120**.

```mermaid
%% caption: Serial T1-then-T2 execution under 2PL
flowchart LR
  T1["T1: lock X<br/>X = 220<br/>commit"] --> T2["T2: lock X<br/>X = 120<br/>commit"]
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  class T1,T2 txn
```

*14 marks*

**Marking points**

- 1 mark: backup/dump facility explained
- 1 mark: transaction log/journal (before- and after-images) explained
- 1 mark: checkpoint facility explained
- 1 mark: recovery manager / UNDO-REDO procedures explained
- 1 mark: purpose of each facility linked to restoring the damaged database
- 1 mark: overall coherence of the three facilities (any three distinct facilities)
- b i) 1 mark: states the value is incorrect
- b i) 1 mark: shows correct computation 200 + 20 - 100
- b i) 1 mark: correct value X = 120
- b ii) 1 mark: identifies lost update / write–write conflict
- b ii) 1 mark: explains T2 overwrites T1's update / schedule not serializable
- b iii) 1 mark: names two-phase locking (or serial execution)
- b iii) 1 mark: explains locks held until commit / T2 waits for T1
- b iv) 1 mark: T1 starts and obtains lock on X
- b iv) 1 mark: T1 reads X = 200
- b iv) 1 mark: T1 computes and writes X = 220
- b iv) 1 mark: T1 commits and releases lock
- b iv) 1 mark: T2 starts after T1 commit, obtains lock, reads X = 220
- b iv) 1 mark: T2 computes and writes X = 120
- b iv) 1 mark: T2 commits; final X = 120 shown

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

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

Entities, attributes, relationships (with cardinality/modality) and the resulting ERD.

ENTITIES AND ATTRIBUTES (PK underlined, FK marked):
1. TEAM — TeamID (PK), TeamName, TeamCity, CoachName, ContactNo
2. PLAYER — PlayerID (PK), PlayerName, Age, Birthplace, Position, TeamID (FK to TEAM)
3. MATCH — MatchID (PK), MatchDate, MatchVenue, HomeScore, AwayScore, ResultComment, WinningTeamID (FK to TEAM)
4. REFEREE — RefereeID (PK), RefereeName, RefereeGrade, ContactNo
5. MATCH_REFEREE (associative entity resolving M:N) — MatchID (PK, FK to MATCH), RefereeID (PK, FK to REFEREE), Designation (e.g. Centre Referee, Assistant Referee 1, Assistant Referee 2, Fourth Official)

RELATIONSHIPS:
R1 TEAM (1) —— has —— (M) PLAYER
   One team has many players; each player belongs to exactly one team.
   Cardinality: 1:M (Team side 1, Player side M).
   Modality: Team side partial (a team may exist with no player yet recorded); Player side mandatory (every player must belong to a team).

R2 TEAM (1) —— plays as home / away in —— (M) MATCH  (two participating teams)
   Each match involves exactly two teams; a team plays many matches.
   Cardinality: M:N between TEAM and MATCH, resolved by the two roles HomeTeam and AwayTeam (both FKs to TEAM in MATCH).
   Modality: Match side mandatory (every match must have exactly two participating teams); Team side partial (a team may not yet have played a match).

R3 TEAM (1) —— wins —— (M) MATCH
   Each match has exactly one winning team; a team can win many matches.
   Cardinality: 1:M (Team 1, Match M).
   Modality: Match side mandatory (every match must have a winning team — for a draw the winner is decided on penalties and the penalty score is recorded in ResultComment); Team side partial (a team may win no match).

R4 MATCH (M) —— officiated by —— (N) REFEREE, via MATCH_REFEREE
   Each match has a few (many) referees; one referee takes part in many matches; the designation can differ per match, so Designation is an attribute of the relationship (stored in MATCH_REFEREE).
   Cardinality: M:N.
   Modality: Match side mandatory (every match must have at least one/few referees); Referee side mandatory (every referee assignment must reference a match and a referee).

ASCII ERD:

  TEAM (TeamID PK, TeamName, TeamCity, CoachName, ContactNo)
    |1                         |1                    |1
    | has                     | home/away          | wins
    |M                         |M                    |M
  PLAYER                    MATCH                 MATCH
  (PlayerID PK,             (MatchID PK,          (WinningTeamID FK)
   PlayerName, Age,          MatchDate, MatchVenue,
   Birthplace, Position,     HomeScore, AwayScore,
   TeamID FK)                ResultComment,
                             HomeTeamID FK,
                             AwayTeamID FK,
                             WinningTeamID FK)
                                  |M
                                  | officiated by (Designation)
                                  |N
                             REFEREE
                             (RefereeID PK, RefereeName,
                              RefereeGrade, ContactNo)

  MATCH_REFEREE (MatchID PK/FK, RefereeID PK/FK, Designation)

Note: the M:N MATCH–REFEREE relationship is shown resolved through MATCH_REFEREE so that Designation (which changes per match) is correctly placed on the relationship.

*14 marks*

### Part b)

A sample result set joining MATCH with TEAM twice (home and away) to show participating teams, score and result comment. Example rows (illustrative data):

MatchID | MatchDate  | HomeTeam        | AwayTeam        | Score | ResultComment
M01     | 2024-01-10 | Melaka United   | MBMB FC         | 2-1   | Melaka United won in normal time
M02     | 2024-01-12 | Hang Tuah FC    | Melaka United   | 1-1   | Draw; penalty 4-3 to Hang Tuah FC
M03     | 2024-01-15 | MBMB FC         | Hang Tuah FC    | 0-3   | Hang Tuah FC won comfortably

SQL used to extract it:
SELECT m.MatchID, m.MatchDate,
       h.TeamName AS HomeTeam,
       a.TeamName AS AwayTeam,
       CONCAT(m.HomeScore,'-',m.AwayScore) AS Score,
       m.ResultComment
FROM MATCH m
JOIN TEAM h ON m.HomeTeamID = h.TeamID
JOIN TEAM a ON m.AwayTeamID = a.TeamID;

*4 marks*

### Part c)

Indexes on non-primary key columns are important because queries frequently filter, join or sort on those columns (e.g. TeamName, MatchDate, PlayerName). Without an index the DBMS must perform a full table scan, which is slow as data grows. A suitable index on such columns speeds up SELECT ... WHERE, JOIN and ORDER BY operations and can enforce uniqueness where required. The trade-off is extra storage and slower INSERT/UPDATE/DELETE because the index must be maintained, so indexes should be chosen for columns used often in search and join conditions.

*2 marks*

**Marking points**

- a: 2 marks — correct identification of the four entities TEAM, PLAYER, MATCH, REFEREE
- a: 2 marks — correct primary keys and appropriate attributes for each entity
- a: 2 marks — TEAM–PLAYER 1:M relationship with correct cardinality and modality
- a: 2 marks — MATCH–TEAM two participating teams (home/away) correctly modelled
- a: 2 marks — winning team relationship (1:M) with mandatory modality on match side and draw/penalty handling in ResultComment
- a: 2 marks — MATCH–REFEREE M:N relationship resolved with Designation as relationship attribute
- a: 2 marks — correct notation, FKs and overall completeness/legibility of the ERD
- b: 2 marks — correct join of MATCH to TEAM twice to show both participating teams
- b: 1 mark — score shown
- b: 1 mark — result comment shown
- c: 1 mark — explains that non-PK columns are used in search/join/sort and indexing avoids full table scans (faster retrieval)
- c: 1 mark — notes the trade-off (storage/maintenance cost, slower writes) or uniqueness enforcement
