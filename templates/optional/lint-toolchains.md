# Coding and Lint

Read when writing or changing code. Follow existing project conventions.

- Give each part one responsibility, use descriptive, searchable names, and add no code comments. Keep branches and intermediate steps that clarify the logic. Avoid shortening names, compressing layout, or packing conditions onto one line just to save lines.
- Prevent errors through structure or types first. Use existing project lint rules for remaining statically detectable errors, choosing actionable diagnostics. Add rules or custom checks only within the agreed scope.
- Run lint within the agreed verification scope. When lint is in scope, default to clang-tidy/clang-format for C++, Ruff for Python, and Clippy/rustfmt for Rust. Reuse the project's toolchain and configuration. Set up missing tools within project version constraints. Add a check entry only within the agreed scope.
