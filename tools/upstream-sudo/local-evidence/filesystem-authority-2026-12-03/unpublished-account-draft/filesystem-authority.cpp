#include <darlingserver/filesystem-authority.hpp>
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <limits>
#include <map>
#include <mutex>
#include <new>
#include <set>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace DarlingServer::Filesystem {
using namespace Records;
namespace {
constexpr size_t maxTransfer = 1024 * 1024;
struct Node { Key key; Kind kind; FD descriptor; };
using Nodes = std::map<Key, std::shared_ptr<Node>>;
using Paths = std::map<std::string, Key>;

bool sameFile(const struct stat& a, const struct stat& b) { return a.st_dev == b.st_dev && a.st_ino == b.st_ino; }
int nativeKind(mode_t mode, Kind& output) {
	if (S_ISREG(mode)) output = Kind::Regular;
	else if (S_ISDIR(mode)) output = Kind::Directory;
	else if (S_ISLNK(mode)) output = Kind::Symlink;
	else return -EOPNOTSUPP;
	return 0;
}
int privateDirectory(int borrowed, FD& output) {
	struct stat original{}, opened{};
	if (fstat(borrowed, &original) < 0) return -errno;
	FD candidate(openat(borrowed, ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
	if (candidate.fd() < 0 || fstat(candidate.fd(), &opened) < 0) return -errno;
	if (!sameFile(original, opened) || opened.st_uid != geteuid() || (opened.st_mode & 07777) != 0700) return -EPERM;
	output = std::move(candidate); return 0;
}
int names(int fd, std::vector<std::string>& output) {
	FD duplicate(openat(fd, ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
	if (duplicate.fd() < 0) return -errno;
	int raw = duplicate.extract(); DIR* directory = fdopendir(raw);
	if (!directory) { int error = -errno; close(raw); return error; }
	std::unique_ptr<DIR, int(*)(DIR*)> guard(directory, closedir);
	std::vector<std::string> candidate;
	errno = 0;
	while (auto* item = readdir(directory)) {
		if (!strcmp(item->d_name, ".") || !strcmp(item->d_name, "..")) continue;
		if (candidate.size() == maxEdges) return -E2BIG;
		candidate.emplace_back(item->d_name); errno = 0;
	}
	if (errno) return -errno;
	std::sort(candidate.begin(), candidate.end()); output = std::move(candidate); return 0;
}
// Live descriptor ancestry only, never persistent identity. No handle encoding
// is requested for ancestors outside the caller-owned component directories.
int within(int child, int ancestor, bool& result) {
	struct stat target{}; if (fstat(ancestor, &target) < 0) return -errno;
	FD cursor(fcntl(child, F_DUPFD_CLOEXEC, 0)); if (cursor.fd() < 0) return -errno;
	for (unsigned depth = 0; depth < 256; ++depth) {
		struct stat here{}, parent{};
		if (fstat(cursor.fd(), &here) < 0) return -errno;
		if (sameFile(here, target)) { result = true; return 0; }
		FD next(openat(cursor.fd(), "..", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
		if (next.fd() < 0 || fstat(next.fd(), &parent) < 0) return -errno;
		if (sameFile(here, parent)) { result = false; return 0; }
		cursor = std::move(next);
	}
	return -ELOOP;
}
int distinctDirectories(int root, int stage, int store) {
	const int descriptors[] = {root, stage, store};
	for (int a : descriptors) for (int b : descriptors) {
		if (a == b) continue;
		bool contained = false; int error = within(a, b, contained);
		if (error) return error;
		if (contained) return -EINVAL;
	}
	return root == stage || root == store || stage == store ? -EINVAL : 0;
}
Record* record(Snapshot& snapshot, const Key& key) {
	auto item = std::lower_bound(snapshot.records.begin(), snapshot.records.end(), key,
		[](const Record& value, const Key& wanted) { return value.key < wanted; });
	return item == snapshot.records.end() || item->key != key ? nullptr : &*item;
}
const Record* record(const Snapshot& snapshot, const Key& key) {
	return record(const_cast<Snapshot&>(snapshot), key);
}
Edge* edge(Snapshot& snapshot, const Key& parent, const std::string& name) {
	auto item = std::find_if(snapshot.edges.begin(), snapshot.edges.end(), [&](const Edge& value) {
		return value.parent == parent && value.name == name;
	});
	return item == snapshot.edges.end() ? nullptr : &*item;
}
const Edge* parentEdge(const Snapshot& snapshot, const Key& key) {
	auto item = std::find_if(snapshot.edges.begin(), snapshot.edges.end(), [&](const Edge& value) { return value.target == key; });
	return item == snapshot.edges.end() ? nullptr : &*item;
}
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
bool member(const OperationCredentials& credentials, uint32_t gid, bool real) {
	return gid == (real ? credentials.realGid : credentials.effectiveGid) ||
		std::find(credentials.supplementaryGroups.begin(), credentials.supplementaryGroups.end(), gid) != credentials.supplementaryGroups.end();
}
int permission(const Metadata& metadata, const OperationCredentials& credentials, int mask, bool real) {
	if ((mask & ~7) || credentials.umask > 0777 || credentials.supplementaryGroups.size() > 256) return -EINVAL;
	uint32_t uid = real ? credentials.realUid : credentials.effectiveUid;
	// Public Darwin access(2) permits privileged X_OK without an execute bit.
	if (!uid) return 0;
	unsigned bits = uid == metadata.uid ? metadata.mode >> 6 : member(credentials, metadata.gid, real) ? metadata.mode >> 3 : metadata.mode;
	return (bits & mask) == static_cast<unsigned>(mask) ? 0 : -EACCES;
}
bool validAccess(DataAccess access) { return access == DataAccess::Read || access == DataAccess::Write || access == DataAccess::ReadWrite; }
bool readable(DataAccess access) { return access == DataAccess::Read || access == DataAccess::ReadWrite; }
bool writable(DataAccess access) { return access == DataAccess::Write || access == DataAccess::ReadWrite; }
}

struct AuthorityReference {
	std::shared_ptr<AuthorityState> owner;
	std::shared_ptr<Node> node;
	FD data;
	DataAccess access;
	AuthorityReference(std::shared_ptr<AuthorityState> owner, std::shared_ptr<Node> node, FD data, DataAccess access);
	~AuthorityReference();
};
struct AuthorityState : std::enable_shared_from_this<AuthorityState> {
	std::mutex mutex;
	std::atomic<ComponentState> phase{ComponentState::ActiveDevelopment};
	std::atomic<size_t> issued{0};
	bool mutating = false;
	ComponentVolume configuration;
	Snapshot snapshot;
	Store store;
	FD rootDirectory, stagingDirectory;
	uint64_t mountId = 0;
	Nodes nodes;

	template<class Function> int perform(Function function) {
		std::lock_guard<std::mutex> lock(mutex);
		if (phase != ComponentState::ActiveDevelopment) return phase == ComponentState::Poisoned ? -EUCLEAN : -EBADF;
		mutating = false;
		try {
			int error = function();
			if (error && mutating) phase = ComponentState::Poisoned;
			mutating = false; return error;
		} catch (const std::bad_alloc&) {
			if (mutating) phase = ComponentState::Poisoned;
			mutating = false; return -ENOMEM;
		}
	}
	int poison(int error = -ESTALE) { phase = ComponentState::Poisoned; return error; }
	int reference(const RecordedReference& value, std::shared_ptr<Node>& output) {
		if (!value._reference || value._reference->owner.get() != this) return -EBADF;
		if (!record(snapshot, value._reference->node->key)) return poison();
		output = value._reference->node; return 0;
	}
	std::shared_ptr<AuthorityReference> makeReference(const std::shared_ptr<Node>& node, FD data = FD(), DataAccess access = DataAccess::Read) {
		return std::make_shared<AuthorityReference>(shared_from_this(), node, std::move(data), access);
	}
	int capture(int borrowed, std::shared_ptr<Node>& output) {
		FD owned(fcntl(borrowed, F_DUPFD_CLOEXEC, 0)); if (owned.fd() < 0) return -errno;
		struct stat state{}; if (fstat(owned.fd(), &state) < 0) return -errno;
		Kind kind; int error = nativeKind(state.st_mode, kind); if (error) return error;
		if (kind == Kind::Directory) {
			FD readableDirectory(openat(owned.fd(), ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
			if (readableDirectory.fd() < 0) return -errno;
			owned = std::move(readableDirectory);
		}
		Key key; uint64_t mount;
		error = captureKey(owned.fd(), configuration.volume, configuration.generation, key, mount); if (error) return error;
		if (mountId && mount != mountId) return -EXDEV;
		auto node = std::make_shared<Node>(); node->key = std::move(key); node->kind = kind; node->descriptor = std::move(owned);
		output = std::move(node); return 0;
	}
	int scan(const std::shared_ptr<Node>& directory, const std::string& path, unsigned depth,
		Nodes& found, Paths& paths, std::vector<Edge>& edges) {
		if (depth > maxDepth || found.size() > maxObjects) return -E2BIG;
		std::vector<std::string> children; int error = names(directory->descriptor.fd(), children); if (error) return error;
		for (const auto& name : children) {
			if (!validName(name) || edges.size() == maxEdges) return -E2BIG;
			std::string childPath = path.empty() ? name : path + "/" + name;
			if (childPath.size() > 4096) return -ENAMETOOLONG;
			FD fd(openat(directory->descriptor.fd(), name.c_str(), O_PATH | O_NOFOLLOW | O_CLOEXEC));
			if (fd.fd() < 0) return -errno;
			std::shared_ptr<Node> child; error = capture(fd.fd(), child); if (error) return error;
			auto existing = found.find(child->key);
			if (existing != found.end() && (child->kind == Kind::Directory || existing->second->kind != child->kind)) return -ELOOP;
			if (existing == found.end()) found.emplace(child->key, child);
			if (found.size() > maxObjects) return -E2BIG;
			paths.emplace(childPath, child->key); edges.push_back({directory->key, name, child->key});
			if (child->kind == Kind::Directory && (error = scan(child, childPath, depth + 1, found, paths, edges))) return error;
		}
		return 0;
	}
	int ancestry(const Key& directory, const OperationCredentials& credentials, bool real) {
		Key cursor = directory;
		for (unsigned depth = 0; depth <= maxDepth; ++depth) {
			auto* value = record(snapshot, cursor); if (!value || value->metadata.kind != Kind::Directory) return -ENOTDIR;
			if (!value->logicalLinks) return -ENOENT;
			int error = permission(value->metadata, credentials, X_OK, real); if (error) return error;
			if (cursor == snapshot.root) return 0;
			auto* parent = parentEdge(snapshot, cursor); if (!parent) return poison();
			cursor = parent->parent;
		}
		return poison(-ELOOP);
	}
	int resolve(const std::shared_ptr<Node>& directory, const std::string& name, std::shared_ptr<Node>& output) {
		if (!validName(name)) return -EINVAL;
		if (directory->kind != Kind::Directory) return -ENOTDIR;
		auto* expected = edge(snapshot, directory->key, name);
		FD fd(openat(directory->descriptor.fd(), name.c_str(), O_PATH | O_NOFOLLOW | O_CLOEXEC));
		if (fd.fd() < 0) return errno == ENOENT && expected ? poison() : -errno;
		std::shared_ptr<Node> actual; int error = capture(fd.fd(), actual); if (error) return poison(error);
		if (!expected || actual->key != expected->target) return poison();
		auto retained = nodes.find(actual->key);
		if (retained == nodes.end() || retained->second->kind != actual->kind) return poison();
		output = retained->second; return 0;
	}
	int parent(const RecordedReference& referenceValue, const OperationCredentials& credentials, bool mutation,
		std::shared_ptr<Node>& output, bool real = false) {
		int error = reference(referenceValue, output); if (error) return error;
		if (output->kind != Kind::Directory) return -ENOTDIR;
		if (mutation && configuration.readOnly) return -EROFS;
		error = ancestry(output->key, credentials, real); if (error) return error;
		return mutation ? permission(record(snapshot, output->key)->metadata, credentials, W_OK | X_OK, false) : 0;
	}
	int sticky(const std::shared_ptr<Node>& directory, const std::shared_ptr<Node>& target, const OperationCredentials& credentials) {
		const auto& parent = record(snapshot, directory->key)->metadata;
		return !(parent.mode & 01000) || !credentials.effectiveUid || credentials.effectiveUid == parent.uid ||
			credentials.effectiveUid == record(snapshot, target->key)->metadata.uid ? 0 : -EPERM;
	}
	int begin(Snapshot& next) {
		if (snapshot.sequence == std::numeric_limits<uint64_t>::max()) return -EOVERFLOW;
		next = snapshot; next.sequence++; next.clean = false;
		return 0;
	}
	int nativeBegin() {
		mutating = true;
		return store.fault(FaultPoint::BeforeNativeMutation);
	}
	int sync(int descriptor) {
		int error = store.fault(FaultPoint::NativeSync); if (error) return error;
		return fsync(descriptor) < 0 ? -errno : 0;
	}
	int commit(Snapshot& next) {
		int error = store.fault(FaultPoint::AfterNativeMutation); if (error) return error;
		account(next); error = store.publish(next); if (error) return error;
		snapshot = std::move(next); return 0;
	}
};
AuthorityReference::AuthorityReference(std::shared_ptr<AuthorityState> ownerValue, std::shared_ptr<Node> nodeValue,
	FD descriptor, DataAccess accessValue): owner(std::move(ownerValue)), node(std::move(nodeValue)), data(std::move(descriptor)), access(accessValue) {
	++owner->issued;
}
AuthorityReference::~AuthorityReference() { --owner->issued; }

namespace {
int construct(int root, int stage, int store, const ComponentVolume& configuration,
	const std::vector<ExplicitSeed>* seeds, std::shared_ptr<Faults> faults, std::shared_ptr<AuthorityState>& output) {
	try {
		if (!getuid() || getuid() != geteuid() || !getgid() || getgid() != getegid()) return -EPERM;
		auto state = std::make_shared<AuthorityState>(); state->configuration = configuration;
		int error = privateDirectory(root, state->rootDirectory); if (error) return error;
		error = privateDirectory(stage, state->stagingDirectory); if (error) return error;
		error = distinctDirectories(state->rootDirectory.fd(), state->stagingDirectory.fd(), store); if (error) return error;
		std::vector<std::string> staged; error = names(state->stagingDirectory.fd(), staged); if (error) return error;
		if (!staged.empty()) return -EUCLEAN;
		Key rootKey, stageKey; uint64_t stageMount;
		error = captureKey(state->rootDirectory.fd(), configuration.volume, configuration.generation, rootKey, state->mountId); if (error) return error;
		error = captureKey(state->stagingDirectory.fd(), configuration.volume, configuration.generation, stageKey, stageMount); if (error) return error;
		if (stageMount != state->mountId || stageKey == rootKey) return -EXDEV;
		error = Store::openAt(store, seeds != nullptr, std::move(faults), state->store); if (error) return error;
		std::shared_ptr<Node> rootNode; error = state->capture(state->rootDirectory.fd(), rootNode); if (error) return error;
		state->nodes.emplace(rootNode->key, rootNode); Paths paths{{"", rootNode->key}};
		std::vector<Edge> edges; error = state->scan(rootNode, "", 0, state->nodes, paths, edges); if (error) return error;
		std::sort(edges.begin(), edges.end());
		if (seeds) {
			if (seeds->size() != paths.size() || seeds->empty()) return -ENODATA;
			std::set<std::string> declared; std::map<Key, Metadata> metadata;
			for (const auto& seed : *seeds) {
				auto found = paths.find(seed.path);
				if (found == paths.end() || !declared.insert(seed.path).second || seed.metadata.kind != state->nodes.at(found->second)->kind) return -EINVAL;
				auto inserted = metadata.emplace(found->second, seed.metadata);
				if (!inserted.second && !(inserted.first->second == seed.metadata)) return -EINVAL;
			}
			state->snapshot.volume = configuration.volume; state->snapshot.generation = configuration.generation;
			state->snapshot.root = rootNode->key; state->snapshot.sequence = 1; state->snapshot.readOnly = configuration.readOnly;
			for (const auto& value : metadata) state->snapshot.records.push_back({value.first, value.second, 0});
			state->snapshot.edges = std::move(edges); account(state->snapshot);
		} else {
			error = state->store.read(state->snapshot); if (error) return error;
			const auto& snapshot = state->snapshot;
			if (!snapshot.clean) return -EUCLEAN;
			if (snapshot.volume != configuration.volume || snapshot.generation != configuration.generation ||
				snapshot.readOnly != configuration.readOnly || snapshot.root != rootNode->key || snapshot.edges != edges ||
				snapshot.records.size() != state->nodes.size()) return -ESTALE;
			for (const auto& value : snapshot.records) {
				auto found = state->nodes.find(value.key);
				if (found == state->nodes.end() || value.metadata.kind != found->second->kind) return -ESTALE;
			}
			if (snapshot.sequence == std::numeric_limits<uint64_t>::max()) return -EOVERFLOW;
			state->snapshot.sequence++; state->snapshot.clean = false;
		}
		// A persisted active session encloses every operation. Restart requires a
		// later successful orderly-close checkpoint, even if no operation ran.
		error = state->store.publish(state->snapshot); if (error) return error;
		output = std::move(state); return 0;
	} catch (const std::bad_alloc&) { return -ENOMEM; }
}
}

int FilesystemAuthority::seedDevelopment(int root, int stage, int store, const ComponentVolume& volume,
	const std::vector<ExplicitSeed>& seeds, std::shared_ptr<Faults> faults, FilesystemAuthority& output) {
	std::shared_ptr<AuthorityState> state; int error = construct(root, stage, store, volume, &seeds, std::move(faults), state);
	if (!error) output._state = std::move(state);
	return error;
}
int FilesystemAuthority::resumeDevelopment(int root, int stage, int store, const ComponentVolume& volume,
	std::shared_ptr<Faults> faults, FilesystemAuthority& output) {
	std::shared_ptr<AuthorityState> state; int error = construct(root, stage, store, volume, nullptr, std::move(faults), state);
	if (!error) output._state = std::move(state);
	return error;
}
int FilesystemAuthority::productionActivationStatus() noexcept { return -EOPNOTSUPP; }
ComponentState FilesystemAuthority::state() const noexcept { return _state ? _state->phase.load() : ComponentState::Closed; }

}
