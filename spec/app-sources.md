# app sources: where an android app comes from, and what keeps it current

"bring your own apk" is a snapshot, not an install. this is the lane that says so, and offers the
sources that actually keep a guest current.

## the premise, in the owner's words

> in android vms most apps like maritime only let u bring ur own apk. we should allow fdroid etc.
> too bcs apks don't auto update etc.

both halves are right. an apk on a disk never replaces itself, so the guest goes stale on a
schedule nobody chose. and "allow fdroid etc" is not one decision but three: whether the app
updates, who signs the update, and whether staying current costs an identity.

## the rule that survives all of it

an android update must carry **the same signing certificate** as the install it replaces. a
different key is a different app. installing over it silently replaces what was tested, and the
next bug report is about software nobody provisioned.

so: record the certificate fingerprint at install, compare before every update, and refuse rather
than reinstall when it differs. a key change is a legitimate event (a project rotated, or the app
changed hands) and it still needs a person to uninstall and reinstall on purpose.

## the sources

| source | what it is | updates | identity |
|---|---|---|---|
| apk | a file you supply, once | none, pinned | none |
| fdroid | the open catalogue, plus third-party repos you add | prompt, auto, pinned | none |
| obtainium | tracks a release feed for an app in no store | prompt, auto, pinned | none |
| play | google play | prompt, auto, pinned | a google account |
| aurora | a third-party client for play's catalogue | prompt, pinned | a shared anonymous session |

## what each update mode costs

- **none** - a snapshot of a build. honest for a one-off, wrong for anything that has to keep
  working.
- **pinned** - held at a declared version on purpose. this is a fixture, and it is the right
  answer for a machine that must reproduce a bug and the wrong answer for a guest that has to stay
  current. the plan says which one it is.
- **prompt** - the client notices a newer build and a person accepts it. a scheduled run can find
  the guest stale, and that is the trade for not needing root.
- **auto** - the client replaces the build itself. needs the privileged installer. the alternative
  is root, and root fails `mobile_tells`: a card cannot claim both "auto-updating" and "unrooted".

## the refusals

- **apk-never-updates** - a sideloaded apk is a snapshot of a build.
- **different-key-different-app** - the signature rule above.
- **unattended-needs-root** - silent updates need the privileged extension or root.
- **account-is-the-identity** - play needs a google account. the account is the identity, so it is
  the owner's and enrolled by the owner. never created or held here.
- **shared-anonymous-sessions** - aurora's anonymous sessions are shared and rot; when one dies the
  app looks broken and the store looks broken, and neither is true.
- **guessed-release-url** - an obtainium feed has to be named. guessing a url installs whatever is
  at that url.
- **no-store-on-aosp** - redroid is aosp: there is no play store in the image to sign into. a gapps
  image is a different base image, not a setting.
- **pinned-is-a-fixture** - a pin is a fixture, and it says so.

## status

`apk`, `fdroid` and `obtainium` are the paths we hold: none of them needs an identity, all three
are on the guest we already run. `play` and `aurora` are cards with their refusals attached and no
verified run behind them: `verified: false`.

the next step is wiring a source onto the order so the provisioner installs through it rather than
copying a file, and a verify step that compares the certificate fingerprint before and after.
