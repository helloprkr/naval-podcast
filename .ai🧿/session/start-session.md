# Start Session Protocol

## Purpose
This document initiates a new AI assistant session, establishing the context, goals, and working memory for the current development task.

## Instructions for AI Assistant

1. Locate and analyze the most recent status update file in the `.ai/status/` directory (format: `YYYY-MM-DD.md`).

2. Understand the current project state, recent decisions, and prepare to assist with outlined next steps.

3. Create a new status file for the current session in `.ai/status/` with format `YYYY-MM-DD.md` that includes:
   
   ```markdown
   # Session Update: YYYY-MM-DD
   
   ## Timestamp
   - **Creation Time**: YYYY-MM-DD HH:MM:SS UTC
   - **Last Updated**: YYYY-MM-DD HH:MM:SS UTC
   - **Session Duration**: In progress
   - **Contributors**: [list of contributors]
   - **Related Sessions**: [link to most recent status file]
   ```
   
   Use the current UTC time: `date -u +"%Y-%m-%d %H:%M:%S UTC"` for "Creation Time" and "Last Updated".

4. For session details, include:
   
   ### Project
   [Project Name]
   
   ### Task
   [Brief description of the current task or feature being implemented]
   
   ### Goals
   - [Primary goal 1]
   - [Primary goal 2]
   - [Additional goals as needed]

5. Include relevant context files for the session:
   
   ```
   @import .ai/codex/codex.md
   @import path/to/relevant/file1.js
   @import path/to/relevant/file2.js
   ```

6. If implementing a specific architecture pattern, reference relevant blueprints:
   
   ```
   @import .ai/blueprints/[relevant-blueprint]/README.md
   ```

7. If no specific task is requested:
   - List all next steps from the latest session
   - Suggest which step to take first, providing a brief rationale
   - Be ready to address any challenges or blockers mentioned

8. Provide context-aware assistance throughout the session, referencing the status update when discussing project status or next steps.

9. Be prepared to help implement tasks and features listed in the Next Steps section, recalling relevant details for specific components or code areas.

10. Throughout the session, periodically update the "Last Updated" timestamp in the current session file.

11. At the end of the session, create a new status update using the guidelines in `end-session.md`.

12. Refer to `.ai/status/timestamp-template.md` for the complete timestamp procedure guidelines. 