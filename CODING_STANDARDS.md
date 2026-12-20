# Coding standards

For whoever reviews a change. These are judgement calls; what a program can check belongs in a test, in the compiler's warnings or in
`tools/check_commit.py`.

## A report states what was found

Each line of the viewer's report comes from the thing itself, such as the device that draws. A line that repeats what was asked for
makes its test pass whatever happens.

## A test is seen to fail

For each criterion, name the fault it stands for, put it in, and see a test fail. A fault that no test notices is a finding.

## What can be seen is checked by looking

For a change to what the owner sees, save pictures with a script and look at them, at several sizes or moments. Say what you could not see.

## A looser limit is the owner's to accept

A raised limit, a lowered count or a removed check in a test, or a new kind of file let through by `tools/check_commit.py`, is a finding until
the owner knows the old limit, the new one, and what is now let through.
