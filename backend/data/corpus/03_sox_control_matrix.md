# SOX 404 IT General Controls Matrix

**Document ID:** FIN-SOX-ITGC-Q3-2026  
**Period:** Q3 2026 (July 1 - September 30)  
**Owner:** Chief Accounting Officer  
**Control framework:** COSO 2013 / SOX Section 404  
**Distribution:** Audit Committee, External Auditor, Internal Audit

---

## 1. Scope and Conclusion

This matrix covers the financially significant applications in scope for the Company's Sarbanes-Oxley program: the ERP production environment (FIN-ERP-PRD), revenue platform, consolidation tool, and privileged identity service.

Management concluded that the IT general controls were **effective as designed** for Q3 2026. Operating effectiveness is subject to independent testing by Internal Audit and the external auditor. A control is not effective if evidence shows it operated outside the stated tolerance, even when the design is adequate.

## 2. Key ITGC Controls

### ITGC-07 - Quarterly User Access Recertification

**Requirement:** Access to financially significant applications must be recertified quarterly by the application owner and reviewed by the SOX Program Office. Privileged accounts require an additional review by Security Governance.

**Frequency:** Quarterly  
**Control owner:** Director, ERP Security  
**Q3 test result:** Effective (management self-assessment)

### ITGC-12 - Deficiency Remediation

**Requirement:** High-risk SOX deficiencies must be remediated within 45 calendar days of validation; critical deficiencies within 15 calendar days. Extensions require written approval from the CFO and Audit Committee Chair.

**Frequency:** Continuous  
**Control owner:** SOX Program Office  
**Q3 test result:** Effective (management self-assessment)

### ITGC-15 - Emergency Change Review

**Requirement:** Emergency ERP changes require 24-hour after-the-fact review by the change advisory board, including a security reviewer. Evidence of approval must be attached to the change ticket.

**Frequency:** Per change  
**Control owner:** Director, ERP Operations

### ITGC-19 - Backup and Recovery Testing

**Requirement:** Production backup restoration testing must be performed quarterly, with a recovery time objective (RTO) not exceeding eight (8) hours for Tier 0 financial systems and a recovery point objective (RPO) not exceeding fifteen (15) minutes.

**Frequency:** Quarterly  
**Control owner:** Director, Infrastructure Resilience  
**Q3 test result:** Test executed; measured restoration was 22 hours (see Section 4)

### ITGC-22 - Audit Committee Reporting

**Requirement:** All open high and critical SOX deficiencies must be reported to the Audit Committee monthly until closure, including owner, age, compensating controls, and expected remediation date.

**Frequency:** Monthly  
**Control owner:** SOX Program Office

### ITGC-31 - Segregation of Duties

**Requirement:** Conflicting ERP roles (vendor creation and payment release; journal entry and approval) must be prevented or mitigated by a documented compensating control.

**Frequency:** Continuous  
**Control owner:** Controller

## 3. Q3 Testing Summary

| Control | Design | Operating effectiveness | Evidence reviewed |
|---|---|---|---|
| ITGC-07 | Adequate | Effective per SOX Program Office | 42 of 42 samples |
| ITGC-12 | Adequate | Effective per SOX Program Office | 17 of 17 samples |
| ITGC-15 | Adequate | 2 exceptions noted | 18 of 20 samples |
| ITGC-19 | Adequate | Failed RTO | Restoration test log |
| ITGC-22 | Adequate | Effective | Monthly committee packs |

The Q3 self-assessment did not incorporate the final Internal Audit report, which was issued after the SOX Program Office signed this matrix. The SOX Program Office will reconcile the matrix with Internal Audit's observations in Q4.

## 4. Resilience Test Note

The September 12 disaster recovery exercise restored FIN-ERP-PRD to service in **22 hours**. The exercise succeeded functionally, but exceeded both the 8-hour ITGC RTO and the 4-hour Tier 0 target in the Incident Response Playbook. Infrastructure Resilience opened a problem record (PRB-4419) and proposed a 90-day remediation plan. No customer data was lost; the RPO was 12 minutes.

## 5. Open Items and Management Response

- Two emergency changes lacked the required 24-hour security review; review was completed on day 31.
- The ERP backup restoration test exceeded the RTO by fourteen hours.
- Management believes the RTO variance is attributable to an unplanned storage-array failover and does not rise to a deficiency because the exercise was not a live event.

## 6. Sign-off

Prepared by the SOX Program Office on October 8, 2026. Submitted to the Audit Committee on October 14, 2026. External auditor field work begins November 2, 2026.
