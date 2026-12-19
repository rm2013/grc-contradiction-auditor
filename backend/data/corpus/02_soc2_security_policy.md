# SOC 2 Security Policy

**Policy ID:** SEC-01  
**Version:** 4.2  
**Effective date:** January 15, 2026  
**Policy owner:** Chief Information Security Officer  
**Review cadence:** Annual  
**Applies to:** Employees, contractors, hosted services, and Tier 1 vendors processing confidential customer data

---

## 1. Purpose and Scope

This policy establishes the minimum security controls for Northstar Governance Systems, Inc. It applies to all production systems, corporate systems that support the SOC 2 Trust Services Criteria, and third parties with access to confidential customer data. Where a vendor agreement is less restrictive than this policy, the stricter requirement applies unless a documented, time-bound exception has been approved under Section 8.

## 2. Governance and Risk Assessment

The Security Governance team maintains the control inventory and performs a formal risk assessment at least annually and whenever a material system or vendor change occurs. Control owners attest to design and operating effectiveness each quarter. Exceptions, compensating controls, and accepted risks are reported to the Audit Committee quarterly.

**GV-01:** The CISO must present the top five information-security risks, including open audit findings, to the Audit Committee every quarter.

**GV-02:** Control failures rated High or Critical require a root-cause analysis within ten business days.

## 3. Access Control

**AC-01:** Access is granted on a least-privilege basis and requires manager, application owner, and, for privileged roles, Security Governance approval.

**AC-06:** Privileged access for administrative and production roles must be reviewed and recertified at least every 90 days by the system owner and the Security Governance team. Third-party privileged accounts are included in this cadence.

**AC-09:** Personnel and contractor access must be revoked within 24 hours of termination, suspension, or a material role change. The identity provider's termination feed is the system of record, and exceptions require CISO approval.

**AC-11:** All administrative access must require phishing-resistant multi-factor authentication (FIDO2 or an equivalent hardware-backed authenticator). SMS and voice callbacks are prohibited for privileged access.

**AC-14:** Break-glass credentials are sealed, monitored, and reviewed within one business day of use.

## 4. Cryptography and Data Protection

**CR-04:** Confidential customer data must be encrypted at rest using AES-256 or stronger, and in transit using TLS 1.2 or higher. Archival copies, backups, and vendor-hosted repositories are in scope.

**CR-05:** Encryption keys are managed through a hardware security module or an approved cloud key-management service. Customer-managed keys must support annual rotation.

**CR-06:** Key rotation must occur at least every twelve months and immediately after suspected compromise.

**CR-07:** Production secrets may not be stored in source code, build logs, or unencrypted collaboration tools.

## 5. Vendor and Subprocessor Management

**VM-01:** Tier 1 vendors are those that process confidential customer data or can materially affect production availability. They are tracked in the Vendor Risk Register.

**VM-03:** Tier 1 vendors must provide an annual SOC 2 Type II report covering a continuous 12-month observation period; a bridge letter is required for any gap exceeding 30 days. The Security Governance team must review the report and document any exceptions before contract renewal.

**VM-05:** Tier 1 vendors must obtain written CISO approval before allowing any subprocessor to process confidential customer data, and must provide the Company with thirty (30) days' prior notice of any subprocessor change.

**VM-08:** Contract renewal packets must include the current vendor risk rating, open remediation items, and evidence that security terms match this policy.

## 6. Logging, Monitoring, and Incident Response

**LM-01:** Security-relevant logs are centralized in the immutable log archive and monitored continuously.

**LM-04:** Log access is restricted to Security Operations and Internal Audit. Retention is governed by the Data Retention Policy.

**IR-01:** Suspected incidents are triaged by the Security Operations Center according to the Incident Response Playbook. The CISO must be notified within fifteen minutes of a Severity 1 declaration.

**IR-03:** A material incident requires executive escalation within one hour. Board notification follows the Incident Response Playbook and the governance expectations recorded by the Corporate Secretary.

## 7. Change Management

**CM-02:** Production changes require peer review, automated security scanning, and an approved change record.

**CM-03:** Emergency changes require after-the-fact review within 24 hours by the change advisory board. The review evidence is retained for audit.

## 8. Exception and Policy Management

**CM-05:** Exceptions to this policy must be time-bound, approved by the CISO, and recorded in the Exception Register (GRC-EX) with a compensating control, risk owner, and expiration date. Exceptions longer than 180 days require Audit Committee acknowledgement.

## 9. Roles and Responsibilities

The CISO owns this policy. Control owners are accountable for evidence. Internal Audit independently tests controls. The Audit Committee receives quarterly reporting on exceptions, incidents, and overdue findings.

## 10. Enforcement

Violations may result in access removal, disciplinary action, or contract remedies. Willful bypass of a privileged-access or encryption control is reported to the Chief Legal Officer.

---

**Approval:** Approved by the CISO and Audit Committee on January 12, 2026.
