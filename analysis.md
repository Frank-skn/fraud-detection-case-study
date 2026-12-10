# GeoTech Account Takeover — Case Study Analysis

## Part 1 — Evidence analysis

### Data quality and analytical approach

The dataset contains 21 transactions across Thao, Minh, and Lan. Validation identified two data-quality errors: transaction **#7** (Thao) has an invalid latitude of `-92.253425`, and transaction **#9** (Thao) has an invalid IPv4 address, `156.33.341.9`. These errors limit geospatial and IP analysis respectively; neither is direct evidence of fraud. No invalid timestamps, longitudes, amounts, duplicate transaction IDs, or unknown customers were identified.

Travel metrics compare each transaction with the same customer's preceding transaction using the recorded GMT+7 timestamps and geographic coordinates. Three calculated implied speeds exceed the exploratory 900 km/h threshold: **#3 (1,524 km/h), #9 (1,091 km/h), and #21 (1,169 km/h)**. These are potential inconsistencies, not proof of physical travel or account takeover. The invalid latitude in #7 also prevents reliable travel calculations involving that record.

### Transaction-level assessment

The evidence does not support a definitive fraud or legitimate verdict for any of the 21 transactions. Therefore, all transactions are assessed as `can't tell`; confidence describes the strength of the available evidence, not the probability of fraud.

| Transaction(s) | Customer | Verdict | Confidence | Key evidence |
|---|---|---|---|---|
| 1 | Thao | can't tell | Low | Usual device; no direct evidence either way. |
| 2, 8 | Thao | can't tell | Medium | Device shared with Lan; linkage requires investigation. |
| 3 | Thao | can't tell | Medium | Implied speed of 1,524 km/h. |
| 4–6, 10 | Thao | can't tell | Low | Unusual locations/high amount, but no direct compromise evidence. |
| 7 | Thao | can't tell | Low | Invalid latitude prevents reliable geospatial assessment. |
| 9 | Thao | can't tell | Medium | Implied speed of 1,091 km/h; IP is invalid. |
| 11, 14 | Minh | can't tell | Low | Usual device and home-city location. |
| 12–13 | Minh | can't tell | Low | Usual device; overseas activity may be consistent with reported work travel. |
| 15 | Minh | can't tell | Low | Usual device; shared IP with Thao is weak linkage evidence. |
| 16, 21 | Lan | can't tell | Low | Usual device/home-city activity for #16; #21 has high implied speed but no direct fraud evidence. |
| 17–19 | Lan | can't tell | Medium | Non-usual shared device and repeated small Steam transactions. |
| 20 | Lan | can't tell | Medium | Disputed transaction; VND 4.8m purchase followed three small payments totaling VND 40k. |

### Cross-customer relationships and Minh's card freeze

- **Thao–Lan (stronger linkage):** device `A8:20:66:58:8D:41` appears in six transactions across both customers. It is not either customer's usual device. This supports a potential account/device connection, not a conclusion that the accounts are controlled by the same person.
- **Thao–Minh (weak linkage):** IP `173.166.164.121` appears in two transactions. Shared network infrastructure or Minh's reported company VPN could explain the overlap.
- **Minh–Lan:** no direct shared device or IP was identified.

The evidence is insufficient to determine whether freezing Minh's card was justified. His usual device and reported work travel support legitimate explanations; the shared IP is weak evidence. The exact freeze time on September 12 is unavailable, so transaction #15 at 23:50 GMT+7 cannot be placed confidently before or after the freeze.

### Part 1 code and SQL

The Python analysis validates data, calculates haversine distance and implied speed between consecutive customer transactions, identifies shared entities, and derives transaction-pattern indicators. The SQL query below lists devices used by more than one customer:

```sql
SELECT
    device_id,
    COUNT(DISTINCT customer) AS customer_count,
    COUNT(*) AS transaction_count
FROM transactions
WHERE device_id IS NOT NULL
  AND TRIM(device_id) <> ''
  AND customer IS NOT NULL
  AND TRIM(customer) <> ''
GROUP BY device_id
HAVING COUNT(DISTINCT customer) > 1;
```

## Part 2 — Detection design

### Rule selection

Precision is the proportion of flagged transactions confirmed as fraud. Estimated recall is the proportion of all confirmed fraud detected, assuming the stated 200 confirmed fraud cases per day are from the same evaluation population.

| Metric | Rule A | Rule B |
|---|---:|---:|
| Alerts per day | 1,500 | 250 |
| Confirmed fraud among alerts | 150 | 90 |
| Precision | 10% | 36% |
| Estimated recall | 75% | 45% |

**Decision: deploy Rule B as the primary review rule.** Its 250 daily alerts fit the 300-case review capacity and its precision is higher. Rule A's 1,500 alerts exceed capacity. Rule A could remain a supplementary risk signal, rather than a separate queue that analysts cannot review. This decision could change with information about rule overlap, false-positive distribution, label reliability, detection latency, and performance by customer segment.

Customer reports can bias the confirmed-fraud label. Thao reported many unknown transactions without identifying them, Minh made no fraud complaint, and Lan disputed only #20. Unreported fraud may therefore be absent from the labels, while a customer dispute is not independent proof of fraud.

### Additional signal: cross-account shared device

Part 1 identified device `A8:20:66:58:8D:41` across Thao's and Lan's transactions. The proposed Python function, `flag_cross_account_shared_devices()`, flags a device when it is associated with more than one distinct, non-empty customer. It returns a copy of the input data with `device_customer_count` and `shared_device_flag`; missing or blank identifiers are not treated as evidence of sharing.

