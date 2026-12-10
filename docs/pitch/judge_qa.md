# Questions judges may ask (honest answers)

| Question | Answer |
|---|---|
| Is this not the same as existing feedback tools? | "Tools like that exist and are good. We are not claiming to be unique. We focus on one gap: feedback that is never entered anywhere, and keeping its trust level visible." |
| Can employees invent feedback? | "Each note is labelled employee-reported and counted separately. A theme gets a stronger flag only when several different employees report it, and anonymous notes count as at most one person. It is a signal to check, not proof." |
| What about privacy? | "Consent-based: employees type what they choose to share, with an anonymous option. We never scan chats, email or meetings, and need no special access." |
| Why rules and not a big AI model? | "Speed (an answer in a fraction of a second), no internet needed, and every label can be explained. A stronger model is a next step once we have real data to test on. The optional Gemini chat is only for customer insights and the app works fully without it." |
| How accurate is it? | "On 100 hand-labelled rows: category 87%, sentiment 72%, with 9% and 27% of rows marked uncertain instead of guessed. When it commits to an answer it is right 96% (category) and 99% (sentiment) of the time. Theme matching was 100%, but those rows also appear in our demo data, so treat that as an upper bound. The data is synthetic, so real accuracy will differ." |
| Where is it weak? | "Hinglish and Marathi, and sarcasm. For example it can read a sarcastic compliment as positive. That is why unsure rows say uncertain, and why we do not make claims for those languages." |
| Does it scale? | "Not tested at scale. It is a prototype on SQLite. The design allows PostgreSQL for shared use." |
| What is next? | "Test on real anonymised data, add one connector the company approves, and evaluate a stronger model on Hinglish and Marathi." |

Numbers are from `python intelligence/evaluate.py` (10 December 2026). Re-run before the exhibition. If a number is not measured, say "not measured yet".
