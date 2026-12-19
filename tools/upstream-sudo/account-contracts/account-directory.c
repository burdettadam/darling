/* The real framework facade is compared with ordinary Libinfo results.
 * No account or password backend is supplied by this test.
 */
#define _DARWIN_C_SOURCE 1
#include "account-check.h"
#include <CoreFoundation/CoreFoundation.h>
#include <OpenDirectory/OpenDirectory.h>
#include <inttypes.h>
#include <pwd.h>
#include <stdio.h>
#include <string.h>

#pragma clang diagnostic ignored "-Wdeprecated-declarations"

static bool value(ODRecordRef record, CFStringRef attribute, const char *expected)
{
    CFErrorRef error = NULL;
    CFStringRef wanted = CFStringCreateWithCString(NULL, expected, kCFStringEncodingUTF8);
    CFArrayRef values = ODRecordCopyValues(record, attribute, &error);
    bool same = error == NULL && wanted && values &&
        CFArrayContainsValue(values, CFRangeMake(0, CFArrayGetCount(values)), wanted);
    if (error) CFRelease(error);
    if (values) CFRelease(values);
    if (wanted) CFRelease(wanted);
    return same;
}

static void user_record(ODNodeRef node, const char *name, uid_t uid, gid_t gid,
    const char *home, const char *shell)
{
    struct passwd pw, *found = NULL;
    char buffer[32768], user_id[32], group_id[32];
    CFErrorRef error = NULL;
    int status = getpwnam_r(name, &pw, buffer, sizeof(buffer), &found);
    snprintf(user_id, sizeof(user_id), "%ju", (uintmax_t)uid);
    snprintf(group_id, sizeof(group_id), "%ju", (uintmax_t)gid);
    bool baseline = status == 0 && found && found->pw_name && !strcmp(found->pw_name, name) &&
        found->pw_uid == uid && found->pw_gid == gid && found->pw_dir && !strcmp(found->pw_dir, home) &&
        found->pw_shell && !strcmp(found->pw_shell, shell);
    account_check(baseline, "the OD comparison starts with the expected Libinfo user record");
    if (!baseline) return;
    CFStringRef username = CFStringCreateWithCString(NULL, name, kCFStringEncodingUTF8);
    account_check(username != NULL, "the public account name converts to a framework string");
    if (!username) return;
    ODRecordRef record = ODNodeCopyRecord(node, kODRecordTypeUsers, username, NULL, &error);
    account_check(record && !error, "the local or search node returns the requested user");
    if (error) { CFRelease(error); error = NULL; }
    if (record) {
        CFStringRef returned_name = ODRecordGetRecordName(record);
        account_check(returned_name && CFEqual(returned_name, username) &&
            value(record, kODAttributeTypeUniqueID, user_id) &&
            value(record, kODAttributeTypePrimaryGroupID, group_id) &&
            value(record, kODAttributeTypeNFSHomeDirectory, found->pw_dir) &&
            value(record, kODAttributeTypeUserShell, found->pw_shell) &&
            value(record, kODAttributeTypeMetaNodeLocation, "/Local/Default"),
            "OD attributes agree with Libinfo and the expected public fields");
        CFRelease(record);
    }
    CFStringRef number = CFStringCreateWithCString(NULL, user_id, kCFStringEncodingUTF8);
    account_check(number != NULL, "the expected UID converts to a framework query value");
    if (number) {
        ODQueryRef query = ODQueryCreateWithNode(NULL, node, kODRecordTypeUsers,
            kODAttributeTypeUniqueID, kODMatchEqualTo, number, NULL, 0, &error);
        account_check(query && !error, "a user query by numeric UID is created");
        if (error) { CFRelease(error); error = NULL; }
        if (query) {
            CFArrayRef results = ODQueryCopyResults(query, false, &error);
            bool exact = results && !error && CFArrayGetCount(results) == 1;
            if (exact) {
                ODRecordRef result = (ODRecordRef)CFArrayGetValueAtIndex(results, 0);
                CFStringRef returned_name = result ? ODRecordGetRecordName(result) : NULL;
                exact = returned_name && CFEqual(returned_name, username);
            }
            account_check(exact, "the UID query returns exactly the same account");
            if (error) { CFRelease(error); error = NULL; }
            if (results) CFRelease(results);
            CFRelease(query);
        }
        CFRelease(number);
    }
    CFRelease(username);
}

static ODNodeRef open_node(unsigned index)
{
    const CFStringRef node_names[] = {CFSTR("/Local/Default"), CFSTR("/Search")};
    CFErrorRef error = NULL;
    ODNodeRef node = ODNodeCreateWithName(NULL, NULL, node_names[index], &error);
    account_check(node && !error, "the real local or search directory node opens");
    if (error) CFRelease(error);
    return node;
}

void account_directory_user(const char *name, uid_t uid, gid_t gid, const char *home, const char *shell)
{
    for (unsigned index = 0; index < 2; ++index) {
        ODNodeRef node = open_node(index);
        if (!node) continue;
        user_record(node, name, uid, gid, home, shell);
        CFRelease(node);
    }
}

void account_directory(const char *const names[4], uid_t uid, gid_t gid)
{
    for (unsigned index = 0; index < 2; ++index) {
        CFErrorRef error = NULL;
        ODNodeRef node = open_node(index);
        if (!node) continue;
        for (unsigned user = 0; user < 3; ++user) {
            char home[160];
            snprintf(home, sizeof(home), "/Users/%s", names[user]);
            user_record(node, names[user], uid + user, gid, home,
                user == 2 ? "/usr/bin/false" : "/bin/sh");
        }
        CFStringRef missing = CFStringCreateWithCString(NULL, names[3], kCFStringEncodingUTF8);
        account_check(missing != NULL, "the absent account name converts to a framework string");
        if (missing) {
            ODRecordRef absent = ODNodeCopyRecord(node, kODRecordTypeUsers, missing, NULL, &error);
            account_check(!absent && !error, "the reserved absent account has no OD record");
            if (error) { CFRelease(error); error = NULL; }
            if (absent) CFRelease(absent);
            CFRelease(missing);
        }
        CFStringRef group_name = CFStringCreateWithCString(NULL, names[0], kCFStringEncodingUTF8);
        account_check(group_name != NULL, "the fixture group name converts to a framework string");
        if (group_name) {
            ODRecordRef group = ODNodeCopyRecord(node, kODRecordTypeGroups, group_name, NULL, &error);
            account_check(group && !error, "the directory node resolves the same fixture group");
            if (error) { CFRelease(error); error = NULL; }
            if (group) {
                char group_id[32];
                snprintf(group_id, sizeof(group_id), "%ju", (uintmax_t)gid);
                account_check(value(group, kODAttributeTypePrimaryGroupID, group_id),
                    "OD group identity agrees with the staged group database");
                for (unsigned member = 0; member < 3; ++member)
                    account_check(value(group, kODAttributeTypeGroupMembership, names[member]),
                        "OD exposes the explicit fixture group member");
                CFRelease(group);
            }
            CFRelease(group_name);
        }
        CFRelease(node);
    }
}
