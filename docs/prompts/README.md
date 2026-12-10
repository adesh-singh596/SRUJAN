# Team prompts

Split from the Team Prompt Kit so each person opens only their own file.

| File | For |
|---|---|
| `../PROJECT_BRIEF.md` | everyone (paste first) |
| `member_A_backend.md` | Member A |
| `member_B_analysis.md` | Member B |
| `member_C_dashboard.md` | Member C |
| `member_D_data_qa.md` | Member D |
| `generic_prompts.md` | everyone (task template, debug, learn, review, contract change) |

## How to use

1. Save the project brief (section 2) in the repo as docs/PROJECT_BRIEF.md. It is the single source of truth. Only the team lead changes it.
2. Start every new AI chat by pasting the project brief, then your role prompt (section 3), then one task prompt.
3. Fill in the [BRACKETS]. The first one to fill is [COMPANY/DOMAIN]: the fictional company our dummy data is about. Member D needs it before the end of Day 1.
4. Run each step before asking for the next. Small tasks, tested immediately, committed only when working.
5. When the brief changes, everyone starts a new AI chat with the new version. AI tools do not remember updates made in old chats.

**Roles:** A = Backend and integration (team lead). B = Analysis. C = Dashboard. D = Data, QA and docs.

## Keeping the prompts updated

- Store everything in docs/prompts/ and the brief in docs/PROJECT_BRIEF.md.
- Keep a version number at the top of the brief. Bump it on every change.
- After a change, everyone starts a fresh AI chat with the new brief.
- Never change a contract silently. Use the change request above.
- Prompts are templates. Add what you learn (for example, mistakes the AI keeps making) as new rules in the brief.
