# ICT502 — Seed 14 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

Logical data independence is the capacity to change the conceptual (logical) schema without having to change the external schemas or application programs. It insulates users/applications from changes to the logical structure (e.g. adding a new entity, adding/removing a column, splitting a table) by adjusting the mapping between the external and conceptual levels. It is harder to achieve than physical data independence because applications are written against the logical structure.

Physical data independence is the capacity to change the internal (physical) schema without having to change the conceptual schema or external schemas. It insulates the conceptual level from changes in storage structures and access methods (e.g. changing file organisation, adding an index, moving data to a different disk, changing the storage engine) by adjusting the mapping between the conceptual and internal levels. It is easier to achieve because the conceptual schema does not depend on physical storage details.

*4 marks*

### Part b)

i) Suitable ROLAP model: a STAR SCHEMA (a ROLAP star schema). The fact table is SALES, containing the measures Quantity (and a count of SalesID) plus foreign keys to the dimension tables FOOD, STAFF, BRANCH and STATE. Because STAFF references BRANCH and BRANCH references STATE, the dimension hierarchy is Staff -> Branch -> State, which can be represented either as a star with a denormalised (flattened) dimension or as a snowflake; the star schema is the suitable ROLAP model for this schema.

ii) ROLAP star schema (ASCII):

                 DIM_FOOD
        +--------------------------+
        | FoodID (PK)              |
        | FoodName                 |
        | FoodPrice                |
        | FoodCategory             |
        | FoodExpiryDate           |
        +------------+-------------+
                     |
                     |
  DIM_STAFF          |          FACT_SALES
+------------------+  |   +---------------------------+
| StaffID (PK)     |  |   | SalesID (PK)              |
| StaffName        |  +-->| FoodID (FK)               |
| StaffEmail       |      | StaffID (FK)              |
| StaffPhone       |      | BranchID (FK)             |
| StaffSalary      |      | StateID (FK)              |
| BranchID (FK)    |      | SalesDate                 |
+--------+---------+      | Quantity (measure)        |
         |                +-------------+-------------+
         |                              |
         v                              v
     DIM_BRANCH                    DIM_STATE
+----------------------+     +----------------------+
| BranchID (PK)        |     | StateID (PK)         |
| BranchName           |     | StateName            |
| BranchPhone          |     +----------------------+
| BranchAddress        |
| StateID (FK)         |
+----------+-----------+
           |
           v
       DIM_STATE (StateID PK, StateName)

Fact table FACT_SALES: SalesID (PK), SalesDate, FoodID (FK), StaffID (FK), BranchID (FK), StateID (FK), Quantity (additive measure). Dimension tables: DIM_FOOD (FoodID PK, FoodName, FoodPrice, FoodCategory, FoodExpiryDate); DIM_STAFF (StaffID PK, StaffName, StaffEmail, StaffPhone, StaffSalary, BranchID FK); DIM_BRANCH (BranchID PK, BranchName, BranchPhone, BranchAddress, StateID FK); DIM_STATE (StateID PK, StateName). The star has one fact table surrounded by dimension tables; the hierarchy Staff->Branch->State is captured by the foreign keys (a snowflaked dimension).

iii) With PURCHASES and SUPPLIER added, a second fact table exists: PURCHASES (PrID PK, PrDate, Quantity, FoodID FK, StaffID FK, SupplD FK) with measures Quantity (and count of PrID). This creates a GALAXY SCHEMA (fact constellation): two fact tables, SALES and PURCHASES, sharing the conformed dimensions FOOD and STAFF, with SUPPLIER as an additional dimension (SupplD PK, Supp, SuppPhone, SuppAddress, StateID FK) linked to STATE. The shared/conformed dimensions (FOOD, STAFF, and STATE via BRANCH/SUPPLIER) allow the two facts to be compared and drilled across consistently.

iv) Complete ROLAP galaxy schema (ASCII):

   DIM_FOOD                         DIM_STAFF
