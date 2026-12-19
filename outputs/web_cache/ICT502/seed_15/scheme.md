# ICT502 — Seed 15 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

| Role | Responsibility |
|---|---|
| Database Administrator (DBA) | Overall management and control of the database: authorising access, monitoring/maintaining performance, backup and recovery, security, and installing/upgrading the DBMS. The DBA has central control over both the data and the programs that access it. |
| Database Designer | Identifies the data to be stored and chooses appropriate structures (tables, keys, relationships); produces the conceptual, logical and physical database designs that meet users' requirements. |

Other acceptable roles: End Users (query, report and application work); Application Programmers/Developers (write programs that access and manipulate the database); Data Administrator (manages the data resource, policies and standards).

*4 marks*

### Part b)

### i) Fact and dimension tables

| Table | Type | Measures / attributes |
|---|---|---|
| Sales | Fact | Measures plus foreign keys to dimensions. |
| Inventory | Fact | Measures plus foreign keys to dimensions. |
| Date | Dimension | Date attributes. |
| Product | Dimension | Product attributes. |
| Store | Dimension | Store attributes. |
| Customer | Dimension | Customer attributes. |

### ii) Suitable ROLAP model

A **star schema** (ROLAP stores data in a relational database and presents it as a star/snowflake of dimension tables around fact tables). Here there are two fact tables — Sales and Inventory — sharing the conformed dimensions Date, Product and Store, with Customer used only by Sales. Each dimension has a single surrogate primary key; each fact table holds the dimension foreign keys plus its numeric measures.

### iii) ROLAP star schema

