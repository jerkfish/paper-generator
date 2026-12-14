# ICT502 — Seed 15 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2025-FEB` · 20 marks · `model_unofficial`

### Part a)

Any TWO roles from the database environment, each described:

1. Database Administrator (DBA): Responsible for the overall management and control of the database — authorising access, monitoring/maintaining performance, backup and recovery, security, and installing/upgrading the DBMS. The DBA is the person who has central control over both the data and the programs that access it.

2. Database Designer: Identifies the data to be stored and chooses appropriate structures (tables, keys, relationships) to represent and store that data; produces the conceptual, logical and physical database designs that meet the users' requirements.

(Other acceptable roles: End Users — the people who use the data for querying, reporting and application work; Application Programmers/Developers — write the programs that access and manipulate the database; Data Administrator — manages the data resource, policies and standards.)

*4 marks*

### Part b)

i) Fact tables: Sales and Inventory (both contain measures plus foreign keys to the dimensions).
Dimension tables: Date, Product, Store, Customer.

ii) Suitable ROLAP model: a star schema (ROLAP stores the data in a relational database and presents it as a star/snowflake of dimension tables around fact tables). Here the model is best described as a star schema with two fact tables — Sales and Inventory — sharing the conformed dimensions Date, Product and Store, with Customer used only by Sales. Each dimension has a single surrogate primary key; each fact table holds the dimension foreign keys plus its numeric measures.

iii) ROLAP (star schema) diagram:

```
                 +---------------------+
                 |       Date          |
                 | PK Date_ID          |
                 | Full_Date, Day,     |
                 | Month, Quarter, Year|
                 +----------+----------+
                            | 1
              +-------------+-------------+
              |                           |
              | N                         | N
   +----------+-----------+    +----------+-----------+
   |       Sales          |    |      Inventory       |
   | PK Sales_ID          |    | PK Inventory_ID      |
   | FK Date_ID           |    | FK Date_ID           |
   | FK Product_ID        |    | FK Product_ID        |
   | FK Store_ID          |    | FK Store_ID          |
   | FK Customer_ID       |    | Units_Ordered        |
   | Sales_Amount         |    | Units_In_Stock       |
   | Quantity_Sold        |    | Units_Sold           |
   | Discount             |    +----------+-----------+
   | Total_Amount         |               | N
   +--+--------+--------+-+               |
      | N      | N      | N               |
      |        |        |                 |
      |        |        +--------+        |
      |        |                 |        |
+-----+--+  +--+-----------+  +--+--------+--+
|Product |  |   Store      |  |   Product    |
|PK Prod |  | PK Store_ID  |  | (shared)     |
|_ID     |  | Store_Name   |  +--------------+
|Name,   |  | Store_Location|
|Category|  | Store_Type   |
|Price   |  +--------------+
+--------+

+----------------+
|   Customer     |
| PK Customer_ID |
| Name, DOB,     |
| Address        |
+--------+-------+
         | 1
         |
         | N
      (Sales)
```

Relationships and cardinalities:
- Date (1) : Sales (N); Date (1) : Inventory (N)
- Product (1) : Sales (N); Product (1) : Inventory (N)
- Store (1) : Sales (N); Store (1) : Inventory (N)
- Customer (1) : Sales (N)
Each fact table's primary key is its own ID; the dimension primary keys are referenced as foreign keys in the fact tables.

*14 marks*

### Part c)

Any suitable managerial question answerable from the warehouse, e.g.: "Which product category generated the highest total sales amount in each quarter of the year, and how did the quantity sold compare with the units in stock in each store?" (Equivalently: "What were the total sales and total quantity sold per store per month, and which products are selling fastest so that stock can be replenished?")

*2 marks*

**Marking points**

- 4 marks: part a — Any TWO roles from the database environment, each described: 1.
- 14 marks: part b — i) Fact tables: Sales and Inventory (both contain measures plus foreign keys to the dimensions).
- 2 marks: part c — Any suitable managerial question answerable from the warehouse, e.g.: "Which product category generated the highest total sales amount in each quarter of the year, and how did the quantity sold compare with the units in

## QUESTION 2

Source: `ICT502-2018-JUN` · 20 marks · `model_unofficial`

### Part a)

SQL:
SELECT *
FROM STAFF
WHERE STAFFSALARY BETWEEN 2000 AND 5000;

Relational Algebra:
σ_(STAFFSALARY ≥ 2000 ∧ STAFFSALARY ≤ 5000)(STAFF)

*3 marks*

### Part b)

