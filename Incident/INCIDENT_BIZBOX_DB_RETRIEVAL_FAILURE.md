# Incident Report: Bizbox Items and Patients Data Not Loading

**Priority:** Critical (P1)
**System:** Bizbox Hospital Information System
**Affected Server:** ISCMMH Database Server
**Reported By:** IT Support
**Date of Incident:** [YYYY-MM-DD]
**Time Detected:** [HH:MM]
**Time Resolved:** [HH:MM]
**Total Downtime:** [duration]
**Status:** Resolved (root cause pending confirmation)

## 1. Summary

The Bizbox application stayed online and its functions responded normally, but the Items and Patients sections returned no data. Hospital operations that depend on patient and item records were halted for the duration of the outage. Service was restored after backing up the database files and restarting the database server.

## 2. Impact

* Items module did not load any records.
* Patients module did not load any patient information.
* Hospital wide transactions that rely on these modules could not be processed.
* Severity: Critical, since patient care workflows were paralyzed.

## 3. Symptoms

* Application interface opened and navigated normally.
* Application functions responded without errors.
* Data tables for Items and Patients stayed empty or failed to load.
* Network connectivity to the system was confirmed working.

## 4. Initial Diagnosis

**Network check:** The system was pinged and responded. This confirms the host was reachable at the network layer only. It does not confirm that the database service was accepting or answering queries.

**Hypothesis:** The application server was healthy, but the database was failing to return records to the application.

**Basis for hypothesis:** The application functions worked while every data dependent section failed. This pattern points to the data layer rather than the application or the network.

## 5. Actions Taken

1. Connected to the ISCMMH database server through Remote Desktop Connection.
2. Saved all existing SQL files on the server as a safety backup before making any changes.
3. Restarted the database as a whole.
4. Verified that the Items and Patients sections loaded again after the restart.

## 6. Resolution

Restarting the database restored normal data retrieval. The behavior after the restart supports the hypothesis that the database was not serving data correctly before the restart.

## 7. Root Cause

**Confirmed:** Not yet determined.

**Working conclusion:** The database stopped retrieving records while the application remained operational. The restart cleared the condition, but the underlying trigger is unknown.

**Possible causes to investigate:**

* Connection pool exhaustion or the maximum connection limit being reached.
* Long running or blocked transactions holding locks on core tables.
* Memory or resource pressure on the database server.
* Disk space or disk I/O problems on the database volume.
* A hung or degraded database service that was still running but not responding to queries.
* Scheduled jobs, backups, or reports running at the time of failure.

## 8. Evidence to Collect

A restart wipes much of the live state, so the following should be gathered from the period before and during the failure:

* Database server error logs for the time window of the incident.
* Windows Event Viewer entries (System and Application) on the database server.
* Resource usage history for CPU, RAM, and disk.
* List of scheduled tasks, jobs, or backups that ran near the time of failure.
* Number of active users and connections around the time of failure.
* Free disk space on the database volume.

## 9. Preventive and Follow Up Actions

* [ ] Enable monitoring and alerts on the database service, not only on ping.
* [ ] Add a health check that runs an actual query against the Items and Patients tables.
* [ ] Set alerts for connection count, disk space, and memory thresholds.
* [ ] Schedule automated database backups and test the restore process.
* [ ] Review database logs and confirm the root cause using the evidence above.
* [ ] Document a standard recovery procedure for this failure.
* [ ] Define a downtime procedure so wards can continue operating on paper during an outage.
* [ ] Coordinate with the Bizbox vendor if the root cause points to the application or its database configuration.

## 10. Lessons Learned

* A successful ping only proves the host is reachable. It says nothing about whether the database is answering queries.
* When an application works but its data does not load, check the data layer first.
* Back up before restarting. This was done correctly in this incident.
* Capture logs before restarting whenever the situation allows, so the root cause can be identified later.

## 11. Recovery Runbook (Quick Reference)

If this issue happens again:

1. Confirm the symptom: application opens, but Items and Patients show no data.
2. Remote Desktop into the ISCMMH database server.
3. Copy the logs and save all SQL files to a backup location.
4. Record the current connection count and resource usage if possible.
5. Restart the database service.
6. Verify the Items and Patients modules load correctly.
7. Log the incident time, duration, and findings in this document.

## 12. Sign Off

**Prepared by:** [Name], IT Support
**Reviewed by:** [Name]
**Date:** [YYYY-MM-DD]
