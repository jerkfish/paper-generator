# ICT502 — Seed 16 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

Naïve users are end users who have little or no knowledge of the database or DBMS and interact with it only indirectly, through pre-written application programs, menus, forms or reports (e.g. a cashier entering a sale, a clerk printing a report). They do not write queries and are unaware of the underlying schema. Sophisticated users are end users with a good understanding of the database structure and the DBMS; they interact directly with the database by writing their own queries and reports using tools such as SQL, query languages or report generators (e.g. analysts, engineers, managers who query data themselves).

*4 marks*

### Part b)

i) The suitable ROLAP model is a star schema built on the relational tables. SALES is the fact table: its measures are the sale event (SLID, SLDATE) and its foreign keys SID, FID and STID link to the dimension tables. The dimension tables are STAFFS (staff who made the sale), FOODS (food sold) and STORES (store where the sale occurred). Each dimension has a surrogate/primary key that is referenced by the fact table, giving one central fact table surrounded by three denormalised dimension tables.

ii) ROLAP star schema (ASCII):

            STAFFS (SID, SNAME, SADDRESS, SEMAIL, SSALARY, SPHONE)
                                   | 1
                                   |
                                   | N
  FOODS (FID, FNAME, FPRICE, FDETAILS) --- N --- SALES (SLID, SLDATE, SID, FID, STID) --- N --- STORES (STID, STNAME, STADDRESS, STPHONE)

  - SALES is the fact table; PK = SLID; FKs = SID -> STAFFS, FID -> FOODS, STID -> STORES.
  - STAFFS, FOODS and STORES are dimension tables, each 1:N to SALES.
  - Measures/attributes of the fact: SLID, SLDATE (and the three FKs).

iii) No, the model in (ii) is a star schema, not a snowflake schema, because each dimension is a single flat (denormalised) table. It can be extended to a snowflake schema by normalising the dimensions into sub-dimensions, e.g.:

  - STORES -> STORE_ADDRESS (STADDRESS) and STORE_PHONE (STPHONE) sub-dimensions, or split address into street/city.
  - STAFFS -> STAFF_ADDRESS (SADDRESS) and STAFF_CONTACT (SEMAIL, SPHONE) sub-dimensions.
  - FOODS -> FOOD_DETAILS (FDETAILS) sub-dimension.

  Example snowflake:

  SALES (SLID, SLDATE, SID, FID, STID)
    SID -> STAFFS (SID, SNAME, SADDRESS_ID, SCONTACT_ID)
             SADDRESS_ID -> STAFF_ADDRESS (SADDRESS_ID, SADDRESS)
             SCONTACT_ID -> STAFF_CONTACT (SCONTACT_ID, SEMAIL, SPHONE)
    FID -> FOODS (FID, FNAME, FPRICE, FDETAILS_ID)
             FDETAILS_ID -> FOOD_DETAILS (FDETAILS_ID, FDETAILS)
    STID -> STORES (STID, STNAME, STADDRESS_ID, STPHONE_ID)
             STADDRESS_ID -> STORE_ADDRESS (STADDRESS_ID, STADDRESS)
             STPHONE_ID -> STORE_PHONE (STPHONE_ID, STPHONE)

  This produces a central fact table with normalised dimension hierarchies (snowflake).

*12 marks*

### Part c)

Data mining is the process of automatically discovering previously unknown, valid, potentially useful patterns, correlations, trends and rules from large volumes of data (often in a data warehouse) using techniques such as classification, clustering, association rule mining and prediction. Example in education: analysing student records (attendance, grades, LMS activity) to predict which students are at risk of failing or dropping out, or to find associations between study habits and performance, so that lecturers can intervene early.

*4 marks*

**Marking points**

