# Overview

**Source agency:** Metropolitan Transportation Authority (MTA)
**Title:** MTA Daily Ridership and Traffic, Quality Checked: Beginning 2020

*Independent student project based on MTA open data. Not an MTA publication.*

## General Description

The MTA runs subways, buses, commuter railroads, paratransit, and bridges and tunnels
in the New York City region. Its Data & Analytics team manages the MTA's open data
program. The 2021 MTA Open Data Law requires the MTA to publish its data in an open
format.

This data asset gives systemwide daily ridership and traffic estimates, with one row
for each calendar day and mode. Most modes begin March 1, 2020. The two congestion
pricing series begin January 5, 2025.

It exists so that users can see whether the source data is complete and current
before they rely on it.

## Data Collection Methodology

The counts are produced and published by the MTA. For how each mode is counted, see the
overview document attached to the [source dataset](https://data.ny.gov/d/sayj-mze2).

This project then:

1. Requests the data daily from the New York State Open Data API and keeps the original
   response.
2. Converts dates and counts from text to proper types.
3. Runs eight quality checks.
4. Publishes a new file only if no critical check fails.

Counts are never estimated, filled in or corrected.

## Statistical and Analytical Issues

- The figures are estimates. The MTA notes that they can differ from official ridership
  totals published elsewhere.
- Units differ. Transit modes count riders, while Bridges and Tunnels and the
  congestion pricing series measure vehicle traffic. Do not add all modes together.
- The two congestion pricing series are related measures. Do not add them together.
- The dashboard shows a 7-day average only when all seven days have a count.

## Limitations

- **Staten Island Railway:** 32 weekend dates between June 21, 2020 and August 15, 2021
  have no count, so weekend averages for that period are incomplete. The source metadata
  reviewed does not give a reason.
- **Late counts:** Congestion pricing counts are published later than other modes. A
  recent row can exist before its count does.
- **Revisions:** Recent counts can change. Each daily run re-pulls a recent window.
  Older revisions are found only when the full history is pulled again.
