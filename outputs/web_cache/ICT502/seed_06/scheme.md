# ICT502 — Seed 6 marking scheme

Five questions, 20 marks each, **100 marks** total.
All answers are `model_unofficial`.

## QUESTION 1

Source: `ICT502-2023-JUL` · 20 marks · `model_unofficial`

### Part a)

```sql
-- i)
ALTER TABLE RECORD
  ADD CONSTRAINT fk_record_country
  FOREIGN KEY (PRODUCEDCOUNTRYID) REFERENCES COUNTRY(COUNTRYID);

-- ii)
DELETE FROM COUNTRY;

-- iii)
COMMIT;
```

Yes, a COMMIT is required. The DELETE is a DML operation and is not automatically committed; it is made permanent only by an explicit COMMIT (or by a DDL statement / normal session termination). COMMIT makes the removal permanent and releases the locks.

*5 marks*

### Part b)

### i) Singers whose record was produced in a different country in 2021–2022

```sql
SELECT S.*
FROM SINGER S
WHERE S.SINGERID IN (
  SELECT R.SINGERID
  FROM RECORD R
  JOIN COUNTRY C ON R.PRODUCEDCOUNTRYID = C.COUNTRYID
  JOIN SINGER S2 ON R.SINGERID = S2.SINGERID
  WHERE R.PRODUCEDCOUNTRYID <> S2.COUNTRYID
    AND EXTRACT(YEAR FROM R.RECORDDATE) IN (2021, 2022)
);
```

```text
RA:
π_{SINGERID, SINGERNAME, BIRTHDATE, VOCALTYPE, COUNTRYID}(SINGER) ⋈ (
  π_{SINGERID}(
    σ_{PRODUCEDCOUNTRYID ≠ COUNTRYID
       ∧ (YEAR(RECORDDATE)=2021 ∨ YEAR(RECORDDATE)=2022)}(
      RECORD ⋈ SINGER
    )
  )
)
```

### ii) Singer with the most albums

```sql
SELECT S.SINGERNAME, COUNT(SA.ALBUMID) AS TOTAL_ALBUMS
FROM SINGER S
JOIN SINGER_ALBUM SA ON S.SINGERID = SA.SINGERID
GROUP BY S.SINGERID, S.SINGERNAME
HAVING COUNT(SA.ALBUMID) = (
  SELECT MAX(cnt)
  FROM (
    SELECT COUNT(ALBUMID) AS cnt
    FROM SINGER_ALBUM
    GROUP BY SINGERID
  )
);
```

```text
RA:
γ_{SINGERNAME, COUNT(ALBUMID) AS TOTAL_ALBUMS}(SINGER ⋈ SINGER_ALBUM)
with selection of the maximum count via a nested aggregation
(MAX over the grouped counts).
```

*15 marks*

**Marking points**

- a i) 1 mark: correct ALTER TABLE RECORD syntax
- a i) 1 mark: correct FOREIGN KEY (PRODUCEDCOUNTRYID) REFERENCES COUNTRY(COUNTRYID)
- a ii) 1 mark: uses DELETE FROM COUNTRY (not DROP/TRUNCATE structure change)
- a ii) 1 mark: correct syntax removing all rows while keeping table structure
- a iii) 1 mark: states COMMIT is needed and justifies that DELETE is DML / not auto-committed
- b i) 1 mark: joins RECORD with SINGER (or COUNTRY) correctly
- b i) 1 mark: condition PRODUCEDCOUNTRYID <> singer's COUNTRYID
- b i) 1 mark: year filter on RECORDDATE for 2021 and 2022
- b i) 1 mark: correct projection of singer details
- b i) 1 mark: correct SQL syntax / subquery or join structure
- b i) 1 mark: correct relational algebra selection and projection
- b i) 1 mark: correct relational algebra join and output of singer details
- b ii) 1 mark: joins SINGER with SINGER_ALBUM
- b ii) 1 mark: GROUP BY singer
- b ii) 1 mark: COUNT of albums per singer
- b ii) 1 mark: HAVING / subquery to select maximum count
- b ii) 1 mark: outputs singer name and total number of albums
- b ii) 1 mark: correct SQL syntax
- b ii) 1 mark: correct relational algebra grouping/aggregation
- b ii) 1 mark: correct relational algebra selection of maximum

## QUESTION 2

Source: `ICT502-2025-JUL` · 20 marks · `model_unofficial`

### Part a)

### Entities and attributes

