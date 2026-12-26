// Ordinary component control. No guest route, mount operation or authorization.
#include <darlingserver/development-copy.hpp>
#include <darlingserver/metadata-parser.hpp>
#include <darlingserver/filesystem-path-resolver.hpp>
#include <darlingserver/recorded-stat-projection.hpp>
#include "filesystem_authority_support.hpp"
#include <charconv>
#include <cstring>
#include <initializer_list>

using namespace ComponentTest;

extern "C" int matches_darwin_stat(const darling_recorded_path_stat*);

static FD directory(const char* path) {
	FD fd(open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC));
	require(fd.fd() >= 0, path);
	return fd;
}

static void checkParent(FilesystemAuthority& authority, const RecordedReference& links,
	const OperationCredentials& user, const WritableObjectPins& pins) {
	NativeMetadata native{};
	okay(pins.at("links")->metadata(native), "inspect private parent");
	check(native.owner == getuid() && native.group == getgid() && (native.mode & 07777) == 0700,
		"backing parent remains private to the ordinary user");
	PathContext context;
	okay(PathContext::create(authority, context), "create parent context");
	PathResolver paths(std::move(context));
	RecordedStatus record{};
	okay(paths.status("/links", user, PathFinalSymlink::Retain, record), "resolve parent");
	darling_recorded_path_stat named{}, held{};
	okay(developmentWritablePathStat(record, named), "project parent path");
	okay(developmentWritablePathStat(status(authority, links), held), "project held parent");
	for (const auto& value : {named, held})
		check(darling_recorded_path_stat_valid_transport(&value) && matches_darwin_stat(&value) &&
			value.kind == DARLING_RECORDED_KIND_DIRECTORY &&
			value.fields.uid == 0 && value.fields.gid == 0 && value.fields.permissions == 0777 &&
			value.fields.inode && value.fields.inode == held.fields.inode && value.fields.device == held.fields.device,
			"parent path and held directory retain the installation owner and mode");
}

static void checkNames(FilesystemAuthority& authority, const RecordedReference& held,
	const OperationCredentials& user, std::initializer_list<const char*> names, uint64_t inode) {
	PathContext context;
	okay(PathContext::create(authority, context), "create path context");
	PathResolver paths(std::move(context));
	darling_recorded_path_stat descriptor{};
	okay(developmentWritablePathStat(status(authority, held), descriptor), "project open file");
	check(darling_recorded_path_stat_valid_transport(&descriptor) && matches_darwin_stat(&descriptor) &&
		descriptor.fields.inode == inode &&
		descriptor.fields.uid == 0 && descriptor.fields.gid == 0 && descriptor.fields.permissions == 0666 &&
		descriptor.fields.links == names.size(), "descriptor preserves declared metadata");
	for (auto path : names) {
		RecordedStatus record{};
		darling_recorded_path_stat named{};
		okay(paths.status(path, user, PathFinalSymlink::Follow, record), "resolve named status");
		okay(developmentWritablePathStat(record, named), "project named status");
		check(darling_recorded_path_stat_valid_transport(&named) && matches_darwin_stat(&named) &&
			named.fields.inode == inode &&
			named.fields.device == descriptor.fields.device && named.fields.uid == 0 && named.fields.gid == 0 &&
			named.fields.permissions == 0666 && named.fields.links == names.size() && named.fields.size == descriptor.fields.size,
			"path and open file agree on identity, owner, permissions, links and size");
	}
}

