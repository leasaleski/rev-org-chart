# icp.json

One file per company. `check` validates it. See `example-icp.json` (a made-up company).

| Key | What it is |
|---|---|
| `company`, `website` | Who the box is for. Never Sumble |
| `connector` | Name of the viewer's Sumble connector. Default "Sumble" |
| `prepared_for` | Optional line in the page header |
| `icp_sources` | Where the ICP came from. Not shown on the page |
| `lanes` | 2 to 5 kinds of buyer, most important first. See below |
| `jobs_query` | Sumble query for the teams' recent job posts. No `hiring_period`: it is added |
| `tools` | Up to 8 `{label, slug}`: rivals, and tools the product works with |
| `roles` | Optional. What seniority means in this deal, most senior first: `{from, label, why}`. The last one has `"from": "Any"`. Default: Director up is a likely buyer, Manager up a champion, anyone else a day-to-day user |
| `customers` | Their customers' domains, marked on the chart |
| `examples` | `{name, company}` for each loaded chart, best first |
| `recorders` | Call recorders to search on a live chart. See below |
| `per_lane` | People searched per lane. Default 8 |
| `new_months` | How long someone counts as new in role. Default 6 |

## A lane

| Key | What it is |
|---|---|
| `id`, `label` | `label` is the column title |
| `icp` | The ICP line behind it. Not shown |
| `play` | What the product does for this team, under 8 words |
| `why` | One sentence: why this team cares |
| `search` | One sentence for people search. Ask for the leaders by title |
| `titles` | Words in a title that put someone here, in every form they come in: "vp of design", "design director", "head of design" |
| `match_functions` | Sumble job functions that put someone here when the title doesn't |
| `functions` | Sumble job functions counted for the team's size |
| `exclude` | Title words that rule someone out, such as "engineer" |
| `uncover` | 2 to 4 things to find out. `{company}` is filled in |
| `intro` | Opening line, under 55 words. `{first}` and `{company}` are filled in. About their work, never about hiring or how you found them |

A title is checked against every lane before any job function, in lane order. Put the narrow
lane before the broad one: "UX research" before "UX design".

## A recorder

Add one entry per connected recorder. **Copy the tool and argument names from that
connector's own tool list. Never guess them.** No recorder connected: leave `recorders` out.

| Key | What it is |
|---|---|
| `server` | The connector's name on claude.ai |
| `tool`, `args` | The search call |
| `read` | Optional second call, `{tool, args}`, that opens a meeting the search found |
| `link` | Link to a meeting, with `{id}` |
| `about` | `"account"` for a search about the company. Leave out for a search by name |

Filled in for you: `{name}`, `{company}`, `{domain}`, `{names}` (up to 20 people on the
chart, each in quotes, as a list), `{plain_names}` (without quotes). In `read`, any key the
search returned for that meeting, such as `{meeting_id}`.

Two that work today. Check them against the connector before using them:

```json
[
  {"server": "Granola", "tool": "search_transcripts",
   "args": {"keywords": "{names}", "limit": 8},
   "read": {"tool": "get_meeting_transcript",
            "args": {"meeting_id": "{meeting_id}", "chunk_ids": "{read_chunk_ids}",
                     "transcript_version": "{transcript_version}"}},
   "link": "https://notes.granola.ai/d/{id}"},
  {"server": "Fireflies", "tool": "fireflies_get_transcripts",
   "args": {"keyword": "{name}", "scope": "sentences", "limit": 4, "format": "json"},
   "read": {"tool": "fireflies_get_transcript", "args": {"transcriptId": "{id}"}},
   "link": "https://app.fireflies.ai/view/{id}"}
]
```

Only use tools that read. Never list one that sends, shares, edits or deletes.

## notes.json

Call notes for a chart you load ahead of time, passed to `add --notes`:

```json
[{"person_id": 123, "date": "2026-05-04", "title": "Intro call", "kind": "met",
  "url": "https://notes.example.com/d/abc", "note": "Wants fewer tools before renewal in June."}]
```

`person_id` is the Sumble id of someone on the chart, or `null` for the account as a whole.
`kind` is `met` when the call shows someone spoke with them, otherwise `mentioned`.
