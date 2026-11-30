# Issue tracker: GitHub

Issues and specs live in GitHub Issues for `vincentoei/slotguard`.
Use the `gh` CLI from this repo.

## Operations

- Verify the target before the session's first issue creation:
  `gh repo view --json nameWithOwner`.
  Resolve any mismatch with `vincentoei/slotguard` before publishing.
- Create: `gh issue create --title "..." --body-file <file>`.
- Read: `gh issue view <number> --json number,title,body,labels,comments`.
- List: `gh issue list --state open --json number,title,body,labels`.
  Add label and state filters as needed.
- Update the body: `gh issue edit <number> --body-file <file>`.
- Comment: `gh issue comment <number> --body-file <file>`.
- Apply or remove labels: `gh issue edit <number> --add-label "..."`
  or `--remove-label "..."`.
- Close: post the explanation as a comment, then run
  `gh issue close <number>`. This also preserves explanations for
  issues that are already closed.

Use files containing actual newlines for multiline bodies.

## Parent issues and dependencies

Use native GitHub sub-issues and dependencies when available.

The installed gh CLI lacks dedicated sub-issue and dependency flags.
Use the API:

- Get an issue's database ID:
  `gh api repos/vincentoei/slotguard/issues/<number> --jq .id`.
- Attach a child:
  `gh api --method POST repos/vincentoei/slotguard/issues/<parent>/sub_issues -F sub_issue_id=<child-database-id>`.
- Add a blocker:
  `gh api --method POST repos/vincentoei/slotguard/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-database-id>`.
- Count open blockers:
  `gh api repos/vincentoei/slotguard/issues/<number> --jq .issue_dependencies_summary.blocked_by`.

If native relationships are unavailable, put `Part of #<parent>` and
`Blocked by: #<number>, #<number>` at the top of the child body, and
list children in the parent's task list. A ticket is startable when
every blocker is closed.

## Pull requests as a triage surface

**PRs as a request surface: no.**

## Skill terminology

- "Publish to the issue tracker": create a GitHub issue.
- "Fetch the relevant ticket": read the GitHub issue and its comments.

## Wayfinding

- Map: one issue labelled `wayfinder:map`, containing Notes,
  Decisions-so-far, and Fog.
- Child ticket: link to the map using the parent convention above.
  Label by type: `wayfinder:research`, `wayfinder:prototype`,
  `wayfinder:grilling`, or `wayfinder:task`.
- Frontier: consider open children in map order; select the first
  with no open blockers and no assignee.
- Claim: `gh issue edit <number> --add-assignee @me`.
- Resolve: comment with the result, close the child, and append a
  concise finding and link to the map's Decisions-so-far.
