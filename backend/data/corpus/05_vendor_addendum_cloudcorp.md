# Addendum 3 - CloudCorp Hosting and Archive Services

**Addendum ID:** ADD-CLOUDCORP-03  
**Underlying agreement:** CloudCorp Enterprise Hosting MSA (effective May 4, 2023)  
**Customer:** Northstar Governance Systems, Inc.  
**Supplier:** CloudCorp Infrastructure, Inc.  
**Addendum effective date:** August 1, 2026  
**Scope:** Dedicated hosting, disaster-recovery region, and encrypted archival storage

---

## 1. Precedence

This Addendum supplements the CloudCorp Enterprise Hosting MSA. For the services described here, this Addendum controls if there is a direct conflict with the underlying agreement, except where the underlying agreement imposes a stricter data-protection obligation required by law.

## 2. Service Commitment

**2.1 Availability.** CloudCorp will provide 99.99% monthly availability for the production hosting environment and 99.9% for the archival service.

**2.2 Maintenance.** Emergency maintenance may occur with four hours' notice. Standard maintenance windows are Sundays from 02:00 to 05:00 Eastern.

## 3. Identity and Access

**3.1 Least Privilege.** CloudCorp administrators use named accounts; shared administrative credentials are prohibited.

**3.2 Just-in-Time Access.** Production administrative access is granted for no more than eight hours per request and requires an approved change or support ticket.

**3.3 Logging.** Administrative activity is logged to an immutable repository for at least one year and made available to Customer on request.

**3.4 Multi-Factor Authentication.** CloudCorp requires hardware-backed FIDO2 security keys for all privileged accounts and does not permit SMS-based authentication for administrative access.

**4.2 Privileged Access Review.** CloudCorp shall review privileged access on a semi-annual basis (every 180 days). Customer may request an off-cycle report for cause. The review covers CloudCorp administrators and Customer-authorized contractor accounts hosted in the CloudCorp environment.

## 5. Encryption and Key Management

**5.1 Primary Storage.** Production volumes are encrypted with AES-256 and customer-specific keys managed in CloudCorp's HSM-backed key service.

**5.2 Key Rotation.** CloudCorp rotates Customer's managed keys annually or upon Customer request, not more than once per quarter.

**5.3 Transit.** Data in transit is protected with TLS 1.3.

**5.6 Archival Backups.** Archival backups older than thirty days may be stored using AES-128 encryption to reduce restore latency on legacy archive appliances. Access to those archives requires a dual-control break-glass request.

## 6. Data Location and Resilience

**6.1 Regions.** Primary data resides in the us-east-2 region; disaster-recovery replicas reside in us-west-2. Customer data will not be transferred outside the United States without written approval.

**6.2 Backups.** CloudCorp performs hourly incremental backups and daily full backups. The contractual recovery time objective is eight hours for the hosted archive.

**6.3 Restoration Testing.** Restoration tests are performed quarterly with Customer participation. Results are delivered within ten business days.

## 7. Subprocessors

**7.1 Authorized Subprocessors.** The current subprocessors are listed at trust.cloudcorp.example/subprocessors.

**7.2 Flow-down.** CloudCorp remains liable for subprocessor acts and omissions to the same extent as its own.

**7.3 Changes.** CloudCorp may engage additional subprocessors without prior notice when required to maintain service availability or security. The subprocessor list is updated annually and made available to Customer on request. Customer's remedy is termination for convenience under Section 12.4 of the underlying MSA.

## 8. Audit and Assurance

**8.1 Audit Reports.** CloudCorp will provide an annual SOC 2 Type II report covering a continuous 12-month period. If the report's coverage gap exceeds thirty (30) days, CloudCorp will provide a bridge letter for the gap.

**8.2 Customer Audits.** Customer may review the SOC 2 report and complete a security questionnaire annually. On-site audits require thirty days' notice and are limited to one per year.

**8.3 Penetration Testing.** CloudCorp commissions an independent penetration test annually and will provide an executive summary upon request.

## 9. Incident Management

**9.1 Notification.** CloudCorp will notify Customer of a confirmed incident affecting Customer data within seventy-two hours, and will provide a written root-cause report within fifteen business days.

**9.2 Cooperation.** CloudCorp will preserve relevant logs for the duration of the investigation and cooperate with Customer's incident response team.

## 10. Data Return and Deletion

**10.1 Export.** Customer may export data in JSON or Parquet format at any time. Standard egress fees apply after the included allotment.

**10.2 Deletion.** Following termination, CloudCorp will delete active Customer data within thirty days and backups within ninety days, subject to legal hold.

## 11. Fees

Hosting fees are $38,500 per month. Archive storage is billed at $0.019 per GB-month. A one-time migration credit of $25,000 applies to the first invoice.

## 12. Signatures

Executed by Rina Calder, Chief Procurement Officer, for Northstar Governance Systems, Inc., and Alicia Chen, VP Enterprise Accounts, for CloudCorp Infrastructure, Inc., on July 24, 2026.

*Note: Section numbering follows the supplier's template; Section 4.1 is intentionally omitted in this Addendum.*