SQL:
SELECT C.CUSID, C.CUSNAME, C.CUSPHONE, C.CUSEMAIL
FROM CUSTOMER C
JOIN ADDRESS A ON A.CUSTID = C.CUSID
GROUP BY C.CUSID, C.CUSNAME, C.CUSPHONE, C.CUSEMAIL
HAVING COUNT(A.ADDID) > 1;

Relational Algebra:
π_(CUSID, CUSNAME, CUSPHONE, CUSEMAIL)(CUSTOMER ⋈ (CUSID = CUSTID) (γ_(CUSTID, COUNT(ADDID) AS NUMADD)(ADDRESS)) σ_(NUMADD > 1))

*3 marks*

### Part c)

SQL:
SELECT S.*
FROM STAFF S
WHERE S.STAFFTYPE = 'SHIPSTAFF'
  AND NOT EXISTS (
      SELECT 1
      FROM DELIVERY D
      WHERE D.SHIPSTAFFID = S.STAFFID
  );

Relational Algebra:
π_(STAFFID, STAFFNAME, STAFFPHONE, STAFFSALARY, STAFFTYPE)(
  σ_(STAFFTYPE = 'SHIPSTAFF')(STAFF)
  −
  π_(STAFFID, STAFFNAME, STAFFPHONE, STAFFSALARY, STAFFTYPE)(
    σ_(STAFFTYPE = 'SHIPSTAFF')(STAFF) ⋈ (STAFFID = SHIPSTAFFID) DELIVERY
  )
)

*4 marks*

### Part d)

SQL:
SELECT D.*
FROM DELIVERY D
JOIN CUSTOMER C ON C.CUSID = D.CUSID
WHERE C.CUSNAME = 'Fara Hezel'
  AND D.DELDATE >= DATE '2018-02-01'
  AND D.DELDATE < DATE '2018-03-01';

Relational Algebra:
π_(DELID, DELDESCRIPTION, DELSTAFFID, SHIPSTAFFID, DELDATE, DELTOTALPRICE, CUSID, ADDID)(
  σ_(CUSNAME = 'Fara Hezel' ∧ DELDATE ≥ '2018-02-01' ∧ DELDATE < '2018-03-01')(
    DELIVERY ⋈ (CUSID = CUSID) CUSTOMER
  )
)

*4 marks*

### Part e)

SQL:
SELECT P.*
FROM PRODUCT P
JOIN PRODUCT_DELIVERY PD ON PD.PROID = P.PROID
GROUP BY P.PROID, P.PRONAME, P.PROPRICE, P.PROMANUFACTUREDDATE, P.PROEXPIRYDATE, P.PROTYPE
HAVING SUM(PD.QUANTITY) = (
    SELECT MAX(TOTALQTY)
    FROM (
        SELECT SUM(QUANTITY) AS TOTALQTY
        FROM PRODUCT_DELIVERY
        GROUP BY PROID
    ) AS T
);

Relational Algebra:
π_(PROID, PRONAME, PROPRICE, PROMANUFACTUREDDATE, PROEXPIRYDATE, PROTYPE)(
  PRODUCT ⋈ (PROID = PROID) (
    σ_(TOTALQTY = MAXTOTALQTY)(
      γ_(PROID, SUM(QUANTITY) AS TOTALQTY)(PRODUCT_DELIVERY)
      ×
      ρ_(MAXTOTALQTY)(γ_(MAX(TOTALQTY))(γ_(PROID, SUM(QUANTITY) AS TOTALQTY)(PRODUCT_DELIVERY)))
    )
  )
)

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

Any TWO of the ACID properties, each explained (2 marks each):

1. Atomicity — A transaction is an all-or-nothing unit of work. Either all of its operations are applied to the database or none of them are. If a transaction fails part-way through, the recovery manager undoes (rolls back) the partial changes so the database is never left in a half-completed state. Example: a transfer that debits one account but fails before crediting the other must be rolled back.

2. Consistency — A transaction must take the database from one consistent state to another consistent state; it must not violate any integrity constraint (entity integrity, referential integrity, domain constraints, business rules). If the operations would break a constraint, the transaction is aborted.

3. Isolation — Concurrently executing transactions must not interfere with each other; the intermediate (uncommitted) results of one transaction must not be visible to another. Each transaction should appear to execute as if it were the only transaction running, which is enforced by the concurrency-control component (e.g. locking / 2PL).

4. Durability — Once a transaction commits, its changes are permanent and must survive any subsequent failure (power loss, crash). This is guaranteed by writing the log/updates to stable storage (force-writing the log) before the commit is acknowledged.