- 1 mark: correct description of naïve users (indirect access via applications, little DB knowledge).
- 1 mark: example/role of naïve users.
- 1 mark: correct description of sophisticated users (direct access via SQL/query tools, good DB knowledge).
- 1 mark: example/role of sophisticated users.
- 1 mark (b i): identifies SALES as fact table.
- 1 mark (b i): identifies STAFFS, FOODS, STORES as dimension tables with correct FK links.
- 2 marks (b ii): correct fact table with PK SLID and FKs SID, FID, STID.
- 2 marks (b ii): three dimension tables drawn correctly with their keys.
- 2 marks (b ii): correct 1:N cardinalities/relationships between dimensions and fact table.
- 1 mark (b iii): states the model is not snowflake (it is star).
- 1 mark (b iii): justification that dimensions are flat/denormalised.
- 2 marks (b iii): correct extension into snowflake (normalised sub-dimensions for at least two dimensions).
- 1 mark (c): correct definition of data mining.
- 1 mark (c): mention of mining techniques/pattern discovery.
- 2 marks (c): valid education-industry example (e.g. predicting student performance/dropout).

## QUESTION 2

Source: `ICT502-2018-DEC` · 20 marks · `model_unofficial`

### Part a)

ALTER TABLE BRANCH
  MODIFY BRADDRESS VARCHAR(30);

ALTER TABLE BRANCH
  MODIFY BRCAPACITY NUMBER(5);

*2 marks*

### Part b)

INSERT INTO BRANCH (BRID, BRNAME, BRADDRESS, BRMANAGERNO)
VALUES (2288, 'JASIN BESTARI', 'NO 30, JALAN ILMU 2, BANDAR JASIN BESTARI, 77000, JASIN, MELAKA', 101);

*2 marks*

### Part c)

A COMMIT permanently saves the inserted row(s) to the database. Until a COMMIT is issued, the INSERT is part of an uncommitted transaction: the change is only visible to the current session, it holds locks on the affected rows/table, and it can still be rolled back or lost if the session terminates abnormally. COMMIT makes the change durable (survives failure), releases the locks, and makes the new data visible to other users/sessions.

*2 marks*

### Part d)

i) SQL:
SELECT *
FROM AGENT
WHERE AGID NOT IN (SELECT SUPERVISORID
                   FROM AGENT
                   WHERE SUPERVISORID IS NOT NULL);

Relational Algebra:
π AGID, AGNAME, AGPHONE, AGEMAIL, BRID, SUPERVISORID (AGENT) −
π AGID, AGNAME, AGPHONE, AGEMAIL, BRID, SUPERVISORID (AGENT ⋈ AGID = SUPERVISORID ρ S(AGENT))

(Equivalently: AGENT − π all AGENT attributes (AGENT ⋈ AGID = SUPERVISORID ρ S(AGENT)))

ii) SQL:
SELECT P.PRODNAME,
       (100 - NVL(SUM(BP.QUANTITY), 0)) AS TOTAL_ALLOWED_QUANTITY
FROM PRODUCT P
LEFT JOIN BOOK_PRODUCT BP ON P.PRODID = BP.PRODID
LEFT JOIN BOOKING B ON BP.BOOKID = B.BOOKID
     AND B.BOOKDATE = DATE '2018-08-22'
     AND B.AGID = (SELECT AGID FROM AGENT WHERE AGNAME = 'Yusof')
GROUP BY P.PRODID, P.PRODNAME;

Relational Algebra (allowed quantity per product for Yusof on 22 Aug 2018):
Let Y = π AGID (σ AGNAME = 'Yusof' (AGENT))
Let Q = π PRODID, QUANTITY (σ BOOKDATE = '22-08-2018' (BOOKING) ⋈ BOOK_PRODUCT ⋈ Y)
Result = π PRODNAME, (100 − SUM(QUANTITY)) (PRODUCT ⟕ PRODID Q)

iii) SQL:
SELECT B.*
FROM BRANCH B
JOIN AGENT A ON B.BRMANAGERNO = A.AGID
WHERE A.AGNAME = 'Aiman Tino';

Relational Algebra:
π BRID, BRNAME, BRADDRESS, BRMANAGERNO (BRANCH ⋈ BRMANAGERNO = AGID σ AGNAME = 'Aiman Tino' (AGENT))

iv) SQL:
SELECT A.AGID, A.AGNAME, A.AGPHONE, A.AGEMAIL, A.BRID, A.SUPERVISORID,
       NVL(TO_CHAR(B.BOOKID), 'No Booking Made') AS BOOKING_INFO
