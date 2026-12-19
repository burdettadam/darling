// Ordinary component control. No guest route, mount operation or authorization.
#include <darlingserver/development-declarations.hpp>
#include <darlingserver/metadata-parser.hpp>
#include <darlingserver/recorded-stat-projection.hpp>
#include "filesystem_authority_support.hpp"

using namespace ComponentTest;

static FD directory(const char* path) {
	FD fd(open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC));
	require(fd.fd() >= 0, path);
	return fd;
}

int main(int argc, char** argv) {
	if (argc != 3 || !getuid() || !getgid()) return 2;
	const std::string subtree = "opt/darling-ownership-contracts";
	auto lower = directory("private"), catalog = directory("metadata"), root = directory(("private/" + subtree).c_str());
	auto stage = directory("stage"), store = directory("store");
	InstallationDeclarations input;
	okay(InstallationDeclarations::snapshotAt(lower.fd(), catalog.fd(), input), "capture producer declarations");
	DevelopmentDeclarations expected{};
	expected.subtree = subtree;
	require(MetadataParsing::decodeDigest(argv[1], expected.generation) &&
		MetadataParsing::decodeDigest(argv[2], expected.payloadGeneration), "producer digests");
	auto regular = metadata(Kind::Regular, 0, 0, 0666);
	expected.seeds = {{"", metadata(Kind::Directory, 0, 0, 0755)}, {"links", metadata(Kind::Directory, 0, 0, 0777)},
		{"lower", regular}, {"links/source", regular}, {"links/alias", regular}};
	expected.regularAliases = {{"links/alias", "links/source"}};
	WritableObjectPins pins;
	for (const auto& seed : expected.seeds) {
		const int flags = seed.metadata.kind == Kind::Directory ? O_PATH | O_DIRECTORY : O_RDONLY;
		FD fd(openat(root.fd(), seed.path.empty() ? "." : seed.path.c_str(), flags | O_NOFOLLOW | O_CLOEXEC));
		auto pin = std::make_shared<Object>();
		okay(Object::pin(fd.fd(), *pin), "retain fixture object");
		pins.emplace(seed.path, std::move(pin));
	}
	auto config = volume();
	config.writableFileNumbers = true;
	config.writableReporting = GuestReportingSelection{INT32_MAX, {GuestStatSource::BackingObservation, 0, 0}};
	FilesystemAuthority a;
	auto start = [&] { return seedDeclaredDevelopment(root.fd(), stage.fd(), store.fd(), config, expected, input, pins, a); };
	expected.generation[0] ^= 1;
	check(start() == -ESTALE, "reject different declaration generation");
	expected.generation[0] ^= 1;
	expected.payloadGeneration[0] ^= 1;
	check(start() == -ESTALE, "reject different payload generation");
	expected.payloadGeneration[0] ^= 1;
	expected.seeds.front().metadata.uid = getuid();
	check(start() == -ESTALE, "native owner cannot replace authored root");
	expected.seeds.front().metadata.uid = 0;
	expected.regularAliases.clear();
	check(start() == -ESTALE, "reject missing alias group");
	expected.regularAliases = {{"links/alias", "links/source"}};
	std::swap(pins.at("lower"), pins.at("links/source"));
	check(start() == -ESTALE, "identical payloads cannot substitute for pinned objects");
	std::swap(pins.at("lower"), pins.at("links/source"));
	char original;
	require(pread(pins.at("lower")->descriptor(), &original, 1, 0) == 1 && original != 'X', "original byte");
	FD writable(openat(root.fd(), "lower", O_WRONLY | O_NOFOLLOW | O_CLOEXEC));
	require(pwrite(writable.fd(), "X", 1, 0) == 1, "change private bytes");
	check(start() == -ESTALE, "reject modified payload on the same inode");
	require(pwrite(writable.fd(), &original, 1, 0) == 1, "restore private bytes");
	writable = FD();
	require(fchmod(root.fd(), 0755) == 0, "set public directory mode");
	check(start() == -EPERM, "catalog cannot admit a nonprivate backing root");
	require(fchmod(root.fd(), 0700) == 0, "restore private directory mode");
	okay(start(), "match installer snapshot before fresh private seed");
	auto user = credentials();
	RecordedReference top, links, file, alias;
	okay(a.root(top), "root");
	okay(a.lookup(top, "links", user, links), "declared directory");
	okay(a.open(links, "source", user, DataAccess::ReadWrite, file), "open source");
	okay(a.write(file, user, 0, bytes("changed")), "write source");
	okay(a.rename(links, "alias", links, "renamed", user), "rename alias");
	okay(a.open(links, "renamed", user, DataAccess::Read, alias), "open renamed alias");
	darling_recorded_path_stat first{}, second{};
	okay(developmentWritablePathStat(status(a, file), first), "held stat");
	okay(developmentWritablePathStat(status(a, alias), second), "alias stat");
	check(first.fields.uid == 0 && first.fields.gid == 0 && first.fields.permissions == 0666 &&
		first.fields.links == 2 && second.fields.inode == first.fields.inode && second.fields.uid == 0 &&
		second.fields.gid == 0 && second.fields.permissions == 0666 && second.fields.links == 2 &&
		read(a, alias).substr(0, 7) == "changed", "ordinary write and rename preserve installer metadata");
	top.reset(); links.reset(); file.reset(); alias.reset();
	okay(a.close(), "orderly private close");
	// Resume from the clean store. The original installation bytes and
	// pathname set are deliberately no longer current after the write.
	auto moved = pins.extract("links/alias");
	moved.key() = "links/renamed";
	pins.insert(std::move(moved));
	FilesystemAuthority resumed;
	okay(FilesystemAuthority::resumeDevelopment(root.fd(), stage.fd(), store.fd(), config, {}, resumed, &pins),
		"resume with surviving retained objects");
	okay(resumed.root(top), "resumed root");
	okay(resumed.lookup(top, "links", user, links), "resumed directory");
	okay(resumed.open(links, "renamed", user, DataAccess::Read, alias), "resumed alias");
	darling_recorded_path_stat after{};
	okay(developmentWritablePathStat(status(resumed, alias), after), "resumed metadata");
	check(after.fields.inode == first.fields.inode && after.fields.links == 2 && after.fields.uid == 0 &&
		after.fields.gid == 0 && after.fields.permissions == 0666 && read(resumed, alias).substr(0, 7) == "changed",
		"clean resume retains edited payload and original guest owner");
	top.reset(); links.reset(); alias.reset();
	okay(resumed.close(), "close resumed authority");
	return finish("development declarations");
}
