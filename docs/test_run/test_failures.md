218 of 540 runs had a wrong first pass, a wrong or missing final record, or an error.

| Cause | Runs |
|---|---|
| ended before both confirmations (a confirmation was not registered, or the run hit its limit) | 90 |
| agent never proposed: statement not registered (no model turn) | 74 |
| wrong number recorded | 45 |
| run failure (error) | 3 |
| first proposal wrong, fixed by correction or read-back | 2 |
| cancelled | 2 |
| no sale: agent proposed then ended without a sale | 2 |

| Run | Protocol | Noise | Lang | Operator voice | Final state | First pass (field: heard vs meant) | Final | Tools | Cause |
|---|---|---|---|---|---|---|---|---|---|
| ST0002 | closed_loop | mandi_5db | hi | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0003 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0004 | open_loop | tv_5db | pa | Algenib | committed | total_kg: heard 7663, meant 7714 | total_kg: heard 7663, meant 7714 | 1 | wrong number recorded |
| ST0004 | open_loop_extra_turn | tv_5db | pa | Algenib | committed | total_kg: heard 7663, meant 7714 | total_kg: heard 7663, meant 7714 | 1 | wrong number recorded |
| ST0004 | closed_loop | tv_5db | pa | Algenib | awaiting_confirmation | total_kg: heard 7400, meant 7714 | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0005 | closed_loop | mandi_10db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0006 | open_loop | mandi_5db | pa | Charon | committed | rate_per_quintal: heard 2600, meant 2660 | rate_per_quintal: heard 2600, meant 2660 | 1 | wrong number recorded |
| ST0006 | closed_loop | mandi_5db | pa | Charon | awaiting_confirmation | rate_per_quintal: heard 2600, meant 2660 | rate_per_quintal: heard 2600, meant 2660 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0006 | open_loop_extra_turn | mandi_5db | pa | Charon | committed | rate_per_quintal: heard 2600, meant 2660 | rate_per_quintal: heard 2600, meant 2660 | 1 | wrong number recorded |
| ST0007 | closed_loop | mandi_5db | hi | Orus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0008 | open_loop | mandi_5db | pa | Fenrir | committed | total_kg: heard 1570, meant 1577 | total_kg: heard 1570, meant 1577 | 1 | wrong number recorded |
| ST0008 | open_loop_extra_turn | mandi_5db | pa | Fenrir | committed | total_kg: heard 1570, meant 1577 | total_kg: heard 1570, meant 1577 | 1 | wrong number recorded |
| ST0008 | closed_loop | mandi_5db | pa | Fenrir | committed | total_kg: heard 1570, meant 1577 | ok | 4 | first proposal wrong, fixed by correction or read-back |
| ST0009 | closed_loop | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0009 | open_loop | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0009 | open_loop_extra_turn | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0010 | closed_loop | tv_5db | pa | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0010 | open_loop_extra_turn | tv_5db | pa | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0011 | open_loop_extra_turn | mandi_10db | hi | Charon | committed | moisture_pct: heard 12, meant 10.5 | moisture_pct: heard 12, meant 10.5 | 4 | wrong number recorded |
| ST0012 | closed_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0012 | open_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0012 | open_loop_extra_turn | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0013 | closed_loop | tv_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0015 | closed_loop | mandi_5db | hinglish | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0016 | closed_loop | mandi_5db | hi | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0018 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0019 | closed_loop | mandi_5db | hi | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0022 | closed_loop | tv_5db | hi | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0023 | closed_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0023 | open_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0023 | open_loop_extra_turn | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0025 | closed_loop | mandi_5db | pa | Iapetus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0027 | open_loop | tv_5db | hinglish | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0027 | closed_loop | tv_5db | hinglish | Orus | awaiting_confirmation | rate_per_quintal: heard 2665, meant 2615 | rate_per_quintal: heard 2665, meant 2615 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0027 | open_loop_extra_turn | tv_5db | hinglish | Orus | committed | rate_per_quintal: heard 2665, meant 2615 | rate_per_quintal: heard 2665, meant 2615 | 1 | wrong number recorded |
| ST0028 | closed_loop | tv_5db | hinglish | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0032 | closed_loop | tv_5db | pa | Orus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0034 | closed_loop | mandi_10db | pa | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0035 | closed_loop | mandi_5db | hinglish | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0036 | closed_loop | mandi_5db | pa | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0038 | open_loop | tv_5db | pa | Fenrir | committed | moisture_pct: heard 11.5, meant 15; rate_per_quintal: heard 2650, meant 2685 | moisture_pct: heard 11.5, meant 15; rate_per_quintal: heard 2650, meant 2685 | 1 | wrong number recorded |
| ST0038 | closed_loop | tv_5db | pa | Fenrir | awaiting_confirmation | moisture_pct: heard 11.6, meant 15; rate_per_quintal: heard 2650, meant 2685 | total_kg: heard 5671, meant 7493; moisture_pct: heard 12.5, meant 15; rate_per_quintal: heard 2650, meant 2685 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0038 | open_loop_extra_turn | tv_5db | pa | Fenrir | pending_approval | total_kg: heard 10876, meant 7493; moisture_pct: heard 8.5, meant 15; rate_per_quintal: heard 2510, meant 2685 | total_kg: heard 10876, meant 7493; moisture_pct: heard 8.5, meant 15; rate_per_quintal: heard 2510, meant 2685 | 2 | wrong number recorded |
| ST0039 | closed_loop | mandi_5db | pa | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0040 | open_loop | mandi_5db | pa | Iapetus | committed | moisture_pct: heard 8.5, meant 8 | moisture_pct: heard 8.5, meant 8 | 1 | wrong number recorded |
| ST0040 | open_loop_extra_turn | mandi_5db | pa | Iapetus | committed | moisture_pct: heard 8.5, meant 8 | moisture_pct: heard 8.5, meant 8 | 1 | wrong number recorded |
| ST0040 | closed_loop | mandi_5db | pa | Iapetus | awaiting_confirmation | moisture_pct: heard 8.5, meant 8 | moisture_pct: heard 8.5, meant 8 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0041 | open_loop | mandi_5db | pa | Charon | pending_approval | rate_per_quintal: heard 2600, meant 2610 | rate_per_quintal: heard 2600, meant 2610 | 1 | wrong number recorded |
| ST0043 | closed_loop | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0043 | open_loop | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0043 | open_loop_extra_turn | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0041 | closed_loop | mandi_5db | pa | Charon | awaiting_confirmation | rate_per_quintal: heard 2600, meant 2610 | rate_per_quintal: heard 2110, meant 2610 | 6 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0044 | open_loop_extra_turn | tv_5db | hinglish | Algenib | committed | total_kg: heard 1500, meant 8135; moisture_pct: heard 11.5, meant 9.5; rate_per_quintal: heard 2585, meant 2610 | total_kg: heard 1500, meant 8135; moisture_pct: heard 11.5, meant 9.5; rate_per_quintal: heard 2585, meant 2610 | 2 | wrong number recorded |
| ST0045 | closed_loop | mandi_5db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0044 | closed_loop | tv_5db | hinglish | Algenib | awaiting_confirmation | ok | total_kg: heard 10876, meant 8135; moisture_pct: heard 11.5, meant 9.5 | 4 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0046 | closed_loop | mandi_5db | hi | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0047 | closed_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0047 | open_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0047 | open_loop_extra_turn | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0048 | closed_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0048 | open_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0048 | open_loop_extra_turn | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0050 | open_loop_extra_turn | tv_5db | pa | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0051 | open_loop | tv_5db | pa | Charon | committed | moisture_pct: heard 11.5, meant 8.5 | moisture_pct: heard 11.5, meant 8.5 | 1 | wrong number recorded |
| ST0050 | closed_loop | tv_5db | pa | Iapetus | awaiting_confirmation | total_kg: heard 8132, meant 10732; rate_per_quintal: heard 2500, meant 2590 | total_kg: heard 5610, meant 10732; moisture_pct: heard 12, meant 9; rate_per_quintal: heard 2500, meant 2590 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0051 | closed_loop | tv_5db | pa | Charon | awaiting_confirmation | moisture_pct: heard 11.5, meant 8.5 | moisture_pct: heard 11.5, meant 8.5 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0052 | closed_loop | mandi_5db | hi | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0051 | open_loop_extra_turn | tv_5db | pa | Charon | committed | moisture_pct: heard 11.5, meant 8.5 | moisture_pct: heard 11.5, meant 8.5 | 1 | wrong number recorded |
| ST0053 | open_loop | tv_5db | hinglish | Fenrir | committed | rate_per_quintal: heard 2600, meant 2635 | rate_per_quintal: heard 2600, meant 2635 | 1 | wrong number recorded |
| ST0053 | closed_loop | tv_5db | hinglish | Fenrir | awaiting_confirmation | rate_per_quintal: heard 2150, meant 2635 | rate_per_quintal: heard 2150, meant 2635 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0053 | open_loop_extra_turn | tv_5db | hinglish | Fenrir | pending_approval | rate_per_quintal: heard 2150, meant 2635 | rate_per_quintal: heard 2150, meant 2635 | 1 | wrong number recorded |
| ST0056 | closed_loop | tv_5db | hi | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0059 | closed_loop | mandi_5db | pa | Algenib | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0060 | closed_loop | tv_5db | hi | Iapetus | awaiting_confirmation | ok | total_kg: heard 7515, meant 9511; moisture_pct: heard 11, meant 10.5; rate_per_quintal: heard 2590, meant 2650 | 3 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0061 | closed_loop | mandi_5db | pa | Charon | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0062 | closed_loop | tv_5db | hi | Orus | awaiting_confirmation | ok | - | 3 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0063 | closed_loop | mandi_10db | hinglish | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0068 | closed_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0068 | open_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0068 | open_loop_extra_turn | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0069 | closed_loop | mandi_10db | pa | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0072 | closed_loop | mandi_10db | pa | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0073 | closed_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0073 | open_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0073 | open_loop_extra_turn | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0076 | closed_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0076 | open_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0076 | open_loop_extra_turn | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | run failure (error) |
| ST0078 | closed_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0078 | open_loop | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0078 | open_loop_extra_turn | tv_5db | hi | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0079 | open_loop | quiet | pa | Algenib | pending_approval | rate_per_quintal: heard 2550, meant 2585 | rate_per_quintal: heard 2550, meant 2585 | 1 | wrong number recorded |
| ST0079 | open_loop_extra_turn | quiet | pa | Algenib | pending_approval | rate_per_quintal: heard 2550, meant 2585 | rate_per_quintal: heard 2550, meant 2585 | 1 | wrong number recorded |
| ST0079 | closed_loop | quiet | pa | Algenib | committed | rate_per_quintal: heard 2550, meant 2585 | ok | 4 | first proposal wrong, fixed by correction or read-back |
| ST0081 | open_loop | tv_5db | pa | Charon | committed | total_kg: heard 2308, meant 2361; moisture_pct: heard 9.2, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | total_kg: heard 2308, meant 2361; moisture_pct: heard 9.2, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | 1 | wrong number recorded |
| ST0081 | closed_loop | tv_5db | pa | Charon | awaiting_confirmation | total_kg: heard 2381, meant 2361; moisture_pct: heard 9.2, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | total_kg: heard 2381, meant 2361; moisture_pct: heard 9.2, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0082 | open_loop | tv_5db | hi | Orus | committed | rate_per_quintal: heard 2605, meant 2650 | rate_per_quintal: heard 2605, meant 2650 | 1 | wrong number recorded |
| ST0081 | open_loop_extra_turn | tv_5db | pa | Charon | committed | total_kg: heard 2308, meant 2361; moisture_pct: heard 9, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | total_kg: heard 2308, meant 2361; moisture_pct: heard 9, meant 8.5; rate_per_quintal: heard 2650, meant 2590 | 1 | wrong number recorded |
| ST0082 | closed_loop | tv_5db | hi | Orus | awaiting_confirmation | rate_per_quintal: heard 2605, meant 2650 | rate_per_quintal: heard 2605, meant 2650 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0082 | open_loop_extra_turn | tv_5db | hi | Orus | committed | rate_per_quintal: heard 2605, meant 2650 | rate_per_quintal: heard 2605, meant 2650 | 1 | wrong number recorded |
| ST0083 | closed_loop | mandi_5db | pa | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0084 | open_loop | tv_5db | hinglish | Algenib | pending_approval | rate_per_quintal: heard 2590, meant 2595 | rate_per_quintal: heard 2590, meant 2595 | 2 | wrong number recorded |
| ST0084 | open_loop_extra_turn | tv_5db | hinglish | Algenib | cancelled | rate_per_quintal: heard 2590, meant 2595 | rate_per_quintal: heard 2590, meant 2595 | 3 | cancelled |
| ST0084 | closed_loop | tv_5db | hinglish | Algenib | awaiting_confirmation | rate_per_quintal: heard 2590, meant 2595 | moisture_pct: heard 10.5, meant 12; rate_per_quintal: heard 2590, meant 2595 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0085 | closed_loop | mandi_10db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0086 | open_loop | tv_5db | hi | Charon | committed | moisture_pct: heard 10.3, meant 10.5 | moisture_pct: heard 10.3, meant 10.5 | 1 | wrong number recorded |
| ST0086 | closed_loop | tv_5db | hi | Charon | awaiting_confirmation | moisture_pct: heard 10.3, meant 10.5 | moisture_pct: heard 10.3, meant 10.5 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0086 | open_loop_extra_turn | tv_5db | hi | Charon | committed | total_kg: heard 3483, meant 2100; moisture_pct: heard 11, meant 10.5; rate_per_quintal: heard 2600, meant 2650 | total_kg: heard 3483, meant 2100; moisture_pct: heard 11, meant 10.5; rate_per_quintal: heard 2600, meant 2650 | 2 | wrong number recorded |
| ST0087 | closed_loop | tv_5db | hinglish | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0090 | closed_loop | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0090 | open_loop | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0090 | open_loop_extra_turn | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0091 | closed_loop | tv_5db | pa | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0091 | open_loop | tv_5db | pa | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0091 | open_loop_extra_turn | tv_5db | pa | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0095 | closed_loop | tv_5db | hinglish | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0096 | open_loop | tv_5db | pa | Charon | committed | rate_per_quintal: heard 2600, meant 2610 | rate_per_quintal: heard 2600, meant 2610 | 1 | wrong number recorded |
| ST0096 | closed_loop | tv_5db | pa | Charon | awaiting_confirmation | rate_per_quintal: heard 2600, meant 2610 | rate_per_quintal: heard 2600, meant 2610 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0096 | open_loop_extra_turn | tv_5db | pa | Charon | committed | rate_per_quintal: heard 2600, meant 2610 | rate_per_quintal: heard 2600, meant 2610 | 1 | wrong number recorded |
| ST0099 | closed_loop | mandi_10db | pa | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0100 | open_loop | tv_5db | hinglish | Iapetus | committed | total_kg: heard 7429, meant 8529; moisture_pct: heard 12, meant 8 | total_kg: heard 7429, meant 8529; moisture_pct: heard 12, meant 8 | 2 | wrong number recorded |
| ST0100 | closed_loop | tv_5db | hinglish | Iapetus | no_sale | no record | no record | 1 | no sale: agent proposed then ended without a sale |
| ST0100 | open_loop_extra_turn | tv_5db | hinglish | Iapetus | pending_approval | total_kg: heard 7429, meant 8529; moisture_pct: heard 11, meant 8; rate_per_quintal: heard 2282, meant 2625 | total_kg: heard 7429, meant 8529; moisture_pct: heard 11, meant 8; rate_per_quintal: heard 2282, meant 2625 | 1 | wrong number recorded |
| ST0101 | closed_loop | mandi_5db | pa | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0102 | closed_loop | mandi_5db | hi | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0103 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0104 | open_loop | mandi_5db | pa | Algenib | pending_approval | total_kg: heard 1000, meant 10300 | total_kg: heard 1000, meant 10300 | 1 | wrong number recorded |
| ST0104 | open_loop_extra_turn | mandi_5db | pa | Algenib | pending_approval | total_kg: heard 1000, meant 10300 | total_kg: heard 1000, meant 10300 | 1 | wrong number recorded |
| ST0104 | closed_loop | mandi_5db | pa | Algenib | awaiting_confirmation | total_kg: heard 1000, meant 10300 | - | 3 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0106 | closed_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0106 | open_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0106 | open_loop_extra_turn | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0108 | closed_loop | mandi_5db | pa | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0109 | open_loop | tv_5db | hinglish | Algenib | committed | rate_per_quintal: heard 2600, meant 2625 | rate_per_quintal: heard 2600, meant 2625 | 1 | wrong number recorded |
| ST0109 | closed_loop | tv_5db | hinglish | Algenib | awaiting_confirmation | rate_per_quintal: heard 2600, meant 2625 | rate_per_quintal: heard 2600, meant 2625 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0109 | open_loop_extra_turn | tv_5db | hinglish | Algenib | committed | rate_per_quintal: heard 2600, meant 2625 | rate_per_quintal: heard 2600, meant 2625 | 1 | wrong number recorded |
| ST0112 | closed_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0112 | open_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0112 | open_loop_extra_turn | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0114 | closed_loop | tv_5db | hi | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0115 | closed_loop | mandi_5db | hinglish | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0116 | closed_loop | mandi_5db | hinglish | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0117 | closed_loop | tv_5db | hinglish | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0117 | open_loop | tv_5db | hinglish | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0119 | closed_loop | mandi_5db | hi | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0122 | open_loop | tv_5db | hinglish | Orus | committed | rate_per_quintal: heard 2599, meant 2590 | rate_per_quintal: heard 2599, meant 2590 | 1 | wrong number recorded |
| ST0123 | closed_loop | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0122 | open_loop_extra_turn | tv_5db | hinglish | Orus | committed | rate_per_quintal: heard 2599, meant 2590 | rate_per_quintal: heard 2599, meant 2590 | 1 | wrong number recorded |
| ST0123 | open_loop | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0123 | open_loop_extra_turn | tv_5db | hinglish | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0122 | closed_loop | tv_5db | hinglish | Orus | awaiting_confirmation | rate_per_quintal: heard 2599, meant 2590 | moisture_pct: heard 9.5, meant 8; rate_per_quintal: heard 2275, meant 2590 | 5 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0124 | open_loop | mandi_10db | pa | Algenib | committed | total_kg: heard 6810, meant 6603 | total_kg: heard 6810, meant 6603 | 1 | wrong number recorded |
| ST0124 | open_loop_extra_turn | mandi_10db | pa | Algenib | committed | total_kg: heard 6810, meant 6603 | total_kg: heard 6810, meant 6603 | 1 | wrong number recorded |
| ST0125 | closed_loop | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0125 | open_loop | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0124 | closed_loop | mandi_10db | pa | Algenib | committed | total_kg: heard 6810, meant 6603 | total_kg: heard 6803, meant 6603 | 4 | wrong number recorded |
| ST0125 | open_loop_extra_turn | tv_5db | hi | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0127 | closed_loop | mandi_5db | pa | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0128 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0130 | closed_loop | tv_5db | hinglish | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0130 | open_loop | tv_5db | hinglish | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0130 | open_loop_extra_turn | tv_5db | hinglish | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0132 | closed_loop | tv_5db | hi | Orus | cancelled | ok | - | 3 | cancelled |
| ST0132 | open_loop_extra_turn | tv_5db | hi | Orus | pending_approval | total_kg: heard 12064, meant 11221; moisture_pct: heard 10.5, meant 8; rate_per_quintal: heard 2550, meant 2660 | total_kg: heard 12064, meant 11221; moisture_pct: heard 10.5, meant 8; rate_per_quintal: heard 2550, meant 2660 | 2 | wrong number recorded |
| ST0133 | closed_loop | tv_5db | pa | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0134 | open_loop | tv_5db | hi | Algenib | pending_approval | rate_per_quintal: heard 2067, meant 2600 | rate_per_quintal: heard 2067, meant 2600 | 1 | wrong number recorded |
| ST0134 | open_loop_extra_turn | tv_5db | hi | Algenib | pending_approval | rate_per_quintal: heard 2067, meant 2600 | rate_per_quintal: heard 2067, meant 2600 | 2 | wrong number recorded |
| ST0134 | closed_loop | tv_5db | hi | Algenib | awaiting_confirmation | rate_per_quintal: heard 2006, meant 2600 | total_kg: heard 12064, meant 4764; moisture_pct: heard 10.5, meant 8 | 3 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0135 | closed_loop | mandi_5db | pa | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0136 | closed_loop | mandi_5db | hi | Charon | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0138 | closed_loop | mandi_5db | pa | Fenrir | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0139 | closed_loop | mandi_10db | hinglish | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0140 | closed_loop | mandi_5db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0142 | open_loop_extra_turn | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0142 | open_loop | tv_5db | pa | Orus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0142 | closed_loop | tv_5db | pa | Orus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0143 | closed_loop | mandi_5db | hinglish | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0144 | closed_loop | tv_5db | pa | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0144 | open_loop | tv_5db | pa | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0145 | closed_loop | mandi_5db | hinglish | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0147 | closed_loop | mandi_5db | hinglish | Orus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0148 | closed_loop | tv_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0149 | closed_loop | tv_5db | hi | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0150 | closed_loop | mandi_5db | hi | Iapetus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0151 | closed_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0151 | open_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0151 | open_loop_extra_turn | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | run failure (error) |
| ST0153 | closed_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0153 | open_loop | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0153 | open_loop_extra_turn | tv_5db | pa | Fenrir | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0154 | closed_loop | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0154 | open_loop | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0154 | open_loop_extra_turn | tv_5db | hi | Algenib | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0159 | closed_loop | mandi_5db | hinglish | Algenib | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0160 | closed_loop | mandi_10db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0162 | closed_loop | tv_5db | pa | Orus | awaiting_confirmation | ok | moisture_pct: heard 10.5, meant 9.5; rate_per_quintal: heard 2590, meant 2605 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0163 | closed_loop | mandi_10db | hinglish | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0165 | closed_loop | mandi_10db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0168 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0169 | closed_loop | mandi_5db | pa | Algenib | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0170 | closed_loop | mandi_5db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0171 | closed_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0171 | open_loop_extra_turn | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0171 | open_loop | tv_5db | hinglish | Charon | no_sale | no record | no record | 0 | run failure (error) |
| ST0172 | closed_loop | mandi_10db | hinglish | Orus | awaiting_confirmation | ok | - | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0173 | closed_loop | mandi_5db | hinglish | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0175 | closed_loop | tv_5db | pa | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0175 | open_loop | tv_5db | pa | Iapetus | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0175 | open_loop_extra_turn | tv_5db | pa | Iapetus | no_sale | no record | no record | 1 | no sale: agent proposed then ended without a sale |
| ST0176 | open_loop | tv_5db | pa | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0176 | closed_loop | tv_5db | pa | Charon | awaiting_confirmation | total_kg: heard 8392, meant 1530; moisture_pct: heard 11.5, meant 9; rate_per_quintal: heard 2275, meant 2600 | total_kg: heard 8392, meant 1530; moisture_pct: heard 11.5, meant 9; rate_per_quintal: heard 2275, meant 2600 | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0176 | open_loop_extra_turn | tv_5db | pa | Charon | no_sale | no record | no record | 0 | agent never proposed: statement not registered (no model turn) |
| ST0177 | open_loop_extra_turn | tv_5db | pa | Orus | pending_approval | total_kg: heard 1570, meant 6493; moisture_pct: heard 11.5, meant 10.5; rate_per_quintal: heard 2650, meant 2610 | total_kg: heard 1570, meant 6493; moisture_pct: heard 11.5, meant 10.5; rate_per_quintal: heard 2650, meant 2610 | 2 | wrong number recorded |
| ST0178 | closed_loop | mandi_5db | hi | Fenrir | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0177 | closed_loop | tv_5db | pa | Orus | awaiting_confirmation | ok | total_kg: heard 6414, meant 6493; moisture_pct: heard 11, meant 10.5; rate_per_quintal: heard 2590, meant 2610 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0179 | closed_loop | tv_5db | hinglish | Algenib | awaiting_confirmation | ok | total_kg: heard 7515, meant 9451; moisture_pct: heard 9.5, meant 8.5; rate_per_quintal: heard 2550, meant 2625 | 2 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
| ST0179 | open_loop_extra_turn | tv_5db | hinglish | Algenib | pending_approval | total_kg: heard 7515, meant 9451; moisture_pct: heard 9.5, meant 8.5; rate_per_quintal: heard 2550, meant 2625 | total_kg: heard 7515, meant 9451; moisture_pct: heard 9.5, meant 8.5; rate_per_quintal: heard 2550, meant 2625 | 2 | wrong number recorded |
| ST0180 | closed_loop | mandi_5db | hi | Iapetus | awaiting_confirmation | ok | - | 1 | ended before both confirmations (a confirmation was not registered, or the run hit its limit) |
