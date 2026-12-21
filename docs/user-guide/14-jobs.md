# Jobs and run details

Long-running work runs as a background job: syncing a data source, ingesting
uploaded files, indexing documents, or executing a managed notebook block. Jobs
run outside the request that started them.

## Run details

Open **Job Run Details** from a SQL or Python block's **Run details** link or
from a chat artifact. The drawer has three tabs:

- **Details** shows the status, timing, trigger, attempt count, execution id, and
  worker.
- **Parameters** shows the payload the run was queued with.
- **Logs** shows the run log lines.

Chart blocks render their data in the browser and do not create a job run.

<!-- docs:capture 14-jobs#2 hash=5da983a72063 -->
1. Select **Run details** on a notebook block to open **Job Run Details**. **Details** shows the status, timing, trigger, attempt count, execution id, and worker.
   ![Select Run details on a notebook block to open Job Run Details. Details shows the status, timing, trigger, attempt count, execution id, and worker.](assets/14-jobs/job-details.png)
2. **Parameters** shows the payload the run was queued with, so you can check what a run was asked to do.
   ![Parameters shows the payload the run was queued with, so you can check what a run was asked to do.](assets/14-jobs/job-parameters.png)
3. **Logs** shows the run's log lines, including the captured output and timing for a Python execution.
   ![Logs shows the run's log lines, including the captured output and timing for a Python execution.](assets/14-jobs/job-logs.png)
<!-- /docs:capture -->