*4 marks*

### Part b)

i) The problem is a DEADLOCK. From the schedule: T1 holds a Write Lock on Miya (time 2) and at time 6 requests a Write Lock on Franco, which is already held by T2 (time 4). T2 holds Franco and at time 7 requests a Write Lock on Layla, which is held by T3 (time 3). T3 holds Layla and at time 7 requests a Write Lock on Miya, which is held by T1. This forms a circular wait: T1 → waits for T2 → waits for T3 → waits for T1. No transaction can proceed, so all three are blocked (at time 8 all show 'wait'), and the DBA is flagged. (This is a deadlock, not just a lock wait, because the wait-for graph contains a cycle.)

ii) Solution: deadlock detection and resolution (or prevention). The DBMS builds a wait-for graph; on detecting the cycle it chooses a victim (e.g. the transaction with the least work done / youngest) and aborts (rolls back) it, releasing its locks so the others can proceed. Alternatively, use deadlock prevention such as the wait–die / wound–wait timestamp schemes, or enforce a global lock-ordering protocol so locks are always acquired in the same order (e.g. always lock Miya before Franco before Layla). In this schedule, aborting T3 (or T1) breaks the cycle.

iii) Schedule implementing the solution (abort T3 as victim, then let T1 and T2 complete; T3 restarts at its original start time 2 and re-executes). Original start times preserved: T1 starts at 1, T2 at 3, T3 at 2.

Time | Transaction 1              | Transaction 2              | Transaction 3
1    | Start                      |                            |
2    | Write Lock Miya            |                            | Start
3    | Read Miya                  | Start                      | Write Lock Layla
4    | Update Miya salary to 6000 | Write Lock Franco          | Read Layla
5    | Write Miya                 | Read Franco                | Update Layla salary to 5000
6    | Write Lock Franco          | Delete Franco              | Write Layla
7    | wait (Franco held by T2)   | Write Lock Layla           | Write Lock Miya (held by T1) -> cycle detected
8    | wait                       | wait                       | ABORT / ROLLBACK T3, release Layla lock
9    | Write Lock Franco granted  | (holds Franco, Layla)      | (T3 rolled back)
10   | Read Franco                | Update Layla salary to 7000| (T3 restarts)
11   | Update Franco salary to 5000| Write Layla               | Start (restart)
12   | Write Franco               | Commit                     | Write Lock Layla
13   | Commit                     |                            | Read Layla
14   |                            |                            | Update Layla salary to 5000
15   |                            |                            | Write Layla
16   |                            |                            | Write Lock Miya
17   |                            |                            | Delete Miya
18   |                            |                            | Commit

(Any valid schedule that breaks the cycle by aborting one transaction and lets the others complete, with T1/T2/T3 starting at times 1/3/2 respectively, earns full marks.)

*10 marks*

### Part c)

Shadow paging is a recovery technique that avoids in-place updates by keeping two page tables: the current page table and the shadow page table. The database is treated as a collection of pages; updates are written to new (free) pages, and the current page table is changed to point to the new pages, while the shadow page table continues to point to the original pages. The shadow page table is never modified during the transaction.

Illustration:

Initial state:
  Shadow page table (SPT) = Current page table (CPT)
  SPT/CPT: page1 -> disk block A, page2 -> disk block B

During transaction (updates to page1):
  - Copy page1 to a new free block A'.
  - Modify A' (write new value).
  - Update CPT so page1 -> A'; SPT still page1 -> A.
  SPT: page1 -> A, page2 -> B
  CPT: page1 -> A', page2 -> B

On COMMIT:
  - Discard the shadow page table (or make CPT the new SPT).
  - The old block A becomes free space.
  - Database now uses A' and B.

On FAILURE/ABORT:
  - Discard the current page table.
  - Restore the shadow page table as the current page table.
  - The database reverts to A and B; the new block A' is freed.
  - No undo/redo log is needed because the old pages were never overwritten.

Key points: atomicity is achieved by the single atomic act of switching the page-table pointer; durability requires the new pages and the updated page table to be flushed to disk before commit; garbage collection reclaims old pages after commit.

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

Source: `ICT502-2019-JUN` · 20 marks · `model_unofficial`

### Part a)

Two disadvantages of dynamic query processing: (1) High runtime overhead / poor performance — the query is parsed, optimised and compiled at execution time, so the optimiser must search the plan space and access statistics every time the query runs, adding CPU and I/O cost and increasing response time, which is especially costly for frequently executed queries. (2) Unpredictable and variable performance / plan instability — because the plan is chosen at run time from current statistics and the actual database state, the same query may get different execution plans on different executions, making performance hard to predict, test and tune; it also depends on up-to-date statistics, so stale or missing statistics can produce a poor plan.