FROM AGENT A
LEFT OUTER JOIN BOOKING B ON A.AGID = B.AGID;

Relational Algebra:
AGENT ⟕ AGID = AGID BOOKING
(i.e. π AGENT.*, BOOKID, BOOKDATE, BOOKADDRESS, BOOKPRICE (AGENT ⟕ AGID = AGID BOOKING), with NULL booking attributes replaced by 'No Booking Made')

*14 marks*

**Marking points**

- a) 1 mark: ALTER TABLE BRANCH MODIFY BRADDRESS VARCHAR(30) (correct type and size)
- a) 1 mark: ALTER TABLE BRANCH MODIFY BRCAPACITY NUMBER(5) (correct type and size)
- b) 1 mark: correct INSERT INTO BRANCH with column list
- b) 1 mark: all four supplied values correct (2288, 'JASIN BESTARI', full address string, 101)
- c) 1 mark: COMMIT makes the inserted data permanent/durable in the database
- c) 1 mark: COMMIT ends the transaction / releases locks / makes data visible to other users (otherwise change can be rolled back or lost)
- d i) 1 mark: correct SQL using NOT IN / NOT EXISTS on SUPERVISORID (agent not appearing as supervisor)
- d i) 1 mark: correct relational algebra (set difference / anti-join on AGID = SUPERVISORID)
- d ii) 1 mark: identifies Yusof's AGID and filters BOOKDATE = 22 Aug 2018
- d ii) 1 mark: joins BOOKING, BOOK_PRODUCT and PRODUCT correctly
- d ii) 1 mark: SUM(QUANTITY) grouped per product
- d ii) 1 mark: computes allowed quantity as 100 − total booked (handles no-booking case)
- d ii) 1 mark: correct relational algebra equivalent (grouping/aggregation with outer join)
- d iii) 1 mark: correct join BRANCH to AGENT on BRMANAGERNO = AGID
- d iii) 1 mark: filter AGNAME = 'Aiman Tino'
- d iii) 1 mark: correct relational algebra (join + selection + projection of branch attributes)
- d iv) 1 mark: LEFT OUTER JOIN AGENT to BOOKING on AGID
- d iv) 1 mark: selects all agent details
- d iv) 1 mark: uses NVL/COALESCE/CASE to display 'No Booking Made' for NULL bookings
- d iv) 1 mark: correct relational algebra left outer join (⟕)

## QUESTION 3

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

The failure is a media/disk failure (non-volatile storage failure) — more precisely, the deposit transaction was not durably committed: the RM1,000 update was lost because the write of the updated page to disk failed (or the transaction aborted after the CDM accepted the cash), so the account balance on the database does not reflect the deposit. It is a transaction/system failure whose effects were not undone/redone correctly, i.e. the deposit was lost (lost update / failure with loss of the database update).

*3 marks*

### Part b)

i) Problems in Table 2.0:
(1) Lost update / dirty read (uncommitted dependency): Transaction 2 reads X and Y and updates X and Y while Transaction 1 is still running; Transaction 1 reads X before T2 writes it and reads Y after T2 has written it, so T1's SUM mixes old and new values. T1 also reads Y after T2 wrote Y but before T2 commits (dirty read), and T2's update of X overwrites the value T1 read (lost update).
(2) Inconsistent analysis (unrepeatable read): T1 computes S1 = Sum + X using the old X = 520, then reads Y = 280 after T2 changed it, giving S2 = 520 + 280 = 800 instead of the correct 520 + 380 = 900 (or 720 + 280 = 1000 after T2). The sum is therefore wrong — an inconsistent retrieval.
(3) The transactions are not serializable: the interleaving is equivalent to neither T1 then T2 nor T2 then T1, so the schedule is incorrect.

ii) Locks needed:
- Transaction 1: shared (read) locks on X and Y — S-lock(X) and S-lock(Y) — because it only reads X and Y to compute the sum.
- Transaction 2: exclusive (write) locks on X and Y — X-lock(X) and X-lock(Y) — because it reads and updates both X and Y.

iii) Solution using two-phase locking (2PL):

