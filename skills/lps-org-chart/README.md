# LPS org chart

Tell it which company it is for. It learns that company's ICP, then builds a box where you
type **any person and company** and get an org chart back:

- who they likely report to, and who is on their team
- everyone else worth reaching there, in one column per kind of buyer
- where to start, why each person matters, what to find out, and an opening line
- notes from past calls about those people, linked to the recording

Everything is read against the company's own ICP. People from their top accounts are loaded
to click through, and anyone else runs live on the viewer's Sumble account, about 200 to
300 credits.

Call notes come from Granola, Fireflies, Zoom or Gong, whichever the viewer has connected.
With no past calls or no connection, the chart leaves them out.

Run it with `lps-account-brief` (1.5.0 or later) and it becomes the brief's Org charts tab.

Needs the Sumble MCP: https://docs.sumble.com/api/mcp. Live charts need the page to be open
on claude.ai with the Sumble connector on.
