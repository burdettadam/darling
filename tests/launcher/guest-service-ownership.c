// SPDX-License-Identifier: GPL-3.0-or-later
// Read-only Darwin fixture for a disposable Rootless prefix before shellspawn.
#include <fcntl.h>
#include <stdint.h>
#include <sys/attr.h>
#include <sys/stat.h>
#include <unistd.h>

static const char* const paths[] = {
	"/System/Library/LaunchDaemons",
	"/System/Library/LaunchAgents",
	"/Library/LaunchDaemons",
	"/Library/LaunchAgents",
	"/System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist",
	"/usr/libexec/shellspawn",
};

// Same returned-mask layout as XNU's getattrlist-ownership test.
struct ownership {
	uint32_t length;
	attribute_set_t returned;
	uid_t uid;
	gid_t gid;
};

static int checkPath(unsigned index, uid_t* uid, gid_t* gid)
{
	const char* path = paths[index];
	struct stat named, held;
	if (stat(path, &named))
		return 30;
	mode_t expected = index < 4 ? S_IFDIR | 0755 : S_IFREG | (index == 4 ? 0644 : 0755);
	if (named.st_mode != expected)
		return 40;
	int fd = open(path, O_RDONLY | O_NOFOLLOW);
	if (fd < 0)
		return 50;
	int error = fstat(fd, &held);
	if (close(fd) || error || named.st_dev != held.st_dev || named.st_ino != held.st_ino ||
		named.st_mode != held.st_mode || named.st_uid != held.st_uid || named.st_gid != held.st_gid)
		return 60;
	struct attrlist request = {
		.bitmapcount = ATTR_BIT_MAP_COUNT,
		.commonattr = ATTR_CMN_RETURNED_ATTRS | ATTR_CMN_OWNERID | ATTR_CMN_GRPID,
	};
	struct ownership attrs = {0};
	if (getattrlist(path, &request, &attrs, sizeof(attrs), FSOPT_NOFOLLOW) ||
		attrs.length != sizeof(attrs) || attrs.returned.commonattr != request.commonattr)
		return 70;
	if (attrs.uid != named.st_uid || attrs.gid != named.st_gid)
		return 80;
	if (index && (*uid != named.st_uid || *gid != named.st_gid))
		return 90;
	*uid = named.st_uid;
	*gid = named.st_gid;
	return 0;
}

int main(void)
{
	uid_t uid = 0;
	gid_t gid = 0;
	for (unsigned i = 0; i < sizeof(paths) / sizeof(paths[0]); i++) {
		int error = checkPath(i, &uid, &gid);
		if (error)
			return error + i;
	}
	// Distinguish an observed result from an unrelated process exiting zero.
	if (getuid() != 0 || geteuid() != 0)
		return 110;
	if (uid == 0 && gid == 0)
		return 100;
	return uid == 1000 && gid == 1000 ? 101 : 102;
}
