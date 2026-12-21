# ColorSync named profiles

Little CMS 2 generates the six fixed ICC v4 display profiles on a Linux host.
The checked-in output is shared by ColorSyncProfileCreateWithName and the
installer's two Generic profile files. Normal builds (including PPC) need
neither Little CMS headers nor a guest library. There is no runtime generator.

The input specifications in src/ICCBuilder.c retain Darling's generic
primaries, transfer curves and names. Little CMS computes the adapted
colorants and matrix, writes the tags and serializes the profile. The adapter
keeps tag order and clears the variable header fields to preserve the bytes
returned by ColorSyncProfileCopyData and the profile digest.

External profiles still go through ICCProfile.c. Its duplicate tag selection,
locale precedence, mutable headers and digest coverage are observable API
behavior. Reserializing an arbitrary input would change that behavior.

## Host checks

From this directory, with a C compiler, Little CMS 2 development files
(reference version 2.16) and OpenSSL development files, run

```sh
sh tests/check-named-profiles.sh
```

For an intentional profile update, build the generator and review the diff.
A change in the host library alone should never silently update shipped data.

```sh
cc -Isrc tools/embed.c src/ICCBuilder.c -llcms2 -o /tmp/colorsync-embed
/tmp/colorsync-embed > src/NamedProfiles.h.new && mv src/NamedProfiles.h.new src/NamedProfiles.h
sh tests/check-named-profiles.sh
```

After building Darling, run the guest tests in tests/src/colorsync_*.c
at the repository root, including name caching, generic RGB, header, tags,
description and MD5 checks.