+------------------+            +------------------+
| FoodID (PK)      |            | StaffID (PK)     |
| FoodName         |            | StaffName        |
| FoodPrice        |            | StaffEmail       |
| FoodCategory     |            | StaffPhone       |
| FoodExpiryDate   |            | StaffSalary      |
+--------+---------+            | BranchID (FK)    |
         |                      +--------+---------+
         |                               |
         |                               v
         |                        DIM_BRANCH
         |                  +----------------------+
         |                  | BranchID (PK)        |
         |                  | BranchName           |
         |                  | BranchPhone          |
         |                  | BranchAddress        |
         |                  | StateID (FK)         |
         |                  +----------+-----------+
         |                             |
         |                             v
         |                        DIM_STATE
         |                  +----------------------+
         |                  | StateID (PK)         |
         |                  | StateName            |
         |                  +----------+-----------+
         |                             ^
         |                             |
         |                      DIM_SUPPLIER
         |                  +----------------------+
         |                  | SupplD (PK)          |
         |                  | Supp                 |
         |                  | SuppPhone            |
         |                  | SuppAddress          |
         |                  | StateID (FK)         |
         |                  +----------+-----------+
         |                             |
         v                             v
  FACT_SALES                    FACT_PURCHASES
+---------------------------+  +---------------------------+
| SalesID (PK)              |  | PrID (PK)                 |
| SalesDate                 |  | PrDate                    |
| FoodID (FK)               |  | FoodID (FK)               |
| StaffID (FK)              |  | StaffID (FK)              |
| BranchID (FK)             |  | SupplD (FK)               |
| StateID (FK)              |  | Quantity (measure)        |
| Quantity (measure)        |  +---------------------------+
+---------------------------+

Both fact tables share the conformed dimensions DIM_FOOD and DIM_STAFF; DIM_BRANCH and DIM_SUPPLIER both roll up to DIM_STATE, giving a galaxy (fact constellation) schema with two fact tables and five dimension tables.

*16 marks*

**Marking points**

- 4 marks: part a — Logical data independence is the capacity to change the conceptual (logical) schema without having to change the external schemas or application programs.
- 16 marks: part b — i) Suitable ROLAP model: a STAR SCHEMA (a ROLAP star schema).

## QUESTION 2

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

i) INSERT INTO PRODUCT (P_ID, P_NAME, P_PRICE, P_DATELAUNCHED) VALUES (2208, 'MERDEKA60', 825, DATE '2019-08-31');

ii) Yes, a COMMIT is needed (assuming the session is not in autocommit mode). The INSERT in (i) is a DML transaction; until COMMIT is issued the new row is only visible to the current transaction and can be rolled back. COMMIT makes the insertion permanent and visible to other users.

*5 marks*

### Part b)

i) SQL:
SELECT p.P_NAME, SUM(rp.QUANTITY) AS TOTAL_QTY
FROM PRODUCT p
JOIN RECEIPT_PROD rp ON p.P_ID = rp.P_ID
JOIN RECEIPT r ON rp.R_ID = r.R_ID
WHERE r.R_DATE >= DATE '2019-10-01' AND r.R_DATE < DATE '2019-11-01'
GROUP BY p.P_ID, p.P_NAME;

Relational Algebra:
π P_NAME, TOTAL_QTY ( P_NAME γ SUM(QUANTITY) ( PRODUCT ⋈ RECEIPT_PROD ⋈ σ R_DATE≥'2019-10-01' ∧ R_DATE<'2019-11-01' (RECEIPT) ) )

ii) SQL:
SELECT *
FROM STAFF
WHERE S_EMAIL NOT LIKE '%\_%' ESCAPE '\';

Relational Algebra:
σ S_EMAIL NOT LIKE '%\_%' ESCAPE '\' (STAFF)

iii) SQL:
SELECT P_NAME
FROM PRODUCT
WHERE P_DATELAUNCHED = ADD_MONTHS(P_DATELAUNCHED, 2);

