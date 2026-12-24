# Campaign pacing playtest

The input-only baseline reached the credits on `omega-fixture-1`. Five of its
seven boss phases moved into a debate before the boss fired once. The default
`fork-in-the-road` run stalled when the controller aimed for a drop through an
updraft, then tried to approach the portal from the shelf above it. The final
controller used the existing descent options and reached the portal without
changes to generated terrain.

| Final replay | Result | Chapter saves reloaded | Recoveries |
| --- | --- | ---: | ---: |
| `omega-fixture-1` | Credits completed | 5 | 1 |
| `fork-in-the-road` | Credits completed | 5 | 2 |

Every boss phase fired at least one field volley before the automatic debate in
both runs. The test driver read each current intent and drove the usual keys. It
did not use warps, inject damage, or alter the maps or inventory.

Keyboard checks in the browser sampled Chapter 1 with the existing QA approach
shortcut. The [Bureaucrat's Carbon Copy attack](bureaucrat-field.jpg) visibly
marked two landing lanes. Holding movement across a Gremlin encounter left the
[first debate turn untouched](first-debate-after-held-movement.jpg). A fresh
Patch press then resolved the turn. These checks complement the full automated
runs.

301 targeted Python checks passed across combat, checkpoints, traversal,
campaign continuity, rendering, and input.
