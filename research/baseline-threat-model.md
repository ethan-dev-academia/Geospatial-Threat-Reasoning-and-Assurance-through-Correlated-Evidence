# Starting threat model v1

## Scope

An offline, fictional missile-defense training simulator checks whether an exercise label is correct. The only decision in scope is whether the simulator marks the label as confirmed or sends it to a human exercise reviewer.

## Control and feedback

```text
Check A's declared source -> Check A --+
                                      +-> Confirmation controller -> Confirm or review
Check B's declared source -> Check B --+

Documented low-information condition -> A and B
Simulator reference ------------------> Evaluation only
```

A and B each return a label and record the source version used. The controller treats the two reports as separate checks unless the starting record specifies a shared source. The documented low-information condition can raise the error rates of both checks. The evaluation reference is held separately and is used to score correctness after the decision.

## Loss and decision rule

**Loss.** A wrong label is recorded as confirmed, making the exercise record unreliable.

**Unsafe control action.** The controller confirms a wrong label because it gives too much weight to agreement between A and B.

**Baseline rule.** Confirm when A and B agree and their declared source relationship permits treating them as separate checks. Otherwise send the case to review. A documented shared source requires review when the two reports are the only confirmation evidence. Save both reports, the declared relationship and the action so the decision can be reproduced.

**Evidence available during review.** The analyst can inspect the starting diagram, the assigned view of the run outcomes, and structured source records. The diagram represents what the original security analysis recorded. The source records describe what each check actually used on each run.
