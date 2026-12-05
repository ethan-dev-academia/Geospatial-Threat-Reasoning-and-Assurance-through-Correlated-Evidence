# Worked example: from a run log to a physical map

## Fictional training simulator

A reports an object's position. B checks the report against a reference. Both use the same physical terrain map. If one bridge is misplaced in that map, both checks can inherit the same mistake. The threat model shows the report passing from A to B but misses the shared input.

The **run stream** is the time-ordered log of simulator cases. Each run records its simulated location, whether the system confirmed the report, and what the simulator's separate reference says actually happened.

| Run | Physical location | Confirmation outcome |
|---|---|---|
| 1 | Near the bridge | Wrong |
| 2 | Across town | Correct |
| 3 | Near the bridge | Wrong |
| 4 | Near the park | Correct |
| 5 | Near the bridge | Wrong |

These five rows are illustrative. The wrong confirmations are separated by time, yet close together on the physical map. In a larger log, compare **mistakes per run** in each location. A busy area can have more mistakes simply because more runs happened there.

A cluster gives the analyst a place to look. Inspect the map versions and inputs, then check whether the pattern holds on other runs. The training simulator pauses for review if the two checks relied on the same map and their agreement was the only confirmation.

## Cases worth testing

- **Missed shared input.** Wrong confirmations cluster where both checks depend on a bad part of the same map.
- **More runs, same error rate.** A busy area has more mistakes in total. This should produce little evidence of an unusually high error rate.
- **Different explanation.** Both checks struggle in an already documented operating condition. Compare against a baseline that accounts for that condition before proposing another relationship.
- **Known shared input.** The original threat model already records the shared map and accounts for it in the rule. Use this case to measure whether the method merely rediscovers a known dependency.

## AI infrastructure analogue

Two monitoring tools cover a fictional inference service. Their status reports depend on one underlying environmental data product. A shared blind spot could make agreement misleading when a controller considers resuming service. The analyst's job is to check whether the shared input was omitted and whether it changes what evidence the controller needs.
