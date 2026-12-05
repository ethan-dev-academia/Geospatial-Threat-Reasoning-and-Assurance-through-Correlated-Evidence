# Finding hidden dependencies in whole-system threat models

## Research question

Can spatial machine learning find dependencies that a whole-system security model missed? Can we turn those findings into security rules that another reviewer can check?

## Example: a fictional missile-defense simulator

Two systems agree that an object should be marked as a possible target in a training exercise. The simulator treats their agreement as independent confirmation. Both systems, however, used the same map. If that map is wrong, both systems can make the same mistake while working as designed.

GeoAI could flag regions where the two systems repeatedly make the same classification errors. That pattern gives a reviewer a reason to look for a shared source. The reviewer can inspect the source records to see whether both systems used the same map.

**Example rule:** When both labels rely on the same source, their agreement alone cannot clear the simulator’s confirmation step. The simulation pauses for review.

## What the project would contribute

The sprint’s missile-defense example shows why whole-system analysis matters. A problem can come from how the parts interact. Security engineering already accounts for known shared causes. The research opportunity is to find one the original model missed and show which decision should change. The same question applies to separately operated monitoring tools for future AI infrastructure that share a model, dataset, or geographic blind spot. [Apart Research sprint brief](https://apartresearch.com/sprints/threat-intelligence-threat-modelling-2026) · [NRC report on common-cause failures](https://www.nrc.gov/reading-rm/doc-collections/nuregs/staff/sr2225/index)

A reviewer should be able to check the shared source, see whether the error pattern holds on other runs, and reproduce whether the rule calls for a pause. A post-quantum signature can authenticate the evidence record if long-term verification matters. The data and analysis support the scientific claim. [NIST ML-DSA standard](https://csrc.nist.gov/pubs/fips/204/final)

## What to find next

Look for one case where a credible threat model already covers known shared causes, yet still treats two sources as independent. Use synthetic data to see whether a spatial pattern exposes a missed dependency and whether adding it changes the decision. If the original model already explains the pattern or makes the same decision, the spatial method has shown little added value in that case.
