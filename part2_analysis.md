# Part 2 — Think Like a Detection Designer

## 2.1. Choose a Rule

Precision measures the proportion of flagged transactions that are confirmed fraud. Recall measures the proportion of confirmed fraud detected.

| Metric | Rule A | Rule B |
|---|---:|---:|
| Flagged/day | 1,500 | 250 |
| Confirmed fraud | 150 | 90 |
| Precision | 10% | 36% |
| Estimated Recall* | 75% | 45% |

*Recall assumes 200 confirmed fraud cases per day belong to the same evaluation population.*

**Decision: Deploy Rule B.**

Rule B has higher precision and generates 250 alerts/day, within the 300-review capacity. Rule A may detect more fraud but generates 1,500 alerts/day, exceeding capacity.

Rule A can be retained as a supplementary risk signal rather than an independent review rule.

**Missing information:** Rule overlap, false-positive distribution, fraud-label reliability, detection latency, and performance across customer segments could change this decision.

**Customer-report bias:** Customer reports are not necessarily reliable ground-truth labels. In Part 1, Thao did not identify specific disputed transactions, Minh did not report fraud, and Lan disputed only transaction #20. Therefore, unreported fraud may be missed, while disputed transactions still require independent verification.

## 2.2. Additional Signal: Cross-Account Shared Device

Part 1 identified device `A8:20:66:58:8D:41` across transactions belonging to Thao and Lan. This pattern is not explicitly covered by Rule A or Rule B.

The proposed signal flags a device associated with more than one distinct customer:

\[
SharedDevice(t)=
\begin{cases}
1 & \text{if distinct customers using device } d_t > 1\\
0 & \text{otherwise}
\end{cases}
\]

The Python implementation is in `src/part2_detection.py`.

**Testing:** Six unit tests passed, covering shared devices, repeated use by one customer, missing values, whitespace normalization, missing columns, and input immutability.

**False positives:** Family members, employees, or users of public devices may legitimately share devices.

**Fraud-ring evasion:** Fraudsters may use separate devices for each account or spoof device identifiers. Therefore, this signal should support investigation prioritization, not automatic fraud decisions.

## 2.3. Conclusion

Rule B is the preferred primary rule because it fits analyst capacity and has higher precision. Cross-account shared-device detection provides complementary evidence for identifying relationships between accounts. Both signals should support human investigation rather than automatically determine fraud.