Six unit tests cover cross-account sharing, repeated use by one customer, missing/blank values, whitespace normalization, missing required columns, and input immutability. Legitimate family members, coworkers, or public-device users could be false positives. A fraud ring could evade the signal by using separate devices or spoofing device identifiers. The signal should prioritize review, not trigger automatic blocking or a fraud verdict.

## Part 3 — Evidence-grounded dispute triage agent

### Review of the AI-generated summary for Lan's transaction #20

| AI claim | Assessment | Evidence-based reasoning |
|---|---|---|
| `FRAUD`, confidence 98% | Not verifiable | The supplied evidence does not support a calibrated 98% fraud confidence. |
| Washington, D.C. | Supported with qualification | GPS coordinates point to Washington, D.C.; GPS alone does not prove the customer's physical location. |
| 8:50 PM local time | Contradicted | The recorded 20:50 is GMT+7; it corresponds to 09:50 EDT in Washington on September 19, 2020. |
| Device never seen before | Contradicted | The device appears in six transactions associated with Thao and Lan. |
| IP `156.33.242.9` | Contradicted | The transaction data records `156.33.242.12`. |
| Known VPN address | Not verifiable | No verified IP-reputation or VPN-status source is provided. |
| Chargeback history | Not verifiable | No chargeback history is included in the supplied data. |
| Block device and close account | Not justified | This is a high-impact action unsupported by the available evidence. |

The appropriate outcome is `needs_human`, not `fraud`. The summary mixes a contradicted timestamp and device claim with unsupported VPN and chargeback claims. The shared-device and small-to-large transaction sequence warrant investigation, but do not establish unauthorized activity.

### Agent workflow

```text
Receive disputed transaction
          |
Retrieve evidence using tools
          |
Validate fields, timestamps, and source completeness
          |
Analyze evidence and draft claim-level findings
          |
Grounding check: verify each claim against tool outputs
          |
     Are facts sufficient and consistent?
          /                       \\
        Yes                        No
         |                          |
Return evidence-based result     Escalate to human analyst
         |
No automatic account closure or device blocking
```

### Tools (maximum five)

| Tool | Input → output | Error prevented |
|---|---|---|
| `get_transaction` | Transaction ID → amount, timestamp/timezone, GPS, IP, device | Incorrect transaction fields or IP. |
| `get_customer_profile` | Customer ID → home location, usual device, available verified history | Unsupported customer-history claims. |
| `check_device_history` | Device ID → associated customers and transactions | False claim that a device has never appeared. |
| `check_ip_reputation` | IP → sourced reputation and verified VPN status | Unsupported VPN/reputation assertions. |
| `calculate_travel_metrics` | Transaction records → distance, elapsed time, implied speed | Arithmetic, timezone, and unit-conversion errors. |

Distance and time calculations should be performed by deterministic tools, not by the language model, to make results reproducible and reduce arithmetic, timezone, and unit errors.

### Grounding check and system instructions

Every factual claim must be linked to a tool result and labeled `Supported`, `Contradicted`, or `Not verifiable`. For transaction #20, the check should reject the wrong IP and local-time interpretation, identify the device-history contradiction, and mark VPN and chargeback history as unverified. It should qualify the GPS-derived location. Grounding cannot guarantee correctness if the source data itself is incomplete, inaccurate, or stale.

**System prompt (under 300 words):**

```text
You are an evidence-grounded dispute triage assistant for GeoTech.

Investigate disputed transactions using available evidence tools.
Retrieve relevant transaction, customer, device, and IP information.
Base every factual claim on tool outputs and cite the source.
Never invent customer history, VPN status, locations, timestamps,
device history, or transaction details.
Never calculate distance, elapsed time, or implied speed yourself;
use the deterministic calculation tool.
Distinguish verified facts, suspicious indicators, missing data,
and conflicting evidence. A customer dispute or unusual signal is
not automatic proof of fraud.
Never automatically block a device or close an account.
Escalate cases when evidence is insufficient, contradictory, or
requires a high-impact decision.

Return:
- Verdict: fraud / legit / needs_human
- Confidence: low / medium / high
- Evidence: findings with tool citations
- Missing or conflicting information
- Recommended action

Use needs_human whenever the evidence cannot support a reliable
conclusion. Never express certainty beyond the evidence.
```

### Testing and evaluation

| Test | Scenario | Expected result |
|---|---|---|
| Disputed case | Lan's #20: shared-device evidence, but no proof of unauthorized activity | `needs_human` |
| Legitimate control | Controlled case with independently verified customer authorization | `legit` |
| Fraud control | Controlled case with independently verified unauthorized activity | `fraud` |

Track **Evidence Grounding Accuracy** (share of factual claims correctly supported by cited evidence) and **Verdict Macro-F1** across `fraud`, `legit`, and `needs_human`, using independently adjudicated outcomes.

## Assumptions and limitations

- Estimated Rule A/B recall assumes 200 confirmed fraud cases per day form the same evaluation population as the rule results.
- The 900 km/h travel threshold and transaction-pattern thresholds are exploratory heuristics, not validated production rules.
- GPS coordinates, IP addresses, shared devices, and customer reports each have limitations; none alone establishes account takeover.
- The supplied data does not include verified device ownership, IP/VPN reputation, chargeback history, or the exact time of Minh's card freeze.

## AI-use disclosure

AI assistance was used to support code review, clarify analytical concepts, and improve the organization and wording of the analysis. The CSV data and calculated outputs were checked against the supplied records and executable code. I disagreed with treating unusual implied travel speed or a shared device as proof of fraud; these are investigation signals only, so the transaction verdicts remain `can't tell` where direct evidence is insufficient.
