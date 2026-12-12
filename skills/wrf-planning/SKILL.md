---
name: wrf-planning
description: Review GFS WRF experiment designs without starting a solver.
---
Collect UTC initialization, domain center in degrees, spacings in metres, duration in hours, available ranks and independent input availability. Call plan_wrf and domain_outline. Reject unsupported spacing and never change the requested area silently. Present margins, approximate budgets, physics IDs and spin-up caveats. Check geo_em before interpreting terrain. A valid plan does not establish executable qualification. Hand the reviewed recipe to the operator. For failed jobs use job_status and report the failed stage. Do not request credentials or raw logs.

