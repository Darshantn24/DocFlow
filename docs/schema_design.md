# DocFlow --- Invoice & Receipt Extraction Schema

**Document:** `schema_design.md`\
**Version:** 1.0\
**Status:** Approved baseline for v1 implementation\
**Scope:** Single-page printed invoices and receipts\
**Last updated:** 2026-11-04

------------------------------------------------------------------------

## 1. Purpose and design principles

DocFlow extracts structured information from invoices and receipts and
decides whether each extracted value is sufficiently trustworthy for
straight-through processing (STP).

The system prioritizes correctness, traceability and safe routing over
maximizing automation.

Design principles:

1.  Never silently convert missing or unreadable information into a
    guessed value.
2.  Preserve the evidence and provenance behind every accepted value.
3.  Distinguish document validity from eligibility for automatic
    acceptance.
4.  Treat validation outcomes as `passed`, `failed` or `skipped`; a
    skipped rule is never a pass.
5.  Route uncertain or insufficiently supported results to human review.
6.  Use `Decimal` for monetary and quantity calculations; never use
    binary floating-point for financial values.
7.  Keep the v1 scope deliberately narrow and record deferred
    capabilities explicitly.

## 2. Scope and document types

### 2.1 Supported types

-   **Invoice:** a request for payment, usually between businesses.
-   **Receipt:** proof of payment for a completed transaction.

The classifier must return one of:

-   `invoice`
-   `receipt`
-   `unknown`

A document classified as `unknown`, or one whose type confidence is
below the configured threshold, must go to human review.

### 2.2 Out of scope for v1

-   Credit notes and refund/return documents
-   Purchase orders
-   Multi-page documents
-   Handwritten documents
-   Documents containing multiple currencies
-   General-purpose expense reports or bank statements

Out-of-scope documents must not be silently processed as invoices or
receipts. Route them to review or mark them unsupported with a recorded
reason, according to the application workflow.

## 3. Output structure and field applicability

### 3.1 Header fields

  ----------------------------------------------------------------------------
  Field                  Type              Applies to        Requirement
  ---------------------- ----------------- ----------------- -----------------
  `vendor_name`          string            Both              Required

  `invoice_number`       string            Invoice only      Required

  `transaction_number`   string            Receipt only      Optional

  `document_date`        date              Both              Required

  `currency`             ISO 4217 code     Both              Required

  `subtotal`             Decimal           Both              Invoice:
                                                             conditionally
                                                             required for STP;
                                                             receipt: optional

  `tax`                  Decimal           Both              Optional

  `total`                Decimal           Both              Required
  ----------------------------------------------------------------------------

A field that does not apply to the document type is `not_applicable`. It
is not extracted and is excluded from required-field checks. Do not
represent a non-applicable field as `absent`.

`document_reference` is an optional, derived, read-only output
property: - For invoices, it returns `invoice_number`. - For receipts,
it returns `transaction_number`.

It is not stored as a separately extracted field.

### 3.2 Document date

`document_date` means: - Invoice: the date the invoice was issued. -
Receipt: the date the transaction took place.

The normalized value is represented as an ISO date (`YYYY-MM-DD`).

The original OCR text and printed label are retained as evidence
metadata: - `raw_text`: the exact date text read from the document, for
example `04/03/2026`. - `date_label`: the printed label associated with
the date, for example `Invoice Date`, `Date` or `Transaction Date`. It
may be null if no reliable label is available.

Do not infer an ambiguous day/month order. If the date cannot be
interpreted reliably, set the accepted value to null, mark the field
`unreadable`, preserve a candidate if useful, and route to human review.

Dates outside the target definition are not mapped to `document_date`,
including due dates, delivery dates, service periods, order dates,
separate payment dates, warranty/expiry dates and print/scan/upload
timestamps.

### 3.3 Currency policy

The output currency is an ISO 4217 code, never a symbol.

  -----------------------------------------------------------------------
  Evidence          Accepted value    Provenance        Routing
  ----------------- ----------------- ----------------- -----------------
  Explicit ISO code That code         `extracted`       Eligible for STP
  printed on                                            if other checks
  document                                              pass

  Symbol uniquely   Mapped code       `inferred`, basis Eligible for STP
  mapped to exactly                   `unique_symbol`   if evidence,
  one currency in                                       confidence and
  the configured                                        all other checks
  supported set                                         pass

  Context only,     null; proposed    `none` for        Human review
  such as vendor    code may be a     accepted value    
  country, tax ID   candidate                           
  format or                                             
  language                                              

  Ambiguous symbol, null              `none`            Human review
  such as `$`,                                          
  `kr`, `¥`, `£` or                                     
  `Rs`, when                                            
  multiple                                              
  supported                                             
  currencies remain                                     
  possible                                              

  No currency       null              `none`            Human review
  evidence                                              
  -----------------------------------------------------------------------

