# Incident Response Playbook

**Policy ID:** IR-04  
**Version:** 2.6  
**Effective date:** April 1, 2026  
**Owner:** Chief Information Security Officer  
**Incident Commander authority:** Security Operations Center  
**Related documents:** SEC-01, DR-01, Corporate Bylaws Article IV

---

## 1. Purpose

This playbook defines how Northstar Governance Systems, Inc. detects, contains, eradicates, and recovers from cybersecurity incidents. It applies to all production environments, corporate systems, and third-party incidents that affect Company data or availability.

## 2. Severity Classification

| Severity | Definition | Examples |
|---|---|---|
| Severity 1 | Material outage, confirmed data exposure, or active ransomware | ERP unavailable, customer data exfiltration |
| Severity 2 | Significant degradation or suspected compromise | Privileged account takeover, regional outage |
| Severity 3 | Limited impact with a workaround | Single-service fault, low-volume phishing |
| Severity 4 | Minor or informational | Blocked malware, policy question |

The Incident Commander assigns severity after triage and consults the CISO for Severity 1 and 2 events.

## 3. Roles

- **Incident Commander:** owns the bridge, timeline, and decision log.
- **Security Lead:** directs investigation and containment.
- **Communications Lead:** coordinates internal and external messaging.
- **Legal Liaison:** evaluates privilege, notification, and regulatory obligations.
- **Executive Sponsor:** the CEO, CFO, or CISO, depending on impact.
- **Scribe:** records actions and timestamps in the incident record.

## 4. Detection and Triage

**4.1 Sources.** Alerts originate from the SIEM, endpoint detection, cloud security posture tools, vendor notifications, and employee reports.

**4.2 Acknowledgment.** Severity 1 alerts must be acknowledged by the on-call security engineer within fifteen (15) minutes. Severity 2 alerts within thirty (30) minutes.

**4.3 Initial Record.** The on-call engineer opens an incident record, records the detection source, and paging history.

## 5. Escalation and Notification

**5.1 Executive Escalation.** The CISO is notified within fifteen minutes of a Severity 1 declaration. The CEO and CFO are notified within one hour for a confirmed material incident.

**5.2 Board Notification.** For a Severity 1 or confirmed material incident, the Incident Commander must notify the Board of Directors within 24 hours of confirmation. Notification is made to the Chair and Audit Committee Chair, with a written summary within 48 hours.

**5.3 Regulatory and Customer Notification.** Legal evaluates state breach laws, SEC disclosure obligations, and contractual notice requirements. Customer notice is sent by the Legal Liaison after facts are verified; the target is 72 hours where contractually required.

**5.4 Vendor Incidents.** A vendor incident affecting Company data is treated as a Company incident for severity and escalation, regardless of the vendor's own notification timeline.

## 6. Containment

Containment options include isolating hosts, revoking sessions and tokens, disabling accounts, rotating secrets, blocking network ranges, and activating the break-glass procedure. The Incident Commander documents the business impact and the risk of each option.

**6.1 Evidence First.** When feasible, acquire volatile memory and relevant logs before wiping or rebuilding a system.

**6.2 Privileged Access.** Any emergency access granted during an incident is reviewed within one business day after containment.

## 7. Eradication and Recovery

The team removes the root cause, validates no persistence remains, and restores from trusted backups. Production restoration requires Security Lead approval and a validation scan.

**7.1 Recovery Priorities.** Tier 0 services are the ERP, revenue platform, identity service, and customer support portal.

**7.2 Verification.** Recovery is complete when monitoring is clean for one full business cycle and the business owner accepts the service.

## 8. Communication

Internal updates occur every two hours for Severity 1. External statements require Legal and Communications approval. The Board summary includes confirmed facts, business impact, containment status, and next update time. The team does not speculate about attribution or data exposure.

## 9. Resilience Targets

**9.1 Recovery Objectives.** The recovery time objective (RTO) for Tier 0 production services is four (4) hours. The recovery point objective (RPO) is fifteen minutes.

**9.2 Dependencies.** If a vendor cannot meet the target, the Incident Commander documents the variance and informs the CISO. The business owner decides whether to invoke an alternate service.

## 10. Post-Incident Activities

**10.1 Post-Incident Review.** A blameless review occurs within ten business days after recovery. The report includes timeline, root cause, control failures, and corrective actions with owners.

**10.2 Evidence Preservation.** Security incident evidence and investigation records must be preserved for seven (7) years after case closure, consistent with the Data Retention Policy.

**10.3 Metrics.** The Security Operations team tracks time to detect, time to contain, time to notify, and percent of corrective actions completed on time.

## 11. Testing and Maintenance

The playbook is tested through an annual tabletop and at least one technical exercise per year. The CISO reviews the document annually or after a Severity 1 incident. Changes to notification times require review by Legal and the Corporate Secretary.

## 12. Appendix - Notification Checklist

- [ ] Declare severity and open incident record.
- [ ] Page CISO, Incident Commander, and Security Lead.
- [ ] Notify CEO/CFO for material impact.
- [ ] Notify Board Chair and Audit Committee Chair within 24 hours of confirmation.
- [ ] Engage Legal for privilege and disclosure assessment.
- [ ] Preserve logs and evidence.
- [ ] Issue customer notice when required.
- [ ] Record all decisions in the timeline.
