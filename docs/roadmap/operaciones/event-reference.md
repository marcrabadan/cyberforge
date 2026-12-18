# Evidence guide for operator practice

Use an anonymized sample. Keep its original offset, host, channel and record ID. Normalize the timeline to UTC and record any measured clock skew separately. A repeated row can be a collector retry. Silence can be a failed collector. Check a second source before inferring either a compromise or a recovery.

## Windows

The first thirteen rows use the Security channel and Microsoft-Windows-Security-Auditing provider. Field names and availability vary by audit policy and event version. Join logon IDs on the same host within a boot. Consult [Microsoft's monitoring reference](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/Appendix-L--Events-to-Monitor) and [System restart guidance](https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/troubleshoot-unexpected-reboots-system-event-logs).

| ID | Evidence to compare | Question for the operator |
|---|---|---|
| 4624 | TargetUserName, TargetLogonId, LogonType, IpAddress | Did the successful session originate where the user or job was expected? |
| 4625 | TargetUserName, Status, SubStatus, LogonType, WorkstationName | Was a failed sign-in caused by a stale scheduled task after rotation? Check cadence before escalating. |
| 4634 | TargetLogonId, LogonType | Which local session ended? Missing logoff records can follow a reboot. |
| 4648 | SubjectLogonId, TargetUserName, TargetServerName, ProcessName | Was explicit credential use part of an approved task? Check the destination log. |
| 4672 | SubjectLogonId, PrivilegeList | Did an expected service acquire special privileges at logon? Check actual use separately. |
| 4688 | NewProcessName, NewProcessId, Creator Process ID, CommandLine when enabled | Does the process tree agree with the maintenance record? Redact arguments. |
| 4720 | SubjectUserName, TargetSid, TargetUserName | Who created the account and which request authorized it? |
| 4726 | SubjectUserName, TargetSid | Was deletion scheduled? Check for services that still reference the SID. |
| 4728 | SubjectUserName, MemberSid, TargetUserName | Was membership in this security-enabled global group approved? |
| 4740 | TargetUserName, Caller Computer Name | Which caller preceded lockout? Reconcile with failures before unlocking. |
| 4768 | TargetUserName, IpAddress, Status | What did the domain controller record for this Kerberos ticket-granting ticket request? |
| 4769 | ServiceName, IpAddress, Status | Does this service ticket request match the expected service and client? Check application logs for actual access. |
| 4776 | TargetUserName, Workstation, Status | Which host requested NTLM credential validation? Compare against logon failures. |
| 1102 | Security · Microsoft-Windows-Eventlog · SubjectUserName, SubjectLogonId | Who cleared the audit log? Preserve remote records and verify authorization. |
| 7045 | System · Service Control Manager · ServiceName, ImagePath, AccountName | Does the installed service match a signed deployment and its approved account? |
| 6008 | System · EventLog · previous shutdown time and host | Compare the unexpected shutdown with power monitoring and restart records. This event alone gives no root cause. |

## Oracle

Compare the exact client endpoint, instance, service, timestamp and error stack. Each code links to the Oracle Database Error Help entry.

| Code | Interpretation and next observation |
|---|---|
| [ORA-00020](https://docs.oracle.com/en/error-help/db/ora-00020/) | Process limit reached. Compare process utilization with session pools and idle workers before changing capacity. |
| [ORA-00054](https://docs.oracle.com/en/error-help/db/ora-00054/) | A resource remained busy at NOWAIT or timeout. Identify the holder and transaction age. |
| [ORA-00060](https://docs.oracle.com/en/error-help/db/ora-00060/) | A deadlock occurred. Inspect the trace for a wait cycle and reconcile transaction outcomes before retry. |
| [ORA-01017](https://docs.oracle.com/en/error-help/db/ora-01017/) | Authentication failed. Check identity, destination service and rotation history without recording credentials. |
| [ORA-01031](https://docs.oracle.com/en/error-help/db/ora-01031/) | Operation lacks privilege. Compare effective grants with the approved operation. |
| [ORA-01555](https://docs.oracle.com/en/error-help/db/ora-01555/) | A consistent read needed older undo. Compare query duration, undo reuse and concurrent writes. |
| [ORA-01653](https://docs.oracle.com/en/error-help/db/ora-01653/) | A table could not extend. Compare tablespace capacity, datafile limits and physical storage. |
| [ORA-04031](https://docs.oracle.com/en/error-help/db/ora-04031/) | Shared memory allocation failed. Identify the named pool and allocation pressure before attributing it to host RAM. |
| [ORA-12154](https://docs.oracle.com/en/error-help/db/ora-12154/) | Client naming failed. Verify the connect identifier and naming configuration before investigating the listener. |
| [ORA-12514](https://docs.oracle.com/en/error-help/db/ora-12514/) | Listener does not recognize the requested service. Compare the service name with current registrations. |
| [ORA-12516](https://docs.oracle.com/en/error-help/db/ora-12516/) | No compatible available handler. Check the protocol stack, registered handlers and saturation. |
| [ORA-12541](https://docs.oracle.com/en/error-help/db/ora-12541/) | No listener at the destination. Compare the endpoint with listener status and the independently observed instance state. |
| [ORA-28000](https://docs.oracle.com/en/error-help/db/ora-28000/) | Account locked. Inspect failed retries, policy and administrative actions before restoring access. |

## Local filter exercises

The [viewer](../../product-website.md) limits text input to 256 KiB and binary EVTX to 8 MiB. Both accept up to 5,000 records. Use a query of at most 160 characters. The browser evaluates one bounded pass per edit, with no wall-clock timeout or user-supplied regex engine. Only the displayed grammar is accepted. Replace the sample values. Comparisons in these simplified filters are case-sensitive. Plain text searches the entire displayed line without regard to case.

| Select | Accepted example | Interpretation |
|---|---|---|
| grep | `grep -F 'offline'` | Literal substring of message |
| awk | `awk '$1 == "db"'` | First logical field is source |
| journalctl | `journalctl -u db` | Source equals unit |
| Get-WinEvent | `Get-WinEvent -FilterHashtable @{Id=4625}` | Matches the numeric Id in exported Windows JSON or a numeric token in plain messages. Check provider and context. EVTX record numbers are excluded. |
| SQL | `SELECT * FROM events WHERE source = 'db'` | Exact source |
| LogQL | `{source="db"} \|= "offline"` | Exact source and message substring |
| Kusto | `events \| where source == "db"` | Exact source |
| Kibana | `source: "db"` | Exact source |
| SPL | `search source="db"` | Exact source |
| Anchored text | `^offline$` | Exact message using letters, digits, spaces, dots, underscores or hyphens. Dots are literal. |

These patterns teach filtering on normalized rows only. No shell, external database, Windows API or logging provider receives the query. No local sample is sent to the instructor.
