# Installer cutover

The actual CLI and GUI use the adapter in the pinned installer fork. Its old GzipReader, CPIOArchive and PbzxReader source and headers are deleted. The installer continues to own package policy, BOM, receipts, scripts and destination semantics. Tests verify physical hardlinks, CLI package installation, GUI regression and isolated upstream sudo package installation. Guest qualification remains mandatory.
