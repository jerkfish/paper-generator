# ICT502 — Seed 10 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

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

## QUESTION 2

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| STAFF | StaffID PK, StaffName, StaffEmail, StaffPhone, Department, Position |
| COURSE | CourseID PK, CourseTitle, CourseType {Technical, Non-Technical}, DurationHours, CourseFee |
| TRAINING_APPLICATION | ApplicationID PK, ApplicationDate, ApprovalStatus {Approved, Rejected, Pending}, ApprovalDate, Remarks, StaffID FK, CourseID FK, ManagerID FK |
| EXTERNAL_COMPANY | CompanyID PK, CompanyName, CompanyAddress, ContactPerson, ContactPhone |
| TECHNICAL_COURSE | CourseID PK/FK → COURSE (subtype) |
| NON_TECHNICAL_COURSE | CourseID PK/FK → COURSE (subtype) |

### Relationships, cardinality and modality

| Relationship | Cardinality / modality | Rule |
|---|---|---|
| APPLIES (STAFF — TRAINING_APPLICATION) | 1 : N; staff partial, application total | One staff can make many applications; each application is made by exactly one staff. |
| FOR (TRAINING_APPLICATION — COURSE) | M : N resolved through the application entity; course partial, application total | One course can appear in many applications; each application is for exactly one course. |
| APPROVES (STAFF as Manager — TRAINING_APPLICATION) | 1 : N; manager partial, application total | One manager can approve/reject many applications; each application is approved/rejected by exactly one manager. |
| MANAGES (STAFF as Manager — STAFF as Subordinate) | Unary 1 : N; manager partial, subordinate total | One manager supervises many staff; each staff has exactly one manager; the top manager has no manager. |
| COOPERATES_WITH (COURSE — EXTERNAL_COMPANY) | 1 : N for technical courses only; company partial, course partial overall | One external company can cooperate on many technical courses; each technical course links to exactly one company. Non-technical courses have no company. |

