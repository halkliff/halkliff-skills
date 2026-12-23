---
name: review-work-plugin
description: Explicitly invoked adapter for the bundled review-work workflow and its local HTML report renderer.
---

# Review work

Use only when the author explicitly invokes this skill, including delegated
assignments within that review. Resolve `<plugin-root>` from this file's location:
it is the directory containing `plugin.json`, two directories above this skill
directory.

1. Read `<plugin-root>/support/skills/review-work/SKILL.md` and the references it
   calls for. Follow its setup, profile, review process, calibration, stopping
   rules, and acceptance requirements. Complete the core's execution-isolation
   gate before write-capable tools, including dependency setup and browser QA.
2. Load named dependencies from `<plugin-root>/support/skills/<name>/` by absolute
   path, including the shared routing and roster references when called for.
   Use the core review skill's grouped routing choice, independent roles and
   single-assessment process. Share only filtered obligations and the required procedures with each
   reader. Default to full scope and blind disclosure throughout.
   Verify actual author authorization for any user-owned task chat or scoped message.
3. Run the bound controller using Python 3.14 or later. Read its usage with:

   ```text
   python -I -B <plugin-root>/support/skills/review-work/scripts/review.py --help
   ```

   Follow the core's reporting reference for the input schema, rendering command,
   output location, and verification. Link the resulting report and evidence.

The review core owns the workflow and any goal-mode choice. Do not create a goal
without the author's explicit request. The controller uses the shared Python
core directly. It requires no implementation session or hook enrollment.