Relational Algebra:
π P_NAME ( σ P_DATELAUNCHED = ADD_MONTHS(P_DATELAUNCHED,2) (PRODUCT) )

*15 marks*

**Marking points**

- a i) 1 mark: correct INSERT INTO PRODUCT with explicit column list (P_ID, P_NAME, P_PRICE, P_DATELAUNCHED)
- a i) 1 mark: correct values 2208, 'MERDEKA60', 825
- a i) 1 mark: correct date literal for 31 August 2019 (e.g. DATE '2019-08-31')
- a ii) 1 mark: states that COMMIT is required (or explains autocommit exception)
- a ii) 1 mark: explains that COMMIT makes the insert permanent/visible and ends the transaction
- b i) 1 mark: joins PRODUCT with RECEIPT_PROD
- b i) 1 mark: joins RECEIPT
- b i) 1 mark: correct October 2019 date filter
- b i) 1 mark: GROUP BY product
- b i) 1 mark: SUM(QUANTITY) with alias
- b i) 1 mark: selects P_NAME
- b i) 1 mark: correct relational algebra with grouping/aggregation
- b ii) 1 mark: SELECT * FROM STAFF
- b ii) 1 mark: uses NOT LIKE
- b ii) 1 mark: escapes underscore correctly (ESCAPE clause)
- b ii) 1 mark: correct relational algebra selection
- b iii) 1 mark: selects P_NAME from PRODUCT
- b iii) 1 mark: uses ADD_MONTHS(...,2) or equivalent date arithmetic
- b iii) 1 mark: correct WHERE comparison
- b iii) 1 mark: correct relational algebra projection/selection

## QUESTION 3

Source: `ICT502-2026-FEB` · 20 marks · `model_unofficial`

### Part a)

i) T1 is the transaction that started before the checkpoint (time 6) and had already committed before the checkpoint was taken. In the timeline T1's bar lies entirely to the left of the checkpoint line, so at checkpoint time T1 is a committed transaction. Its description is therefore: T1 = committed transaction, finished before the checkpoint; it needs no REDO and no UNDO during recovery (its updates are already reflected in the database and in the checkpoint's active-transaction list it does not appear).

ii) Immediate update with the stable (commit/checkpoint) point at time 7. Under immediate update, a transaction's updates are written to the database as they occur, but a transaction's effect is only made permanent (committed) at its commit point; any transaction that has not committed by the crash must be undone (rolled back to its before-image), and committed transactions are kept (redone if needed).

- T2: X = 2 at time 0, X = 10 at time 6, X = 10 at time 10. T2 started before the checkpoint and is still active at the crash (it never commits), so it must be UNDONE. Its value is rolled back to its before-image, i.e. X returns to the value it had before T2 wrote it. Final value of X = 2 (the pre-T2 value).
- T3: Y = 4 at time 0, Y = 4 at time 6, Y = 20 at time 10. T3 also never commits before the crash, so it is UNDONE and Y is restored to its before-image. Final value of Y = 4.
- T4: Z = 10 at time 0, Z = 12 at time 6, Z = 12 at time 10. T4 is still uncommitted at the crash, so it is UNDONE and Z is restored to its before-image. Final value of Z = 10.

(All three transactions are losers at the crash, so all three are rolled back to their before-images: X = 2, Y = 4, Z = 10.)

*8 marks*

### Part b)

i) The problem is the lost-update (write–write) problem caused by the rollback of Transaction 2. Transaction 1 reads X (=200), adds 20 and writes X = 220. Transaction 2 then reads the same X, and when it rolls back it restores X to X − 100 = 200, overwriting Transaction 1's committed update. Transaction 1's update is lost. The supposed (correct) value of X after both transactions is X = 200 + 20 = 220 (Transaction 2's rollback should not affect Transaction 1's committed value).

