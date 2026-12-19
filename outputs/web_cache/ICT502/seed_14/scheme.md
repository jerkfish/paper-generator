# ICT502 — Seed 14 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

| Aspect | Logical data independence | Physical data independence |
|---|---|---|
| Definition | Capacity to change the conceptual (logical) schema without changing external schemas or application programs. | Capacity to change the internal (physical) schema without changing the conceptual schema or external schemas. |
| Changes covered | Adding a new entity, adding/removing a column, splitting a table; adjusted through the external-to-conceptual mapping. | Changing file organisation, adding an index, moving data to another disk, changing the storage engine; adjusted through the conceptual-to-internal mapping. |
| Difficulty | Harder to achieve because applications are written against the logical structure. | Easier to achieve because the conceptual schema does not depend on physical storage details. |

*4 marks*

### Part b)

### i) Suitable ROLAP model

A **star schema** is suitable. The fact table is SALES, containing the measures Quantity (and a count of SalesID) plus foreign keys to dimension tables FOOD, STAFF, BRANCH and STATE. Because STAFF references BRANCH and BRANCH references STATE, the dimension hierarchy is Staff → Branch → State, represented either as a star with a denormalised dimension or as a snowflake; the star schema is the suitable ROLAP model.

### ii) ROLAP star schema

| Table | Type | Key | Foreign keys / measures |
|---|---|---|---|
| FACT_SALES | Fact | SalesID PK | SalesDate, FoodID FK, StaffID FK, BranchID FK, StateID FK, Quantity |
| DIM_FOOD | Dimension | FoodID PK | FoodName, FoodPrice, FoodCategory, FoodExpiryDate |
| DIM_STAFF | Dimension | StaffID PK | StaffName, StaffEmail, StaffPhone, StaffSalary, BranchID FK |
| DIM_BRANCH | Dimension | BranchID PK | BranchName, BranchPhone, BranchAddress, StateID FK |
| DIM_STATE | Dimension | StateID PK | StateName |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: ROLAP star schema for FACT_SALES
erDiagram
  DIM_FOOD ||--o{ FACT_SALES : "1:N"
  DIM_STAFF ||--o{ FACT_SALES : "1:N"
  DIM_BRANCH ||--o{ FACT_SALES : "1:N"
  DIM_STATE ||--o{ FACT_SALES : "1:N"
```

The hierarchy Staff → Branch → State is captured by the foreign keys, giving a snowflaked dimension.

### iii) Adding PURCHASES and SUPPLIER

With PURCHASES and SUPPLIER added, a second fact table exists: PURCHASES (PrID PK, PrDate, Quantity, FoodID FK, StaffID FK, SupplD FK) with measure Quantity (and count of PrID). This creates a **galaxy schema** (fact constellation): two fact tables, SALES and PURCHASES, sharing conformed dimensions FOOD and STAFF, with SUPPLIER as an additional dimension (SupplD PK, Supp, SuppPhone, SuppAddress, StateID FK) linked to STATE.

### iv) Complete ROLAP galaxy schema

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Galaxy schema with FACT_SALES and FACT_PURCHASES
erDiagram
  DIM_FOOD ||--o{ FACT_SALES : "1:N"
  DIM_FOOD ||--o{ FACT_PURCHASES : "1:N"
  DIM_STAFF ||--o{ FACT_SALES : "1:N"
  DIM_STAFF ||--o{ FACT_PURCHASES : "1:N"
  DIM_BRANCH ||--o{ FACT_SALES : "1:N"
  DIM_SUPPLIER ||--o{ FACT_PURCHASES : "1:N"
  DIM_STATE ||--o{ DIM_BRANCH : "1:N"
  DIM_STATE ||--o{ DIM_SUPPLIER : "1:N"
```

Both fact tables share the conformed dimensions DIM_FOOD and DIM_STAFF; DIM_BRANCH and DIM_SUPPLIER both roll up to DIM_STATE, giving a galaxy (fact constellation) schema with two fact tables and five dimension tables. FACT_PURCHASES contains PrID PK, PrDate, Quantity (measure), and FKs FoodID, StaffID, SupplD.

*16 marks*

**Marking points**

- 4 marks: part a — Logical data independence is the capacity to change the conceptual (logical) schema without having to change the external schemas or application programs.
- 16 marks: part b — i) Suitable ROLAP model: a STAR SCHEMA (a ROLAP star schema).

## QUESTION 2

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

i) Insert the product row:

```sql
INSERT INTO PRODUCT (P_ID, P_NAME, P_PRICE, P_DATELAUNCHED)
VALUES (2208, 'MERDEKA60', 825, DATE '2019-08-31');
```

ii) Commit requirement:

| Aspect | Explanation |
|---|---|
| Is COMMIT needed? | Yes, assuming the session is not in autocommit mode. |
| Before COMMIT | The INSERT is a DML transaction; the new row is visible only to the current transaction and can be rolled back. |
| After COMMIT | The insertion is permanent and visible to other users. |

*5 marks*

### Part b)

### i) Total quantity sold per product in October 2019

```sql
SELECT p.P_NAME, SUM(rp.QUANTITY) AS TOTAL_QTY
FROM PRODUCT p
JOIN RECEIPT_PROD rp ON p.P_ID = rp.P_ID
JOIN RECEIPT r ON rp.R_ID = r.R_ID
WHERE r.R_DATE >= DATE '2019-10-01' AND r.R_DATE < DATE '2019-11-01'
GROUP BY p.P_ID, p.P_NAME;
```

```text
RA:
π P_NAME, TOTAL_QTY (
  P_NAME γ SUM(QUANTITY) (
    PRODUCT ⋈ RECEIPT_PROD ⋈
    σ R_DATE≥'2019-10-01' ∧ R_DATE<'2019-11-01' (RECEIPT)
  )
)
```

### ii) Staff email addresses without an underscore

```sql
SELECT *
FROM STAFF
WHERE S_EMAIL NOT LIKE '%\_%' ESCAPE '\';
```

```text
RA:
σ S_EMAIL NOT LIKE '%\_%' ESCAPE '\' (STAFF)
```

### iii) Products launched exactly two months later

```sql
SELECT P_NAME
FROM PRODUCT
WHERE P_DATELAUNCHED = ADD_MONTHS(P_DATELAUNCHED, 2);
```

```text
RA:
π P_NAME ( σ P_DATELAUNCHED = ADD_MONTHS(P_DATELAUNCHED, 2) (PRODUCT) )
```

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

### i) Transaction T1

T1 started before the checkpoint (time 6) and had already committed before the checkpoint was taken. Its bar lies entirely to the left of the checkpoint line, so at checkpoint time T1 is a committed transaction: it finished before the checkpoint and needs no REDO or UNDO during recovery. Its updates are already reflected in the database, and it does not appear in the checkpoint's active-transaction list.

### ii) Immediate update with stable point at time 7

Under immediate update, a transaction's updates are written to the database as they occur, but its effect is only permanent at its commit point. Any transaction that has not committed by the crash must be undone (rolled back to its before-image), while committed transactions are kept (redone if needed).

| Transaction | Values at times 0 / 6 / 10 | Committed? | Recovery | Final value |
|---|---|---|---|---|
| T2 | X = 2 / 10 / 10 | No — active at crash | UNDO to before-image | X = 2 |
| T3 | Y = 4 / 4 / 20 | No — active at crash | UNDO to before-image | Y = 4 |
| T4 | Z = 10 / 12 / 12 | No — active at crash | UNDO to before-image | Z = 10 |

All three transactions are losers at the crash, so all three are rolled back to their before-images: X = 2, Y = 4, Z = 10.

*8 marks*

### Part b)

### i) Problem

| Aspect | Detail |
|---|---|
| Problem | Lost update (write–write problem) caused by rollback of Transaction 2. |
| Sequence | T1 reads X = 200, adds 20 and writes X = 220. T2 reads the same X; when it rolls back it restores X to X − 100 = 200, overwriting T1's committed update. |
| Correct value | X = 200 + 20 = 220; T2's rollback should not affect T1's committed value. |

### ii) Solution

Use concurrency control that prevents one transaction from overwriting another's data — make the schedule serializable using locking. T1 must hold an exclusive lock (X-lock) on X from before it reads X until it commits, and T2 must not read/write X until T1 releases the lock. Equivalently, T2's rollback must restore only its own before-image and must not overwrite T1's committed value; the transactions must be serialized (T1 then T2, or T2 then T1).

### iii) Rewritten serializable schedule (T1 first, then T2)

| Time | Transaction 1 | Transaction 2 |
|---:|---|---|
| 1 | Start |  |
| 2 | X-lock(X) |  |
| 3 | Read X |  |
| 4 | X = X + 20 |  |
| 5 | Write X |  |
| 6 | Commit; unlock(X) |  |
| 7 |  | Start |
| 8 |  | X-lock(X) |
| 9 |  | Read X |
| 10 |  | X = X − 100 |
| 11 |  | Write X |
| 12 |  | Rollback; unlock(X) |

```mermaid
%% caption: Serial T1-then-T2 execution preserving X = 220
flowchart LR
  T1["T1: lock X<br/>X = 220<br/>commit"] --> T2["T2: lock X<br/>read 220<br/>rollback to 220"]
  classDef txn fill:#EAF2FB,stroke:#1F4E79,stroke-width:2px,color:#102A43
  class T1,T2 txn
```

After T1 commits, X = 220; T2 then reads 220, and its rollback restores X to 220 (its own before-image). The final value is X = 220 and T1's update is not lost.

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

| Aspect | System definition (first DDLC phase) |
|---|---|
| Purpose | Establishes the scope, boundaries, objectives and constraints of the proposed database system before design or coding begins. |
| Activities | Identifies users, business problems, requirements, resources and feasibility. |
| Importance | Gives the project a clear, agreed direction so later phases do not drift or waste effort on out-of-scope work. |

*2 marks*

### Part b)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| BRANCH | BranchID PK, BranchName, BranchAddress |
| STAFF | StaffID PK, FullName, Email, Salary, BranchID FK |
| QUARTERS | QuartersID PK, QuartersType {Terrace, Apartment}, Address, MonthlyRent, NoOfBedrooms, Status/Availability |
| TERRACE | QuartersID PK/FK, LandArea, NoOfFloors |
| APARTMENT | QuartersID PK/FK, FloorLevel, BlockName, NoOfUnits |
| MANAGER | ManagerID PK, ManagerName, Email, BranchID FK |
| APPLICATION | ApplicationID PK, ApplicationDate, Status {pending, approved, rejected}, DecisionDate, Remarks, StaffID FK, QuartersID FK, ManagerID FK |

### Relationships, cardinality and modality

| Relationship | Cardinality / modality | Rule |
|---|---|---|
| BRANCH — employs — STAFF | BRANCH (1,1) — STAFF (0,N) | A branch has many staff; each staff belongs to one current branch. |
| STAFF — submits — APPLICATION | STAFF (1,1) — APPLICATION (0,N) | Many staff can apply; a staff can make many applications including re-applications after rejection. |
| QUARTERS — is for — APPLICATION | QUARTERS (1,1) — APPLICATION (0,N) | An application is for one quarters unit; a quarters unit may be applied for by many staff over time. |
| MANAGER — decides — APPLICATION | MANAGER (1,1) — APPLICATION (0,N) | Each application is approved/rejected by exactly one manager; a manager may decide zero or many applications. |
| BRANCH — managed by — MANAGER | BRANCH (1,1) — MANAGER (1,1) | A manager manages one branch; a branch has one manager. |
| QUARTERS — TERRACE / APARTMENT | Disjoint, total specialization | Every quarters is either a terrace or an apartment. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Staff quarters application ERD
erDiagram
  BRANCH ||--o{ STAFF : "1..1 employs 0..N"
  STAFF ||--o{ APPLICATION : "1..1 submits 0..N"
  QUARTERS ||--o{ APPLICATION : "1..1 is for 0..N"
  MANAGER ||--o{ APPLICATION : "1..1 decides 0..N"
  BRANCH ||--|| MANAGER : "1..1 managed by"
  QUARTERS ||--o| TERRACE : "ISA disjoint total"
  QUARTERS ||--o| APARTMENT : "ISA disjoint total"
```

Business rules captured:

- Status on APPLICATION is restricted to {pending, approved, rejected}.
- Re-application is supported because STAFF has a 1:N relationship with APPLICATION.
- Quarters type is modelled by specialization so terrace and apartment can have different attributes.

*14 marks*

### Part c)

| Criterion | Meaning |
|---|---|
| Completeness and correctness | The model must capture all required entities, attributes, relationships, cardinalities, modalities and business rules with no missing or incorrect facts, supporting current and foreseeable information needs. |
| Simplicity / minimal redundancy | Only necessary entities and relationships; avoid redundant attributes and repeating groups; normalise to at least 3NF to avoid update, insert and delete anomalies; easy to understand, maintain and implement. |

Other acceptable criteria: scalability/extensibility, integrity and security constraints, clear naming, efficient performance, ease of implementation.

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
