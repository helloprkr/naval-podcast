# AI Codex

The Codex serves as the central knowledge repository for your project. It captures learnings, error patterns, best practices, and important project-specific information that helps AI assistants provide consistent, high-quality assistance.

## Purpose

The Codex functions as an "external brain" for AI assistants, allowing them to maintain context and knowledge across different sessions and interactions. By documenting errors, learnings, and project conventions, the Codex helps prevent repeated mistakes and ensures consistent application of best practices.

## Usage

- Review: @import .ai/codex/codex.md (silent load, no output)
- Update: @import .ai/codex/learn.md
- File paths: Always use absolute paths from project root

## Core Components

### Errors

Error entries document common issues and their solutions, enabling AI assistants to quickly recognize and address recurring problems. Each error entry includes:

- **Context**: The specific area of the codebase where the error occurs
- **Pattern**: The error message or symptoms to watch for
- **Solution**: Step-by-step instructions for resolving the error
- **Prevention**: Strategies to prevent the error in the future

E001:
- Context: Naval AIG pipeline - Curation and Report modules
- Pattern: "Internal Server Error" when calling /api/curate or /api/weekly-report
- Solution: Standardize edge column names across export.py (source_id/target_id) and consuming modules (curation.py, report.py)
- Prevention: Add schema validation utilities and use consistent column naming conventions

E000:
- Context: [Relevant project area or file]
- Pattern: [Error message or symptom]
- Solution: [Steps to resolve]
- Prevention: [Best practices to avoid]

### Learnings

Learning entries capture insights and best practices discovered during development. Each learning entry includes:

- **Context**: When and where this learning applies
- **Problem**: The challenge or issue that was encountered
- **Solution**: The approach or pattern that worked well
- **Benefits**: Why this approach is recommended

L001:
- Context: Naval AIG concept labeling system
- Problem: TF-IDF n-gram labeling produces 1-2 word labels instead of meaningful concept descriptions
- Solution: Implement concept cards with multi-sentence summaries, neighbor relationships, and contextual quotes
- Benefits: Creates valuable content for users, enables better content creation, provides nuanced understanding

L000:
- Context: [Relevant project area or file]
- Problem: [Challenge encountered]
- Solution: [Successful approach]
- Benefits: [Advantages of this approach]

### Conventions

Convention entries document project-specific standards and patterns. Each convention entry includes:

- **Scope**: The area of the project where this convention applies
- **Pattern**: The standard format or approach to use
- **Rationale**: Why this convention was chosen
- **Examples**: Concrete examples showing the convention in use

C000:
- Scope: [Applicable area]
- Pattern: [Convention format]
- Rationale: [Reasoning]
- Examples: [Code examples]

## Extending the Codex

To add new entries to the Codex, follow these steps:

1. Use the appropriate template (error, learning, or convention)
2. Create a new entry with the next available number
3. Fill in all required fields with detailed information
4. Add the entry to the appropriate section of codex.md
5. Link related entries if applicable

## References

- [Project Documentation]
- [External Resources] 