static int checkInstalledHome(const char* declarations, const char* payloads) {
	const auto owner = credentials(60010, 60020);
	const auto other = credentials(60011, 60020);
	const auto home = metadata(Kind::Directory, 60010, 60020, 0700);
	DevelopmentDeclarations expected{};
	expected.subtree = "Users/darling-sudo-test-auth";
	expected.seeds = {{"", home}};
	require(MetadataParsing::decodeDigest(declarations, expected.generation) &&
		MetadataParsing::decodeDigest(payloads, expected.payloadGeneration), "detached home digests");
	auto source = directory("prefix"), catalog = directory("transaction/home-catalog-input/metadata");
	auto parent = directory("private/Users"), stage = directory("private/stage"), store = directory("private/store");
	InstallationDeclarations installed;
	okay(InstallationDeclarations::snapshotAt(source.fd(), catalog.fd(), installed), "capture installed home declaration");
	DeclaredObject origin;
	okay(installed.bind(expected.subtree, origin), "pin the installed home");
	auto original = std::make_shared<Object>();
	okay(Object::pin(origin.object().descriptor(), *original), "retain source home");
	WritableObjectPins sourcePins{{"", original}}, pins;
	auto config = volume();
	config.handleProfile = NativeHandleProfile::IdentityOnly;
	config.writableFileNumbers = true;
	config.writableReporting = GuestReportingSelection{INT32_MAX, {GuestStatSource::BackingObservation, 0, 0}};
	okay(copyDeclaredDevelopment(parent.fd(), "darling-sudo-test-auth", config, expected, installed, sourcePins, pins),
		"copy the checked home into disposable backing");
	auto tree = directory("private"), root = directory(("private/" + expected.subtree).c_str());
	InstallationDeclarations copied;
	okay(InstallationDeclarations::snapshotAt(tree.fd(), catalog.fd(), copied), "capture detached catalog");
	bool same = false;
	okay(origin.matches(root.fd(), same), "compare detached and source root");
	require(!same, "detached root must not alias the installed home");
	FilesystemAuthority authority;
	okay(seedDeclaredDevelopment(root.fd(), stage.fd(), store.fd(), config, expected, copied, pins, authority),
		"seed detached home from matched pins and catalog");
	auto checkHome = [&](const PathResolver& paths) {
		RecordedReference held;
		RecordedStatus named{};
		okay(authority.root(held), "hold home root");
		okay(paths.status("/", owner, PathFinalSymlink::Reject, named), "observe named home");
		const auto retained = status(authority, held);
		check(named.metadata == home && retained.metadata == home && named.key == retained.key &&
			named.writableFileNumber && named.writableFileNumber == retained.writableFileNumber,
			"the named and held home preserve its authored identity and metadata");
		return named.key;
	};
	Key homeKey{};
	{
		PathContext context;
		okay(PathContext::create(authority, context), "resolve paths in detached home");
		PathResolver paths(std::move(context));
		homeKey = checkHome(paths);
		RecordedReference marker;
		check(paths.create("/probe", other, Kind::Regular, 0600, {}, DataAccess::ReadWrite, marker) == -EACCES && !marker,
			"non-owner cannot create in the private home");
		okay(paths.create("/probe", owner, Kind::Regular, 0600, {}, DataAccess::ReadWrite, marker),
			"owner can create a file in the detached home");
		okay(authority.write(marker, owner, 0, bytes("detached\n")), "write detached file");
		okay(authority.syncFile(marker), "sync detached file");
	}
	okay(authority.close(), "checkpoint detached home");
	check(authority.closeStatus() == CloseStatus::Confirmed, "detached store closed cleanly");
	pins.clear();
	auto probe = metadata(Kind::Regular, 60010, 60020, 0600);
	probe.contentRevision = 2;
	expected.seeds.push_back({"probe", probe});
	okay(pinPrivateDevelopment(root.fd(), expected, pins), "pin revised detached inventory");
	okay(FilesystemAuthority::resumeDevelopment(root.fd(), stage.fd(), store.fd(), config, {}, authority,
		&pins, &expected.seeds), "reopen the revised detached store");
	{
		PathContext context;
		okay(PathContext::create(authority, context), "resolve paths after reopen");
		PathResolver paths(std::move(context));
		check(checkHome(paths) == homeKey, "home identity survives reopen");
		RecordedReference marker;
		okay(paths.open("/probe", owner, DataAccess::Read, PathFinalSymlink::Reject, marker), "reopen detached file");
		check(status(authority, marker).metadata == probe && read(authority, marker) == "detached\n",
			"file ownership and bytes survive reopen");
	}
	okay(authority.close(), "close reopened detached home store");
	return finish("detached installed home");
}

