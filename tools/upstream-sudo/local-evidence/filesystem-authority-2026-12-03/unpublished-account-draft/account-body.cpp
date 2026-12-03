void account(Snapshot& snapshot) {
	std::sort(snapshot.records.begin(), snapshot.records.end(), [](const Record& a, const Record& b) { return a.key < b.key; });
	std::sort(snapshot.edges.begin(), snapshot.edges.end());
	for (auto& value : snapshot.records) value.logicalLinks = value.key == snapshot.root ? 2 : 0;
	for (const auto& value : snapshot.edges) {
		auto* target = record(snapshot, value.target);
		if (target->metadata.kind == Kind::Directory) {
			target->logicalLinks = 2; ++record(snapshot, value.parent)->logicalLinks;
		} else ++target->logicalLinks;
	}
}
