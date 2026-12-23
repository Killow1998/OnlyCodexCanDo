## Project delegation

- Handle small tasks directly. For substantial work, delegate primary execution to one worker with fresh context within the user's standing scope; otherwise obtain task-specific authorization. The main conversation owns the goal, constraints, decisions and acceptance without repeating the work. Workers do not delegate. Contact another project only at the user's explicit request.
- For delegation, long jobs or remote execution, read `guides/orchestration.md` beside this file. Hand off long jobs asynchronously. Once the executor has accepted the job and events can wake the original thread, finish independent work and end the turn. Resume only on completion, failure, a required decision or user input. No model polling or scheduled wakeups.