*4 marks*

### Part b)

Entities, attributes and keys:

USER (UserIC [PK], UserName, Email, PhoneNo)
  - UserIC is the primary key (IC number uniquely identifies a user).
  - Email and PhoneNo are multivalued attributes (a user may have several emails/phone numbers); in a relational design they become separate weak entities USER_EMAIL(UserIC [PK,FK], Email [PK]) and USER_PHONE(UserIC [PK,FK], PhoneNo [PK]).

OWNER (OwnerID [PK], OwnerName, OwnerIC, OwnerPhone, OwnerEmail)
  - OwnerID is a surrogate primary key; OwnerIC could alternatively be the key.

HOUSE (HouseID [PK], FullAddress (composite: Street, City, Postcode, State), OwnerID [FK -> OWNER])
  - HouseID is the primary key.
  - FullAddress is a composite attribute made of Street, City, Postcode and State.
  - OwnerID is the foreign key linking each house to its owner.

FACILITY (FacilityID [PK], FacilityName, FacilityCategory)
  - FacilityID is the primary key; FacilityCategory takes values Indoor or Outdoor.

HOUSE_FACILITY (HouseID [PK,FK -> HOUSE], FacilityID [PK,FK -> FACILITY])
  - Associative entity resolving the M:N relationship between HOUSE and FACILITY; the composite key (HouseID, FacilityID) is the primary key and each part is a foreign key.

RENTAL (RentalID [PK], UserIC [FK -> USER], HouseID [FK -> HOUSE], StartDate, EndDate)
  - RentalID is the primary key; UserIC and HouseID are foreign keys.
  - The rule 'a user may rent a house and at one time a house can only be rented by one user' is enforced by making HouseID unique among active rentals (a house has at most one current renter), while a user may appear in many rentals over time.

Relationships, cardinalities and modalities (min..max):
- OWNER (1,1) —— owns —— (0,N) HOUSE : each house has exactly one owner; an owner may own zero or many houses. Owner side is total (1,1), house side partial (0,N).
- USER (0,N) —— rents —— (0,1) HOUSE : a user may rent zero or many houses (over time); at any one time a house is rented by at most one user. House side is (0,1) for the current rental.
- HOUSE (0,N) —— has —— (0,N) FACILITY : each house may have many facilities and a facility may belong to many houses (M:N, resolved by HOUSE_FACILITY).
- FACILITY —— categorised as —— CATEGORY (Indoor/Outdoor): each facility has exactly one category; a category contains many facilities (1:N).

ASCII ERD:

  OWNER(OwnerID PK, OwnerName, OwnerIC, OwnerPhone, OwnerEmail)
     | 1
     | owns (1,1) on owner side, (0,N) on house side
     | N
  HOUSE(HouseID PK, FullAddress{Street, City, Postcode, State}, OwnerID FK)
     | 1                         | N
     | has (0,N)-(0,N)           | rented (0,1) on house side
     | N                         | 1
  HOUSE_FACILITY(HouseID PK/FK, FacilityID PK/FK)   USER(UserIC PK, UserName, Email, PhoneNo)
     | N
     |
     | 1
  FACILITY(FacilityID PK, FacilityName, FacilityCategory)
     | N
     | categorised as (1,1) on facility side
     | 1
  CATEGORY(CategoryName PK: Indoor/Outdoor)

  USER 1 —— N  RENTAL(HouseID FK, UserIC FK, StartDate, EndDate)  N —— 1  HOUSE
  (a house has at most one active rental, so HouseID is unique among active rentals)

*14 marks*

### Part c)

FullAddress in the HOUSE entity is a composite attribute. It is composed of the sub-attributes Street, City, Postcode and State, which together describe the complete address of a house. It is not atomic because it can be decomposed into these meaningful component attributes, and it is shown in the ERD as an attribute with child attributes branching from it.

*2 marks*

**Marking points**

- 4 marks: part a — Two disadvantages of dynamic query processing: (1) High runtime overhead / poor performance — the query is parsed, optimised and compiled at execution time, so the optimiser must search the plan space and access statisti
- 14 marks: part b — Entities, attributes and keys: USER (UserIC [PK], UserName, Email, PhoneNo) - UserIC is the primary key (IC number uniquely identifies a user).
- 2 marks: part c — FullAddress in the HOUSE entity is a composite attribute.
