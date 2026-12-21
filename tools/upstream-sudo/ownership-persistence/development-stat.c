/* Keep Darwin declarations in a separate translation unit from Linux stat. */
#include <sys/stat.h>
#include <darling/emulation/conversion/stat/recorded.h>

_Static_assert(sizeof(struct stat) == 120 && sizeof(darling_stat64_t) == 144,
	"expected the Darwin x86_64 legacy and wide layouts");

int matches_darwin_stat(const struct darling_recorded_path_stat* record)
{
	struct stat legacy;
	darling_stat64_t wide;
	if (darling_recorded_path_stat_project(record, &legacy) ||
		darling_recorded_path_stat_project64(record, &wide))
		return 0;
	const struct darling_recorded_regular_stat* fields = &record->fields;
	const unsigned mode = fields->permissions | (record->kind == DARLING_RECORDED_KIND_DIRECTORY ? S_IFDIR : S_IFREG);
	return legacy.st_mode == mode && wide.st_mode == mode &&
		legacy.st_uid == fields->uid && wide.st_uid == fields->uid &&
		legacy.st_gid == fields->gid && wide.st_gid == fields->gid &&
		legacy.st_dev == fields->device && wide.st_dev == fields->device &&
		legacy.st_ino == fields->inode && wide.st_ino == fields->inode &&
		legacy.st_nlink == fields->links && wide.st_nlink == fields->links;
}
