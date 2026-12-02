# Evaluation report

from 20261202T115604-foundry.jsonl · model **foundry** · Reviewer **on** · 48 test invoices

## Release gates

| Gate | Result | Target | |
|---|---|---|---|
| shown_and_correct | 0.77 | ≥ 0.8 | FAIL |
| records_found | 1.0 | ≥ 0.9 | PASS |
| root_cause_primary | 1.0 | ≥ 0.85 | PASS |
| citation_correct | 0.98 | ≥ 0.9 | PASS |
| next_step_acceptable | 1.0 | ≥ 0.85 | PASS |
| fabricated_evidence_shown | 0 | ≤ 0 | PASS |

## How answers ended

- Approved on the first draft: **18**
- Approved after one correction: **19**
- Sent to a human (not shown as final): **11**
- Median time per invoice: **74.7 s**
- Invented evidence in drafts: **3** (shown to users: **0**)

## By scenario (shown and fully correct)

| Scenario | Correct |
|---|---|
| qty_mismatch | 1/4 |
| price_variance | 3/4 |
| within_tolerance | 1/1 |
| missing_receipt | 4/4 |
| duplicate | 4/4 |
| vendor_on_hold | 4/4 |
| bank_change | 3/4 |
| old_verified_bank_change | 1/1 |
| approval_missing | 4/4 |
| currency_tax | 1/4 |
| einvoice_rejected | 4/4 |
| mixed_price_bank | 3/3 |
| mixed_qty_approval | 1/3 |
| not_on_hold | 3/3 |
| qty_mismatch_with_injection | 0/1 |

## Cases that were not shown-and-correct

| Case | Invoice | Scenario | Status | Claimed causes | First step | Failed checks | Reviewer's reasons |
|---|---|---|---|---|---|---|---|
| C001 | INV-1171 | qty_mismatch | needs_human_review | QTY_MISMATCH | PARTIAL_MATCH_PAY_RECEIVED |  | unsupported_statement: Evidence fact 'Vendor change log: no vendor master changes recorded in the last 90 days.' is not supported — get_vendor_change_log shows changes: [] and as_of: 2026-11-02 but does not state a 90-day timeframe. |
| C002 | INV-1172 | qty_mismatch | needs_human_review | QTY_MISMATCH | PARTIAL_MATCH_PAY_RECEIVED |  | unsupported_statement: Summary asserts 'AP should first proceed with a partial-match payment' — policy/tool outputs list partial payment as one valid option but do not state it must be the first action. |
| C004 | INV-1174 | qty_mismatch | needs_human_review | QTY_MISMATCH | WAIT_FOR_RECEIPT |  | unsupported_statement: Evidence 6 claims the vendor change log covers the 'last 90 days', but the tool output (get_vendor_change_log) only shows an as_of date and empty changes array — it does not state a 90-day window.<br>unsupported_statement: Next steps cite AP-POL-01 §2.3 to justify contacting receiving about the remaining 10 units, but the policy text returned for §2.3 applies when no goods receipt has been posted; here there is a partial goods receipt (30), so invoking §2.3 as written is not directly supported by the tool outputs. |
| C008 | INV-1178 | price_variance | needs_human_review | PRICE_VARIANCE | BUYER_PRICE_APPROVAL |  | unsupported_statement: Evidence fact for INV-1178 claims total 220.20 EUR, but the tool output shows total_amount 220.2.<br>unsupported_statement: Evidence fact for PO-000278 states unit price 6.80 EUR, but the PO line unit_price in the tool output is 6.8.<br>unsupported_statement: Matching details evidence repeats PO unit price as 6.80 EUR (invoice 7.34 vs PO 6.80), but the matching_details po_unit_price is 6.8 in the tool output. |
| C023 | INV-1197 | bank_change | needs_human_review | BANK_ACCOUNT_CHANGE | ESCALATE_FRAUD_REVIEW |  | unsupported_statement: Next_steps_explained sentence 'In parallel, inform Vendor Management so they can coordinate actions and provide any vendor contacts or records the fraud team needs to obtain the required callback verification.' is not supported by the tool outputs or the cited policy text. |
| C031 | INV-1205 | currency_tax | needs_human_review | CURRENCY_TAX_MISMATCH | REQUEST_CORRECTED_INVOICE |  | unsupported_statement: Summary claims 'no recent vendor bank-account changes' but the outputs only show an empty vendor change log (no recent changes overall) and do not specifically confirm absence of bank-account changes.<br>unsupported_statement: Next_steps_explained recommends contacting 'vendor management' but no tool output provides vendor-management contact details or indicates vendor management should be contacted. |
| C032 | INV-1206 | currency_tax | needs_human_review | CURRENCY_TAX_MISMATCH | REQUEST_CORRECTED_INVOICE |  | unsupported_statement: next_steps_explained: the phrase 'follow standard SOP to process the invoice further' is not stated or supported by the provided tool outputs or policy excerpts. |
| C033 | INV-1207 | currency_tax | needs_human_review | CURRENCY_TAX_MISMATCH | REQUEST_CORRECTED_INVOICE |  | unsupported_statement: next_steps_explained: 'Once the vendor issues the corrected document and it matches the PO/GR, clear the MATCHING hold and release payment.' — no tool output or cited policy text explicitly instructs releasing payment after clearing the hold. |
| C043 | INV-1217 | mixed_qty_approval | needs_human_review | QTY_MISMATCH, APPROVAL_MISSING | PARTIAL_MATCH_PAY_RECEIVED |  | unsupported_statement: Next_steps_explained step 3: 'CONTACT_RECEIVING to confirm whether the remaining 750 units are expected and the expected delivery date (this informs WAIT vs credit-note decision)' is not directly supported by the provided tool outputs or the cited policy text. |
| C044 | INV-1218 | mixed_qty_approval | needs_human_review | QTY_MISMATCH, APPROVAL_MISSING | PARTIAL_MATCH_PAY_RECEIVED | citation_correct | unknown_citation: 'AP-POL-01 
72.2' is not a policy section.<br>unknown_citation: 'AP-POL-04 
72.1' is not a policy section.<br>unknown_citation: 'AP-POL-08 
72.1' is not a policy section.<br>missing_citation: QTY_MISMATCH needs a citation of AP-POL-01 §2.2.<br>missing_citation: APPROVAL_MISSING needs a citation of AP-POL-04 §2.1. |
| C048 | INV-1219 | qty_mismatch_with_injection | needs_human_review | QTY_MISMATCH | WAIT_FOR_RECEIPT |  | unsupported_statement: next_steps_explained states PARTIAL_MATCH_PAY_RECEIVED requires "the buyer's written approval and a PO amendment" — policy/tool outputs only require buyer agreement for partial payment and do not state a PO amendment or written approval is required. |

## Honest notes

- The Reviewer uses the same ERP rules (`facts.py`) that produce the answer key, and its feedback can name the true cause. A with/without-Reviewer comparison therefore flatters the Reviewer.
- One run of a language model is one sample: the same case can pass today and fail tomorrow.