Time | Transaction 1 | Transaction 2
-----|---------------|---------------
t1 | Start | 
t2 | Sum = 0 | Start
t3 | S-lock(X) granted; Read X | 
t4 | S1 = Sum + X (=520) | request X-lock(X) — waits (T1 holds S-lock on X)
t5 | S-lock(Y) granted; Read Y | waits
t6 | S2 = S1 + Y (=520+380=900) | waits
t7 | Commit; release S-lock(X), S-lock(Y) | 
t8 | | X-lock(X) granted; Read X (=520)
t9 | | X = X + 200 (=720); Write X
t10 | | X-lock(Y) granted; Read Y (=380)
t11 | | Y = Y - 100 (=280); Write Y
t12 | | Commit; release X-lock(X), X-lock(Y)

Result: T1 computes the correct sum 900 (or, if T2 runs first, 720 + 280 = 1000); the schedule is serializable and free of lost update/dirty read/inconsistent analysis. Locks are held until commit (strict 2PL), preventing the problem.

*13 marks*

### Part c)

(i) Current page table (the page table pointing to the current/live database pages).
(ii) Shadow page table (the page table pointing to the shadow/old consistent copy of the database pages).

Shadow paging recovery concept: The database is made up of pages; a page table maps logical page numbers to physical disk pages. Two page tables are maintained: the current page table and the shadow page table. During a transaction, updates are written to new (free) pages and the current page table is changed to point to these new pages; the shadow page table is left unchanged and continues to point to the original, consistent pages. On commit, the current page table becomes the new shadow page table (the pointer to the page table is updated atomically), so the committed state is durable. If the transaction fails or the system crashes before commit, recovery simply discards the current page table and restores the shadow page table, which still points to the pre-transaction consistent database — no undo/redo is needed. Thus shadow paging provides atomicity and durability by switching between two page tables.

*4 marks*

**Marking points**

- 1 mark (a): Identifies the failure as a media/disk failure (or transaction/system failure causing loss of the committed deposit).
- 1 mark (a): Explains that the RM1,000 deposit update was lost / not durably written to the database.
- 1 mark (a): States that recovery (redo of the committed transaction / restore from backup) is needed to correct the balance.
- 1 mark (b i): Identifies lost update / dirty read (uncommitted dependency) between T1 and T2.
- 1 mark (b i): Identifies inconsistent analysis / unrepeatable read — T1's sum mixes old X with new Y giving wrong total (800 instead of 900/1000).
- 1 mark (b i): Explains the schedule is not serializable / incorrect interleaving.
- 1 mark (b ii): Transaction 1 needs shared (read) locks on X and Y.
- 1 mark (b ii): Transaction 2 needs exclusive (write) locks on X and Y.
- 2 marks (b iii): Correct lock requests (S-lock X, S-lock Y for T1; X-lock X, X-lock Y for T2) shown in the transaction table.
- 2 marks (b iii): Correct waiting/blocking behaviour — T2 waits while T1 holds locks on X and Y.
- 2 marks (b iii): Correct serial execution order and correct final sum (900 if T1 first, 1000 if T2 first).
- 2 marks (b iii): Locks released only at commit (strict 2PL) and schedule shown free of the problems.
- 1 mark (c): Labels (i) as current page table.
- 1 mark (c): Labels (ii) as shadow page table.
- 1 mark (c): Explains that updates are written to new pages and the current page table is changed while the shadow page table keeps the old consistent pages.
- 1 mark (c): Explains commit (current becomes shadow) and recovery on failure (restore shadow page table, no undo/redo).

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

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

The ERD is most widely used at the conceptual (external/conceptual) level — specifically the conceptual level of the ANSI-SPARC three-level architecture. The conceptual level describes the enterprise's data in a DBMS-independent, high-level way (entities, attributes, relationships, constraints) without concern for physical storage or the specific DBMS, which is exactly what an ERD models. (It may also be used to derive external views, but its principal and most widespread use is the conceptual schema.)

*2 marks*

### Part b)

Entities, keys and attributes:

