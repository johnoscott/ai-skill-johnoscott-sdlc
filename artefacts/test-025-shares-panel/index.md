# Test: the owner's Shares panel (025, phase 3)

The owner asked for a "panel for me as the owner to see and manage all the shares" (022). Phase 3 of 025 adds it:
owner-only endpoints on the Worker (`/_owner/*`), the Shares panel in the viewer, and the recipient's side (a
banner, the way up stopping at the share, "this share has ended").

## How it was run

1. **Tests** (`tests/test_artefacts_shares.py`, 3 new): the real Worker under node over a folder bucket, the owner
   signed in by an owner link, a recipient by a share link.
2. **Locally, in a browser** (the pinned headless shell): `make dev-share` (the real Worker on :8796 over the
   preview), signed in as the owner by a local link; then the share's link opened in a fresh browser as a recipient.
   The share was revoked and deleted afterwards.

## Results

| Check | Expected | Got |
|---|---|---|
| Who reaches `/_owner/*` | the owner only; a recipient, or nobody signed in, refused | 200 for the owner; 401 otherwise |
| Writes without a matching Origin, without JSON, or without `x-sdlc-owner` | refused | 403, 415, 403 |
| Over 90 days, or a scope reaching `_shares` | refused | 400 |
| The panel's shares and the CLI's | the same records | a panel share shows in `shares show`; a CLI `extend` after a panel `hide` keeps both |
| Hide, show, extend, new link, revoke, delete, log | as the CLI's | yes; the old link stops on a new one; delete only once revoked |
| The Shares button | for the owner only | shown signed in as the owner; not to a recipient |
| Share a folder from the side bar | the form, what it would show, then a link | "The folder artefacts", 38 artefacts, then the link |
| The share's page in the panel | link, until when, what it shows with hide and show, who opened it, revoke | all there; hiding one made it 37 of 38 |
| The recipient's view | a "Shared with you" banner; the way up stops at the share; no stars, Deleted area or Shares button | as expected |
| Hidden from the panel | gone from the recipient's view | gone |
| Revoked while open | "This share has ended" | shown at the next check |

**All pass**, with the full suite at 246 and lint clean.

Bugs found and fixed while checking: the side bar drew before the owner check was declared (the page didn't load);
an older page-wide style showed the panel's hidden "New share" button; empty parts printed "null"; `make dev-share`
lost its owner link when it handed over to node.

![The owner's panel: a folder share, one artefact hidden, and who opened it](panel-detail.png)

![Making a share from a folder](panel-form.png)

![What the recipient sees](recipient.png)

Still for the owner: the panel on the live site, after the Worker is redeployed (on their word).