int main(int argc, char** argv) {
	if (!getuid() || !getgid()) return 2;
	if (argc == 4 && std::string(argv[1]) == "--installed-home")
		return checkInstalledHome(argv[2], argv[3]);
	const bool seed = argc == 4 && std::string(argv[1]) == "--mounted-seed";
	const bool resume = argc == 3 && std::string(argv[1]) == "--mounted-resume";
	if (!seed && argc != 3) return 2;
	const bool mounted = seed || resume;
	const std::string originalBytes = "Darling copy-up lower payload.\n";
	const std::string modifiedBytes = "Darling copy-up modified payload.\n";
	uint64_t singleInode = 0;
	uint64_t inode = 0;
	if (resume) {
		const auto end = argv[2] + std::strlen(argv[2]);
		const auto parsed = std::from_chars(argv[2], end, inode);
		if (parsed.ec != std::errc{} || parsed.ptr != end || !inode) return 2;
	}
	const std::string subtree = "opt/darling-ownership-contracts";
	const std::string tree = mounted ? "private" : "producer";
	auto root = directory((tree + "/" + subtree).c_str());
	auto stage = directory(mounted ? "private/stage" : "stage"), store = directory("store");
	InstallationDeclarations input;
	DevelopmentDeclarations expected{};
	expected.subtree = subtree;
	if (!resume) {
		auto lower = directory(tree.c_str()), catalog = directory("metadata");
		okay(InstallationDeclarations::snapshotAt(lower.fd(), catalog.fd(), input), "capture producer declarations");
		require(MetadataParsing::decodeDigest(argv[argc - 2], expected.generation) &&
			MetadataParsing::decodeDigest(argv[argc - 1], expected.payloadGeneration), "producer digests");
	}
	auto regular = metadata(Kind::Regular, 0, 0, 0666);
	expected.seeds = {{"", metadata(Kind::Directory, 0, 0, 0755)}, {"links", metadata(Kind::Directory, 0, 0, 0777)},
		{"lower", regular}, {"links/source", regular}, {resume ? "links/renamed" : "links/alias", regular}};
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
	if (mounted) config.handleProfile = Records::NativeHandleProfile::IdentityOnly;
	config.writableFileNumbers = true;
	config.writableReporting = GuestReportingSelection{INT32_MAX, {GuestStatSource::BackingObservation, 0, 0}};
	if (!mounted) {
		auto parent = directory("private/opt");
		WritableObjectPins copied, refused;
		auto copy = [&](WritableObjectPins& result) {
			return copyDeclaredDevelopment(parent.fd(), "darling-ownership-contracts", config, expected, input, pins, result);
		};
		expected.payloadGeneration[0] ^= 1;
		check(copy(refused) == -ESTALE && refused.empty(), "refuse changed receipt before creating a tree");
		expected.payloadGeneration[0] ^= 1;
		okay(copy(copied), "copy only checked payloads into new private backing");
		check(copy(refused) == -EEXIST && refused.empty(), "cannot adopt an existing private tree");
		pins.swap(copied);
		root = directory(("private/" + subtree).c_str());
		auto lower = directory("private"), catalog = directory("metadata");
		okay(InstallationDeclarations::snapshotAt(lower.fd(), catalog.fd(), input), "bind independent backing snapshot");
	}
	auto user = credentials();
	RecordedReference top, links, file, alias;
	if (!resume) {
		FilesystemAuthority a;
		auto start = [&] { return seedDeclaredDevelopment(root.fd(), stage.fd(), store.fd(), config, expected, input, pins, a); };
		// Keep destructive negative controls off the pristine copy-up fixture.
		if (!mounted) {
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
		}
		okay(start(), "match installer snapshot before fresh private seed");
		if (!mounted) {
			okay(a.close(), "checkpoint unedited installation");
			pins.clear();
			require(fchmodat(root.fd(), "links", 0755, 0) == 0, "change nested private mode");
			check(pinPrivateDevelopment(root.fd(), expected, pins) == -EPERM && pins.empty(),
				"no partial inventory after a nonprivate child");
			require(fchmodat(root.fd(), "links", 0700, 0) == 0, "restore nested private mode");
			okay(pinPrivateDevelopment(root.fd(), expected, pins), "rebuild pins after orderly close");
			auto reopen = [&] {
				return resumeDeclaredDevelopment(root.fd(), stage.fd(), store.fd(), config, expected, input, pins, a);
			};
			FD writer(openat(root.fd(), "lower", O_WRONLY | O_NOFOLLOW | O_CLOEXEC));
			char byte;
			require(pread(pins.at("lower")->descriptor(), &byte, 1, 0) == 1 && byte != 'X', "read checkpoint byte");
			require(pwrite(writer.fd(), "X", 1, 0) == 1, "edit checkpoint backing");
			check(reopen() == -ESTALE, "unchanged keys and metadata cannot admit changed installation bytes");
			require(pwrite(writer.fd(), &byte, 1, 0) == 1, "restore checkpoint byte");
			writer = FD();
			okay(reopen(), "reopen original installation after rejected payload");
		}
		okay(a.root(top), "root");
		if (!mounted) {
			RecordedReference single;
			okay(a.open(top, "lower", user, DataAccess::ReadWrite, single), "open private single file");
			singleInode = status(a, single).writableFileNumber.value_or(0);
			require(singleInode != 0, "single file has a stable guest file number");
			checkNames(a, single, user, {"/lower"}, singleInode);
			check(read(a, single) == originalBytes, "private single file starts with the lower bytes");
			okay(a.write(single, user, 0, bytes(modifiedBytes)), "edit private single file");
			okay(a.syncFile(single), "synchronize private single file");
			checkNames(a, single, user, {"/lower"}, singleInode);
			check(read(a, single) == modifiedBytes, "private single file contains the complete edit");
		}
		okay(a.lookup(top, "links", user, links), "declared directory");
		checkParent(a, links, user, pins);
		{
			PathContext context;
			okay(PathContext::create(a, context), "create directory-relative context");
			PathResolver paths(std::move(context));
			RecordedReference original;
			okay(paths.open("source", user, DataAccess::Read, PathFinalSymlink::Reject, original, &links), "open lower source");
			darling_recorded_path_stat lower{};
			okay(developmentWritablePathStat(status(a, original), lower), "lower stat");
			if (!mounted)
				check(lower.fields.inode != singleInode && read(a, original) == originalBytes,
					"editing the single file leaves the separate linked object intact");
			checkNames(a, original, user, {"/links/source", "/links/alias"}, lower.fields.inode);
			original.reset();
			okay(paths.open("source", user, DataAccess::ReadWrite, PathFinalSymlink::Reject, file, &links), "open source");
			okay(a.write(file, user, 0, bytes("changed")), "write source");
			okay(a.syncFile(file), "synchronize edited source");
			okay(paths.rename("alias", &links, "renamed", &links, user), "rename alias");
			checkNames(a, file, user, {"/links/source", "/links/renamed"}, lower.fields.inode);
		}
		okay(a.open(links, "renamed", user, DataAccess::Read, alias), "open renamed alias");
		darling_recorded_path_stat first{}, second{};
		okay(developmentWritablePathStat(status(a, file), first), "held stat");
		okay(developmentWritablePathStat(status(a, alias), second), "alias stat");
		check(first.fields.uid == 0 && first.fields.gid == 0 && first.fields.permissions == 0666 &&
			first.fields.links == 2 && second.fields.inode == first.fields.inode && second.fields.uid == 0 &&
			second.fields.gid == 0 && second.fields.permissions == 0666 && second.fields.links == 2 &&
			read(a, alias).substr(0, 7) == "changed", "ordinary write and rename preserve installer metadata");
		checkParent(a, links, user, pins);
		top.reset(); links.reset(); file.reset(); alias.reset();
		okay(a.close(), "orderly private close");
		inode = first.fields.inode;
		if (seed) {
			std::printf("FIRST_INODE=%llu\n", static_cast<unsigned long long>(inode));
			return finish("mounted seed");
		}
		// Resume from the clean store. The original installation bytes and
		// pathname set are deliberately no longer current after the write.
		auto moved = pins.extract("links/alias");
		moved.key() = "links/renamed";
		pins.insert(std::move(moved));
	}
	// Both links share a revision. Only the private copy also edited the singleton.
	for (auto& entry : expected.seeds) {
		if (entry.path == "links/alias") entry.path = "links/renamed";
		if (entry.path == "links/source" || entry.path == "links/renamed" || (!mounted && entry.path == "lower"))
			++entry.metadata.contentRevision;
	}
	FilesystemAuthority resumed;
	okay(FilesystemAuthority::resumeDevelopment(root.fd(), stage.fd(), store.fd(), config, {}, resumed, &pins, &expected.seeds),
		"resume with retained objects and matching guest metadata");
	okay(resumed.root(top), "resumed root");
	if (!mounted) {
		RecordedReference single;
		okay(resumed.open(top, "lower", user, DataAccess::Read, single), "reopen private single file");
		checkNames(resumed, single, user, {"/lower"}, singleInode);
		check(read(resumed, single) == modifiedBytes, "resumed single file retains the complete edit");
		auto producer = directory(("producer/" + subtree).c_str());
		for (auto name : {"lower", "links/source", "links/alias"})
			check(nativeRead(producer.fd(), name) == originalBytes, "private edits leave producer bytes unchanged");
	}
	okay(resumed.lookup(top, "links", user, links), "resumed directory");
	checkParent(resumed, links, user, pins);
	okay(resumed.open(links, "renamed", user, DataAccess::Read, alias), "resumed alias");
	okay(resumed.open(links, "source", user, DataAccess::Read, file), "resumed source");
	checkNames(resumed, file, user, {"/links/source", "/links/renamed"}, inode);
	darling_recorded_path_stat after{}, source{};
	okay(developmentWritablePathStat(status(resumed, file), source), "resumed source metadata");
	check(source.fields.inode == inode && source.fields.links == 2 && read(resumed, file) == read(resumed, alias),
		"both resumed names retain the same file number and bytes");
	okay(developmentWritablePathStat(status(resumed, alias), after), "resumed metadata");
	check(after.fields.inode == inode && after.fields.links == 2 && after.fields.uid == 0 &&
		after.fields.gid == 0 && after.fields.permissions == 0666 && read(resumed, alias).substr(0, 7) == "changed",
		"clean resume retains edited payload and original guest owner");
	top.reset(); links.reset(); file.reset(); alias.reset();
	okay(resumed.close(), "close resumed authority");
	return finish("development declarations");
}
