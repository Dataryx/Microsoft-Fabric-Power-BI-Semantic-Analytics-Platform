# Cost model (summary)

| Driver | Assumption | Control |
| --- | --- | --- |
| Fabric capacity CU | F64 baseline prod | Scale for month-end; pause non-prod nights |
| OneLake storage | Delta + 7d vacuum | OPTIMIZE weekly |
| Direct Lake framing | After gold gate only | Avoid failed refresh burn |
| Spark notebook seconds | Metadata-driven incremental | Watermarks; full reload explicit |

Breaks first at interactive query concurrency on large unconstrained explores — mitigate with aggregation tables and RLS-scoped models.