| Table | Type | Key | Foreign keys / measures |
|---|---|---|---|
| Date | Dimension | Date_ID PK | Full_Date, Day, Month, Quarter, Year |
| Product | Dimension | Product_ID PK | Name, Category, Price |
| Store | Dimension | Store_ID PK | Store_Name, Store_Location, Store_Type |
| Customer | Dimension | Customer_ID PK | Name, DOB, Address |
| Sales | Fact | Sales_ID PK | FK Date_ID, Product_ID, Store_ID, Customer_ID; Sales_Amount, Quantity_Sold, Discount, Total_Amount |
| Inventory | Fact | Inventory_ID PK | FK Date_ID, Product_ID, Store_ID; Units_Ordered, Units_In_Stock, Units_Sold |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Two-fact star schema with conformed dimensions
erDiagram
  Date ||--o{ Sales : "1:N"
  Date ||--o{ Inventory : "1:N"
  Product ||--o{ Sales : "1:N"
  Product ||--o{ Inventory : "1:N"
  Store ||--o{ Sales : "1:N"
  Store ||--o{ Inventory : "1:N"
  Customer ||--o{ Sales : "1:N"
```

Relationships and cardinalities: Date (1):Sales (N); Date (1):Inventory (N); Product (1):Sales (N); Product (1):Inventory (N); Store (1):Sales (N); Store (1):Inventory (N); Customer (1):Sales (N). Each fact table's primary key is its own ID; dimension primary keys are referenced as foreign keys in the fact tables.

*14 marks*

### Part c)

| Managerial question | Warehouse columns used |
|---|---|
| Which product category generated the highest total sales amount in each quarter of the year, and how did quantity sold compare with units in stock in each store? | Product.Category, Date.Quarter, Sales.Total_Amount, Sales.Quantity_Sold, Inventory.Units_In_Stock, Store.Store_Name |
| What were the total sales and total quantity sold per store per month, and which products are selling fastest so stock can be replenished? | Store.Store_Name, Date.Month, Sales.Total_Amount, Sales.Quantity_Sold, Product.Name |

*2 marks*

**Marking points**

- 4 marks: part a — Any TWO roles from the database environment, each described: 1.
- 14 marks: part b — i) Fact tables: Sales and Inventory (both contain measures plus foreign keys to the dimensions).
- 2 marks: part c — Any suitable managerial question answerable from the warehouse, e.g.: "Which product category generated the highest total sales amount in each quarter of the year, and how did the quantity sold compare with the units in

## QUESTION 2

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

```sql
SELECT *
FROM STAFF
WHERE STAFFSALARY BETWEEN 2000 AND 5000;
```

```text
RA:
σ_(STAFFSALARY ≥ 2000 ∧ STAFFSALARY ≤ 5000)(STAFF)
```

*3 marks*

### Part b)

```sql
SELECT C.CUSID, C.CUSNAME, C.CUSPHONE, C.CUSEMAIL
FROM CUSTOMER C
JOIN ADDRESS A ON A.CUSTID = C.CUSID
GROUP BY C.CUSID, C.CUSNAME, C.CUSPHONE, C.CUSEMAIL
HAVING COUNT(A.ADDID) > 1;
```

```text
RA:
π_(CUSID, CUSNAME, CUSPHONE, CUSEMAIL)(
  CUSTOMER ⋈ (CUSID = CUSTID) (
    γ_(CUSTID, COUNT(ADDID) AS NUMADD)(ADDRESS) σ_(NUMADD > 1)
  )
)
```

*3 marks*

### Part c)

```sql
SELECT S.*
FROM STAFF S
WHERE S.STAFFTYPE = 'SHIPSTAFF'
  AND NOT EXISTS (
    SELECT 1 FROM DELIVERY D WHERE D.SHIPSTAFFID = S.STAFFID
  );
```

```text
RA:
π_(STAFFID, STAFFNAME, STAFFPHONE, STAFFSALARY, STAFFTYPE)(
  σ_(STAFFTYPE = 'SHIPSTAFF')(STAFF)
  −
  π_(STAFFID, STAFFNAME, STAFFPHONE, STAFFSALARY, STAFFTYPE)(
    σ_(STAFFTYPE = 'SHIPSTAFF')(STAFF) ⋈ (STAFFID = SHIPSTAFFID) DELIVERY
  )
)
```

*4 marks*

### Part d)

```sql
SELECT D.*
FROM DELIVERY D
JOIN CUSTOMER C ON C.CUSID = D.CUSID
WHERE C.CUSNAME = 'Fara Hezel'
  AND D.DELDATE >= DATE '2018-02-01'
  AND D.DELDATE < DATE '2018-03-01';
```

```text
RA:
π_(DELID, DELDESCRIPTION, DELSTAFFID, SHIPSTAFFID, DELDATE,
   DELTOTALPRICE, CUSID, ADDID)(
  σ_(CUSNAME = 'Fara Hezel' ∧ DELDATE ≥ '2018-02-01'
     ∧ DELDATE < '2018-03-01')(
    DELIVERY ⋈ (CUSID = CUSID) CUSTOMER
  )
)
```

*4 marks*

### Part e)

```sql
SELECT P.*
FROM PRODUCT P
JOIN PRODUCT_DELIVERY PD ON PD.PROID = P.PROID
GROUP BY P.PROID, P.PRONAME, P.PROPRICE,
         P.PROMANUFACTUREDDATE, P.PROEXPIRYDATE, P.PROTYPE
HAVING SUM(PD.QUANTITY) = (
  SELECT MAX(TOTALQTY)
  FROM (
    SELECT SUM(QUANTITY) AS TOTALQTY
    FROM PRODUCT_DELIVERY
    GROUP BY PROID
  ) T
);
```

```text
RA:
π_(PROID, PRONAME, PROPRICE, PROMANUFACTUREDDATE, PROEXPIRYDATE, PROTYPE)(
  PRODUCT ⋈ (PROID = PROID) (
    σ_(TOTALQTY = MAXTOTALQTY)(
      γ_(PROID, SUM(QUANTITY) AS TOTALQTY)(PRODUCT_DELIVERY)
      ×
      ρ_(MAXTOTALQTY)(
        γ_(MAX(TOTALQTY))(
          γ_(PROID, SUM(QUANTITY) AS TOTALQTY)(PRODUCT_DELIVERY)
        )
      )
    )
  )
)
```

*6 marks*

**Marking points**

- 1 mark (a): correct SELECT * FROM STAFF
- 1 mark (a): correct WHERE STAFFSALARY BETWEEN 2000 AND 5000 (or equivalent >=/<=)
- 1 mark (a): correct relational algebra selection σ on STAFF with salary predicate
- 1 mark (b): join CUSTOMER and ADDRESS on CUSID = CUSTID
- 1 mark (b): GROUP BY customer with HAVING COUNT(ADDID) > 1
- 1 mark (b): correct relational algebra using grouping/count and selection > 1
- 1 mark (c): filter STAFFTYPE = 'SHIPSTAFF'
- 1 mark (c): correct NOT EXISTS / NOT IN subquery on DELIVERY.SHIPSTAFFID
- 1 mark (c): correct SQL overall returning staff details
- 1 mark (c): correct relational algebra using set difference (or equivalent) on SHIPSTAFF vs assigned
- 1 mark (d): join DELIVERY and CUSTOMER on CUSID
- 1 mark (d): filter CUSNAME = 'Fara Hezel'
- 1 mark (d): filter DELDATE for February 2018 (correct date range or EXTRACT)
- 1 mark (d): correct relational algebra with join, selection and projection
- 1 mark (e): aggregate PRODUCT_DELIVERY by PROID with SUM(QUANTITY)
- 1 mark (e): find maximum total quantity
- 1 mark (e): select product(s) with total equal to maximum (handles ties)
- 1 mark (e): join to PRODUCT and project product details
- 1 mark (e): correct SQL overall
- 1 mark (e): correct relational algebra using grouping, max and join

## QUESTION 3

Source: `ICT502-2024-JAN` · 20 marks · `model_unofficial`

### Part a)

| ACID property | Meaning |
|---|---|
| Atomicity | A transaction is all-or-nothing: either all operations are applied or none. If a transaction fails part-way, the recovery manager undoes partial changes. Example: a transfer that debits one account but fails before crediting the other must be rolled back. |
| Consistency | A transaction must take the database from one consistent state to another and must not violate integrity constraints (entity integrity, referential integrity, domain constraints, business rules). If the operations would break a constraint, the transaction is aborted. |
| Isolation | Concurrent transactions must not interfere; intermediate uncommitted results of one transaction must not be visible to another. Each transaction appears to execute alone, enforced by concurrency control such as locking/2PL. |
| Durability | Once a transaction commits, its changes are permanent and must survive failure. This is guaranteed by writing the log/updates to stable storage before commit is acknowledged. |

*4 marks*

### Part b)

### i) Deadlock in the schedule

T1 holds a Write Lock on Miya (time 2) and at time 6 requests a Write Lock on Franco, held by T2 (time 4). T2 holds Franco and at time 7 requests a Write Lock on Layla, held by T3 (time 3). T3 holds Layla and at time 7 requests a Write Lock on Miya, held by T1. This forms a circular wait T1 → T2 → T3 → T1; no transaction can proceed.

```mermaid
%% caption: Wait-for cycle causing the deadlock
flowchart LR
  T1(["T1 holds Miya"]) -->|"waits for Franco"| T2(["T2 holds Franco"])
  T2 -->|"waits for Layla"| T3(["T3 holds Layla"])
  T3 -->|"waits for Miya"| T1
  classDef txn fill:#FDECEA,stroke:#C53030,stroke-width:2px,color:#742A2A
  class T1,T2,T3 txn
```

The wait-for graph contains a cycle, so this is a deadlock, not just a lock wait.

### ii) Solution

Deadlock detection and resolution: the DBMS builds a wait-for graph; on detecting the cycle it chooses a victim (e.g. the transaction with the least work done / youngest) and aborts it, releasing its locks. Alternatively, use deadlock prevention such as wait-die / wound-wait timestamp schemes, or enforce a global lock-ordering protocol (always lock Miya before Franco before Layla). In this schedule, aborting T3 (or T1) breaks the cycle.

### iii) Schedule implementing the solution (abort T3 as victim)

| Time | Transaction 1 | Transaction 2 | Transaction 3 |
|---:|---|---|---|
| 1 | Start |  |  |
| 2 | Write Lock Miya |  | Start |
| 3 | Read Miya | Start | Write Lock Layla |
| 4 | Update Miya salary to 6000 | Write Lock Franco | Read Layla |
| 5 | Write Miya | Read Franco | Update Layla salary to 5000 |
| 6 | Write Lock Franco | Delete Franco | Write Layla |
| 7 | wait (Franco held by T2) | Write Lock Layla | Write Lock Miya (held by T1) → cycle detected |
| 8 | wait | wait | ABORT / ROLLBACK T3, release Layla lock |
| 9 | Write Lock Franco granted | (holds Franco, Layla) | (T3 rolled back) |
| 10 | Read Franco | Update Layla salary to 7000 | (T3 restarts) |
| 11 | Update Franco salary to 5000 | Write Layla | Start (restart) |
| 12 | Write Franco | Commit | Write Lock Layla |
| 13 | Commit |  | Read Layla |
| 14 |  |  | Update Layla salary to 5000 |
| 15 |  |  | Write Layla |
| 16 |  |  | Write Lock Miya |
| 17 |  |  | Delete Miya |
| 18 |  |  | Commit |

Any valid schedule that breaks the cycle by aborting one transaction and lets the others complete, with T1/T2/T3 starting at times 1/3/2, earns full marks.

*10 marks*

### Part c)

Shadow paging is a recovery technique that avoids in-place updates by keeping two page tables: the current page table (CPT) and the shadow page table (SPT). Updates are written to new free pages; the CPT points to the new pages while the SPT continues to point to the original pages and is never modified during the transaction.

```mermaid
%% caption: Shadow paging commit and failure paths
flowchart LR
  I["Initial: SPT = CPT<br/>page 1 → A, page 2 → B"] --> U["Update page 1<br/>copy to free block A'<br/>CPT page 1 → A'"]
  U --> C{"Commit or failure?"}
  C -->|"COMMIT"| K["CPT becomes new SPT<br/>database uses A' and B<br/>old A is free"]
  C -->|"FAILURE / ABORT"| R["Discard CPT<br/>restore SPT<br/>database uses A and B<br/>A' is freed"]
  classDef state fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef commit fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  classDef recovery fill:#FDECEA,stroke:#C53030,color:#742A2A
  class I,U,C state
  class K commit
  class R recovery
```

No undo/redo log is needed because the old pages were never overwritten. Atomicity is achieved by the single atomic switch of the page-table pointer; durability requires the new pages and updated page table to be flushed before commit; garbage collection reclaims old pages after commit.

*6 marks*

**Marking points**

- a: 2 marks — correct naming and definition of one ACID property (e.g. Atomicity).
- a: 2 marks — correct naming and definition/explanation of a second ACID property (e.g. Isolation/Durability/Consistency).
- b i): 1 mark — identifies the problem as a deadlock (circular wait).
- b i): 1 mark — explains the cycle: T1 waits for Franco (T2), T2 waits for Layla (T3), T3 waits for Miya (T1).
- b ii): 1 mark — states deadlock detection and resolution (wait-for graph, abort a victim) or a valid prevention scheme (wait-die/wound-wait/lock ordering).
- b ii): 1 mark — explains how the chosen solution breaks the cycle and releases locks so remaining transactions proceed.
- b iii): 2 marks — correct schedule showing T1, T2, T3 starting at original times 1, 3, 2 respectively.
- b iii): 2 marks — shows the victim transaction aborted/rolled back and its locks released.
- b iii): 2 marks — shows the remaining transactions completing (commit) without deadlock, with correct lock/unlock ordering.
- c: 2 marks — defines shadow paging (current page table vs shadow page table, copy-on-write).
- c: 2 marks — illustrates the update process (new page written, CPT updated, SPT unchanged).
- c: 2 marks — illustrates commit (CPT becomes SPT, old pages freed) and abort/failure (restore SPT, discard CPT).

## QUESTION 4

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

The four blanks in the Query Processing figure:

| Blank | Stage / item | Role |
|---|---|---|
| (i) | Query | Input to Query Decomposition. |
| (ii) | Query Optimisation | Stage that uses database statistics. |
| (iii) | Query Evaluation / Query Execution Plan | The optimised plan produced using statistics. |
| (iv) | Query Results | Output of Runtime Query Execution. |

```mermaid
%% caption: Query processing pipeline
flowchart LR
  Q[Query] --> D[Query Decomposition]
  D --> O[Query Optimisation<br/>uses statistics]
  O --> P[Query Evaluation /<br/>Execution Plan]
  P --> E[Runtime Query Execution]
  E --> R[Query Results]
  classDef input fill:#FFF4D6,stroke:#B7791F,color:#5C3D00
  classDef stage fill:#EAF2FB,stroke:#1F4E79,color:#102A43
  classDef output fill:#E8F5E9,stroke:#2F855A,color:#1C4532
  class Q input
  class D,O,P,E stage
  class R output
```

*4 marks*

### Part b)

| Problem of a centralized database | Explanation |
|---|---|
| Single point of failure / poor reliability and availability | All data and processing sit on one site, so a crash or network loss makes the whole system unavailable and can lose data. |
| Bottleneck and poor scalability / high communication cost | All users and transactions contend for one server, so performance degrades as load and geographic spread grow; remote users incur high communication delays and cost. |

*4 marks*

### Part c)

### i) STAFF fragmentation type

**Vertical fragmentation.** STAFF is split by columns (attributes) into a personal fragment and a work fragment, both sharing the key STAFFID so the original relation can be reconstructed by a join.

### ii) Personal and work fragments

```text
Personal = π(STAFFID, STAFFNAME, STAFFADDRESS, STAFFPHONE, STAFFEMAIL)(STAFF)
Work     = π(STAFFID, STAFFSALARY, STAFFROLE, STAFFDEPT)(STAFF)
```

### iii) SALES fragmentation type

**Horizontal fragmentation** (range/derived horizontal fragmentation on SALESDATE). SALES is split by rows into three fragments according to the year ranges 2011–2015, 2016–2020 and 2021–2025.

### iv) SALES fragments

| Fragment | Predicate |
|---|---|
| F1 | σ(SALESDATE ≥ '2011-01-01' ∧ SALESDATE ≤ '2015-12-31')(SALES) |
| F2 | σ(SALESDATE ≥ '2016-01-01' ∧ SALESDATE ≤ '2020-12-31')(SALES) |
| F3 | σ(SALESDATE ≥ '2021-01-01' ∧ SALESDATE ≤ '2025-12-31')(SALES) |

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

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

| Disadvantage | Explanation |
|---|---|
| High runtime overhead / poor performance | The query is parsed, optimised and compiled at execution time; the optimiser must search the plan space and read statistics every time, adding CPU and I/O cost and increasing response time, especially for frequently executed queries. |
| Unpredictable and variable performance | The plan is chosen at run time from current statistics and the actual database state, so the same query may get different plans on different executions. Performance is hard to predict and tune, and stale or missing statistics can produce a poor plan. |

*4 marks*

### Part b)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| USER | UserIC PK, UserName, Email, PhoneNo |
| USER_EMAIL | UserIC PK/FK, Email PK |
| USER_PHONE | UserIC PK/FK, PhoneNo PK |
| OWNER | OwnerID PK, OwnerName, OwnerIC, OwnerPhone, OwnerEmail |
| HOUSE | HouseID PK, FullAddress (Street, City, Postcode, State), OwnerID FK → OWNER |
| FACILITY | FacilityID PK, FacilityName, FacilityCategory {Indoor, Outdoor} |
| HOUSE_FACILITY | HouseID PK/FK → HOUSE, FacilityID PK/FK → FACILITY |
| RENTAL | RentalID PK, UserIC FK → USER, HouseID FK → HOUSE, StartDate, EndDate |

Email and PhoneNo are multivalued attributes of USER; in a relational design they become separate weak entities USER_EMAIL and USER_PHONE. FullAddress is a composite attribute. HOUSE_FACILITY resolves the M:N relationship between HOUSE and FACILITY. HouseID is unique among active rentals, enforcing that a house has at most one current renter.

### Relationships, cardinalities and modalities

| Relationship | Cardinality / modality | Rule |
|---|---|---|
| OWNER — owns — HOUSE | OWNER (1,1) — HOUSE (0,N) | Each house has exactly one owner; an owner may own zero or many houses. |
| USER — rents — HOUSE | USER (0,N) — HOUSE (0,1) | A user may rent zero or many houses over time; at any one time a house is rented by at most one user. |
| HOUSE — has — FACILITY | HOUSE (0,N) — FACILITY (0,N) | M:N, resolved by HOUSE_FACILITY. |
| FACILITY — categorised as — CATEGORY | FACILITY (1,1) — CATEGORY (1,N) | Each facility has exactly one category; a category contains many facilities. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: House rental ERD
erDiagram
  OWNER ||--o{ HOUSE : "1..1 owns 0..N"
  USER ||--o{ RENTAL : "0..N rents 0..1"
  HOUSE ||--o{ RENTAL : "1..1 rented via 0..N"
  HOUSE ||--o{ HOUSE_FACILITY : "0..N has 0..N"
  FACILITY ||--o{ HOUSE_FACILITY : "1..1 linked to 0..N"
  FACILITY }o--|| CATEGORY : "1..1 in 1..N"
```

*14 marks*

### Part c)

| Attribute | Classification | Explanation |
|---|---|---|
| FullAddress in HOUSE | Composite attribute | Composed of Street, City, Postcode and State, which together describe a house's complete address. It is not atomic because it can be decomposed into meaningful components, and is shown in the ERD with child attributes branching from it. |

*2 marks*

**Marking points**

- 4 marks: part a — Two disadvantages of dynamic query processing: (1) High runtime overhead / poor performance — the query is parsed, optimised and compiled at execution time, so the optimiser must search the plan space and access statisti
- 14 marks: part b — Entities, attributes and keys: USER (UserIC [PK], UserName, Email, PhoneNo) - UserIC is the primary key (IC number uniquely identifies a user).
- 2 marks: part c — FullAddress in the HOUSE entity is a composite attribute.
