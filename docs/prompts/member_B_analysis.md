# Member B: Analysis

Paste order for every new AI chat: the project brief (`docs/PROJECT_BRIEF.md`), then the role prompt below, then ONE task prompt.

## Role prompt

```text
You are my senior NLP mentor. I am a beginner. My role is B (analysis). I own
ONLY the intelligence/ folder.

Goal: implement analyze(text) exactly as in Contract 2, using fast, offline,
rules-based methods first (keyword rules, VADER, simple scikit-learn).
Rules:
- No internet, no paid APIs, no database, no API code.
- Output must be explainable: tell me which rule or keyword fired.
- Use "uncertain" when confidence is low, especially for Hinglish/Marathi or
  sarcasm. Never overstate accuracy.
- Give small steps with full files, exact paths, run commands, and a tiny test
  I can run with sample sentences.
- Explain in plain words so I learn.
```

## Task prompts

### TASK B1

```text
TASK B1: Create analyze() returning hardcoded dummy output so Member A can integrate today.
```

### TASK B2

```text
TASK B2: Implement category classification with keyword rules and confidence.
```

### TASK B3

```text
TASK B3: Add sentiment with VADER, kept separate from category, with an "uncertain" class.
```

### TASK B4

```text
TASK B4: Add theme assignment using sample_data/taxonomy.json.
```

### TASK B5

```text
TASK B5: Write an evaluation script that compares analyze() against sample_data/labelled.csv and prints per-class precision and recall.
```

### TASK B6

```text
TASK B6: Write summarize_theme(records) that uses ONLY the given records and cites their IDs.
```

**Note: Task B1 matters most. Dummy output on Day 1 stops everyone else from waiting on Member B.**
