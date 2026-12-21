# PBZX qualification

The published libarchive fork pin 3b4887af7c0dbe554f5ba6e09e87eb4e9b47f195 incorporates the qualified PBZX filter and GZIP integrity work. It uses liblzma, supports explicit-size and known legacy final-zero framing, rejects unsupported magic and malformed lengths, and bounds decoded chunks and decoder memory. The public proposal libarchive #2857 was examined and its contributor copyright preserved. No private Apple code was used.

Run sh qualify-pinned.sh to exercise the actual pinned sources, upstream GZIP test, 21 PBZX cases, payload tests, physical inode tests, and XIP fixtures. Synthetic legacy XIP tests do not establish comprehensive real-world XIP compatibility.
