# composition: what runs inside a guest

one fact decides almost every case, and it is not the OS's name. it is whether the guest has a
kernel of its own to hand out.

an android guest **is** a linux kernel. so a linux userland is free. a second kernel needs
virtualisation, and no guest of ours has it: no `/dev/kvm`, no `vmx` or `svm` in `/proc/cpuinfo`
(measured 2026-10-31), and nested virt is not supported. everything below follows from that line.

| what you asked for | answer | why |
|---|---|---|
| android on an x86 vm | **yes** | the catalog ships it: android-x86 15, and redroid 15 in plain, samsung and tablet flavours |
| a linux distro inside an android guest | **yes, as a userland** | proot or chroot plus a rootfs: the guest's kernel does the work, so nothing is virtualised |
| windows or macos inside a guest | **refused** | a second kernel needs /dev/kvm, and there is none |
| ubuntu touch, postmarketos, ios | **refused** | device operating systems own their hardware: you flash a phone, you do not run them inside one |
| grapheneos | **yes, but not as a guest** | pixel 6+ only, because it needs verified boot and the titan m2 |

## a userland is not a machine

the linux case is real and cheap, and it is still not a second computer. it shares the guest's
kernel, so it has no lifecycle of its own: `pause`, `freeze` and `burn` act on the android guest
and never on the distro inside it. it has no init, so there is nothing to snapshot, and no kernel
modules of its own. android also restricts user namespaces on many builds, which is why proot's
ptrace trick is what carries it rather than a clean `chroot`.

## box64 and wine are not an operating system

they run *some* x86 windows applications on arm android. that is an app-compat layer: no kernel, no
services, no drivers, no desktop. calling it "windows in android" is the overclaim this file exists
to prevent.

## an emulator build is not the hardened os

grapheneos publishes emulator builds for app-compat testing, and they carry none of the security
properties: no secure element, no hardware verified boot. a build that looks like grapheneos is not
grapheneos, and reporting it as such would be a card that lies.

## what a second kernel would actually take

a host with kvm and nested virtualisation allowed, then `/dev/kvm` exposed into the guest with a
caps flag. that is a host decision, not a guest setting, and nothing in this repo has measured a
host that allows it. until one is measured, "windows in a guest" stays a requirement that is stated
and not checked.
