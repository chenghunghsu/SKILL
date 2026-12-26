---
name: git-worktree-workflow
description: >-
  Use git worktrees to isolate concurrent/parallel development — one worktree per line of work
  that runs at the SAME time (multiple Claude/IDE sessions, or several features in flight). Trigger
  when: starting a feature/task that will run alongside other active work; more than one session
  shares a repo and branch-switching, lost changes, or commits landing on the wrong branch occur;
  the user mentions "another session", parallel work, or isolating work. Not for finishing a
  feature. Key fact: creating a branch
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

## Finishing

For integration options, consult superpowers:finishing-a-development-branch if useful.
Follow the user's authorization and project rules for commits, merges, pushes and cleanup.
Plugin defaults do not authorize changing .gitignore or creating a worktree.

## Quick reference

| Want | Do |
|---|---|
| History isolation / clean merge | a branch |
| Two sessions working at the SAME time | one worktree each |
| Finish a feature | Follow the approved integration plan |
| List worktrees | `git worktree list` |
| Branch "already checked out" error | it's live in another worktree — work there, or pick a different branch |
