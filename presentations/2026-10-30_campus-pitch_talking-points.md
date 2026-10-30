# Campus pitch 30.10.2026: talking points

2 minutes in total. Deck: [2026-10-30_campus-pitch.pdf](2026-10-30_campus-pitch.pdf). Interview evidence: CLAUDE.md, "Interview findings".

- **Christoph:** slides 1–3, the problem, about 30 s.
- **Lukas:** slides 4–5, the solution, at most 1:30.

With every bullet, Lukas's part runs about 1:30 at a calm pace. Drop the *(cut)* bullets first and it is about 1:10.

## Christoph: the problem (0:00–0:30)

**Slide 1, title**
- "I'm Christoph, I fly paragliders myself. This is Para-Oracle."

**Slide 2, the problem**
- Before every flight: wind and gusts, the forecast, the launch's orientation, local conditions.
- Spread across apps: Burnair, MeteoSwiss, Windy, the DABS. One pilot told us: "four or five applications".
- *(cut)* Your own example: a day the conditions surprised you.

**Slide 3, interview results**
- We interviewed 8 pilots, most of them newly licensed.
- New pilots spend the most time on planning and are never sure they checked everything.
- All 8 see value in an AI assistant, but most want to double-check it. So it has to explain itself.
  - Don't say "8/8 find AI helpful" as a flat claim. 3 of the 8 said yes only with conditions.
- Hand over: "Lukas shows you how we solve this."

## Lukas: the solution (0:30–2:00)

**Slide 4, how it works (about 35 s)**
- "Para-Oracle is a chat assistant that does your pre-flight homework. You say what you want; it tells you where and when to fly, and why."
- **Collect:** live forecasts, over 200 Swiss launch sites, airspace, plus your profile: experience, wind limit, how you travel.
- **Prompt-engineered LLM:** it compares the sites, fits them to your limits and explains every ranking. That's what the pilots asked for.
- **Safety:** wind and airspace checks run in code, so the AI never invents a number.
- **Map:** sites in green, yellow or red.

**Slide 5, the walkthrough (about 35 s)**
- The ask: "Saturday, train from Zürich, 30 flights since my licence. Where should I go?"
- The answer: every site checked against your limits.
  - Niederhorn: GO.
  - First: marginal, because of the valley wind after 2 pm.
  - Pilatus: no-go, and you can ask why not.
- Then just keep chatting: "Last train home?" "How windy at noon?" Each answer lands in your plan and on the map.
- *(cut)* The plan builds itself: flying window, airspace ceiling, trains, to-dos.
- *(cut)* Every number shows its source, and the pilot always decides.

**Close (about 20 s)**
- Hypothesis: "If an assistant combines the data and explains its ranking, new pilots plan faster and more confidently than with their usual apps."
- *(cut)* Next: we test our prompts on the pilots' real questions, against answers from experienced pilots.
- Last line: "Para-Oracle: less time in five apps, more time in the air."