ii) The needed solution is concurrency control that prevents one transaction from overwriting another's uncommitted/committed data — i.e. the schedule must be made serializable. This is achieved by locking: Transaction 1 must hold an exclusive lock (X-lock) on X from before it reads X until it commits, and Transaction 2 must not be allowed to read/write X until Transaction 1 releases the lock. Equivalently, Transaction 2's rollback must restore only its own before-image and must not overwrite Transaction 1's committed value; the two transactions must be serialized (T1 then T2, or T2 then T1).

iii) Rewritten serializable schedule (T1 completed first, then T2):

Time | Transaction 1        | Transaction 2
1    | Start                |
2    | X-lock(X)            |
3    | Read X               |
4    | X = X + 20           |
5    | Write X              |
6    | Commit; unlock(X)    |
7    |                      | Start
8    |                      | X-lock(X)
9    |                      | Read X
10   |                      | X = X − 100
11   |                      | Write X
12   |                      | Rollback; unlock(X)

After T1 commits, X = 220; T2 then reads 220, and its rollback restores X to 220 (its own before-image), so the final value of X = 220 and T1's update is not lost.

*12 marks*

**Marking points**

- a i) 1 mark: identifies T1 as a committed transaction that finished before the checkpoint.
- a i) 1 mark: states T1 needs no REDO/UNDO (not in the active list at checkpoint).
- a ii) 2 marks: X = 2 with justification (T2 uncommitted → undone to before-image).
- a ii) 2 marks: Y = 4 with justification (T3 uncommitted → undone to before-image).
- a ii) 2 marks: Z = 10 with justification (T4 uncommitted → undone to before-image).
- b i) 1 mark: names the problem as lost update (write–write conflict caused by T2's rollback).
- b i) 2 marks: states supposed value X = 220 with reasoning (200 + 20).
- b ii) 2 marks: explains locking/serializability solution (X-lock held by T1 until commit; T2 waits / rollback must not overwrite T1's value).
- b iii) 7 marks: correct rewritten serializable schedule — 2 marks for ordering T1 fully before T2 (or T2 before T1), 2 marks for correct lock/unlock placement, 2 marks for correct read/write/rollback steps, 1 mark for correct final value of X = 220.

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

System definition is the first phase of the database development life cycle (DDLC). Its importance is that it establishes the scope, boundaries, objectives and constraints of the proposed database system before any design or coding begins. It identifies the users, the business problems to be solved, the requirements and the resources/feasibility, so that the project has a clear, agreed direction and later phases (design, implementation) do not drift or waste effort on out-of-scope work.

*2 marks*

### Part b)

Entities, attributes and keys:

1. BRANCH (BranchID PK, BranchName, BranchAddress)
2. STAFF (StaffID PK, FullName, Email, Salary, BranchID FK)
3. QUARTERS (QuartersID PK, QuartersType {Terrace, Apartment}, Address, MonthlyRent, NoOfBedrooms, Status/Availability)
   - Subtypes (different attributes):
     • TERRACE (QuartersID PK/FK, LandArea, NoOfFloors)
     • APARTMENT (QuartersID PK/FK, FloorLevel, BlockName, NoOfUnits)
4. MANAGER (ManagerID PK, ManagerName, Email, BranchID FK)
5. APPLICATION (ApplicationID PK, ApplicationDate, Status {pending, approved, rejected}, DecisionDate, Remarks, StaffID FK, QuartersID FK, ManagerID FK)

Relationships, cardinality and modality:

- BRANCH — STAFF: "A branch has many staff; each staff belongs to one current branch."
  BRANCH (1,1) ——< employs >—— (0,N) STAFF
  (Branch side: one and only one branch per staff; Staff side: a branch may have zero to many staff.)

- STAFF — APPLICATION: "Many staff can apply for quarters; a staff can make many applications (including re-applications after rejection)."
  STAFF (1,1) ——< submits >—— (0,N) APPLICATION
  (Each application is submitted by exactly one staff; a staff may have zero or many applications.)