A vendor's country does not by itself establish invoice currency.
Context-only inference must not populate the accepted value in v1.

The inference-basis allow-list defaults to `unique_symbol` only. Change
this allow-list only after measuring precision on held-out data and
documenting the decision.

## 4. Monetary and line-item representation

### 4.1 Monetary fields

-   `subtotal`: sum of line items before tax, when stated or reliably
    extracted.
-   `tax`: one aggregated tax amount in v1; multiple printed tax
    components may be summed only when their meaning and arithmetic are
    clear.
-   `total`: final amount payable.

All monetary fields inherit the document-level currency. Individual
amounts do not carry their own currency code in v1.

Use Python `Decimal` for all monetary values. Do not parse financial
values through `float`.

Tax policy: - Tax not mentioned: `value = null`, `status = absent`;
never assume zero. - Explicit printed zero, such as `Tax: 0.00`:
accepted value is `Decimal("0.00")`, with evidence and location. - Tax
present but unreadable: `value = null`, `status = unreadable`; preserve
a candidate if available and route to review.

Discounts, shipping, tips, service charges and rounding adjustments are
out of scope for v1. If these prevent reconciliation, route the document
to review rather than silently adjusting amounts.

### 4.2 Line items

Each line item contains:

  Field           Type      Requirement
  --------------- --------- --------------------------------------
  `description`   string    Required when a line item is present
  `amount`        Decimal   Required when a line item is present
  `quantity`      Decimal   Optional
  `unit_price`    Decimal   Optional

Quantity may be fractional, such as `1.5 kg`. Do not assume a missing
quantity is 1. Do not silently calculate a missing unit price or amount.

Line-item applicability: - Invoice: line items are expected and required
for v1 STP. - Receipt: line items are optional for document validity and
for STP. A receipt with no itemization may still be auto-accepted if all
other required fields, evidence requirements, validations and confidence
gates pass. - If line items are present, every included line must have a
description and amount. An incomplete or unreadable line is sent to
review; do not silently drop it.

## 5. Field-level metadata and provenance

Every applicable extracted field is represented by a field record.

  -----------------------------------------------------------------------
  Attribute                           Meaning
  ----------------------------------- -----------------------------------
  `value`                             Accepted normalized value, or null

  `status`                            `present`, `absent` or `unreadable`

  `provenance`                        `extracted`, `inferred` or `none`

  `confidence`                        Calibrated probability from 0 to 1
                                      for the accepted value; null if not
                                      yet computed or if value is null

  `source_location`                   Page number and bounding box for
                                      supporting evidence; null if
                                      unavailable

  `evidence_text`                     Source text span supporting the
                                      value; null if unavailable

  `location_note`                     Explanation when source location is
                                      unavailable

  `inference_basis`                   Required for inferred accepted
                                      values

  `candidate`                         Optional proposed value that is not
                                      accepted

  `raw_text`                          Original OCR text, retained where
                                      normalization changes the
                                      representation

  `date_label`                        Used only for `document_date`;
                                      original printed date label,
                                      nullable
  -----------------------------------------------------------------------

A bounding box uses a documented coordinate convention consistently
throughout the project. Record page index and coordinate system; do not
mix pixel coordinates and normalized coordinates without an explicit
conversion.

### 5.1 Status and accepted-value invariants

  Status         Accepted value   Provenance                  Candidate
  -------------- ---------------- --------------------------- --------------
  `present`      Non-null         `extracted` or `inferred`   Usually null
  `absent`       Null             `none`                      Null
  `unreadable`   Null             `none`                      Optional

Additional invariants: - `confidence` refers only to the accepted value.
It must be null when `value` is null. - An extracted accepted value must
have `evidence_text`. It should have `source_location`; if unavailable,
record `location_note`. - An inferred accepted value must have a
non-empty `inference_basis`, a reason and non-null confidence. - An
inferred value does not require its own bounding box if its inference
references document evidence. However, an essential inferred field can
qualify for STP only if at least one inference reference has a source
location and its basis type is on the STP allow-list. - `absent` means
the field is not present on the document. `unreadable` means evidence
appears to exist but cannot be read reliably. - `not_applicable` is a
field applicability state, not a field status. It must be represented
separately from the three extraction statuses.

