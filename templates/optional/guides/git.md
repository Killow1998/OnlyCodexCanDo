# Review, Commits, and Pushes

- Review only: report findings without edits. For a plain commit or push, go directly to the next section.
- For simplification or code closeout, use `simplify-codebase` if installed. If absent, read the [fallback prompt](closeout.md). Respect the requested scope for targeted work. Explicit code closeout (“代码收尾”) covers the codebase within existing functionality; “收尾推送” then commits and pushes.
- Apply the global verification policy when assessing regression value.

## Commit and push

- Inspect the staged diff for unrelated edits, credentials, and temporary artifacts.
- Review READMEs affected by this task: foreground the project's purpose, core capabilities, and getting-started path; place work records and maintenance instructions in the appropriate documents and update stale status.
- Group commits by intent. Follow repository conventions and explain what changed and why.
- Use the authorized branch and remote. Review alone does not authorize a push. Force-pushing or rewriting shared history requires matching authority; existing authorization remains valid within its scope.