COURSE is a supertype with disjoint, total subtypes TECHNICAL_COURSE and NON_TECHNICAL_COURSE. TECHNICAL_COURSE inherits CourseID and has COOPERATES_WITH to EXTERNAL_COMPANY; NON_TECHNICAL_COURSE has no extra relationship.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Training application ERD
erDiagram
  STAFF ||--o{ TRAINING_APPLICATION : "1 applies 0..N"
  STAFF ||--o{ TRAINING_APPLICATION : "1 manager approves 0..N"
  TRAINING_APPLICATION }o--|| COURSE : "N for 1"
  STAFF ||--o{ STAFF : "1 manages 0..N"
  COURSE ||--o| TECHNICAL_COURSE : "ISA disjoint total"
  COURSE ||--o| NON_TECHNICAL_COURSE : "ISA disjoint total"
  TECHNICAL_COURSE ||--o{ EXTERNAL_COMPANY : "N cooperates with 1"
```

*12 marks*

### Part b)

| Report field | Aggregation |
|---|---|
| CourseID, CourseTitle | Grouping key |
| TotalApplications | COUNT(ApplicationID) |
| Approved | SUM(CASE WHEN ApprovalStatus='Approved' THEN 1 ELSE 0 END) |
| Rejected | SUM(CASE WHEN ApprovalStatus='Rejected' THEN 1 ELSE 0 END) |
| Pending | SUM(CASE WHEN ApprovalStatus='Pending' THEN 1 ELSE 0 END) |
| TotalHours | SUM(DurationHours) |

This is an aggregated (GROUP BY) Training Application Summary report that helps the manager monitor training progress against the 40-hour annual requirement.

*2 marks*

### Part c)

| Aspect | APPLIES relationship |
|---|---|
| Entities | STAFF and TRAINING_APPLICATION |
| Cardinality | 1:N (one-to-many). One STAFF member can submit many TRAINING_APPLICATION records, but each application is submitted by exactly one STAFF member. |
| STAFF participation | Partial: a staff member may exist without having submitted any training application (e.g. a newly hired staff member). |
| TRAINING_APPLICATION participation | Total: every training application must be linked to exactly one staff member; an application cannot exist without an applicant. |
| ERD notation | STAFF connects to APPLIES with cardinality 1 and a single line (partial); TRAINING_APPLICATION connects with cardinality N and a double line (total). |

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

Source: `ICT502-2019-DEC` · 20 marks · `model_unofficial`

### Part a)

| Transformation rule | Description |
|---|---|
| Selection push-down (cascade of selection) | A selection applied to a join or union can be moved down so it is applied to the individual base relations before the join/union, reducing the size of intermediate results. |
| Join/selection commutation and combining unary operations | Selections and projections can be commuted with joins (for example, a selection over a join can be pushed to one operand), and consecutive selections/projections can be combined. |

Other acceptable rules: replacing a selection with a Cartesian product by a join, distributing selection over union, and eliminating redundant operations.

*4 marks*

### Part b)

| Aspect | DDBMS — Global Conceptual Schema (GCS) | FMDBS — federated schema |
|---|---|---|
| Ownership | A single, integrated, logically unified schema defined once by the DBA. | No single global schema owned by one authority. |
| Local schemas | Every local conceptual schema is a subset/derivation of the GCS (top-down: GCS → fragmentation → allocation → local schemas). | Each participating database keeps its own autonomous local schema; the global schema is a federated/virtual schema built by integrating exported schemas. |
| Stability | Defined centrally and changes through the global design process. | Often partial, may be defined per federation/user, and local schemas can change independently. |

*4 marks*

### Part c)

| Strategy | Description |
|---|---|
| Horizontal fragmentation | Primary horizontal fragmentation: rows are divided by a predicate. |
| Vertical fragmentation | Columns are divided into fragments, with the primary key repeated. |
| Mixed/hybrid fragmentation | Horizontal then vertical (or vertical then horizontal). |
| Derived horizontal fragmentation | Fragmentation derived from another relation's fragmentation. |
| No fragmentation | The complete/centralized relation is stored whole at one site. |

*5 marks*

### Part d)

Let STAFF(STAFFID, NAME, STATE, SALARY, COMMISSION_PCT). Full salary = SALARY + SALARY × COMMISSION_PCT.

```text
INCOME = π_{STAFFID, NAME, STATE, SALARY, COMMISSION_PCT,
           (SALARY + SALARY * COMMISSION_PCT) AS FULL_SALARY}(STAFF)
```

### i) Fragments of the income indicator

| Fragment | Predicate |
|---|---|
| LOW | σ_{FULL_SALARY < 10000}(INCOME) |
| AVERAGE | σ_{FULL_SALARY ≥ 10000 ∧ FULL_SALARY ≤ 20000}(INCOME) |
| HIGH | σ_{FULL_SALARY > 20000}(INCOME) |

### ii) Personal information of high-income staff

```text
π_{STAFFID, NAME, STATE}(σ_{FULL_SALARY > 20000}(INCOME))
```

Equivalently: π_{STAFFID, NAME, STATE}(HIGH).

*7 marks*

**Marking points**

- 4 marks: part a — Two transformation rules used in query normalization/optimization: (1) Selection push-down (cascade of selection / 'push selections down the tree'): a selection applied to a join or to a union can be moved down so that i
- 4 marks: part b — In DDBMS the Global Conceptual Schema (GCS) is a single, integrated, logically unified schema that describes the whole distributed database; it is defined once by the DBA and every local conceptual schema is a subset/der
- 5 marks: part c — Five fragmentation strategies: (1) Horizontal fragmentation (primary horizontal).
- 7 marks: part d — Let STAFF(STAFFID, NAME, STATE, SALARY, COMMISSION_PCT).

## QUESTION 5

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

| Benefit of views | Explanation |
|---|---|
| Security / access control | A view can expose only selected rows or columns, hiding sensitive data. |
| Data independence | Changes to base-table structure can be hidden behind a view so applications need not change. |
| Simplicity / convenience | A view can present a simplified, pre-joined or pre-aggregated subset for users. |
| Reusability / consistency | A commonly used query can be stored once as a view and shared, ensuring consistent results. |

*4 marks*

### Part b)

Yes, the network can be considered part of the database environment. In distributed/client–server and cloud database systems, the database is accessed over a network; the network (communication hardware and protocols) connects users, application software and the DBMS to the data. Without it, multi-user and distributed access would be impossible, so it functions as an extension of the hardware/software components of the environment.

*2 marks*

### Part c)

### i) Data cube for February 2019: BRAND × STAFF

| Brand | Rusli | Bahar | Hasrita | TOTAL |
|---|---:|---:|---:|---:|
| Apples | 131 | 240 | 339 | 710 |
| SumSang | 385 | 120 | 476 | 981 |
| WeiHua | 20 | 780 | 165 | 965 |
| TOTAL | 536 | 1140 | 980 | 2656 |

This is the corrected aggregation (the first draft had incorrect subtotals; for example Rusli Apples = 75 + 56 = 131; Hasrita SumSang = 140 + 336 = 476; Bahar WeiHua = 720 + 60 = 780).

### ii) Pivot operation

A pivot rotates the data cube to change the axes of presentation: it re-orients the cross-tabulation so a different dimension becomes the rows (or columns), allowing the same aggregated data to be viewed from another perspective.

| Staff | Apples | SumSang | WeiHua | TOTAL |
|---|---:|---:|---:|---:|
| Rusli | 131 | 385 | 20 | 536 |
| Bahar | 240 | 120 | 780 | 1140 |
| Hasrita | 339 | 476 | 165 | 980 |
| TOTAL | 710 | 981 | 965 | 2656 |

*8 marks*

### Part d)

The data access layer is the component of the data warehouse architecture through which end users and applications retrieve data from the warehouse. It provides the query, reporting, OLAP and analysis tools (query tools, reporting tools, OLAP/analysis tools, data mining tools) that sit on top of the warehouse. It acts as the interface between the stored, integrated warehouse data and the users, supporting ad hoc queries, reports and analytical processing.

*2 marks*

### Part e)

| Aspect | OLTP | Data warehouse |
|---|---|---|
| Design focus | Day-to-day transaction processing: fast, concurrent insert/update/delete. | Analysis and decision support: querying and summarising large volumes of historical data. |
| Data | Current, detailed, operational data. | Historical, integrated, subject-oriented data. |
| Schema | Normalized to minimise redundancy and ensure integrity. | Typically denormalized star/snowflake schema. |
| Workload | Frequent short updates. | Few updates; complex read-only analytical queries. |

*4 marks*

**Marking points**

- 4 marks: part a — Four benefits of views: (1) Security/access control — a view can expose only selected rows/columns, hiding sensitive data.
- 2 marks: part b — Yes, network can be considered part of the database environment.
- 8 marks: part c — i) Data cube for BRAND and STAFF (February 2019).
- 2 marks: part d — The data access layer is the component of the data warehouse architecture through which end users and applications retrieve data from the warehouse.
- 4 marks: part e — OLTP vs DW design focus: OLTP is designed for day-to-day transaction processing — it focuses on fast, concurrent insert/update/delete of current, detailed, operational data, with normalized schemas to minimise redundancy
