## Superpower Lite (SPL)

SPL is the project’s lightweight development control system. It helps an agent understand what kind of task it is performing, load only the necessary rules, coordinate parallel work safely, and verify that the result is genuinely complete.

### Task-aware workflows

SPL classifies work using explicit triggers:

- Frontend and UI updates
- Backend, FastAPI and SQLite changes
- Curriculum content updates
- Complete lesson publication
- Focused section updates
- Explainer creation
- Full-stack features
- Security reviews
- SPL and FastStack maintenance

Each trigger loads only the instructions required for that task.

How this helps:

- Reduces unnecessary context loading.
- Prevents unrelated rules from influencing the task.
- Keeps implementation decisions consistent across sessions.
- Makes completion requirements predictable.
- Reduces token consumption and repeated repository exploration.

The always-loaded instruction footprint has been reduced from approximately 10,935 to 1,347 estimated tokens.

### Safe parallel and sub-agent work

SPL provides a shared contract that can be given to multiple sub-agents working on separate parts of a larger task.

For example, a complete lesson publication can be divided into:

- Learn content processing
- Practice-question publishing
- Interview-question publishing
- Cheat Sheet generation
- Explainer preparation
- Frontend visualization work
- Validation and accessibility review

Why sub-agents can help:

- Independent workstreams can run simultaneously.
- Large source files do not need to be loaded repeatedly by one agent.
- Specialized reviews can happen alongside implementation.
- Frontend, backend and curriculum work can remain separated.
- Validation can run independently from content transformation.

SPL does not blindly create more sub-agents. Work should be delegated only when the subtasks are independent, clearly bounded and unlikely to edit the same files.

This prevents:

- Conflicting edits
- Duplicate work
- Excessive context copying
- Multiple agents rewriting the same component
- Sub-agents being created for trivial tasks

The primary agent remains responsible for:

- Selecting the correct trigger
- Dividing work safely
- Providing shared constraints
- Integrating the results
- Resolving overlapping changes
- Running final verification

### Canonical-content protection

SPL treats user-provided files inside `content/` as canonical sources.

It ensures that:

- Canonical Markdown is not silently shortened.
- Text is not deleted merely to simplify presentation.
- Content may be reorganized visually without changing its meaning.
- Supplementary teaching details may be added.
- The original source hash is retained during publishing.
- Later validation proves that the source did not change.

### Complete lessons versus section updates

SPL distinguishes between two kinds of content work.

#### Complete lesson package

A complete lesson must publish all five targets:

1. Learn
2. Practice
3. Interview
4. Cheat Sheet
5. Explainer

It also requires:

- Source-fidelity validation
- Question-count verification
- Explainer coverage
- Production build
- Desktop and mobile QA
- Console-error checks
- Horizontal-overflow checks

#### Focused section update

A smaller source may replace or improve only one section, such as an Overview or Foundation block.

SPL then:

- Uses the focused section workflow.
- Requires only the affected targets.
- Avoids pretending the file is a complete lesson package.
- Preserves both the original and replacement sources.
- Records which source controls the updated range.

### Validation and completion discipline

SPL requires checks to be reported truthfully.

A skipped check cannot be reported as passed.

Depending on the task, validation can include:

- Source hash verification
- Targeted unit tests
- Python compilation
- Frontend production build
- Backend route testing
- SQLite safety checks
- Security checks
- Responsive browser testing
- Console-error detection
- Horizontal-overflow testing
- Accessibility and interaction review

### Progress and context management

SPL keeps operational instructions compact.

- Current task rules stay in active context.
- Historical milestones are stored separately.
- Unchanged files should not be read repeatedly.
- Full source files should not be loaded when a symbol or bounded range is sufficient.
- Only material changes and verification results are reported at completion.

### Safety boundaries

SPL prevents unrelated expansion of scope.

It discourages:

- Unrequested deployment work
- Automatic Git operations
- Machine-specific configuration
- Hardcoded credentials
- Unrelated architectural refactoring
- Destructive changes to canonical content
- Unnecessary frameworks or dependencies

---

## FastStack MCP

FastStack is the project’s local, read-only repository intelligence and curriculum-validation service.

Its main purpose is to give agents precise, compact information instead of forcing them to repeatedly read large files.

## Project orientation

FastStack can:

- Bootstrap and index the complete project workspace.
- Reuse an unchanged index in later sessions.
- Return compact repository statistics.
- Produce an indexed file tree.
- Describe the structure of one file.
- Search exact text across the repository.
- Find references to a function, component or symbol.
- Return a bounded range around a particular line.

How this helps:

- Agents can understand the repository faster.
- Large files such as `App.jsx` do not need to be loaded completely.
- Relevant code can be retrieved with fewer tokens.
- Change impact can be checked before editing.
- Sub-agents can request only the context needed for their assigned work.

## Code intelligence

FastStack recognises:

- Python functions
- Python classes and methods
- FastAPI routes
- React components
- JavaScript and JSX functions
- React-style hooks
- JSON and configuration structures

It supports targeted navigation across:

- Python
- JavaScript
- JSX
- Markdown
- Jupyter notebooks
- CSS
- HTML
- JSON
- TOML
- YAML
- INI files

