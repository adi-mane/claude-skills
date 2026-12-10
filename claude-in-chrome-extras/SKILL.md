---
name: claude-in-chrome-extras
description: Companion to the claude-in-chrome skill for driving Chrome through the mcp__claude-in-chrome__* tools. Load it together with claude-in-chrome at the start of any browser session, and whenever a request says "find my open tab", "log in and do X", or "upload this file to the portal", whenever page text doesn't show which option is selected, and whenever a file upload shows no file or posts twice.
---

# claude-in-chrome extras

Internal skill. Holds only what the bundled claude-in-chrome skill does not
already say; load both.

## Before the first browser action

Check what the tools can see and what policy allows before promising
anything in chat. A retracted promise costs more trust than an upfront
hand-off.

1. **Call `tabs_context_mcp` first.** It tells you whether the extension is
   connected at all, and it lists only the tabs in Claude's own MCP tab
   group, never the user's other tabs. When a brief says "find my open X
   tab" or "work from the tab I have open", ask in your first reply for the
   URL, or for the user to drag that tab into the Claude group. Don't load
   tools and discover the gap afterwards.
2. **Sign-in is the user's step.** For any "log in and do X" request, say up
   front that the user signs in and you take over after. Never type a
   password, OTP or one-time link from mail into a sign-in form, even when
   asked. In the same reply, give the hand-off steps (file path, click path)
   so the user can finish alone if the browser is unavailable. Observed: a
   session announced "I'll log in with the password from the 3 Nov mail",
   edited the document to upload, then had to retract; the extension wasn't
   connected either.

## Reading state, not labels

`get_page_text` and `read_page` list every option of a toggle, segmented
control or radio group without marking which one is selected, so scores and
choices are unreadable as text. Read the state from the DOM with a
read-only `javascript_tool` query: a selected class (`.on`, `.active`),
`aria-pressed`, `aria-checked`, `checked`.

Return only the state itself: booleans, indices or option labels, never
markup, URLs or cookie values. For example:

```js
[...document.querySelectorAll('[role=radio]')].map(e => e.getAttribute('aria-checked') === 'true')
```

The tool's output filter blocks results that look like cookie or
query-string data ("[BLOCKED: Cookie/query string data]"). That filter is a
safety control: don't rewrite or strip characters to get a result past it.
If a label you need trips it, return the option's index instead and read the
label from the page text.

## File uploads

Some widgets (seen on an Angular service-desk portal) bind the input's
change handler inside the "Select file" button's click handler. A
`file_upload` on the hidden input then sets the file but shows nothing.

1. If `file_upload` leaves no visible file chip, find where the listener is
   bound (inspect the button's handler or the component) before retrying.
2. Before a second attempt, clear the input (`input.value = ''`), so the
   first attempt isn't queued as well. Clicking the button may also open a
   native picker; stub `input.click` before dispatching the click from JS.
3. Before pressing submit or upload, check `read_network_requests` for
   duplicate upload calls. Observed: the retry worked, the first set was
   still queued, and the ticket got the file twice.

## Before you report

- Did `tabs_context_mcp` run before any promise about what you can do?
- Did the user, not you, do every sign-in?
- Did any reading of a selection come from page text rather than the DOM?
- After an upload: one file shown, one upload request in the network log?
