/* Only force-included by the host test build, never by the guest recipe. */
#define getuid control_getuid
#define geteuid control_geteuid
#define getgid control_getgid
#define getegid control_getegid
#define seteuid control_seteuid
#define setegid control_setegid
#define issetugid control_issetugid
#define execv control_execv
#define sysconf control_sysconf
