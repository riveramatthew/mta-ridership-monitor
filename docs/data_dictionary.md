# Data dictionary

| Column Name | Data Type | Data Description |
|---|---|---|
| date | Date | Calendar day the travel took place, including weekends and holidays. Never blank. |
| mode | Text | The MTA service or crossing being measured, as listed below. Never blank. |
| count | Number | Estimated total ridership or traffic for that mode on that day. Blank means no value was published. It does not mean zero. Zero (0) means a value of zero was published. |

Each combination of `date` and `mode` appears once.

## Values in the mode column

| Value | Meaning | Begins |
|---|---|---|
| Subway | New York City Subway | March 1, 2020 |
| Bus | MTA buses | March 1, 2020 |
| LIRR | Long Island Rail Road | March 1, 2020 |
| MNR | Metro-North Railroad | March 1, 2020 |
| SIR | Staten Island Railway | March 1, 2020 |
| AAR | Access-A-Ride, the MTA's paratransit service | March 1, 2020 |
| BT | Bridges and Tunnels | March 1, 2020 |
| CBD Entries | Entries to the Central Business District | January 5, 2025 |
| CRZ Entries | Entries to the Congestion Relief Zone | January 5, 2025 |

## Changes from the source

| Source | Here |
|---|---|
| `date` is a text timestamp | Date |
| `count` is text | Whole number |
| The API leaves out a blank `count` | Kept as an explicit blank |