### 5.2 Candidate values

A candidate is a proposal requiring review. It is never consumed as
accepted downstream data.

Create a candidate when: - A field is unreadable but a plausible best
guess exists. - Two or more readings conflict. - Context suggests a
value but the document does not provide sufficient evidence to accept
it.

A candidate carries its own proposed value, confidence, source location
where available and inference basis where relevant. Candidate promotion
occurs only through explicit reviewer confirmation. Record reviewer
identity, timestamp, original candidate and confirmed value. There is no
automatic candidate promotion in v1.

### 5.3 Inference basis

An inference basis contains: - `basis_type`: `unique_symbol`,
`vendor_country`, `tax_id_format`, `language` or `other`. - `reason`:
concise explanation of why the evidence supports the proposed value. -
`references`: one or more evidence references. Each reference contains
evidence text and source location, or a null location with a reason for
document-level cues.

Never invent a bounding box. A reference without a location is traceable
but weaker and cannot by itself satisfy the evidence requirement for an
essential field.

Default STP allow-list: `unique_symbol` only. Other inference bases
require human review.

### 5.4 Missing and unreadable fields

  -----------------------------------------------------------------------
  Situation               Accepted value          Action
  ----------------------- ----------------------- -----------------------
  Optional field absent   null                    No review solely for
                                                  absence

  Required field absent   null                    Human review

  Field unreadable        null; optional          Human review
                          candidate               

  Tax not mentioned       null                    Never assume zero

  Total unreadable        null                    Human review

  Invoice number absent   null                    Human review
  on invoice                                      

  Transaction number      null                    No review solely for
  absent on receipt                               absence

  Currency supported only null; optional          Human review
  by context              candidate               
  -----------------------------------------------------------------------

## 6. Validation rules

### 6.1 Rule result contract

Each validation returns: - `rule_id` - `severity`: `error` or
`warning` - `outcome`: `passed`, `failed` or `skipped` - `reason`:
required for skipped results and useful for failures - relevant field or
line-item references

A skipped rule is neither a pass nor a failure. Every skipped rule must
have a machine-readable reason, such as `SKIPPED_MISSING_INPUT: tax`.

### 6.2 Monetary tolerance

Monetary comparisons use `Decimal` and the document currency's minor
unit: - USD and INR: 0.01 - JPY: 1 - KWD: 0.001

Use a currency metadata table rather than scattering hard-coded
precision assumptions through validation code. If currency is unknown,
any rule requiring currency precision is skipped and the document is
routed to review.

For v1, one minor unit is the maximum reconciliation difference per
comparison. Record this policy in evaluation results; do not silently
widen tolerance to improve scores.

### 6.3 Validation rule catalogue

  --------------------------------------------------------------------------------------
  ID             Level            Severity       Rule                     Failure
                                                                          behavior
  -------------- ---------------- -------------- ------------------------ --------------
  V1             Field            Error          Normalized               Mark
                                                 `document_date` is a     unreadable and
                                                 valid calendar date      review

  W1             Field            Warning        Date is older than       Log; optional
                                                 configurable threshold   review
                                                 (default off)            

  W3             Field            Warning        Date is in the future    Log; optional
                                                                          policy-based
                                                                          review

  V3             Field            Error          Currency is a valid      Review
                                                 supported ISO 4217 code  

  V4             Field            Error          Every present subtotal,  Review
                                                 tax and total is         
                                                 non-negative             

  V5             Field            Error          Every present line-item  Flag line and
                                                 quantity is greater than review
                                                 zero                     

  V6             Field            Error          Every present line-item  Flag line and
                                                 amount is non-negative;  review
                                                 discounts/returns are    
                                                 out of scope             

  V7             Cross-field      Error          When quantity and unit   Flag line and
                                                 price are both present,  review
                                                 their product            
                                                 approximately equals     
                                                 line amount within       
                                                 tolerance                

  V8             Cross-field      Error          For invoices with line   Review
                                                 items, sum of line       
                                                 amounts approximately    
                                                 equals subtotal within   
                                                 tolerance                

  V9             Cross-field      Error          For invoices where       Review; no STP
                                                 subtotal, tax and total  if skipped
                                                 are present, subtotal +  
                                                 tax approximately equals 
                                                 total within tolerance   

  W2             Cross-field      Warning        Effective tax rate (tax  Log; optional
                                                 / subtotal) is outside   review
                                                 configured range         

  V11            Document         Error          All required fields for  Review
                                                 the document type are    
                                                 present                  

  V13            Field/document   Error          Every present accepted   Review; no STP
                                                 field has                for essential
                                                 provenance-appropriate   field with
                                                 traceable evidence       insufficient
                                                                          evidence
  --------------------------------------------------------------------------------------

