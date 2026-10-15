---
name: org-guide-writing
description: Write a step-by-step how-to guide, runbook, or onboarding manual for readers inside one organisation, built from a finished setup used as the worked example and illustrated with screenshots of the real web console. Use this whenever asked to write, draft, or rescope a how-to, setup guide, onboarding guide, runbook, or "steps for other teams" document, whenever a guide is being built from one team's completed setup, whenever a guide tells readers they need a role, permission, or licence, and whenever screenshots of a signed-in console or portal are to be captured for a document. Triggers include "write a guide for other teams", "turn this setup into a how-to", "make an onboarding doc", "add screenshots to the guide", "what role do they need for this", and "steps for the other owners".
---

# Org guide writing

Internal skill. The methodology is client-agnostic.

Writes step-by-step guides for readers inside one organisation from a finished
worked example, checks every prerequisite against the live environment, and
captures screenshots from a signed-in session without leaking people or
secrets. Distilled from corrections made while writing internal setup guides.
Feedback on the method goes to the observation log; if the agent didn't follow
these rules, acknowledge it and correct the output.

## Why this exists

A guide for other teams usually starts from one team's finished setup. That
setup is the best evidence available, and it pulls the guide in the wrong
directions. Failures this skill prevents, all observed in real work:

- A guide built from a worked example followed the example's own history: a
  one-time cost fix it had received, a legacy integration it happened to
  have, and a table of items it had chosen to exclude. None of it was on
  the next reader's path. The guide had to be rescoped to first-time owners
  with a single target.
- The guide said readers need a particular least-privilege role to register
  an application identity. That came from vendor docs and was technically
  correct. One read of the organisation's directory policy showed
  self-service registration was switched off and nobody held that role. The
  real path was a request to the identity team.
- While capturing screenshots, the agent typed example values into a create
  form so the image would match the guide, then navigated to another URL.
  The browser's "leave this page?" dialog appeared, every browser-automation
  call timed out, and the user had to dismiss it by hand.
- Screenshots of a signed-in console carry the signed-in account, people
  lists and masked secret hints. Automatic border trimming also failed on
  compressed images, so every crop needed explicit coordinates.

## 1. Fix the reader and the path before drafting

Write these down before the first heading:

- **Reader:** their role, and whether this is their first time.
- **Starting point:** what they already have when they open the guide.
- **Target:** the one end state they are trying to reach.
- **Asks:** the items they will actually be asked to provide or configure.
- **Destination:** where the guide will be published (wiki page, shared
  document, PDF). This constrains image handling, captions and length, so
  settle it first (cross-cutting principle 2).

Then hold every section to that path. Test each section: does this reader do
or decide something here? If not, cut it.

The worked example supplies names, settings and proof (screenshots, verified
values). It does not supply scope. Drop:

- remediation history and one-off fixes the example received;
- integrations the example happens to have that the reader won't;
- assessments made for the example, such as "what we excluded" tables.

Put limitations inline, next to the item the reader is asked for ("X is not
available for this resource type; use Y"), not in a separate exclusion
table. If the guide must serve two kinds of reader or two targets, write two
guides or clearly branched sections. Do not blend them.

## 2. Check every prerequisite against the live environment

A line like "you need role X", "you need permission Y" or "licence Z is
required" usually comes from generic vendor docs. In an org-specific guide
it is a hypothesis until checked (cross-cutting principle 1).

For each one:

1. Read the organisation's actual setting: is the action self-service, or
   restricted to admins?
2. Check whether anyone actually holds role X, and who grants it.
3. If the documented role isn't available in practice, write the real path:
   which team or queue to request from, what they create, what they grant
   the reader, and what details to put in the request.
4. If you cannot read the policy or the assignments, say so in the guide
   ("not verified; confirm with the identity team") instead of stating the
   generic role as fact.

Note the date you checked each one. Re-check before republishing, because
policies and assignments change.

## 3. Screenshots from a live, signed-in console

Treat capture as handling real data: the session shows real people, real
identifiers and hints of real secrets.

### Plan the shots

Make a shot list before opening the browser: one row per guide step, with the
page or pane to capture, what must be visible, and the item numbers it
illustrates. Capture only what the list asks for.

### Capture read-only

- Open panes, read settings pages, and use filter or search boxes. Never
  submit, save, create or delete anything.
- For a "create" step, capture the empty create pane. Don't fill it in to
  make the image match the text; describe the values in the step instead.
- Avoid pages that display keys, connection strings or tokens, even masked.
  If a step needs one, describe where to find it in text.

### Never leave a dirty form by navigating

Typing into a form turns ordinary navigation into a dialog trigger. Leaving
an edited form by URL, reload or closing the tab makes the browser show a
native "leave this page?" prompt. Browser automation can't dismiss it, and
every later call times out until a person clicks it.

- Don't type into forms you don't intend to submit.
- If you did, leave through the application's own Cancel, Close or X
  control, never by navigating away.
- If a call times out right after you left a form, assume that dialog is
  open. Stop retrying and ask the user to dismiss it.

### Privacy pass, before anything leaves the machine

- Crop the header or banner that shows the signed-in account, avatar and
  organisation name.
- Crop the browser's address bar; URLs carry organisation and object
  identifiers.
- Black out masked secret hints (the visible last characters of a key) and
  identifiers the reader doesn't need.
- For people lists (role assignments, members), filter to the one principal
  the step is about before capturing, rather than redacting many names
  afterwards.

### Frame consistently

- Fix the browser viewport size for the whole set.
- Crop with explicit coordinates per image. Automatic border trimming is
  unreliable on compressed images, because the margins carry noise.
- Open two or three finished crops and look at them before processing the
  rest, and again on the final set.

### Store, index and place

- Save images in one local folder, named in step order (for example
  `03-create-pane.png`), with a README index: file, step, what it shows,
  date captured, and what was redacted.
- That folder is the canonical copy. Images embedded in the published guide
  are copies; when a screenshot changes, update the folder first and
  re-upload from it (cross-cutting principle 3).
- Place each image next to its step, with one caption that names the step and
  the item numbers it illustrates.

## Before you deliver

Re-read this list against the guide you are about to hand over. These rules
are easy to follow while capturing and easy to drop while writing up.

- Are the reader, starting point, target, asks and destination written down,
  and is every section on that path?
- Is any of the worked example's history left in: remediation, one-off
  fixes, integrations the reader won't have, exclusion tables?
- Are limitations inline, next to the items they affect?
- Was every role, permission and licence line checked against the live
  policy and the people who actually hold it? Where the documented role
  isn't available, is the real request path written? Are unverified lines
  marked as unverified?
- For every screenshot: captured read-only, account header and address bar
  cropped, secret hints blacked out, people lists filtered? Did you open and
  check two or three crops?
- Is any form left edited, or a leave-page dialog left open?
- Do the local folder and README index match the images in the guide, with
  one caption per image tied to its step?
- Is anything in the guide stated as fact that you inferred rather than read
  from the live system?