| Entity | Attributes and keys |
|---|---|
| INDUSTRY | IndustryID PK, IndustryName |
| COMPANY | CompanyID PK, CompanyName, CompanyAddress, IndustryID FK |
| MEDICAL_COMPANY | CompanyID PK/FK, MedicalLicenseNo, RegulatoryApprovalBody |
| CONTACT_PERSON | ContactPersonID PK, CPName, CPEmail, CPPhone, Position, CompanyID FK |
| STUDENT | StudentID PK, StudentName, StudentEmail, StudentPhone, Programme, YearOfStudy |
| INTERNSHIP | InternshipID PK, StartDate, EndDate, Duration, Status, StudentID FK, CompanyID FK, ContactPersonID FK, LecturerID FK |
| LECTURER | LecturerID PK, LecturerName, LecturerEmail, Department |
| BACKUP | LecturerID PK/FK, BackupLecturerID PK/FK |

### Relationships

| Relationship | Cardinality | Modality and rule |
|---|---|---|
| STUDENT — has — INTERNSHIP | 1 : M | One student must have one or more internships; each internship belongs to exactly one student. |
| COMPANY — offers — INTERNSHIP | 1 : M | A company may offer many internships; each internship is with exactly one company (company optional, internship mandatory). |
| CONTACT_PERSON — supervises — INTERNSHIP | 1 : M | A contact person may supervise many internships; each internship has exactly one contact person. |
| COMPANY — employs — CONTACT_PERSON | 1 : M | A company has one or more contact persons; each contact person works for exactly one company. |
| LECTURER — monitors — INTERNSHIP | 1 : M | Each internship is monitored or rejected by exactly one lecturer; a lecturer may monitor many internships. |
| LECTURER — backup for — LECTURER | 1 : M (recursive) | Each lecturer has exactly one backup lecturer; a lecturer may be backup to one or more other lecturers. |
| INDUSTRY — classifies — COMPANY | 1 : M | Each company belongs to exactly one industry; an industry may contain many companies. |
| COMPANY — is a — MEDICAL_COMPANY | 1 : 0..1 | Optional, disjoint subtype: a company may be a medical company; every medical company is a company. |

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: SIMS ERD — entity relationships with cardinality and modality
erDiagram
  INDUSTRY ||--o{ COMPANY : "1..1 classifies 0..N"
  COMPANY ||--o{ CONTACT_PERSON : "1..1 employs 0..N"
  COMPANY ||--o{ INTERNSHIP : "1..1 offers 0..N"
  STUDENT ||--|{ INTERNSHIP : "1..1 has 1..N"
  CONTACT_PERSON ||--o{ INTERNSHIP : "1..1 supervises 0..N"
  LECTURER ||--o{ INTERNSHIP : "1..1 monitors 0..N"
  LECTURER ||--|| BACKUP : "1..1 has one backup"
  LECTURER ||--o{ BACKUP : "0..N is backup for"
  COMPANY ||--o| MEDICAL_COMPANY : "ISA optional"
```

*16 marks*

### Part b)

### General constraints

| Constraint | Type | Rule | Enforcement in the schema |
|---|---|---|---|
| Medical-company participation | Conditional participation | A COMPANY row may exist without medical details, but if the company is medical, its license number and regulatory body are mandatory. | MEDICAL_COMPANY shares CompanyID as PK/FK with COMPANY; the subtype row is optional. |
| Lecturer backup | Recursive mandatory participation | Every lecturer must have exactly one backup lecturer and must also act as backup for at least one other lecturer. | BackupLecturerID FK in LECTURER references LecturerID; a uniqueness/participation check enforces one backup per lecturer. |

*4 marks*

**Marking points**

- 1 mark: Correct identification of STUDENT entity with PK and attributes
- 1 mark: Correct identification of LECTURER entity with PK and attributes
- 1 mark: Correct identification of COMPANY entity with PK and attributes
- 1 mark: Correct identification of CONTACT_PERSON entity with PK and attributes
- 1 mark: Correct identification of INTERNSHIP entity with PK, StartDate, EndDate, Duration
- 1 mark: Correct identification of INDUSTRY entity/attribute and relationship to COMPANY
- 1 mark: Correct modelling of MEDICAL_COMPANY subtype with MedicalLicenseNo and RegulatoryApprovalBody
- 1 mark: STUDENT–INTERNSHIP relationship with correct cardinality (1:M) and mandatory modality on student side
- 1 mark: COMPANY–INTERNSHIP relationship with correct cardinality and modality
- 1 mark: CONTACT_PERSON–INTERNSHIP relationship with correct cardinality (1:M) and modality
- 1 mark: CONTACT_PERSON–COMPANY relationship with correct cardinality and modality
- 1 mark: LECTURER–INTERNSHIP monitoring relationship with correct cardinality (1:M) and modality
- 1 mark: Recursive LECTURER backup relationship with correct cardinality and mandatory modality
- 1 mark: Correct use of primary keys and foreign keys throughout
- 1 mark: Clear, complete ERD diagram with all entities, attributes, relationships, cardinalities and modalities
- 1 mark: Appropriate additional assumed attributes included
- 2 marks: First valid general constraint explained correctly with reference to ERD (e.g., medical-company conditional attributes)
- 2 marks: Second valid general constraint explained correctly with reference to ERD (e.g., recursive backup lecturer constraint)

## QUESTION 3

Source: `ICT502-2024-JUL` · 20 marks · `model_unofficial`

### Part a)

| Transaction | Update mode | Recovery action | Reason |
|---|---|---|---|
| T1 | Immediate | Rollback (undo) | Started before the checkpoint and finished before the failure, but its updates were written to the database before commit, so they must be undone. |
| T1 | Deferred | Do nothing | It committed before the checkpoint, so its updates are already permanently in the database. |
| T3 | Immediate | Rollback (undo) | It started before the checkpoint and was still active at the crash, so its uncommitted updates must be undone. |
| T3 | Deferred | Do nothing | Under deferred update no updates were written before commit, so there is nothing to undo. |
| T4 | Immediate | Rollback (undo) | It started after the checkpoint and was active at the crash, so its uncommitted updates must be undone. |
| T4 | Deferred | Do nothing | No updates were written before commit, so there is nothing to undo. |

*6 marks*

### Part b)

### i) Values displayed by Transaction 3

| Read | Value | Why |
|---|---:|---|
| X | 300 | T3 reads X after T1 wrote X = 300. |
| Y | 90 | T3 reads Y after T2 wrote Y = 90 but before T1's later update Y = 290. |
| Z | 400 | T3 reads Z after T1 wrote Z = 400. |

### ii) Concurrency problem

| Aspect | Detail |
|---|---|
| Problem | Lost update (write–write conflict). |
| Interleaving | T1 reads Y = 100 and computes 100 − 10 = 90, writes Y = 90 and unlocks Y. T2 reads Y = 90, computes 90 + 200 = 290 and writes Y = 290. T3 reads Y = 90 before T1's later update to Y = 290 is applied. |
| Why it is wrong | T3 displays a value that is not consistent with the final committed state; it sees a mixture of old and new values (X = 300, Y = 90, Z = 400), an inconsistent read. |
| Serializability | The interleaving is not serializable — it is equivalent to neither T1→T2→T3 nor any other serial order. |
| Root cause | Locks are released before the transaction commits, so other transactions can read and overwrite uncommitted data. |

### iii) Strict 2PL schedule

| Time | Transaction 1 | Transaction 2 | Transaction 3 |
|---:|---|---|---|
| 1 | Write-lock X; read X; X = X + 100; write X | — | — |
| 2 | Write-lock Y; read Y; Y = Y − 10; write Y | — | — |
| 3 | Write-lock Z; read Z; Z = Z × 2; write Z | — | — |
| 4 | Commit; unlock X, Y, Z | — | — |
| 5 | — | Write-lock Y; read Y; Y = Y + 200; write Y | — |
| 6 | — | Commit; unlock Y | — |
| 7 | — | — | Read-lock X; read X; display X |
| 8 | — | — | Read-lock Y; read Y; display Y |
| 9 | — | — | Read-lock Z; read Z; display Z |
| 10 | — | — | Commit; unlock X, Y, Z |

Final display: **X = 300, Y = 290, Z = 400**. T3 reads X and Z after T1 commits and Y after T2 commits, so the schedule is serializable.

*14 marks*

**Marking points**

- 1 mark: (i) Transaction 1 immediate update = Rollback/Undo
- 1 mark: (ii) Transaction 1 deferred update = Do nothing
- 1 mark: (iii) Transaction 3 immediate update = Rollback/Undo
- 1 mark: (iv) Transaction 3 deferred update = Do nothing
- 1 mark: (v) Transaction 4 immediate update = Rollback/Undo
- 1 mark: (vi) Transaction 4 deferred update = Do nothing
- 3 marks: b(i) X = 300, Y = 90, Z = 400 (1 mark per correct value)
- 3 marks: b(ii) explanation of lost update / inconsistent read / non-serializable schedule and premature unlock (1 mark for identifying lost update, 1 mark for inconsistent read by T3, 1 mark for explaining cause: locks released before commit)
- 8 marks: b(iii) correct 2PL schedule with growing/shrinking phases, locks acquired before use, released only after commit, and T3 reads X = 300, Y = 290, Z = 400 (2 marks for correct lock acquisition order, 2 marks for correct commit/unlock placement, 2 marks for T3 reading after T1 and T2 commit, 2 marks for final displayed values)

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

Data dependency in a file-based approach means that data stored in one file depends on (is tied to) data in another file, so the same fact is duplicated across files and a change in one place must be repeated everywhere.

| Aspect | Example |
|---|---|
| Dependency | A sales order file stores the customer's name and address together with each order; the customer address depends on the customer but is repeated in every order record. |
| Update anomaly | If the customer moves house, the address must be updated in every order record. If one record is missed, the files become inconsistent. |
| Root cause | The address is only correct because of redundant copies rather than because of a single controlled source. |

*4 marks*

### Part b)

| Aspect | Typical frequent end-user |
|---|---|
| Role | Business analyst / marketing or sales manager at head office. |
| Activity | Runs reports and queries regularly (for example daily or weekly) rather than doing day-to-day transaction entry. |
| Example analysis | Compares total sales of each product by branch and by month for the first half of the year (slice-and-dice / roll-up), then drills down to monthly trends to decide on promotions and stock levels. |

*3 marks*

### Part c)

### i) Fact and dimension tables

| Table | Type | Key / measure |
|---|---|---|
| SALES | Fact | Measure QUANTITY; foreign keys to PRODUCT, MONTH and BRANCH |
| PRODUCT | Dimension | Product name (key) |
| MONTH | Dimension | Month (key) |
| BRANCH | Dimension | Branch (key) |

### ii) Data cube for Jasin (product × month)

| Product | Jan | Feb | Mar | Apr | May | Jun |
|---|---:|---:|---:|---:|---:|---:|
| Macadamia | 0 | 55 | 0 | 0 | 70 | 0 |
| Hazelnut | 0 | 69 | 0 | 0 | 0 | 20 |
| Peas | 0 | 0 | 175 | 100 | 0 | 0 |

Each cell is the total QUANTITY for that product in that month at the Jasin branch; 0 means no sales recorded in Table 1.0.

### iii) Dicing on PRODUCT = 'Peas'

| Product | Jan | Feb | Mar | Apr | May | Jun |
|---|---:|---:|---:|---:|---:|---:|
| Peas | 0 | 0 | 175 | 100 | 0 | 0 |

Peas at Jasin sold 175 in March and 100 in April, and nothing in the other four months.

```mermaid
%%{init: {'themeVariables': {'primaryColor': '#EAF2FB', 'primaryBorderColor': '#1F4E79', 'lineColor': '#1F4E79'}}}%%
%% caption: Star schema for SALES by product, month and branch
erDiagram
  PRODUCT ||--o{ SALES : "1:N"
  MONTH ||--o{ SALES : "1:N"
  BRANCH ||--o{ SALES : "1:N"
```

*11 marks*

### Part d)

| Quality dimension | Risk without management | Control during ETL |
|---|---|---|
| Accuracy | Inaccurate values are loaded and used for decisions. | Validation and business-rule checks. |
| Completeness | Missing values make reports unreliable. | Required-field and null checks. |
| Consistency | Conflicting values from different sources disagree. | Standardisation and integration rules. |
| Duplication / currency | Duplicate or outdated records distort analysis. | De-duplication and freshness checks. |

Data quality management ensures the warehouse data is accurate, complete, consistent and trustworthy, so the analyses and reports produced for headquarters are reliable and lead to correct business decisions.

*2 marks*

**Marking points**

- 1 mark (a): correct definition/explanation of data dependency in a file-based approach
- 1 mark (a): appropriate example (e.g. customer address repeated in order file)
- 1 mark (a): explanation of the consequence (redundancy / update anomaly / inconsistency)
- 1 mark (a): coherent link between example and dependency
- 1 mark (b): correct identification of a frequent data warehouse end-user (e.g. business/sales analyst or manager)
- 1 mark (b): justification of why this end-user uses the warehouse frequently (decision support, reporting)
- 1 mark (b): valid example of the type of analysis needed (e.g. product sales by branch/month, OLAP roll-up/drill-down)
- 1 mark (c i): correct fact table SALES with measure QUANTITY
- 1 mark (c i): correct dimension tables PRODUCT, MONTH, BRANCH
- 1 mark (c i): correct structure/keys linking fact to dimensions
- 2 marks (c ii): correct filtering to Jasin branch and correct aggregation of quantities per product per month
- 2 marks (c ii): correct product × month cube layout with all three products and six months
- 2 marks (c ii): correct cell values (Macadamia Feb 55, May 70; Hazelnut Feb 69, Jun 20; Peas Mar 205, Apr 100; others 0)
- 1 mark (c iii): correct dice operation selecting PRODUCT = 'Peas'
- 1 mark (c iii): correct resulting slice values (Mar 205, Apr 100, others 0)
- 1 mark (d): need for data quality due to integration of multiple sources / risk of poor data
- 1 mark (d): benefit — accurate, consistent, trustworthy data for reliable analysis and decisions
