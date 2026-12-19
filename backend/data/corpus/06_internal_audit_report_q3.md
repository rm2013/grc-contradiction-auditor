# Internal Audit Report - Q3 2026

**Report ID:** IA-2026-Q3  
**Issued:** October 14, 2026  
**Period:** July 1 - September 30, 2026  
**Prepared by:** Internal Audit, Northstar Governance Systems, Inc.  
**Distribution:** Audit Committee, Chief Financial Officer, Chief Information Security Officer, General Counsel  
**Overall rating:** Needs Improvement

---

## 1. Executive Summary

Internal Audit completed eleven engagements in Q3 2026 covering SOX IT general controls, privileged access, vendor governance, resilience, and data retention. The overall control environment remains capable of detecting errors, but remediation discipline and Board reporting require improvement.

At September 30, 2026, **eleven findings remained open: three critical, five high, and three medium**. Two of the critical findings relate to production access and one relates to an unpatched ERP vulnerability. Management has begun remediation on all three.

The final report was issued to the Audit Committee on October 14, 2026, eight days before the Q3 Board executive summary was circulated. Internal Audit did not receive a request to omit any finding from Board materials.

## 2. Scope and Methodology

We tested 42 controls, inspected 186 evidence items, performed walkthroughs with control owners, and re-performed selected configuration checks in the ERP, identity provider, and vendor-management systems. We considered the Committee of Sponsoring Organizations framework and the Company's SOC 2 and SOX control criteria.

## 3. Summary of Findings

| Ref | Finding | Severity | Status |
|---|---|---|---|
| IA-01 | Terminated contractor access not revoked | Critical | Open |
| IA-02 | SOX access deficiencies exceed remediation SLA | High | Open |
| IA-03 | Unpatched ERP vulnerability (see footnote 3) | Critical | Open |
| IA-04 | Third-party access review cadence accepted without exception | High | Open |
| IA-05 | Subprocessor changes lacked required notice | High | Open |
| IA-06 | Vendor retention terms exceed corporate schedule | Medium | Open |
| IA-07 | Emergency change reviews performed late | Medium | Open |
| IA-08 | Disaster recovery test exceeded RTO | High | Open |
| IA-09 | Board minutes did not reflect policy escalation target | Medium | Open |
| IA-10 | Related-party renewal lacked committee approval | High | Open |
| IA-11 | Evidence completeness for quarterly recertification | Medium | Open |

## 4. Detailed Findings

### IA-01 - Terminated Contractor Access (Critical)

We compared the human-resources termination feed to active accounts in the ERP and VPN for the quarter. Five terminated contractor accounts retained active ERP and VPN access for an average of 47 days after separation, contrary to the 24-hour deprovisioning requirement in SEC-01 AC-09. One account approved two vendor payments after the contractor's end date. Management disabled the accounts on October 2.

**Root cause:** The contractor termination process relied on a manual email and did not feed the identity provider automatically.  
**Management response:** Automate the feed by November 30 and perform a full reconciliation by October 31.

### IA-02 - SOX Access Deficiency Aging (High)

Two high-risk ERP access findings remained open for 118 and 96 days, exceeding the 45-day remediation standard in ITGC-12. Both were initially documented in Q1. The SOX Program Office marked the related control as effective in the Q3 matrix based on a sample that excluded the open segregation-of-duties issues.

**Root cause:** Ownership was transferred twice and compensating controls were not documented.  
**Management response:** Assign a single owner and complete remediation by November 15.

### IA-03 - Critical ERP Vulnerability (Critical)

The ERP production cluster was missing a vendor security update for a remote-code-execution vulnerability. Network segmentation reduced but did not eliminate exposure. The detailed timeline is in Appendix A and is referenced in footnote 3.

### IA-04 - Third-Party Access Review Cadence (High)

CloudCorp's 180-day privileged access review cadence was accepted by IT operations without a documented CISO exception in GRC-EX. The vendor addendum was approved in July and the first review under the new cadence occurred in September. IT operations considered semi-annual review sufficient for a hosted archive.

**Root cause:** The vendor-management team treated the contractual cadence as controlling and did not compare it to SEC-01 AC-06.  
**Management response:** File an exception or renegotiate the clause by December 15.

### IA-05 - Subprocessor Governance (High)

CloudCorp added two subprocessors during Q3. The vendor's annual web posting was the only notice provided. Vendor Management could not produce the thirty-day advance notice or CISO approval required for Tier 1 subprocessors handling confidential data. The CloudCorp addendum permits changes without prior notice when needed for availability or security.

**Root cause:** The addendum's notice provision was not compared with the internal vendor policy during legal review.  
**Management response:** Issue a contract amendment and require quarterly subprocessor attestations.

### IA-06 - Vendor Retention (Medium)

Acme's master agreement retains Customer Data, including logs, for ten years after termination. The corporate retention schedule requires deletion at seven years. Legal is evaluating whether the vendor's legal-hold obligation provides a valid exception.

### IA-07 - Emergency Change Reviews (Medium)

Two emergency ERP changes received security review on day 31 rather than within 24 hours. No unauthorized code was found.

### IA-08 - Resilience Test (High)

The September disaster-recovery exercise restored FIN-ERP-PRD in 22 hours. The ITGC target is 8 hours and the Incident Response Playbook Tier 0 target is 4 hours. The exercise was reported to the Board as successful.

### IA-09 - Governance Documentation (Medium)

The September Board minutes state a 72-hour cyber notification expectation. The Incident Response Playbook requires Board notification within 24 hours for a material incident. The Corporate Secretary was asked to reconcile the documents within thirty days under Bylaws Section 4.2, but the playbook remains unchanged.

### IA-10 - Related-Party Approval (High)

The Acme renewal exceeds the $250,000 Audit Committee threshold in Bylaws Section 1.3. The Board approved the renewal at its September meeting without Audit Committee review. The relationship was disclosed in the minutes but the interested director did not recuse from the vote.

## 5. Appendix A - Detailed Observations

> Footnote 3: The ERP production cluster (FIN-ERP-PRD) remained exposed to CVE-2026-31842 for 62 days, 47 days beyond the 15-day critical remediation SLA. No compensating control was effective during the exposure window.

The vulnerability was identified by the vendor on July 18, validated by Security Operations on July 21, and patched on September 17. Change freeze restrictions during the quarter-end close delayed the production change. The CISO approved an interim segmentation rule, but Internal Audit's penetration test bypassed it through a misconfigured management jump host.

## 6. Appendix B - Management Summary

Management agrees with nine findings and partially agrees with IA-04 and IA-08. The CFO has committed to a remediation dashboard delivered to the Audit Committee monthly. Internal Audit will perform follow-up testing in Q4 and report closures using the same reference IDs.

## 7. Auditor Statement

The findings above are based on evidence available as of October 10, 2026. Internal Audit received full cooperation from management. Final closure requires evidence that the control operates effectively for at least one full cycle.
