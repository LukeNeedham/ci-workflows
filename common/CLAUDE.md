# Working in the library (`common/`)

You cannot build or run an app from here, and you do not need to: **every PR that changes `common/` or `common-uitest/` gets a pre-release and an auto-opened draft PR in the guinea-pig app (Bar)**, which builds the APK, runs its tests and renders its previews and demos with your change.
Do not worry that your PR shows no app change, and never call the change untested for that reason.

Once your PR is open, follow that draft **without being asked**: read [`.claude/skills/library-preview-fix/SKILL.md`](../.claude/skills/library-preview-fix/SKILL.md) (wait for the sticky comment on your PR, attach the app with `add_repo` push access, subscribe to the draft with `subscribe_pr_activity`),
check that its CI is green and that its previews and demos are right, fix the app on its branch if it is red, and report the result. How it works: [`docs/library-prereleases.md`](../docs/library-prereleases.md).

Everything in this module is `internal` unless an app has to call it ([`docs/library.md`](../docs/library.md#the-public-api-is-small-and-deliberate)).
