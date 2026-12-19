/* Inherit Darling's target feature checks, never the Linux host's config.h. */
#include "../external/libarchive/config.h"
#define HAVE_LIBXML_XMLREADER_H 1
#define HAVE_LIBXML_XMLWRITER_H 1
#define HAVE_LIBXML_XMLVERSION_H 1
#undef LIBARCHIVE_VERSION_NUMBER
#undef LIBARCHIVE_VERSION_STRING
#undef PACKAGE_VERSION
#undef PACKAGE_STRING
#undef VERSION
#define LIBARCHIVE_VERSION_NUMBER "3008011"
#define LIBARCHIVE_VERSION_STRING "3.8.11"
#define PACKAGE_VERSION "3.8.11"
#define PACKAGE_STRING "libarchive 3.8.11"
#define VERSION "3.8.11"
