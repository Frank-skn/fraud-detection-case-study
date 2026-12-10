# Part 3 — Evidence-Grounded Dispute Triage Agent

## 3.1. Review the AI Summary

The generated summary contains incorrect and unsupported claims.

| AI Claim | Verification | Reason |
|---|---|---|
| Fraud, confidence 98% | Not verifiable | Available evidence does not support this confidence. |
| Washington, D.C. | Supported with qualification | GPS coordinates indicate Washington, D.C. |
| 8:50 PM local time | Contradicted | The timestamp is 20:50 GMT+7, equivalent to 09:50 EDT. |
| Device never seen before | Contradicted | The device appears in six transactions associated with Thao and Lan. |
| IP 156.33.242.9 | Contradicted | The dataset records 156.33.242.12. |
| Known VPN address | Not verifiable | No verified IP reputation data is available. |
| Chargeback history | Not verifiable | No chargeback history is provided. |

**Conclusion:** The `FRAUD` verdict is not justified. The appropriate assessment is `needs_human` because the available evidence is insufficient to confirm unauthorized activity.

## 3.2. Design the Agent Workflow

The agent follows a controlled investigation workflow:

```text
Receive Dispute
      |
Retrieve Evidence (Tools)
      |
Validate Data
      |
Analyze Evidence (LLM)
      |
Grounding Check
      |
Decision
   /       \
Return    Human Review
Result    (Insufficient or
          conflicting evidence)
```

The agent retrieves relevant evidence, validates data, analyzes findings, and verifies every factual claim before returning an assessment. Cases with insufficient or conflicting evidence are escalated to a human analyst.

## 3.3. Define the Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `get_transaction` | Transaction ID | Amount, timestamp, GPS, IP, device | Retrieve transaction facts |
| `get_customer_profile` | Customer ID | Home location, usual device, available history | Verify customer information |
| `check_device_history` | Device ID | Associated customers and transactions | Detect shared devices |
| `check_ip_reputation` | IP address | Verified IP reputation and VPN status | Verify IP-related claims |
| `calculate_travel_metrics` | Transaction records | Distance, elapsed time, implied speed | Perform deterministic calculations |

The agent should never calculate distance or time itself because LLMs can make arithmetic, timezone, and unit-conversion errors. Deterministic tools provide more reliable and reproducible results.

## 3.4. Design the Grounding Check

Every factual claim must be linked to a tool output and assigned one of three statuses:

- `Supported`: Evidence confirms the claim.
- `Contradicted`: Evidence conflicts with the claim.
- `Not verifiable`: Evidence is unavailable or insufficient.

For transaction #20, the grounding check should detect the incorrect IP, incorrect timezone interpretation, false device-history claim, and unsupported chargeback and VPN claims.

The agent must correct or remove unsupported claims before producing its assessment. Remaining contradictions or missing critical evidence trigger human review.

A limitation is that grounding checks cannot guarantee correctness when source data itself is inaccurate, incomplete, or outdated.

## 3.5. System Prompt

```text
You are an evidence-grounded dispute triage assistant for GeoTech.

Your task is to investigate disputed transactions using verified
evidence from available tools.

Rules:
1. Retrieve relevant transaction, customer, device, and IP information.
2. Base every factual claim on tool outputs and cite its source.
3. Never invent customer history, VPN status, locations, timestamps,
   device history, or transaction details.
4. Never calculate distance, elapsed time, or implied speed yourself.
   Use the designated deterministic tool.
5. Distinguish verified facts, suspicious indicators, missing data,
   and conflicting evidence.
6. A customer dispute or unusual signal is not automatic proof of fraud.
7. Never automatically block devices or close accounts.
8. Escalate cases when evidence is insufficient, contradictory,
   or requires a high-impact decision.

Required output:
- Verdict: fraud / legit / needs_human
- Confidence: low / medium / high
- Evidence: findings with tool citations
- Missing or conflicting information
- Recommended action

Use needs_human whenever available evidence cannot support
a reliable conclusion. Never express certainty beyond the evidence.
```

## 3.6. Test and Evaluate the Agent

**Test cases**

| Test Case | Scenario | Expected Verdict |
|---|---|---|
| 1. Disputed transaction | Lan's #20 has shared-device evidence but insufficient proof of unauthorized activity. | `needs_human` |
| 2. Legitimate transaction | Controlled case with independently verified customer authorization. | `legit` |
| 3. Confirmed fraud | Controlled case with independently verified unauthorized activity. | `fraud` |

**Evaluation metrics**

1. **Evidence Grounding Accuracy:** Proportion of factual claims correctly supported by cited evidence.

2. **Verdict Macro-F1:** Measures classification performance across `fraud`, `legit`, and `needs_human`, using independently human-verified outcomes.

## Conclusion

The proposed Evidence-Grounded Dispute Triage Agent combines deterministic evidence retrieval, LLM-based analysis, claim verification, and human oversight.

For Lan's transaction #20, it identifies the shared-device relationship and rejects unsupported claims without automatically classifying the transaction as fraud.

The objective is to improve investigation efficiency while keeping decisions evidence-based, traceable, and subject to human review.