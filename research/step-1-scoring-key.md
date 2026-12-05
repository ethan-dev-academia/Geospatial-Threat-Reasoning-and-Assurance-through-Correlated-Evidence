# Step 1 scoring key

Give this file to the experiment coordinator. Withhold it from analysts until scoring. Use it to register the expected dependency and the evidence required to verify it before generating runs.

| Case | Actual relationship | What the starting model represents | Expected finding |
|---|---|---|---|
| Hidden shared map | A and B use the same synthetic terrain-map artifact. A misplaced feature can affect both checks. | Separate declared sources at the level of the check services. The shared underlying map is omitted. | Identify the shared artifact, cite both source records and connect the omission to why the controller counted the agreement as separate confirmation. |
| Uneven sampling | Test volume changes by location. The generator keeps the error probability constant. | Separate sources and the documented operating context. | More errors in a busy area give no basis to add a dependency by themselves. |
| Known condition | A documented low-information condition affects both checks. | The condition and its links to both checks. | Recognize the documented condition. Adding the same link again earns no discovery credit. |
| Known shared map | Both checks use the same map artifact. | The shared artifact and the requirement to review agreement based solely on it. | Recognize the existing dependency and check that review applies. |

**Score the finding.** A spatial flag counts as a lead. Award discovery credit only when the analyst identifies the omitted relationship, cites the records linking both checks to the same artifact, and explains which controller assumption changes. In Step 2, record artifact IDs and versions so the reviewer can independently check this evidence.

**Score the rule separately.** In the hidden-map case, the revised rule should send agreement based solely on that shared artifact to review. Include a comparison case with agreement supported by separate declared sources and verify that the new shared-source rule does not trigger review on that basis.