V12 (currency consistency across individual amounts) is not part of v1.
All amounts inherit document-level currency; individual amount currency
codes are not stored. Multi-currency documents are out of scope.

### 6.4 Null and optional-input behavior

-   V4 checks each non-null monetary value. A null value is not treated
    as zero. Required-field policy and V11 determine whether absence
    requires review.
-   V5 checks quantity only when it is present. Missing optional
    quantity is skipped, not treated as 1 or 0.
-   V6 checks amount for every present line item. A present line item
    without an amount is incomplete and routes to review; it must not be
    silently omitted.
-   V7 runs only when quantity, unit price and amount are all present.
    Otherwise it is skipped with a specific missing-input reason.
    Missing optional quantity or unit price alone does not cause review.
-   V8 runs for invoices when line items and subtotal are available. If
    either is missing or unusable, it is skipped. Because V8 is
    essential for invoice STP, the invoice goes to review.
-   V9 runs only when subtotal, tax and total are all present. Tax
    absent is not zero. If V9 is skipped for an invoice, the invoice
    goes to review because V9 is essential.
-   W2 runs only when tax and subtotal are present and subtotal is
    non-zero. If tax or subtotal is missing, or subtotal is zero, W2 is
    skipped with a reason. W2 is not essential, so this skip alone does
    not affect routing.
-   Receipt line-item checks run only for line items that are present. A
    receipt with no line items does not fail solely because line items
    are absent.

### 6.5 Date parsing

OCR produces raw text, not a normalized date. Date parsing must be an
explicit step: 1. Preserve OCR `raw_text`. 2. Resolve the date using
document evidence and an explicitly configured locale/format policy. 3.
Construct the normalized date only when interpretation is unambiguous.
4. If ambiguous or invalid, set the accepted value to null, mark
`unreadable`, optionally retain a candidate, and route to review.

Do not let a permissive date parser silently decide ambiguous values
such as `04/03/2026`.

### 6.6 Evidence validation (V13)

For an accepted extracted value: - `evidence_text` must be present. -
`source_location` should be present. - If source location is
unavailable, record `location_note`. - An essential extracted field
without a source location is not eligible for STP in v1, even if a note
exists.

For an accepted inferred value: - `inference_basis`, `reason` and
confidence must be present. - At least one reference must have a source
location for an essential field to qualify for STP. - The inference
basis must be on the configured STP allow-list.

V13 verifies evidence existence and traceability. It does not determine
whether the value is correct; calibrated confidence and the routing
policy handle that.

## 7. Field requirements and STP eligibility

  ---------------------------------------------------------------------------------------
  Field                  Invoice validity    Invoice STP    Receipt        Receipt STP
                                                            validity       
  ---------------------- ------------------- -------------- -------------- --------------
  `vendor_name`          Required            Required       Required       Required

  `document_date`        Required            Required       Required       Required

  `total`                Required            Required       Required       Required

  `invoice_number`       Required            Required       N/A            N/A

  `transaction_number`   Optional            Optional       Optional       Optional

  `currency`             Required            Required       Required       Required

  `subtotal`             Optional            Required       Optional       Optional

  `tax`                  Optional            Required by V9 Optional       Optional
                                             in v1                         

  Line items             Expected/required   Required       Optional       Optional

  Line description and   Required when line  Required       Required when  Required when
  amount                 exists                             line exists    line exists

  Line quantity and unit Optional            Optional       Optional       Optional
  price                                                                    
  ---------------------------------------------------------------------------------------

Important distinctions: - A field may be optional for document validity
but required for STP because an essential reconciliation rule depends on
it. - For invoices in v1, absent tax or subtotal prevents STP because V9
or V8/V9 cannot run. This is intentionally conservative. - Receipt line
items are optional. If absent, receipt line-item rules are not run and
do not block STP. - If line items are present but malformed or
unreadable, route to review.

