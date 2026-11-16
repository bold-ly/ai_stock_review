---
name: sync-master-safely
description: Safely publish the current requested changes to origin/master when the user explicitly asks to check cloud changes first, update and merge them, then push. Preserves unrelated local files and never force-pushes.
---

# Sync Master Safely

Use this workflow only when the user explicitly asks to push changes to `master`. The goal is to integrate the latest remote work before publishing only the changes in the user's current scope.

## Workflow

1. Inspect before changing Git state:
   - Confirm the repository root, current branch, `origin` URL, tracking branch, status, and latest commits.
   - Identify the exact files belonging to the current request. Treat all other tracked edits and untracked files as user-owned and out of scope.
2. Fetch `origin/master` before committing or pushing.
   - If this repository fails because its configured localhost proxy is unavailable, retry only that Git command with `git -c http.proxy= -c https.proxy=`. Do not modify global Git proxy settings.
   - Compare local and remote with `git rev-list --left-right --count master...origin/master`.
3. Integrate remote changes first when `origin/master` is ahead:
   - Temporarily stash only the in-scope paths when necessary. Include in-scope untracked files explicitly; never stash unrelated files by accident.
   - Prefer a fast-forward when possible. Otherwise merge `origin/master` into local `master`; never force-push or rewrite published history.
   - Restore the scoped stash and resolve conflicts carefully. Stop and ask the user if resolving a conflict would require choosing between ambiguous business changes.
4. Validate the integrated result in proportion to the change. At minimum run whitespace checks plus the relevant build, syntax check, or focused tests.
5. Stage only explicit in-scope paths. Review the staged diff and commit with a concise message that describes the user-visible change.
6. Fetch `origin/master` again immediately before pushing.
   - If new remote commits appeared, integrate them and repeat the relevant validation.
7. Push with a normal `git push origin master`, then verify that local `master` and `origin/master` point to the same commit.
8. Report the commit hash, remote synchronization result, validation performed, and any unrelated files intentionally left uncommitted.

## Safety Rules

- Never use `--force`, `--force-with-lease`, `reset --hard`, or destructive cleanup for this workflow.
- Never stage logs, caches, generated output, credentials, environment files, or scratch scripts unless the user explicitly includes them.
- A clean push does not imply unrelated untracked files should be deleted or committed.
- If authentication, repository permissions, unresolved conflicts, or branch protection blocks the push, preserve all work and report the exact blocker.
