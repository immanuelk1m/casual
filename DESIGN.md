# Design

## Source of truth

Active, 2026-12-02. Covers the public commodity leaderboard in [docs/leaderboard](docs/leaderboard/). The common-period evaluation artifacts supply results, experiment group identifiers, and evaluation counts. Every method uses the same 196 weeks, inputs, truth snapshot, and scorer.

## Brand

A Korean-language financial research terminal with original typography and layout. Show evaluation conditions and metric definitions.

## Product goals

Make the shared 196-week period visible above the tables. Let readers inspect the nodes each experiment selected in a given commodity and week, and switch to aggregate rankings. Detail counts must agree with the published rankings.

## Personas and jobs

External researchers compare methods, inspect per-commodity tradeoffs, and retrieve the benchmark snapshot.

## Information architecture

One page with an integrated ranking, five commodity tabs, and an evaluation-method disclosure. Each commodity opens its weekly node comparison and offers an aggregate ranking view.

## Design principles

Use consistent numeric precision for rankings. Rank all methods by the active metric, retain ranks when filtering, and show equal ranks for ties. In the node comparison, label columns with experiment names and distinguish omitted labels from additional selections.

## Visual language

Use a charcoal canvas, dark inset panels, amber controls and highlights, tabular monospace for figures, and compact spacing. Use thin borders and square corners.

## Components

Title header, commodity tabs, view switch, date jump, one node comparison table per commodity, experiment group selector for rankings, sortable table, and evaluation-method disclosure.

## Accessibility

Aim for WCAG 2.2 AA. Use semantic tabs and tables, keyboard arrows for tabs, visible focus, and text alongside color for active controls. Give matrix symbols text equivalents and explain them in a visible legend.

## Responsive behavior

Keep the experiment column visible in rankings and the node name and truth marker visible in the comparison while the tables scroll horizontally. Keep experiment headers visible during vertical scrolling.

## Interaction states

Show loading and fetch errors with status text and offer a retry for detail data. List all weeks newest first. The date picker jumps within the table and remembers the explicit selection per commodity. Label weeks with no ground-truth pair as unscored, and distinguish unavailable predictions from empty selections.

## Content voice

Use concise Korean and preserve experiment identifiers and metric acronyms.

## Implementation constraints

Use static HTML, CSS, JavaScript, and validated public snapshots for Hugging Face Spaces. Fetch only the active commodity's node data. Publish to the public `ComdtyCasualX/commodity-causal-leaderboard` Space.

## Open questions

None.