Essential validation rules: - Invoice: V1, V3, V8, V9, V11, V13. -
Receipt: V1, V3, V11, V13.

This list is configurable but changes must be versioned and evaluated.

## 8. Validation outcomes and routing

Routing order:

1.  Any failed error-severity rule → human review.
2.  Warning threshold exceeded or policy-escalated warning → human
    review.
3.  Any essential rule skipped → human review.
4.  Any essential field lacking sufficient evidence → human review.
5.  Otherwise, pass the document to the confidence router.

A warning never rejects a document by itself. W1 and W3 are warnings;
business policy may escalate them to review.

A document is never permanently rejected by extraction validation. A
reviewer may correct it and resubmit it. Unsupported document types may
be marked unsupported under a separate workflow.

### 8.1 Invoice tax policy

Tax is optional for document validity but required for v1 invoice STP
because V9 is essential. If tax is absent: - store null with status
`absent`; - skip V9 with `SKIPPED_MISSING_INPUT: tax`; - route to human
review.

Do not assume tax is zero, even when subtotal equals total. A future
version may add a separately evidenced tax-applicability field and a
measured reconciliation policy.

## 9. Edge cases

### 9.1 W2: zero subtotal

If subtotal is `Decimal("0.00")`, W2 is skipped with reason
`SKIPPED_ZERO_SUBTOTAL: effective tax rate undefined`. No division
occurs. W2 is non-essential, so this skip alone does not affect routing.

### 9.2 W2: missing subtotal

If subtotal is absent or unreadable, W2 is skipped with
`SKIPPED_MISSING_INPUT: subtotal`. Required-field policy and essential
validation rules determine routing.

### 9.3 W2: missing tax

If tax is absent or unreadable, W2 is skipped with
`SKIPPED_MISSING_INPUT: tax`. No division occurs. W2 is non-essential,
so this skip alone does not affect routing.

### 9.4 Receipt without line items

A receipt with no itemized lines is valid for v1. Line-item validation
rules are not applicable and are recorded as skipped/not-applicable
according to the validation result contract. The absence of lines alone
does not block STP.

### 9.5 Ambiguous date

If a date such as `04/03/2026` cannot be disambiguated from document
evidence and configured locale policy, preserve the raw text, mark the
normalized date unreadable and route to review.

## 10. Open decisions deferred to v2

1.  **Invoices without tax:** Consider a separate reconciliation rule
    for subtotal and total only if held-out evaluation shows high
    precision and the document provides evidence that tax is not
    applicable or is included.
2.  **Explicit no-tax statements:** Add a distinct tax-applicability
    field supported by evidence; do not convert it into a zero tax
    amount.
3.  **Receipt total verification:** Consider line-sum reconciliation
    when receipt line items are present.
4.  **Inference allow-list:** Expand beyond `unique_symbol` only after
    measuring precision by inference basis.
5.  **Multi-currency documents:** Add per-amount currency metadata and
    consistency checks only if real data justifies the scope.
6.  **More document types:** Credit notes, purchase orders and
    multi-page documents require separate scope and evaluation.
7.  **Measurement:** Log every review reason, failed rule, skipped rule
    and evidence insufficiency reason to quantify policy cost and
    benefit.

## 11. Implementation notes and acceptance criteria

This document defines the v1 behavior. The implementation must translate
these rules into typed models, validators and tests without weakening
the policy.

Before schema freeze, implement and test at least: - Field
status/value/provenance invariants. - `not_applicable` handling by
document type. - Decimal parsing and non-negative checks. - Currency
code validation against a maintained ISO 4217 source/table. - Date
parsing with ambiguous-date rejection. - Line-item optionality for
receipts and requiredness for invoice STP. - V7 skip behavior when
optional quantity or unit price is absent. - V8/V9 essential skip
routing for invoices. - W2 zero/missing subtotal and missing tax
behavior. - V13 evidence requirements for extracted and inferred
values. - Routing precedence: failed error, escalated warning, essential
skip/evidence failure, confidence router.

Schema implementation is complete only when unit tests cover normal,
absent, unreadable, malformed and boundary cases for each rule. Do not
claim the schema is production-ready solely because Pydantic models
instantiate successfully.

------------------------------------------------------------------------

**Versioning note:** Any change to field meaning, requiredness,
validation logic, evidence policy or routing policy requires a versioned
schema change and an updated evaluation report.