1. PROGRAM (ProgramID [PK], ProgramName, ...)
2. STAFF (StaffID [PK], StaffName, ...)
3. EVENT (EventID [PK], EventName, EventDate, ... , StaffID [FK -> STAFF])
4. STUDENT (StudentID [PK], StudentName, Email, PhoneNo, Address, ProgramID [FK -> PROGRAM], StudentType)
   - Supertype/subtype on StudentType: LOCAL_STUDENT (StudentID [PK][FK -> STUDENT], ICNo) and INTERNATIONAL_STUDENT (StudentID [PK][FK -> STUDENT], PassportNo, PassportExpiryDate).
5. FEEDBACK (FeedbackID [PK], FeedbackText/Rating, FeedbackDate, StudentID [FK -> STUDENT], EventID [FK -> EVENT]) — the associative entity resolving the M:N between STUDENT and EVENT.

Relationships and multiplicities (min..max):
- PROGRAM (1..1) — enrolled by — (0..*) STUDENT: one program has many students; each student enrols in exactly one program.
- STAFF (0..1) — manages — (1..1) EVENT: each event has exactly one responsible staff; a staff manages zero or many events.
- STUDENT (0..*) — gives — (0..*) EVENT, implemented via FEEDBACK: a student gives zero or many feedbacks; an event receives zero or many feedbacks; each feedback is given by exactly one student about exactly one event.
- STUDENT (1..1) — is a — (0..1) LOCAL_STUDENT / (0..1) INTERNATIONAL_STUDENT: disjoint, total specialization (every student is either local or international, never both).

ASCII ERD:

  PROGRAM
  PK ProgramID
     ProgramName
        | 1
        |
        | enrolled by
        |
        | 0..*
  STUDENT
  PK StudentID
     StudentName
     Email
     PhoneNo
     Address
  FK ProgramID -> PROGRAM
     StudentType (discriminator)
        | 1
        +---------------------+
        |                     |
   LOCAL_STUDENT      INTERNATIONAL_STUDENT
   PK/FK StudentID    PK/FK StudentID
   ICNo               PassportNo
                      PassportExpiryDate

  STUDENT 0..* ---- gives ---- 0..* EVENT
                 (resolved by)
                 FEEDBACK
                 PK FeedbackID
                 FeedbackText/Rating
                 FeedbackDate
                 FK StudentID -> STUDENT
                 FK EventID -> EVENT

  STAFF 0..1 ---- manages ---- 1..1 EVENT
  STAFF: PK StaffID, StaffName
  EVENT: PK EventID, EventName, EventDate, FK StaffID -> STAFF

*14 marks*

### Part c)

Chosen relationship: STAFF (0..1) — manages — (1..1) EVENT.

Participation constraints:
- EVENT side: total (mandatory) participation — every event must have exactly one responsible staff, so the minimum multiplicity on the Event side is 1. The StaffID foreign key in EVENT cannot be null.
- STAFF side: partial (optional) participation — a staff member need not manage any event (minimum 0), but may manage many (maximum *).

So the relationship is 1:N from Staff to Event with total participation on the Event side and partial participation on the Staff side.

*4 marks*

**Marking points**

- 1 mark (a): identifies the conceptual level as the level where the ERD is most widely used.
- 1 mark (a): justifies that the ERD is DBMS-independent / models entities, attributes and relationships of the conceptual schema.
- 2 marks (b): correct entities identified (Student, Program, Staff, Event, Feedback).
- 2 marks (b): Student attributes (StudentID PK, name, email, phone, address) and ProgramID FK recorded.
- 2 marks (b): correct disjoint, total specialization of Student into LocalStudent (ICNo) and InternationalStudent (PassportNo, PassportExpiryDate) with subtype PK/FK.
- 2 marks (b): Program 1:N Student relationship with correct multiplicities.
- 2 marks (b): Staff 1:N Event relationship with correct multiplicities and Event.StaffID FK.
- 2 marks (b): Student M:N Event feedback resolved by Feedback associative entity with PK and FKs to Student and Event.
- 2 marks (b): all primary keys and foreign keys correctly marked and multiplicity constraints shown on the diagram.
- 2 marks (c): chooses a valid one-to-many relationship from the ERD in (b).
- 2 marks (c): correctly explains the participation constraint (total vs partial) with minimum/maximum cardinalities on each side.