- QUARTERS — APPLICATION: "An application is for one quarters unit; a quarters unit may be applied for by many staff over time."
  QUARTERS (1,1) ——< is for >—— (0,N) APPLICATION
  (Each application refers to exactly one quarters unit; a quarters unit may appear in zero or many applications.)

- MANAGER — APPLICATION: "Applications are approved/rejected by the manager."
  MANAGER (1,1) ——< decides >—— (0,N) APPLICATION
  (Each application is decided by exactly one manager; a manager may decide zero or many applications.)

- MANAGER — BRANCH: "A manager manages one branch; a branch has one manager."
  BRANCH (1,1) ——< managed by >—— (1,1) MANAGER

- QUARTERS supertype — TERRACE / APARTMENT subtypes: disjoint, total specialization (every quarters is either terrace or apartment).

ASCII ERD:

  BRANCH (1,1) ----< employs >---- (0,N) STAFF (1,1) ----< submits >---- (0,N) APPLICATION (0,N) ----< is for >---- (1,1) QUARTERS
     |                                                                              |
     | (1,1)                                                                        | (0,N)
     |                                                                              |
  MANAGER (1,1) ----< decides >---- (0,N) APPLICATION                              |
                                                                                   |
                                              QUARTERS (supertype, disjoint, total)
                                                 /            \
                                          TERRACE            APARTMENT

Business rules captured:
- Status attribute on APPLICATION is restricted to {pending, approved, rejected}.
- Re-application is supported because STAFF has a 1:N relationship with APPLICATION (many applications per staff).
- Quarters type is modelled by specialization so terrace and apartment can have different attributes.

*14 marks*

### Part c)

Two criteria for an optimal data model:

1. Completeness and correctness (faithful representation): the model must capture all the required entities, attributes, relationships, cardinalities, modalities and business rules stated by the users, with no missing or incorrect facts. It should support all current and reasonably foreseeable information needs.

2. Simplicity / minimal redundancy (well-normalised, no unnecessary duplication): the model should contain only necessary entities and relationships, avoid redundant attributes and repeating groups, and be normalised to at least 3NF so that update, insert and delete anomalies are avoided. This makes the model easy to understand, maintain and implement.

(Other acceptable criteria: scalability/extensibility, integrity and security constraints, clear and consistent naming, efficient performance, and ease of implementation.)

*4 marks*

**Marking points**

- 1 mark (a): States system definition is the first/initial phase of the DDLC that defines the problem, scope and objectives.
- 1 mark (a): Explains the benefit — captures user requirements/constraints/feasibility and provides a clear baseline that guides later phases and prevents scope creep/rework.
- 2 marks (b): Correctly identifies the main entities (BRANCH, STAFF, QUARTERS, MANAGER, APPLICATION) with appropriate attributes.
- 2 marks (b): Correct primary keys for each entity and correct foreign keys placed on the many side (BranchID in STAFF; StaffID, QuartersID, ManagerID in APPLICATION).
- 2 marks (b): Correctly models the QUARTERS specialization into TERRACE and APARTMENT with different attributes and shows it as disjoint/total.
- 2 marks (b): Correct cardinality and modality for BRANCH–STAFF and STAFF–APPLICATION relationships.
- 2 marks (b): Correct cardinality and modality for QUARTERS–APPLICATION and MANAGER–APPLICATION relationships.
- 2 marks (b): Includes the Status attribute restricted to pending/approved/rejected and shows how re-application is supported (1:N STAFF–APPLICATION).
- 2 marks (b): ERD is clearly drawn/labelled with all relationships, cardinalities and modalities consistent with the requirements.
- 2 marks (c): Describes one valid criterion for an optimal data model (e.g. completeness/correctness) with explanation.
- 2 marks (c): Describes a second valid criterion (e.g. simplicity/minimal redundancy/normalisation) with explanation.
