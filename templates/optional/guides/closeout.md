# Code closeout without simplify-codebase

For explicit code closeout, simplify and restructure the entire codebase within its existing functionality. For a targeted request, apply the following only to the requested scope. Add no features; focus on reducing code, decoupling responsibilities, and improving architecture.

Remove meaningless repeated null checks and defensive boundary checks. Before introducing complex logic for hypothetical low-probability concurrency or security scenarios, agree with the user on the concrete risk, likelihood, and code cost. Validate external input at the system entry and convert it to definite types; trust that contract internally and remove repeated validation. Remove abstractions and designs that serve no purpose. Inline logic used only once when it has no independent complexity; avoid unnecessary try/catch blocks and function splitting. Remove all code comments in scope, abandoned code, and redundant explanations so the code explains itself and reflects the current design.

Review the relevant data and control flow and fix structural causes rather than local symptoms. Preserve readability and extensibility, clarify module boundaries, and remove implicit coupling so changing or adding a module does not require system-wide debugging. Split overloaded files along cohesive responsibilities.
