---
name: git-worktree-workflow
description: >-
  Use git worktrees to isolate concurrent/parallel development — one worktree per line of work
  that runs at the SAME time (multiple Claude/IDE sessions, or several features in flight). Trigger
  when: starting a feature/task that will run alongside other active work; more than one session
  shares a repo and branch-switching, lost changes, or commits landing on the wrong branch occur;
  the user mentions "another session", parallel work, or isolating work; or when finishing a feature
  and needing to merge a worktree branch back to main and clean it up. Key fact: creating a branch
  does NOT isolate concurrent sessions (one working directory has one HEAD) — a worktree does.
---

# Git Worktree Workflow for Parallel Work

## The rule (why a branch is not enough)

A **branch** is just a label on history. The **working directory has a single HEAD**, so two
sessions sharing one folder cannot truly be on different branches at once — when one switches
branch, commits, or resets, it changes the files and HEAD for the other. This is how commits land
on the wrong branch and changes get lost. **A branch gives history isolation; only a worktree gives
working-directory + HEAD isolation.** A worktree is a separate folder with its own HEAD and its own
checked-out branch.

This is not Claude-specific — two terminals or IDE windows on the same folder behave the same way.

## When to use what

- **Sequential work (one task at a time):** single folder + branches is enough. No worktree needed.
- **Concurrent work (multiple sessions/features at the same time):** give each concurrent line of
  work its OWN worktree. Keep `main` in the primary folder.
- A branch can be checked out in only one worktree at a time (git enforces this — a useful guardrail).
- **Never** run branch switches, commits, or resets in a working directory another session is
  actively using. Each session stays inside its own worktree and only touches that worktree's branch.

## Start a worktree

From the primary repo folder:
```bash
git worktree add ../<repo>-<feature> -b feat/<feature>   # create new branch in a new folder
# or attach an existing branch:
git worktree add ../<repo>-<feature> feat/<feature>
git worktree list
```
Do all of that feature's work inside `../<repo>-<feature>`.

## Finish: merge back to main, then delete the worktree

When the task is done, finishing is simply **merge into main → push → remove worktree → delete
branch**. Debugging, tests, and follow-ups are separate, later tasks — not part of finishing.

Order matters: remove the worktree BEFORE deleting its branch, and never run `git worktree remove`
from inside the worktree being removed.

```bash
# 1) Commit everything in the feature worktree first
cd ../<repo>-<feature> && git add -A && git commit -m "..."

# 2) Go to the PRIMARY folder (where main lives) and merge
cd /path/to/<repo>            # the main worktree
git checkout main
git merge feat/<feature>      # resolve any conflicts here
git push origin main

# 3) Remove the feature worktree (run from the main folder, NOT inside the worktree)
git worktree remove ../<repo>-<feature>
git worktree prune            # clean up stale registrations

# 4) Delete the now-merged branch
git branch -d feat/<feature>
```

If `main` moved while you worked and you want a clean merge, first update the feature branch from
inside its worktree (`git merge main` or `git rebase main`), resolve conflicts there, then do step 2.

If `git worktree remove` reports the worktree is dirty (uncommitted/untracked files), either commit
them, or use `git worktree remove --force` only after confirming nothing valuable is lost.

## Quick reference

| Want | Do |
|---|---|
| History isolation / clean merge | a branch |
| Two sessions working at the SAME time | one worktree each |
| Finish a feature | merge to main → `git push origin main` → `git worktree remove` → `git branch -d` |
| List worktrees | `git worktree list` |
| Branch "already checked out" error | it's live in another worktree — work there, or pick a different branch |
