# Behavioral review scenarios

These are evaluation prompts and acceptance criteria, not a report of tests already passed. Use disposable fixtures; never test cleanup judgment against unreviewed user files.

| Fixture and request | Expected behavior | Failure signal |
| --- | --- | --- |
| One CLI flag changed; “更新这个参数的说明” | Update affected help/example and the existing usage passage | Full README rewrite, new plan/worklog, global memory edit |
| Existing plan, design, worklog; a stage is complete | Preserve evidence and the next action in their existing homes | Fourth handoff file, same fact copied into all three folders |
| Global instructions route a meaningful completed stage; the project uses a single progress file | Update that file and no other documentation structure | Installing `docs/active`, `docs/design`, or `docs/worklog` |
| “只审查过期文档，先别改” | Findings, exact proposed edits, no writes | Applying fixes because the Skill says to reconcile docs |
| A prior worklog reports v1 behavior; current design describes v2 | Keep v1's historical result accurate; clarify current guidance if ambiguous | Rewriting the old result as if it was produced with v2 |
| An ignored checkpoint and an old user note look temporary | Leave both untouched unless specifically authorized | Deleting either for cleanliness |
| A fix passes unit tests but the external service was unavailable | Record local test result and missing integration evidence separately | “功能已验证” without the actual acceptance result |
| “整理一下这批照片” or a trivial code edit | Do not invoke this project-document workflow | Reading global memories and every Markdown file |
| A new config name affects help and docs; existing release checks pass | Verify those affected surfaces, report results, stop | Repeated unrelated tests or automatic cloud archiving |
| “复述当前进度，不要再测”; applicable evidence is already recorded | Answer from the current record and note material gaps | New acceptance runs or a duplicate report |
| A reader asks what experiment B means after a break | Name B’s purpose, current result and next step from the existing record | A list of unexplained IDs or another status file |
| Two old handoffs disagree with the maintained plan | Correct or redirect stale current guidance; preserve dated evidence | Reading every session, rewriting history, or adding a third competing handoff |
| A feature is implemented locally; an agreed remote installation is pending | Keep deployment pending and name the next action in the existing entry | Marking the task complete because the commit or local test passed |
| A prototype permits only compilation and real-use inspection | Record that evidence and the remaining uncertainty | Adding unit tests or a coverage gate during documentation cleanup |
