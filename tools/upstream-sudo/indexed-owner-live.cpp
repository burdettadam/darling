// SPDX-License-Identifier: GPL-3.0-or-later
#include <darlingserver/held-ownership.hpp>
#include <darlingserver/overlay-owner-index.hpp>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>
#include <fstream>
using namespace DarlingServer::Filesystem;

static void check(int error, const char* stage) {
	if (error) {
		fprintf(stderr, "%s failed (%d)\n", stage, error);
		exit(1);
	}
}

static auto pin(const char* path) {
	auto item = std::make_shared<Object>();
	int fd = open(path, O_PATH | O_NOFOLLOW | O_CLOEXEC);
	if (fd < 0) check(-errno, path);
	check(Object::pin(fd, *item), path);
	close(fd);
	return item;
}

static NativeMetadata metadata(const Object& item) {
	NativeMetadata meta{};
	check(item.metadata(meta), "statx");
	return meta;
}

static Records::Key identity(const Object& item) {
	Records::Key key;
	uint64_t mount = 0;
	check(Records::captureKey(item.descriptor(), {'o','v','l','-','o','w','n','e','r'}, {2},
		Records::NativeHandleProfile::IdentityOnly, key, mount), "capture overlay identifier");
	check(mount != metadata(item).mountId, "handle mount");
	return key;
}

int main(int argc, char** argv) {
	check(argc != 2, "test phase");
	const bool remounted = !strcmp(argv[1], "remounted");
	check(!remounted && strcmp(argv[1], "initial"), "unknown phase");
	check(geteuid() == 0, "must run unprivileged");
	MountDomain reference;
	check(MountDomain::capture(9, reference), "detached reference");
	auto root = pin("merged");
	OverlayOwnerIndex index(metadata(*root).mountId);
	HeldOwnership owners;
	const char* paths[] = {"dir", "dir/file", "dir/alias", "dir/link"};
	auto expected = [](const char* path) -> GuestOwner {
		if (!strcmp(path, "dir")) return {502, 21};
		if (!strcmp(path, "dir/link")) return {503, 22};
		return {501, 20};
	};
	for (auto path : paths) {
		auto lower = pin(("lower/" + std::string(path)).c_str());
		struct stat observed{};
		check(fstat(lower->descriptor(), &observed), "lower stat");
		check(owners.add(lower, metadata(*lower).mountId, observed, expected(path)), "record lower");
		Object source;
		check(reference.openAt(reference.root(), path, FinalSymlink::NoFollow, source), path);
		check(index.add(identity(source), lower), "index lower");
	}
	auto verify = [&](const char* path, bool copy = false) {
		auto live = pin(("merged/" + std::string(path)).c_str());
		auto meta = metadata(*live);
		const Object* lower = nullptr;
		int result = index.find(identity(*live), meta.mountId, meta, lower);
		if (copy) {
			check(result != -ENODATA || lower, "independent copy");
			return;
		}
		check(result, path);
		GuestOwner owner{};
		check(owners.lookup(*lower, owner), "owner lookup");
		check(owner.uid != expected(path).uid || owner.gid != expected(path).gid, path);
	};
	if (!remounted) {
		for (auto path : paths) verify(path);
		puts("Lower descendants, symlink and aliases passed");
		std::ofstream("merged/dir/file") << "changed";
	}
	auto contents = [](const char* path) {
		std::string s;
		std::ifstream(path) >> s;
		return s;
	};
	check(contents("lower/dir/file") != "original" || contents("merged/dir/file") != "changed"
		|| contents("merged/dir/alias") != "changed", "indexed alias copy-up");
	if (!remounted) {
		for (auto path : paths) verify(path);
		std::ofstream("merged/dir/copy") << std::ifstream("merged/dir/file").rdbuf();
		if (rename("merged/dir/alias", "merged/dir/moved")) check(-errno, "rename indexed alias");
		if (link("merged/dir/copy", "merged/dir/alias")) check(-errno, "replace old name with copy");
		if (link("merged/dir/moved", "merged/dir/new-link")) check(-errno, "link copied-up origin");
	}
	for (auto path : {"dir", "dir/file", "dir/link", "dir/moved", "dir/new-link"}) verify(path);
	verify("dir/alias", true);
	check(contents("merged/dir/moved") != "changed" || contents("merged/dir/new-link") != "changed",
		"renamed origin contents");
	puts("Renamed origin, new hard link and replacement at original path passed");
	check(contents("merged/dir/copy") != "changed", "copy contents");
	verify("dir/copy", true);
	puts(remounted ? "Remounted origins and independent copy passed" : "Indexed copy-up and independent copy passed");
}
