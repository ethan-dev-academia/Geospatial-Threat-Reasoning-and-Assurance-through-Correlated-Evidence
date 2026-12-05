# Finding hidden dependencies in whole-system threat models

**Research question.** Can spatial machine learning identify dependencies that a conventional whole-system security model misses, and can we turn those findings into security constraints that someone else can check?

In a fictional missile-defense training simulator, A reports an object's position and B checks the report. The threat model shows A sending its result to B. It leaves out that **both use the same physical map**. If the map puts a bridge in the wrong place, that one error can affect both answers. Each part can work as designed, and the simulator can still mistake agreement for independent confirmation.

The run log records when and where each simulated case happened and whether its confirmation was correct. Wrong confirmations may be spread out in time but concentrated near the bridge. A higher **error rate**, accounting for how many runs took place there, gives the analyst a lead. The shared map is a hypothesis until someone checks the source records and other runs.

**Example constraint.** If both checks used the same map, their agreement alone cannot clear the simulator's confirmation step. The simulation pauses for review. Another reviewer can inspect the inputs and replay that decision.

This is a Track 2 study of how an interaction missed by the threat model changes a control decision. The same question applies to monitoring for fictional AI infrastructure when separate tools depend on one input. [Apart Research sprint brief](https://apartresearch.com/sprints/threat-intelligence-threat-modelling-2026)

Read the [worked example](examples.md), [research direction](direction.md), [experimental design](experimental-design.md), [prior work](prior-work.md), and [weekend plan](sprint-plan.md).
