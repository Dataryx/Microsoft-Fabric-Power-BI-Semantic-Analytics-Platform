# Access model (least privilege)

| Role | Dev WS | Test WS | Prod WS | Lakehouse data | Semantic model | Reports | Pipelines |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Platform Admin | Admin | Admin | Admin | ReadAll | Admin | Admin | Admin |
| Data Engineer | Contributor | Contributor | Viewer* | ReadWrite (non-prod) | Contributor | Contributor | Contributor |
| Report Author | Contributor | Viewer | Viewer | Read (gold) | Build | Contributor | None |
| Executive Viewer | None | None | Viewer | None | Read | Read (exec) | None |
| Regional Manager | None | None | Viewer | None | Read+RLS | Read | None |
| Store Associate | None | None | Viewer | None | Read+RLS+OLS | Read (ops) | None |
| Support L1/L2 | Viewer | Viewer | Viewer | Read (qa/support) | Read | Read (DQ/Support) | Viewer |

\* Prod changes only via deployment pipeline.

Sensitivity labels: PII columns masked by silver; gold customer attributes non-sensitive. Endorsement: gold semantic model **Certified** in prod after gates; dev models Promoted only.