### Symbol-based workflow

Instead of reading an entire source file, an agent can:

1. Search for a symbol such as `LearnContent`.
2. Receive its path and line boundaries.
3. Retrieve only that component’s source.
4. Find all references to it.
5. Edit with a clearer understanding of the change surface.

This is particularly useful for very large application files.

## Support for parallel agents

FastStack gives every sub-agent the same deterministic view of the project.

For example:

- A UI agent can retrieve a React component.
- A backend agent can retrieve one FastAPI route.
- A curriculum agent can retrieve one learner-content range.
- A review agent can inspect references and validation output.
- A QA agent can receive the affected paths and test requirements.

This reduces the need to copy large source blocks into every sub-agent’s prompt.

It also prevents agents from relying on inconsistent memory about:

- File locations
- Lesson targets
- Current source hashes
- Existing visual assets
- Question counts
- Curriculum structure

FastStack’s SQLite cache supports concurrent access, allowing several independent workstreams to reuse the same compact inspection results.

## Curriculum inspection

For canonical lesson Markdown, FastStack can determine:

- Source path
- Source SHA-256
- File size and line count
- Learner-content starting line
- Author-only directive boundaries
- Learn range
- Practice range
- Interview range
- Cheat Sheet range
- Topic parts
- Foundation cards
- Core cards
- Good to Know cards
- Common Traps
- Additional Information
- Practice-question count
- Interview-question count
- Explainer count
- Existing reusable visual assets

It returns these details without sending the complete source file into the working context.

## Automatic target resolution

FastStack identifies the appropriate application files for a lesson:

- Learn notebook
- Practice notebook
- Interview notebook
- Cheat Sheet
- Explainer script

This helps prevent:

- Publishing to the wrong curriculum folder
- Creating duplicate lesson files
- Missing one of the five required targets
- Replacing an existing visual unnecessarily
- Using inconsistent lesson names

## Content-type classification

FastStack classifies incoming content as either:

- `complete_lesson`
- `section_update`

It also returns:

- The appropriate workflow trigger
- Required publication targets
- Bounded source ranges
- Existing target paths
- Reusable visuals
- The source hash required for validation

This prevents a short Overview document from being treated like a 5,000-line complete lesson.

## Source-fidelity validation

After publishing, FastStack verifies:

- The canonical source hash is unchanged.
- Required targets exist.
- Learner-facing lines are present.
- Practice and Interview notebooks can be parsed.
- Lesson metadata labels are present.
- Replacement sections follow the registered precedence.
- Missing content is reported with a small preview.

If validation fails, the agent only needs to inspect the missing preview and its surrounding source range rather than rereading the entire lesson.

## Controlled content replacements

Sometimes a newer source intentionally replaces part of an older canonical lesson.

FastStack supports this through a publication override registry.

The registry records:

- Original source
- Replacement source
- Exact replacement-source hash
- Affected application target
- Superseded source-line range
- Purpose of the replacement

How this helps:

- Neither source file needs to be deleted.
- Intentional replacements are distinguished from accidental content loss.
- Validation remains deterministic.
- A changed replacement file invalidates the override automatically.
- Future agents understand which source currently controls that section.

## SQLite caching

FastStack stores compact derived inspection results in SQLite.

It may store:

- Source hashes
- Relative target paths
- Counts
- Section boundaries
- Validation summaries
- Dependency fingerprints

It does not store:

- Canonical lesson text
- Credentials
- Environment secrets
- Learner data
- Absolute workspace paths

### Cache behavior

- Parameterized queries protect database operations.
- WAL mode supports concurrent readers and writers.
- Busy timeouts reduce conflicts between parallel agents.
- Hash changes invalidate stale results.
- SQLite integrity is checked through health diagnostics.
- Cache entries are bounded.
- Project indexes are limited to the newest 32.
- Incomplete and obsolete indexes are removed automatically.

## Security boundaries

FastStack’s active tools are restricted to the configured project workspace.

It protects against:

- Path traversal outside the project
- Indexing environment files
- Reading credentials or private keys
- Following unsafe symbolic links
- Loading oversized files without limits
- Treating cached output as authoritative source
- Accessing a different indexed workspace through a supplied project ID

It excludes common sensitive files such as:

- `.env`
- Private keys
- Certificates
- Secret files
- Credential files

## Health diagnostics

FastStack health checks report:

- Workspace availability
- Project index status
- Number of retained indexes
- Curriculum-directory availability
- Content-directory availability
- Entrypoint configuration
- SQLite availability
- SQLite integrity
- Inspection and validation cache counts
- Whether canonical text is stored

This makes configuration failures visible instead of forcing the agent to silently fall back to expensive full-file exploration.

## Overall relationship

```
User request
    ↓
SPL selects the correct workflow
    ↓
FastStack supplies compact project context
    ↓
Independent subtasks may be delegated
    ↓
Agents implement scoped changes
    ↓
FastStack validates source and targets
    ↓
SPL runs final build, tests and QA
    ↓
Primary agent integrates and reports completion
```

SPL controls how work should be performed. FastStack supplies the compact repository intelligence needed to perform it efficiently and safely.
