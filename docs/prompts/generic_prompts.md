# Generic prompts everyone can reuse

## Task template (for anything new)

```text
CONTEXT: [which file/feature I'm working on and what already works]
TASK: [one specific thing to build or change]
INPUT: [what goes in]
EXPECTED OUTPUT: [what should come out]
CONSTRAINTS: only edit [my files]; follow the contracts; no new libraries
DONE WHEN: [how I'll check it works]
Give me full files, exact paths, run commands, and plain-language explanations.
```

## Debug prompt

```text
I ran: [exact command]
I expected: [what]
I got: [paste full error or describe the screen]
Relevant file: [paste file]
Find the root cause, explain it in plain words, and give the smallest fix.
Don't rewrite unrelated code.
```

## Learn prompt

```text
Explain this code like I'm a beginner: [paste]. Cover what each part does,
why it's written this way, and what would break if I removed it.
```

## Lead's review prompt (used before merging anyone's work)

```text
Here is the project brief: [paste]. Here is a teammate's code: [paste].
Check it against the contracts and rules. List (1) contract violations,
(2) anything that could break the demo, (3) anything that edits files outside
its owner's folder. Be specific and brief.
```

## Contract change request (a message sent to the team lead)

```text
CONTRACT CHANGE REQUEST
Who: [name]   What to change: [field/endpoint]   Why: [reason]
Who else is affected: [roles]
```

The lead approves or rejects, updates PROJECT_BRIEF.md (bump to v2), and announces it to everyone, so nobody builds against an old version.

