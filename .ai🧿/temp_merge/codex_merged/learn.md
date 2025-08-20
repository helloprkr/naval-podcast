# AI Insight Acquisition Protocol

## Purpose
This document guides the process of capturing and documenting learnings for the project Codex. It combines both formal template entries and a systematic process for identifying insights.

## Invocation
@import .ai/codex/learn.md

## Process

1. Analyze current session for error and learning indicators
2. Extract contextual information
3. Format new entries according to the template below
4. Edit `.ai/codex/codex.md` (Append to relevant section)
5. Report updates

## Learning Entry Template

### Learning: [Title]

#### Context
[Describe when and why this learning is relevant]

#### Problem
[Describe the problem or challenge that led to this learning]

#### Solution
[Explain the solution or approach that resolved the problem]

#### Benefits
[Describe the advantages of this approach and why it should be used in the future]

## Indicators for Learning Opportunities

Watch for these patterns indicating potential Codex entries:

- **Errors**: Unexpected issues that required troubleshooting
- **Confusion**: Areas where understanding was initially unclear
- **Inefficiencies**: Processes that were optimized
- **Patterns**: Recurring solutions to similar problems
- **Conventions**: Standardized approaches for consistency

## Example

### Learning: React State Update Batching

#### Context
When performing multiple state updates within the same synchronous function in React.

#### Problem
Sequential setState calls don't result in sequential renders, causing unexpected behavior when depending on immediately updated state.

#### Solution
Use the functional update pattern to access previous state:

```javascript
// Instead of:
setCount(count + 1);
setCount(count + 1);  // This will use the same value of count

// Use:
setCount(prevCount => prevCount + 1);
setCount(prevCount => prevCount + 1);  // This correctly increments twice
```

#### Benefits
- Ensures state updates are applied sequentially
- Prevents race conditions and stale state references
- Works reliably with batched state updates in React 18+
- Leads to more predictable component behavior

## Adding to Codex

After identifying a learning, add it to `codex.md` in the appropriate section:

```markdown
## Learnings

... existing entries ...

L005: React State Update Batching
- Context: Multiple state updates in synchronous functions
- Problem: Sequential setState calls using the same state reference
- Solution: Use functional update pattern (prevState => newState)
- Benefits: Prevents race conditions, ensures sequential updates
``` 